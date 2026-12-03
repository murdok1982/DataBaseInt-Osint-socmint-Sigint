"use client";

/** DIRECTOR_CELL — misiones, transiciones auditadas y tasking. */
import type { ReactElement } from "react";
import { useState } from "react";

import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { MissionSummary, MissionTaskSummary, MissionState } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

const NEXT_STATES: Record<MissionState, MissionState[]> = {
  DRAFT: ["APPROVED", "CANCELLED"],
  APPROVED: ["ACTIVE", "CANCELLED"],
  ACTIVE: ["PAUSED", "COMPLETED", "CANCELLED"],
  PAUSED: ["ACTIVE", "CANCELLED"],
  COMPLETED: ["ARCHIVED"],
  CANCELLED: ["ARCHIVED"],
  ARCHIVED: [],
};

function stateTone(state: MissionState): "info" | "success" | "warning" | "danger" | "neutral" {
  if (state === "ACTIVE") return "success";
  if (state === "PAUSED" || state === "DRAFT") return "warning";
  if (state === "CANCELLED") return "danger";
  if (state === "COMPLETED" || state === "ARCHIVED") return "neutral";
  return "info";
}

export function MissionsView(): ReactElement {
  const { can } = useAuth();
  const canWrite = can("analysis:write");
  const { data, loading, error, reload } = useAsync(() => api.listMissions({ limit: 200 }), []);
  const [selected, setSelected] = useState<MissionSummary | null>(null);
  const [tasks, setTasks] = useState<MissionTaskSummary[]>([]);
  const [tasksError, setTasksError] = useState<string | null>(null);
  const [reason, setReason] = useState("Transición solicitada desde el panel de mando");
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState<{ name: string; purpose: string; legal_basis: string; tlp: import("@/services/api").Tlp }>({ name: "", purpose: "", legal_basis: "", tlp: "TLP:AMBER" });
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const missions = data?.missions ?? [];
  const active = missions.filter((mission) => mission.state === "ACTIVE").length;
  const paused = missions.filter((mission) => mission.state === "PAUSED").length;

  async function loadTasks(mission: MissionSummary): Promise<void> {
    setSelected(mission);
    setTasks([]);
    setTasksError(null);
    try {
      const response = await api.listMissionTasks(mission.mission_id);
      setTasks(response.tasks);
    } catch (cause) {
      setTasksError(cause instanceof Error ? cause.message : "No se pudieron cargar las tareas");
    }
  }

  async function createMission(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setActionError(null);
    try {
      await api.createMission(form);
      setForm({ name: "", purpose: "", legal_basis: "", tlp: "TLP:AMBER" });
      setShowCreate(false);
      reload();
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "No se pudo crear la misión");
    } finally {
      setBusy(false);
    }
  }

  async function transition(mission: MissionSummary, target: MissionState): Promise<void> {
    setBusy(true);
    setActionError(null);
    try {
      const updated = await api.transitionMission(mission.mission_id, { target, reason });
      setSelected(updated);
      reload();
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "Transición rechazada");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="DIRECTOR_CELL · Mission Orchestrator"
        title="Misiones de inteligencia"
        description="Estados, PIR/EEI y tasking con trazabilidad. Ninguna tarea amplía el alcance de la misión por decisión autónoma."
        actions={
          canWrite ? (
            <button
              type="button"
              onClick={() => setShowCreate((value) => !value)}
              className="rounded-lg bg-neon-cyan px-3 py-2 text-sm font-semibold text-base-950 hover:bg-cyan-300"
            >
              {showCreate ? "Cancelar" : "Nueva misión"}
            </button>
          ) : null
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Misiones" value={missions.length} hint="Todas las visibles para tu rol" />
        <StatCard label="Activas" value={active} tone="success" hint="En ejecución" />
        <StatCard label="En pausa" value={paused} tone="warning" hint="Requieren decisión" />
        <StatCard label="Ventana" value="15 min" hint="JWT; el backend es la autoridad" />
      </div>

      {showCreate && canWrite ? (
        <SectionCard title="Crear misión" subtitle="La misión nace en DRAFT; requiere aprobación y activación explícitas.">
          <form className="grid gap-3 md:grid-cols-2" onSubmit={createMission}>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">Nombre</span>
              <input
                required
                minLength={3}
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 text-slate-100"
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">TLP</span>
              <select
                value={form.tlp}
                onChange={(event) => setForm({ ...form, tlp: event.target.value as import("@/services/api").Tlp })}
                className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 text-slate-100"
              >
                {["TLP:CLEAR", "TLP:GREEN", "TLP:AMBER", "TLP:AMBER+STRICT", "TLP:RED"].map((tlp) => (
                  <option key={tlp} value={tlp}>
                    {tlp}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-slate-300">Finalidad (mínimo 10 caracteres)</span>
              <textarea
                required
                minLength={10}
                rows={2}
                value={form.purpose}
                onChange={(event) => setForm({ ...form, purpose: event.target.value })}
                className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 text-slate-100"
              />
            </label>
            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-slate-300">Base jurídica documentada</span>
              <input
                required
                minLength={5}
                value={form.legal_basis}
                onChange={(event) => setForm({ ...form, legal_basis: event.target.value })}
                className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 text-slate-100"
              />
            </label>
            <div className="md:col-span-2">
              <button
                type="submit"
                disabled={busy}
                aria-busy={busy}
                className="rounded-lg bg-neon-emerald px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50"
              >
                {busy ? "Creando…" : "Crear en DRAFT"}
              </button>
            </div>
          </form>
        </SectionCard>
      ) : null}

      {actionError ? <ErrorBanner message={actionError} onRetry={reload} /> : null}
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}

      <SectionCard
        title="Registro de misiones"
        subtitle="Cada transición exige actor, motivo y queda auditada."
        actions={
          <label className="flex items-center gap-2 text-xs text-slate-400">
            Motivo
            <input
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              className="w-64 rounded border border-base-600 bg-base-950 px-2 py-1 text-xs text-slate-200"
            />
          </label>
        }
      >
        {loading ? (
          <Skeleton lines={5} />
        ) : missions.length === 0 ? (
          <EmptyState
            title="Aún no hay misiones"
            description="Crea la primera misión para fijar finalidad, base jurídica y TLP antes de recolectar evidencia."
            action={
              canWrite ? (
                <button
                  type="button"
                  onClick={() => setShowCreate(true)}
                  className="rounded-lg bg-neon-cyan px-3 py-2 text-sm font-semibold text-base-950"
                >
                  Crear misión
                </button>
              ) : undefined
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="border-b border-base-700 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Misión</th>
                  <th className="py-2 pr-3">Estado</th>
                  <th className="py-2 pr-3">TLP</th>
                  <th className="py-2 pr-3">Prioridad</th>
                  <th className="py-2">Transiciones</th>
                </tr>
              </thead>
              <tbody>
                {missions.map((mission) => (
                  <tr key={mission.mission_id} className="border-b border-base-800 align-top">
                    <td className="py-3 pr-3">
                      <button
                        type="button"
                        onClick={() => void loadTasks(mission)}
                        className="text-left font-medium text-slate-100 hover:text-neon-cyan"
                      >
                        {mission.name}
                      </button>
                      <p className="mt-0.5 max-w-md truncate text-xs text-slate-500">{mission.purpose}</p>
                    </td>
                    <td className="py-3 pr-3">
                      <StatusPill tone={stateTone(mission.state)}>{mission.state}</StatusPill>
                    </td>
                    <td className="py-3 pr-3 font-mono text-xs text-slate-400">{mission.tlp}</td>
                    <td className="py-3 pr-3 tabular-nums text-slate-300">{mission.priority}</td>
                    <td className="py-3">
                      <div className="flex flex-wrap gap-1">
                        {canWrite
                          ? NEXT_STATES[mission.state].map((target) => (
                              <button
                                key={target}
                                type="button"
                                disabled={busy}
                                onClick={() => void transition(mission, target)}
                                className="rounded border border-base-600 px-2 py-1 text-[11px] text-slate-300 hover:border-neon-cyan/60 hover:text-neon-cyan disabled:opacity-50"
                              >
                                {target}
                              </button>
                            ))
                          : <span className="text-xs text-slate-500">Solo lectura</span>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {selected ? (
        <SectionCard title={`Tasking · ${selected.name}`} subtitle={`Misión ${selected.mission_id}`}>
          {tasksError ? <ErrorBanner message={tasksError} /> : null}
          {tasks.length === 0 ? (
            <EmptyState
              title="Sin tareas encoladas"
              description="Solo una misión ACTIVE puede recibir tasking. Cada tarea es idempotente y tiene timeout."
            />
          ) : (
            <ul className="space-y-2">
              {tasks.map((task) => (
                <li key={task.task_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-base-700 bg-base-950/60 px-3 py-2">
                  <div>
                    <p className="text-sm font-medium text-slate-200">{task.name}</p>
                    <p className="font-mono text-[10px] text-slate-500">{task.task_id}</p>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <StatusPill tone={task.state === "SUCCEEDED" ? "success" : task.state === "DEAD_LETTER" ? "danger" : "warning"}>
                      {task.state}
                    </StatusPill>
                    <span className="tabular-nums">{task.attempts}/{task.max_attempts}</span>
                    {task.last_error ? <span className="max-w-xs truncate text-neon-crimson">{task.last_error}</span> : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      ) : null}
    </div>
  );
}

export default MissionsView;
