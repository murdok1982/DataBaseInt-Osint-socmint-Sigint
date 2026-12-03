"use client";

/** Hypothesis Management — tesis humanas vs hechos, sin conversión automática. */
import type { ReactElement } from "react";
import { useState } from "react";

import { api } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

export function HypothesesView(): ReactElement {
  const { data, loading, error, reload } = useAsync(() => api.listAnalyses(), []);
  const [expanded, setExpanded] = useState<string | null>(null);
  const analyses = data?.items ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Hypothesis Management"
        title="Hipótesis y tesis analíticas"
        description="Las tesis del analista se conservan como hipótesis. Una recomendación o inferencia nunca se presenta como hecho confirmado."
      />
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      <SectionCard title="Expedientes y tesis" subtitle="Fuente: análisis humanos registrados en el grafo.">
        {loading ? <Skeleton lines={5} /> : analyses.length === 0 ? (
          <EmptyState title="Sin hipótesis registradas" description="Crea un análisis en el panel táctico para formular la primera tesis y sus requerimientos de inteligencia." />
        ) : (
          <ul className="space-y-2">
            {analyses.map((analysis) => (
              <li key={analysis.id} className="rounded-lg border border-base-700 bg-base-950/60">
                <button type="button" onClick={() => setExpanded((current) => (current === analysis.id ? null : (analysis.id ?? null)))} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-100">{analysis.title}</p>
                    <p className="font-mono text-[10px] text-slate-500">{analysis.code} · {analysis.status}</p>
                  </div>
                  <StatusPill tone={analysis.status === "ACTIVE" ? "info" : "neutral"}>{String(analysis.status ?? "UNKNOWN")}</StatusPill>
                </button>
                {expanded === analysis.id ? (
                  <div className="border-t border-base-800 px-4 py-3">
                    <p className="text-xs uppercase tracking-wider text-slate-500">Tesis</p>
                    <p className="mt-1 text-sm text-slate-200">{analysis.thesis_summary}</p>
                    <p className="mt-3 text-[11px] text-slate-500">Hipótesis sujeta a evidencia de apoyo y contradicción; no es una atribución.</p>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </SectionCard>
    </div>
  );
}

export default HypothesesView;
