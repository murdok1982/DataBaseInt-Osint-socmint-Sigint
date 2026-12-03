"use client";

/** Multi-INT Correlation — candidatos, evidencia y revisión humana. */
import type { ReactElement } from "react";
import { useState } from "react";

import { api } from "@/services/api";
import type { CorrelationCandidate, Discipline } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import StatCard from "@/components/ui/StatCard";
import StatusPill from "@/components/ui/StatusPill";

const DISCIPLINES: Discipline[] = ["OSINT", "SOCMINT", "SIGINT", "HUMINT", "TECHINT", "FININT", "GEOINT"];

export function CorrelationView(): ReactElement {
  const [left, setLeft] = useState({ id: "obs-osint-1", discipline: "OSINT" as Discipline, entity: "ent-1", seconds: "0", evidence: "ev-1" });
  const [right, setRight] = useState({ id: "obs-sigint-1", discipline: "SIGINT" as Discipline, entity: "ent-1", seconds: "30", evidence: "ev-2" });
  const [candidates, setCandidates] = useState<CorrelationCandidate[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const base = Date.now();
    try {
      const response = await api.correlateObservations({
        observations: [
          { observation_id: left.id, discipline: left.discipline, observed_at: new Date(base).toISOString(), entity_id: left.entity, evidence_ids: [left.evidence] },
          { observation_id: right.id, discipline: right.discipline, observed_at: new Date(base + Number(right.seconds) * 1000).toISOString(), entity_id: right.entity, evidence_ids: [right.evidence] },
        ],
        window_seconds: 600,
        max_distance_m: 500,
      });
      setCandidates(response.candidates);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo correlacionar");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="ATENEA · Multi-INT Fusion"
        title="Correlación de observaciones"
        description="Coincidencia temporal o de entidad no implica identidad ni causalidad. Todo candidato queda en revisión humana y sin confidence."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard label="Candidatos" value={candidates.length} />
        <StatCard label="Confianza" value="null" tone="warning" hint="Hasta revisión humana" />
        <StatCard label="Disciplinas" value={new Set(candidates.flatMap((item) => item.disciplines)).size} />
      </div>
      <SectionCard title="Nuevo par de observaciones" subtitle="Misma entidad, disciplinas distintas y ventana de 10 minutos.">
        <form className="grid gap-3 md:grid-cols-2" onSubmit={submit}>
          {([
            ["Observación A", left, setLeft],
            ["Observación B", right, setRight],
          ] as const).map(([label, state, setState]) => (
            <fieldset key={label} className="rounded-lg border border-base-700 p-3">
              <legend className="px-1 text-xs font-semibold text-slate-400">{label}</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                <label className="text-xs"><span className="mb-1 block text-slate-500">ID</span><input value={state.id} onChange={(event) => setState({ ...state, id: event.target.value })} className="w-full rounded border border-base-600 bg-base-950 px-2 py-1" /></label>
                <label className="text-xs"><span className="mb-1 block text-slate-500">Disciplina</span><select value={state.discipline} onChange={(event) => setState({ ...state, discipline: event.target.value as Discipline })} className="w-full rounded border border-base-600 bg-base-950 px-2 py-1">{DISCIPLINES.map((item) => <option key={item}>{item}</option>)}</select></label>
                <label className="text-xs"><span className="mb-1 block text-slate-500">Entidad</span><input value={state.entity} onChange={(event) => setState({ ...state, entity: event.target.value })} className="w-full rounded border border-base-600 bg-base-950 px-2 py-1" /></label>
                <label className="text-xs"><span className="mb-1 block text-slate-500">Evidencia</span><input value={state.evidence} onChange={(event) => setState({ ...state, evidence: event.target.value })} className="w-full rounded border border-base-600 bg-base-950 px-2 py-1" /></label>
                {"seconds" in state ? <label className="text-xs sm:col-span-2"><span className="mb-1 block text-slate-500">Desfase (s)</span><input type="number" value={state.seconds} onChange={(event) => setState({ ...state, seconds: event.target.value })} className="w-full rounded border border-base-600 bg-base-950 px-2 py-1" /></label> : null}
              </div>
            </fieldset>
          ))}
          <div className="md:col-span-2"><button type="submit" disabled={busy} aria-busy={busy} className="rounded-lg bg-neon-cyan px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50">{busy ? "Correlacionando…" : "Correlacionar"}</button></div>
        </form>
      </SectionCard>
      {error ? <ErrorBanner message={error} /> : null}
      {candidates.length === 0 ? (
        <EmptyState title="Sin candidatos" description="Ejecuta una correlación para ver la evidencia de apoyo, las contradicciones y la base de la coincidencia." />
      ) : (
        <div className="space-y-3">
          {candidates.map((candidate) => (
            <SectionCard key={candidate.correlation_id} title={`Candidato ${candidate.correlation_id.slice(0, 8)}`} subtitle={candidate.explanation} actions={<StatusPill tone="warning">REVISIÓN HUMANA</StatusPill>}>
              <div className="grid gap-3 md:grid-cols-3">
                <div><p className="text-[10px] uppercase tracking-wider text-slate-500">Disciplinas</p><p className="mt-1 text-sm text-slate-200">{candidate.disciplines.join(" · ")}</p></div>
                <div><p className="text-[10px] uppercase tracking-wider text-slate-500">Apoyo</p><p className="mt-1 font-mono text-xs text-neon-emerald">{candidate.supporting_evidence.join(", ") || "—"}</p></div>
                <div><p className="text-[10px] uppercase tracking-wider text-slate-500">Contradicción</p><p className="mt-1 font-mono text-xs text-neon-crimson">{candidate.contradicting_evidence.join(", ") || "—"}</p></div>
              </div>
              <p className="mt-3 border-t border-base-800 pt-2 text-[11px] text-slate-500">TLP {candidate.tlp} · base: {candidate.match_basis.join(", ")} · confidence: null</p>
            </SectionCard>
          ))}
        </div>
      )}
    </div>
  );
}

export default CorrelationView;
