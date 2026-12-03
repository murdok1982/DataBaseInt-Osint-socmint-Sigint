"""Scheduler de tareas de misión con reintentos, timeouts y DLQ."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Optional


class TaskState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    RETRY_WAIT = "RETRY_WAIT"
    SUCCEEDED = "SUCCEEDED"
    DEAD_LETTER = "DEAD_LETTER"
    CANCELLED = "CANCELLED"


TERMINAL_STATES = frozenset(
    {TaskState.SUCCEEDED, TaskState.DEAD_LETTER, TaskState.CANCELLED}
)


class CircuitOpenError(RuntimeError):
    """El circuit breaker está abierto; no se aceptan nuevas ejecuciones."""


class TaskTimeout(RuntimeError):
    """La tarea superó su timeout."""


class TaskStateError(RuntimeError):
    """Operación no válida para el estado actual de la tarea."""


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class CircuitBreaker:
    """Circuit breaker de fallos consecutivos con recuperación half-open."""

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        cooldown_seconds: float = 60.0,
        now_fn: Callable[[], datetime] = _utc_now,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold debe ser >= 1.")
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds no puede ser negativo.")
        self.failure_threshold = failure_threshold
        self.cooldown = timedelta(seconds=cooldown_seconds)
        self.now_fn = now_fn
        self.failures = 0
        self.state = "CLOSED"
        self.opened_at: Optional[datetime] = None

    def allow(self, now: Optional[datetime] = None) -> bool:
        """``True`` si se permite un intento en este instante."""
        current = _as_utc(now or self.now_fn())
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if self.opened_at and current - self.opened_at >= self.cooldown:
                self.state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN: se permite un intento de prueba

    def record_success(self) -> None:
        self.failures = 0
        self.state = "CLOSED"
        self.opened_at = None

    def record_failure(self, now: Optional[datetime] = None) -> None:
        self.failures += 1
        if self.state == "HALF_OPEN" or self.failures >= self.failure_threshold:
            self.state = "OPEN"
            self.opened_at = _as_utc(now or self.now_fn())


@dataclass
class ScheduledTask:
    """Tarea atómica de una misión."""

    task_id: str
    mission_id: str
    name: str
    payload: dict[str, Any] = field(default_factory=dict)
    priority: int = 3
    max_attempts: int = 3
    timeout_s: float = 60.0
    idempotency_key: Optional[str] = None
    state: TaskState = TaskState.PENDING
    attempts: int = 0
    available_at: datetime = field(default_factory=_utc_now)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    started_at: Optional[datetime] = None
    deadline: Optional[datetime] = None
    last_error: Optional[str] = None
    result: Any = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not (self.mission_id or "").strip():
            raise ValueError("mission_id es obligatorio.")
        if not (self.name or "").strip():
            raise ValueError("El nombre de la tarea es obligatorio.")
        if not 1 <= int(self.priority) <= 5:
            raise ValueError("priority debe estar entre 1 y 5.")
        if int(self.max_attempts) < 1:
            raise ValueError("max_attempts debe ser >= 1.")
        if float(self.timeout_s) <= 0:
            raise ValueError("timeout_s debe ser > 0.")

    def _mark(self, state: TaskState, at: datetime, detail: str = "") -> None:
        self.state = state
        self.updated_at = at
        self.history.append(
            {
                "state": state.value,
                "at": _as_utc(at).isoformat(),
                "detail": detail,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "mission_id": self.mission_id,
            "name": self.name,
            "state": self.state.value,
            "priority": self.priority,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "timeout_s": self.timeout_s,
            "idempotency_key": self.idempotency_key,
            "available_at": _as_utc(self.available_at).isoformat(),
            "last_error": self.last_error,
            "result": self.result,
        }


class Scheduler:
    """Cola de tareas en memoria con semántica de reintento y DLQ.

    En producción la cola es Redis/Celery; esta implementación fija el contrato
    de comportamiento (idempotencia, backoff, timeout, circuit breaker) que el
    adaptador distribuido debe respetar.
    """

    def __init__(
        self,
        *,
        now_fn: Callable[[], datetime] = _utc_now,
        breaker: Optional[CircuitBreaker] = None,
        retry_base_seconds: float = 5.0,
        retry_max_seconds: float = 300.0,
    ) -> None:
        self.now_fn = now_fn
        self.breaker = breaker or CircuitBreaker(now_fn=now_fn)
        self.retry_base_seconds = retry_base_seconds
        self.retry_max_seconds = retry_max_seconds
        self._tasks: dict[str, ScheduledTask] = {}
        self._idempotency: dict[str, str] = {}

    # --- alta --------------------------------------------------------
    def submit(
        self,
        *,
        mission_id: str,
        name: str,
        payload: Optional[dict[str, Any]] = None,
        priority: int = 3,
        max_attempts: int = 3,
        timeout_s: float = 60.0,
        idempotency_key: Optional[str] = None,
        available_at: Optional[datetime] = None,
    ) -> ScheduledTask:
        """Encola una tarea; si la clave de idempotencia existe, devuelve la previa."""
        if idempotency_key:
            existing_id = self._idempotency.get(idempotency_key)
            if existing_id and existing_id in self._tasks:
                return self._tasks[existing_id]
        now = self.now_fn()
        task = ScheduledTask(
            task_id=str(uuid.uuid4()),
            mission_id=mission_id,
            name=name,
            payload=dict(payload or {}),
            priority=priority,
            max_attempts=max_attempts,
            timeout_s=timeout_s,
            idempotency_key=idempotency_key,
            available_at=_as_utc(available_at or now),
            created_at=now,
            updated_at=now,
        )
        self._tasks[task.task_id] = task
        if idempotency_key:
            self._idempotency[idempotency_key] = task.task_id
        return task

    # --- consulta ----------------------------------------------------
    def get(self, task_id: str) -> ScheduledTask | None:
        return self._tasks.get(task_id)

    def tasks(self) -> list[ScheduledTask]:
        return list(self._tasks.values())

    def dead_letters(self) -> list[ScheduledTask]:
        return [task for task in self._tasks.values() if task.state is TaskState.DEAD_LETTER]

    # --- ciclo de vida ----------------------------------------------
    def claim(self, now: Optional[datetime] = None) -> ScheduledTask:
        """Reclama la siguiente tarea ejecutable.

        :raises CircuitOpenError: si el circuit breaker está abierto.
        :raises TaskTimeout: no se lanza aquí; se usa :meth:`check_timeouts`.
        """
        current = _as_utc(now or self.now_fn())
        if not self.breaker.allow(current):
            raise CircuitOpenError("Circuit breaker abierto; reintento bloqueado.")
        self.check_timeouts(current)
        runnable = [
            task
            for task in self._tasks.values()
            if task.state in {TaskState.PENDING, TaskState.RETRY_WAIT}
            and _as_utc(task.available_at) <= current
        ]
        if not runnable:
            raise LookupError("No hay tareas ejecutables.")
        task = min(
            runnable,
            key=lambda item: (-item.priority, _as_utc(item.created_at), item.task_id),
        )
        task.attempts += 1
        task.started_at = current
        task.deadline = current + timedelta(seconds=task.timeout_s)
        task._mark(TaskState.RUNNING, current, detail=f"intento {task.attempts}")
        return task

    def succeed(self, task_id: str, result: Any = None, now: Optional[datetime] = None) -> ScheduledTask:
        """Marca la tarea como completada y cierra el circuito."""
        task = self._require(task_id)
        if task.state is not TaskState.RUNNING:
            raise TaskStateError(f"No se puede completar una tarea en {task.state.value}.")
        current = _as_utc(now or self.now_fn())
        task.result = result
        task.last_error = None
        task._mark(TaskState.SUCCEEDED, current)
        self.breaker.record_success()
        return task

    def fail(
        self,
        task_id: str,
        error: str,
        *,
        retryable: bool = True,
        now: Optional[datetime] = None,
    ) -> ScheduledTask:
        """Registra un fallo; reintenta con backoff o envía a la DLQ."""
        task = self._require(task_id)
        if task.state not in {TaskState.RUNNING, TaskState.RETRY_WAIT}:
            raise TaskStateError(f"No se puede fallar una tarea en {task.state.value}.")
        current = _as_utc(now or self.now_fn())
        task.last_error = str(error)[:2000]
        self.breaker.record_failure(current)
        if not retryable or task.attempts >= task.max_attempts:
            task._mark(TaskState.DEAD_LETTER, current, detail=task.last_error)
            return task
        delay = min(
            self.retry_base_seconds * (2 ** max(0, task.attempts - 1)),
            self.retry_max_seconds,
        )
        task.available_at = current + timedelta(seconds=delay)
        task._mark(
            TaskState.RETRY_WAIT,
            current,
            detail=f"reintento en {delay:.0f}s: {task.last_error}",
        )
        return task

    def cancel(self, task_id: str, *, reason: str = "") -> ScheduledTask:
        """Cancela una tarea no terminal."""
        task = self._require(task_id)
        if task.state in TERMINAL_STATES:
            raise TaskStateError(f"La tarea ya está en {task.state.value}.")
        current = self.now_fn()
        task._mark(TaskState.CANCELLED, current, detail=reason or "cancelada")
        return task

    def cancel_mission(self, mission_id: str, *, reason: str = "") -> int:
        """Cancela todas las tareas no terminales de una misión."""
        count = 0
        for task in self._tasks.values():
            if task.mission_id == mission_id and task.state not in TERMINAL_STATES:
                self.cancel(task.task_id, reason=reason)
                count += 1
        return count

    def check_timeouts(self, now: Optional[datetime] = None) -> list[ScheduledTask]:
        """Marca como fallidas las tareas que superaron su deadline."""
        current = _as_utc(now or self.now_fn())
        expired: list[ScheduledTask] = []
        for task in self._tasks.values():
            if (
                task.state is TaskState.RUNNING
                and task.deadline is not None
                and current >= _as_utc(task.deadline)
            ):
                self.fail(
                    task.task_id,
                    f"timeout tras {task.timeout_s:.0f}s",
                    retryable=True,
                    now=current,
                )
                expired.append(task)
        return expired

    def recover_stale(
        self, *, lease_seconds: float = 300.0, now: Optional[datetime] = None
    ) -> list[ScheduledTask]:
        """Recupera tareas ``RUNNING`` cuyo worker desapareció."""
        current = _as_utc(now or self.now_fn())
        recovered: list[ScheduledTask] = []
        for task in self._tasks.values():
            if task.state is not TaskState.RUNNING or task.started_at is None:
                continue
            if current - _as_utc(task.started_at) >= timedelta(seconds=lease_seconds):
                self.fail(
                    task.task_id,
                    "worker perdido: lease expirado",
                    retryable=True,
                    now=current,
                )
                recovered.append(task)
        return recovered

    def stats(self) -> dict[str, int]:
        counts = {state.value: 0 for state in TaskState}
        for task in self._tasks.values():
            counts[task.state.value] += 1
        counts["dlq"] = len(self.dead_letters())
        counts["circuit_open"] = int(self.breaker.state == "OPEN")
        return counts

    def _require(self, task_id: str) -> ScheduledTask:
        task = self._tasks.get(task_id)
        if task is None:
            raise KeyError(f"Tarea desconocida: {task_id}")
        return task


__all__ = [
    "CircuitBreaker",
    "CircuitOpenError",
    "ScheduledTask",
    "Scheduler",
    "TaskState",
    "TaskStateError",
    "TaskTimeout",
    "TERMINAL_STATES",
]
