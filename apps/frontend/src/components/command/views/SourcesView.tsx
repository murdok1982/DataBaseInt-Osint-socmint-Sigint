"use client";

/** Source Intelligence — independencia, republicación y calidad. */
import type { ReactElement } from "react";
import { useState } from "react";

import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { SourceEvaluationResponse } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

function scoreTone(total: number): "success" | "warning" | "danger" {
  if (total >= 70) return "success";
  if (total >= 40) return "warning";
  return "danger";
}

export function SourcesView(): ReactElement {
  const { can } = useAuth();
  const canWrite = can("analysis:write");
  const { data, loading, error, reload } = useAsync(() => api.listSources(), []);
  const [evaluation, setEvaluation] = useState<SourceEvaluationResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [form, setForm] = useState({
    source_id: "src-primary",
    name: "Fuente primaria",
    reliability: "B",
    independence_key: "original",
    content_hash: "informe-compartido-001",
  });
  const [replica, setReplica] = useState("src-replica");

  async function evaluate(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setActionError(null);
    try {
      const now = new Date().toISOString();
      const result = await api.evaluateSources({
        sources: [
          { ...form, category: "OSINT", last_validated_at: now, terms_of_use: "Uso autorizado", coverage: 0.7, bias: 0.1, owner_known: true },
          {
            source_id: replica,
            name: "Réplica de la misma noticia",
            category: "OSINT",
            reliability: "C",
            independence_key: "copia",
            last_validated_at: now,
            terms_of_use: "Uso autorizado",
            coverage: 0.5,
            bias: 0.2,
            owner_known: false,
          },
        ],
        reports: [
          { report_id: "r-primary", source_id: form.source_id, canonical_content_hash: form.content_hash, published_at: now },
          { report_id: "r-replica", source_id: replica, canonical_content_hash: form.content_hash, published_at: now },
        ],
      });
      setEvaluation(result);
      reload();
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "No se pudo evaluar");
    } finally {
      setBusy(false);
    }
  }

  const sources = data?.sources ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Source Intelligence Engine"
        title="Calidad e independencia de fuentes"
        description="Diez páginas que reproducen la misma noticia no son diez confirmaciones. El motor agrupa republicaciones y expone cada componente."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard label="Fuentes registradas" value={sources.length} />
        <StatCard label="Independientes" value={evaluation?.independence.independent_count ?? "—"} tone="success" hint="Orígenes, no URLs" />
        <StatCard label="Republicaciones" value={evaluation?.independence.duplicate_references ?? "—"} tone="warning" hint="Duplicados detectados" />
      </div>

      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      {actionError ? <ErrorBanner message={actionError} onRetry={() => void evaluate(new Event("submit") as unknown as React.FormEvent)} /> : null}

      {canWrite ? (
        <SectionCard title="Evaluar un corpus" subtitle="Se registran dos fuentes y dos reportes con el mismo contenido canónico.">
          <form className="grid gap-3 md:grid-cols-2" onSubmit={evaluate}>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">ID fuente primaria</span>
              <input value={form.source_id} onChange={(event) => setForm({ ...form, source_id: event.target.value })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">ID réplica</span>
              <input value={replica} onChange={(event) => setReplica(event.target.value)} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">Nombre</span>
              <input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-300">Fiabilidad (A-F)</span>
              <input value={form.reliability} maxLength={1} onChange={(event) => setForm({ ...form, reliability: event.target.value.toUpperCase() })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
            </label>
            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-slate-300">Hash canónico del contenido</span>
              <input value={form.content_hash} onChange={(event) => setForm({ ...form, content_hash: event.target.value })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 font-mono text-xs" />
            </label>
            <div className="md:col-span-2">
              <button type="submit" disabled={busy} aria-busy={busy} className="rounded-lg bg-neon-cyan px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50">
                {busy ? "Evaluando…" : "Evaluar corpus"}
              </button>
            </div>
          </form>
        </SectionCard>
      ) : null}

      {evaluation ? (
        <SectionCard title="Resultado de independencia" subtitle={evaluation.disclaimer}>
          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-lg border border-base-700 bg-base-950/60 p-4">
              <p className="text-sm font-semibold text-slate-200">Confirmaciones efectivas</p>
              <p className="mt-2 text-3xl font-semibold text-neon-emerald">{evaluation.independence.independent_count}</p>
              <p className="mt-1 text-xs text-slate-500">de {evaluation.independence.total_references} referencias</p>
            </div>
            <div className="space-y-2">
              {evaluation.sources.map((source) => (
                <div key={source.source_id} className="rounded-lg border border-base-700 bg-base-950/60 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm text-slate-200">{source.source_id}</span>
                    <StatusPill tone={scoreTone(source.score.total)}>{`${source.score.total.toFixed(1)}/100`}</StatusPill>
                  </div>
                  <div className="mt-2 grid grid-cols-3 gap-1 text-[10px] text-slate-500">
                    <span>fiab. {source.score.reliability.toFixed(2)}</span>
                    <span>fresc. {source.score.freshness.toFixed(2)}</span>
                    <span>indep. {source.score.independence.toFixed(2)}</span>
                  </div>
                  {source.warnings.length ? <p className="mt-1 text-[11px] text-neon-amber">{source.warnings.join(" · ")}</p> : null}
                </div>
              ))}
            </div>
          </div>
        </SectionCard>
      ) : null}

      <SectionCard title="Registro de fuentes" subtitle="Condiciones de uso, frescura y disponibilidad.">
        {loading ? (
          <Skeleton lines={4} />
        ) : sources.length === 0 ? (
          <EmptyState title="Sin fuentes registradas" description="Evalúa un corpus para registrar fuentes con fiabilidad, independencia y condiciones de uso." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-base-700 text-[11px] uppercase tracking-wider text-slate-500">
                <tr><th className="py-2 pr-3">Fuente</th><th className="py-2 pr-3">Categoría</th><th className="py-2 pr-3">Fiabilidad</th><th className="py-2">Estado</th></tr>
              </thead>
              <tbody>
                {sources.map((source) => (
                  <tr key={source.source_id} className="border-b border-base-800">
                    <td className="py-2 pr-3"><span className="text-slate-200">{source.name}</span><p className="font-mono text-[10px] text-slate-500">{source.source_id}</p></td>
                    <td className="py-2 pr-3 text-slate-400">{source.category}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{source.reliability}</td>
                    <td className="py-2"><StatusPill tone={source.available ? "success" : "danger"}>{source.available ? "DISPONIBLE" : "NO DISPONIBLE"}</StatusPill></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  );
}

export default SourcesView;
