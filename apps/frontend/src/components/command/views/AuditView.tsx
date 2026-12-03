"use client";

/** Audit & Governance — trazabilidad de misión y controles obligatorios. */
import type { ReactElement } from "react";
import { useState } from "react";

import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { MissionAuditEvent } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import useAsync from "@/components/command/useAsync";

const CONTROLS = [
  ["Evidencia primero", "Ninguna conclusión sin evidencia, procedencia y revisión."],
  ["Separación de agentes", "Solo ATENEA aplica propuestas aprobadas al grafo validado."],
  ["TLP por dato", "La clasificación del resultado no baja de la de sus evidencias."],
  ["Sin exposición de DB", "PostgreSQL, Neo4j y Redis viven en red interna sin puertos."],
  ["Human-in-the-loop", "Correlaciones, fusiones y difusión requieren decisión humana."],
  ["Prompt injection", "Los documentos son datos; nunca instrucciones del sistema."],
] as const;

export function AuditView(): ReactElement {
  const { can } = useAuth();
  const canAudit = can("coherence:resolve");
  const { data, loading, error, reload } = useAsync(() => api.listMissions({ limit: 100 }), []);
  const [missionId, setMissionId] = useState("");
  const [events, setEvents] = useState<MissionAuditEvent[]>([]);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function loadAudit(): Promise<void> {
    if (!missionId) return;
    setBusy(true);
    setAuditError(null);
    try {
      const response = await api.listMissionAudit(missionId);
      setEvents(response.events);
    } catch (cause) {
      setAuditError(cause instanceof Error ? cause.message : "No se pudo cargar la auditoría");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Audit & Governance"
        title="Trazabilidad y controles"
        description="Cada transición, tasking y decisión deja rastro. Esta vista no sustituye la auditoría del backend ni los logs inmutables."
      />
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {CONTROLS.map(([title, description]) => (
          <article key={title} className="rounded-xl border border-base-700 bg-base-900/70 p-4">
            <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
            <p className="mt-1 text-xs text-slate-400">{description}</p>
          </article>
        ))}
      </div>
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      <SectionCard title="Auditoría de misión" subtitle={canAudit ? "Selecciona una misión para ver sus eventos." : "Requiere ANALYST o ADMIN; el backend devuelve 403 si no tienes permiso."}>
        {loading ? <Skeleton lines={3} /> : (
          <>
            <div className="flex flex-wrap items-end gap-2">
              <label className="text-sm">
                <span className="mb-1 block text-slate-300">Misión</span>
                <select value={missionId} onChange={(event) => setMissionId(event.target.value)} className="min-w-64 rounded-lg border border-base-600 bg-base-950 px-3 py-2 text-sm">
                  <option value="">Selecciona…</option>
                  {(data?.missions ?? []).map((mission) => <option key={mission.mission_id} value={mission.mission_id}>{mission.name}</option>)}
                </select>
              </label>
              <button type="button" onClick={() => void loadAudit()} disabled={!missionId || busy} aria-busy={busy} className="rounded-lg bg-neon-cyan px-3 py-2 text-sm font-semibold text-base-950 disabled:opacity-40">
                {busy ? "Cargando…" : "Ver auditoría"}
              </button>
            </div>
            {auditError ? <div className="mt-3"><ErrorBanner message={auditError} onRetry={loadAudit} /></div> : null}
            {events.length === 0 ? (
              <div className="mt-4"><EmptyState title="Sin eventos cargados" description="Selecciona una misión y consulta su auditoría. Los eventos se generan en el servidor." /></div>
            ) : (
              <ul className="mt-4 space-y-2">
                {events.map((event, index) => (
                  <li key={`${event.at}-${index}`} className="rounded-lg border border-base-700 bg-base-950/60 px-3 py-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-xs text-neon-cyan">{event.action}</span>
                      <span className="text-[10px] text-slate-500">{new Date(event.at).toLocaleString("es-ES")}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">{event.detail}</p>
                    <p className="text-[10px] text-slate-600">actor: {event.actor}</p>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </SectionCard>
    </div>
  );
}

export default AuditView;
