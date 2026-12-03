"use client";

/** GraphRAG Console — respuesta citada o abstención explícita. */
import type { ReactElement } from "react";
import { useState } from "react";

import { api } from "@/services/api";
import type { RagAnswerResponse } from "@/services/api";

import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import StatusPill from "@/components/ui/StatusPill";

export function GraphRagView(): ReactElement {
  const [query, setQuery] = useState("");
  const [missionId, setMissionId] = useState("");
  const [answer, setAnswer] = useState<RagAnswerResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      setAnswer(await api.answerRag({ query, mission_id: missionId || undefined, top_k: 5 }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo consultar");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Hybrid RAG / GraphRAG"
        title="Consola de recuperación fundamentada"
        description="BM25 + vector + grafo, filtros TLP/misión y verificación de citas. Si no hay evidencia suficiente, la respuesta se abstiene."
      />
      <SectionCard title="Consulta" subtitle="El clearance lo aplica el backend según tu rol; no se envía desde el cliente.">
        <form className="grid gap-3 md:grid-cols-[2fr_1fr_auto]" onSubmit={submit}>
          <label className="text-sm md:col-span-2">
            <span className="mb-1 block text-slate-300">Pregunta</span>
            <input required minLength={3} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="¿Qué evidencia relaciona ACME con el dominio?" className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
          </label>
          <label className="text-sm">
            <span className="mb-1 block text-slate-300">Misión (opcional)</span>
            <input value={missionId} onChange={(event) => setMissionId(event.target.value)} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
          </label>
          <div className="md:col-span-3">
            <button type="submit" disabled={busy} aria-busy={busy} className="rounded-lg bg-neon-cyan px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50">
              {busy ? "Recuperando…" : "Consultar"}
            </button>
          </div>
        </form>
      </SectionCard>

      {error ? <ErrorBanner message={error} /> : null}

      {answer ? (
        <SectionCard
          title="Respuesta"
          subtitle={`Tipo de consulta: ${answer.query_type} · Evidencias: ${answer.evidence_count}`}
          actions={<StatusPill tone={answer.abstained ? "warning" : "success"}>{answer.abstained ? "ABSTENCIÓN" : "FUNDAMENTADA"}</StatusPill>}
        >
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">{answer.answer}</p>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Citas verificadas</h3>
              {answer.citations.length === 0 ? <p className="mt-1 text-sm text-slate-500">Ninguna cita verificable.</p> : (
                <ul className="mt-1 flex flex-wrap gap-1">
                  {answer.citations.map((citation) => <li key={citation}><span className="rounded border border-neon-emerald/40 bg-neon-emerald/10 px-2 py-0.5 font-mono text-[11px] text-neon-emerald">{citation}</span></li>)}
                </ul>
              )}
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Contradicciones</h3>
              {answer.contradictions.length === 0 ? <p className="mt-1 text-sm text-slate-500">No se detectaron.</p> : <p className="mt-1 text-sm text-neon-amber">{answer.contradictions.join(", ")}</p>}
            </div>
            {answer.invalid_citations.length ? (
              <div className="md:col-span-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Citas no verificadas (eliminadas)</h3>
                <p className="mt-1 text-sm text-neon-crimson">{answer.invalid_citations.join(", ")}</p>
              </div>
            ) : null}
            {answer.unsupported_claims.length ? (
              <div className="md:col-span-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Afirmaciones sin cita</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-neon-amber">
                  {answer.unsupported_claims.map((claim) => <li key={claim}>{claim}</li>)}
                </ul>
              </div>
            ) : null}
          </div>
          <p className="mt-4 border-t border-base-700 pt-3 text-xs text-slate-500">
            La recuperación no es una probabilidad de verdad; <code>confidence</code> permanece null.
          </p>
        </SectionCard>
      ) : null}
    </div>
  );
}

export default GraphRagView;
