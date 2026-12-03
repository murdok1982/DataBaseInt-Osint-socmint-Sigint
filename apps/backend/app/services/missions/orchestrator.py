"""Orquestador de misión: une máquina de estados, scheduler y auditoría."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from app.services.missions.scheduler import (
    CircuitOpenError,
    ScheduledTask,
    Scheduler,
    TaskState,
)
from app.services.missions.state_machine import (
    InvalidTransition,
    Mission,
    MissionState,
)
from app.services.governance.tlp import TLP


class OrchestratorError(RuntimeError):
    """Operación inválida sobre una misión."""


@dataclass
class MissionOrchestrator:
    """DIRECTOR_CELL en proceso; sin acceso directo a evidencia ni a la DB."""

    scheduler: Scheduler = field(default_factory=Scheduler)
    missions: dict[str, Mission] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)

    # --- alta --------------------------------------------------------
    def create_mission(
        self,
        *,
        name: str,
        purpose: str,
        legal_basis: str,
        created_by: str,
        tlp: TLP | str = TLP.AMBER,
        priority: int = 3,
        mission_id: Optional[str] = None,
        pir: Optional[list[str]] = None,
        eei: Optional[list[str]] = None,
    ) -> Mission:
        """Crea una misión en ``DRAFT`` (no ejecuta nada todavía)."""
        identifier = mission_id or str(uuid.uuid4())
        if identifier in self.missions:
            raise OrchestratorError(f"Misión duplicada: {identifier}")
        mission = Mission(
            mission_id=identifier,
            name=name,
            purpose=purpose,
            legal_basis=legal_basis,
            created_by=created_by,
            tlp=TLP(tlp) if isinstance(tlp, TLP) else TLP(str(tlp).upper()),
            priority=priority,
            pir=list(pir or []),
            eei=list(eei or []),
        )
        self.missions[identifier] = mission
        self._audit("MISSION_CREATED", identifier, created_by, name)
        return mission

    def get_mission(self, mission_id: str) -> Mission:
        mission = self.missions.get(mission_id)
        if mission is None:
            raise OrchestratorError(f"Misión desconocida: {mission_id}")
        return mission

    def transition(
        self,
        mission_id: str,
        target: MissionState | str,
        *,
        actor: str,
        reason: str,
        now: Optional[datetime] = None,
    ) -> Mission:
        """Aplica una transición auditada; no permite saltos de estado."""
        mission = self.get_mission(mission_id)
        mission.transition(target, actor=actor, reason=reason, now=now)
        self._audit(
            "MISSION_TRANSITION",
            mission_id,
            actor,
            f"{mission.state.value}: {reason}",
        )
        if mission.state in {MissionState.CANCELLED, MissionState.COMPLETED}:
            self.scheduler.cancel_mission(
                mission_id, reason=f"misión {mission.state.value.lower()}"
            )
        return mission

    # --- tasking -----------------------------------------------------
    def add_task(
        self,
        mission_id: str,
        *,
        name: str,
        payload: Optional[dict[str, Any]] = None,
        priority: int = 3,
        max_attempts: int = 3,
        timeout_s: float = 60.0,
        idempotency_key: Optional[str] = None,
    ) -> ScheduledTask:
        """Encola una tarea; solo misiones ``ACTIVE`` pueden ampliar tasking."""
        mission = self.get_mission(mission_id)
        if not mission.is_active:
            raise OrchestratorError(
                f"La misión {mission_id} no está ACTIVE (estado={mission.state.value})."
            )
        task = self.scheduler.submit(
            mission_id=mission_id,
            name=name,
            payload=payload,
            priority=priority,
            max_attempts=max_attempts,
            timeout_s=timeout_s,
            idempotency_key=idempotency_key,
        )
        if task.attempts == 0 and task.state is TaskState.PENDING:
            self._audit("TASK_SCHEDULED", mission_id, "system", task.name)
        return task

    def run_due(
        self,
        executor: Callable[[ScheduledTask], Any],
        *,
        limit: int = 10,
        now: Optional[datetime] = None,
    ) -> list[ScheduledTask]:
        """Ejecuta tareas listas; captura fallos y aplica retry/DLQ."""
        processed: list[ScheduledTask] = []
        for _ in range(max(0, limit)):
            try:
                task = self.scheduler.claim(now)
            except (LookupError, CircuitOpenError):
                break
            try:
                result = executor(task)
            except Exception as exc:  # noqa: BLE001 - se convierte en fallo auditado
                self.scheduler.fail(
                    task.task_id,
                    f"{type(exc).__name__}: {exc}",
                    retryable=True,
                    now=now,
                )
                self._audit(
                    "TASK_FAILED", task.mission_id, "system", f"{task.name}: {exc}"
                )
            else:
                current = now or self.scheduler.now_fn()
                if task.deadline is not None and current >= task.deadline:
                    self.scheduler.fail(
                        task.task_id,
                        "timeout: el ejecutor terminó fuera de plazo",
                        retryable=True,
                        now=now,
                    )
                    self._audit(
                        "TASK_TIMEOUT", task.mission_id, "system", task.name
                    )
                else:
                    self.scheduler.succeed(task.task_id, result, now=now)
                    self._audit("TASK_SUCCEEDED", task.mission_id, "system", task.name)
            processed.append(task)
        return processed

    def cancel_mission(
        self, mission_id: str, *, actor: str, reason: str
    ) -> Mission:
        """Cancela la misión y todas sus tareas no terminales."""
        return self.transition(
            mission_id, MissionState.CANCELLED, actor=actor, reason=reason
        )

    def recover(
        self, *, lease_seconds: float = 300.0, now: Optional[datetime] = None
    ) -> list[ScheduledTask]:
        """Recupera tareas huérfanas tras la caída de un worker."""
        recovered = self.scheduler.recover_stale(lease_seconds=lease_seconds, now=now)
        for task in recovered:
            self._audit(
                "TASK_RECOVERED", task.mission_id, "system", task.last_error or ""
            )
        return recovered

    # --- auditoría ---------------------------------------------------
    def _audit(self, action: str, mission_id: str, actor: str, detail: str) -> None:
        self.audit_log.append(
            {
                "at": datetime.now(tz=timezone.utc).isoformat(),
                "action": action,
                "mission_id": mission_id,
                "actor": actor,
                "detail": detail[:500],
            }
        )

    def summary(self) -> dict[str, Any]:
        return {
            "missions": len(self.missions),
            "by_state": {
                state.value: sum(1 for m in self.missions.values() if m.state is state)
                for state in MissionState
            },
            "tasks": self.scheduler.stats(),
            "audit_events": len(self.audit_log),
        }


__all__ = ["MissionOrchestrator", "OrchestratorError"]
