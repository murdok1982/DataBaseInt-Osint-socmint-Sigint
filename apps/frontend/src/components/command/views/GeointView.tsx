"use client";

/** GEOINT — incertidumbre espacial explícita; nunca posiciones exactas. */
import type { ReactElement } from "react";
import { useState } from "react";

import { api } from "@/services/api";
import type { CorrelationCandidate } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";

export function GeointView(): ReactElement {
  const [result, setResult] = useState<CorrelationCandidate[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const now = Date.now();
    try {
      const response = await api.correlateObservations({
        observations: [
          { observation_id: "geo-osint", discipline: "OSINT", observed_at: new Date(now).toISOString(), entity_id: "ent-geo", evidence_ids: ["ev-geo-1"], point: { lat: 40.4168, lon: -3.7038 }, precision_m: 120 },
          { observation_id: "geo-sigint", discipline: "SIGINT", observed_at: new Date(now + 120000).toISOString(), entity_id: "ent-geo", evidence_ids: ["ev-geo-2"], point: { lat: 40.4171, lon: -3.7042 }, precision_m: 80 },
        ],
        window_seconds: 600,
        max_distance_m: 500,
      });
      setResult(response.candidates);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo analizar la zona");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="GEOINT Workspace"
        title="Áreas de precisión, no puntos exactos"
        description="La correlación espacial resta la incertidumbre de las fuentes. Una coordenada aproximada nunca se presenta como posición exacta."
      />
      <SectionCard title="Análisis de zona" subtitle="Dos observaciones con precisión de 120 m y 80 m; el backend devuelve la precisión combinada.">
        <form onSubmit={submit}>
          <button type="submit" disabled={busy} aria-busy={busy} className="rounded-lg bg-neon-cyan px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50">
            {busy ? "Calculando…" : "Analizar correlación espacial"}
          </button>
        </form>
      </SectionCard>
      {error ? <ErrorBanner message={error} /> : null}
      {result === null ? (
        <EmptyState title="Sin análisis GEOINT" description="Ejecuta el análisis para ver el área combinada y la explicación de incertidumbre." />
      ) : result.length === 0 ? (
        <EmptyState title="Sin coincidencias espaciales" description="Las observaciones no cumplen la ventana temporal o la distancia compatible con su precisión." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {result.map((candidate) => {
            const spatial = candidate.spatial_precision as Record<string, unknown>;
            return (
              <SectionCard key={candidate.correlation_id} title="Área candidata" subtitle={candidate.explanation}>
                <dl className="grid grid-cols-2 gap-2 text-xs text-slate-400">
                  <div><dt>Distancia</dt><dd className="tabular-nums text-slate-200">{String(spatial.distance_m ?? "—")} m</dd></div>
                  <div><dt>Precisión combinada</dt><dd className="tabular-nums text-slate-200">{String(spatial.combined_precision_m ?? "—")} m</dd></div>
                  <div><dt>Aproximada</dt><dd className="text-neon-amber">{String(spatial.approximate)}</dd></div>
                  <div><dt>Posición exacta</dt><dd className="text-neon-crimson">{String(spatial.exact_position_claimed)}</dd></div>
                </dl>
                <p className="mt-3 border-t border-base-800 pt-2 text-[11px] text-slate-500">El centro es una media descriptiva; no se infiere trayectoria.</p>
              </SectionCard>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default GeointView;
