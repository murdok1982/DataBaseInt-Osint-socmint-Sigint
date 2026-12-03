"""Tests de DIRECTOR_CELL (REQ-04, AC-07, AC-08)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.missions.orchestrator import MissionOrchestrator, OrchestratorError
from app.services.missions.scheduler import (
    CircuitBreaker,
    CircuitOpenError,
    Scheduler,
    TaskState,
)
from app.services.missions.state_machine import InvalidTransition, MissionState

START = datetime(2026, 3, 1, tzinfo=timezone.utc)


class Clock:
    def __init__(self, start: datetime = START) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: float) -> datetime:
        self.current += timedelta(seconds=seconds)
        return self.current


def test_mission_state_machine_rejects_invalid_transition() -> None:
    orchestrator = MissionOrchestrator()
    mission = orchestrator.create_mission(
        name="Misión de prueba",
        purpose="Analizar infraestructura pública autorizada",
        legal_basis="Orden interna 2026-01",
        created_by="analyst-1",
    )
    with pytest.raises(InvalidTransition):
        orchestrator.transition(
            mission.mission_id,
            MissionState.COMPLETED,
            actor="analyst-1",
            reason="salto no permitido",
        )
    orchestrator.transition(
        mission.mission_id, MissionState.APPROVED, actor="admin", reason="aprobada"
    )
    orchestrator.transition(
        mission.mission_id, MissionState.ACTIVE, actor="admin", reason="inicio"
    )
    assert mission.state is MissionState.ACTIVE
    assert len(mission.history) == 2


def test_transition_requires_actor_and_reason() -> None:
    orchestrator = MissionOrchestrator()
    mission = orchestrator.create_mission(
        name="M",
        purpose="Propósito suficientemente largo",
        legal_basis="Base legal",
        created_by="analyst",
    )
    with pytest.raises(InvalidTransition):
        orchestrator.transition(
            mission.mission_id, MissionState.APPROVED, actor="", reason="ok"
        )
    with pytest.raises(InvalidTransition):
        orchestrator.transition(
            mission.mission_id, MissionState.APPROVED, actor="admin", reason=""
        )


def test_scheduler_is_idempotent() -> None:
    scheduler = Scheduler()
    first = scheduler.submit(
        mission_id="m-1", name="tarea", idempotency_key="key-1"
    )
    second = scheduler.submit(
        mission_id="m-1", name="tarea", idempotency_key="key-1"
    )
    assert first.task_id == second.task_id
    assert len(scheduler.tasks()) == 1


def test_scheduler_retries_then_dead_letters() -> None:
    clock = Clock()
    scheduler = Scheduler(now_fn=clock, retry_base_seconds=10)
    task = scheduler.submit(mission_id="m-1", name="fetch", max_attempts=2)
    claimed = scheduler.claim()
    assert claimed.attempts == 1
    scheduler.fail(task.task_id, "temporary")
    assert task.state is TaskState.RETRY_WAIT
    assert task.available_at > clock.current
    clock.advance(10)
    scheduler.claim()
    scheduler.fail(task.task_id, "still failing")
    assert task.state is TaskState.DEAD_LETTER
    assert len(scheduler.dead_letters()) == 1


def test_circuit_breaker_opens_and_recovers() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        failure_threshold=2, cooldown_seconds=30, now_fn=clock
    )
    scheduler = Scheduler(now_fn=clock, breaker=breaker)
    first = scheduler.submit(mission_id="m", name="a")
    second = scheduler.submit(mission_id="m", name="b")
    claimed_first = scheduler.claim()
    scheduler.fail(claimed_first.task_id, "boom")
    claimed_second = scheduler.claim()
    scheduler.fail(claimed_second.task_id, "boom")
    assert breaker.state == "OPEN"
    with pytest.raises(CircuitOpenError):
        scheduler.claim()
    scheduler.cancel(first.task_id, reason="aislar prueba")
    scheduler.cancel(second.task_id, reason="aislar prueba")
    clock.advance(31)
    third = scheduler.submit(mission_id="m", name="c")
    claimed = scheduler.claim()
    assert claimed.task_id == third.task_id
    assert breaker.state == "HALF_OPEN"
    scheduler.succeed(third.task_id)
    assert breaker.state == "CLOSED"


def test_timeout_and_stale_recovery() -> None:
    clock = Clock()
    scheduler = Scheduler(now_fn=clock)
    task = scheduler.submit(mission_id="m", name="slow", timeout_s=10)
    scheduler.claim()
    clock.advance(11)
    expired = scheduler.check_timeouts()
    assert expired == [task]
    assert task.state is TaskState.RETRY_WAIT
    # Forzar una tarea RUNNING huérfana y recuperarla.
    task2 = scheduler.submit(mission_id="m", name="orphan", timeout_s=1000)
    scheduler.claim()
    clock.advance(400)
    recovered = scheduler.recover_stale(lease_seconds=300)
    assert task2 in recovered
    assert task2.state is TaskState.RETRY_WAIT


def test_orchestrator_requires_active_mission_and_runs_tasks() -> None:
    orchestrator = MissionOrchestrator()
    mission = orchestrator.create_mission(
        name="Misión",
        purpose="Propósito suficientemente largo",
        legal_basis="Base legal",
        created_by="analyst",
    )
    with pytest.raises(OrchestratorError):
        orchestrator.add_task(mission.mission_id, name="tarea")
    orchestrator.transition(
        mission.mission_id, MissionState.APPROVED, actor="admin", reason="aprobada"
    )
    orchestrator.transition(
        mission.mission_id, MissionState.ACTIVE, actor="admin", reason="activa"
    )
    task = orchestrator.add_task(mission.mission_id, name="task-1")
    processed = orchestrator.run_due(lambda item: {"ok": item.task_id})
    assert len(processed) == 1
    assert task.state is TaskState.SUCCEEDED
    assert any(event["action"] == "TASK_SUCCEEDED" for event in orchestrator.audit_log)


def test_orchestrator_failure_retries() -> None:
    orchestrator = MissionOrchestrator()
    mission = orchestrator.create_mission(
        name="Misión",
        purpose="Propósito suficientemente largo",
        legal_basis="Base legal",
        created_by="analyst",
    )
    orchestrator.transition(
        mission.mission_id, MissionState.APPROVED, actor="admin", reason="aprobada"
    )
    orchestrator.transition(
        mission.mission_id, MissionState.ACTIVE, actor="admin", reason="activa"
    )
    task = orchestrator.add_task(
        mission.mission_id, name="falla", max_attempts=1, timeout_s=60
    )

    def boom(_: object) -> None:
        raise RuntimeError("fuente no disponible")

    orchestrator.run_due(boom)
    assert task.state is TaskState.DEAD_LETTER
    assert "RuntimeError" in (task.last_error or "")


def test_cancel_mission_cancels_tasks() -> None:
    orchestrator = MissionOrchestrator()
    mission = orchestrator.create_mission(
        name="Misión",
        purpose="Propósito suficientemente largo",
        legal_basis="Base legal",
        created_by="analyst",
    )
    orchestrator.transition(
        mission.mission_id, MissionState.APPROVED, actor="admin", reason="aprobada"
    )
    orchestrator.transition(
        mission.mission_id, MissionState.ACTIVE, actor="admin", reason="activa"
    )
    task = orchestrator.add_task(mission.mission_id, name="pendiente")
    orchestrator.cancel_mission(
        mission.mission_id, actor="admin", reason="fin de la misión"
    )
    assert mission.state is MissionState.CANCELLED
    assert task.state is TaskState.CANCELLED
