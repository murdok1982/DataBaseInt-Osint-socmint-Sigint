"use client";

/** Temporal Analysis — línea de tiempo de misiones y ventanas de validez. */
import type { ReactElement } from "react";

import { api } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

function format(value: string): string {
  try {
    return new Date(value).toLocaleString("es-ES", { dateStyle: "medium", timeStyle: "short" });
  } catch {
    return value;
  }
}

export function TemporalView(): ReactElement {
  const { data, loading, error, reload } = useAsync(() => api.listMissions({ limit: 200 }), []);
  const missions = [...(data?.missions ?? [])].sort((left, right) => left.created_at.localeCompare(right.created_at));

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Temporal Analysis"
        title="Línea de tiempo de misiones"
        description="Validez temporal explícita: una observación no se extrapola fuera de su ventana. Las fechas son de creación y actualización, no de causalidad."
      />
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      <SectionCard title="Cronología" subtitle="Ordenada por creación; las transiciones se muestran con su estado actual.">
        {loading ? <Skeleton lines={5} /> : missions.length === 0 ? (
          <EmptyState title="Sin eventos temporales" description="Crea una misión para iniciar la cronología y registrar sus transiciones auditadas." />
        ) : (
          <ol className="relative space-y-4 border-l border-base-700 pl-5">
            {missions.map((mission) => (
              <li key={mission.mission_id} className="relative">
                <span aria-hidden="true" className="absolute -left-[1.42rem] top-1.5 h-2.5 w-2.5 rounded-full bg-neon-cyan" />
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-medium text-slate-100">{mission.name}</p>
                  <StatusPill tone={mission.state === "ACTIVE" ? "success" : "neutral"}>{mission.state}</StatusPill>
                  <span className="font-mono text-[10px] text-slate-500">{mission.tlp}</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">Creada {format(mission.created_at)} · actualizada {format(mission.updated_at)}</p>
                {mission.history.length > 0 ? (
                  <ul className="mt-2 space-y-1 text-[11px] text-slate-400">
                    {mission.history.map((event, index) => (
                      <li key={`${mission.mission_id}-${index}`}>
                        <span className="font-mono text-slate-500">{format(event.at)}</span> · {event.from} → {event.to} · {event.reason}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </SectionCard>
    </div>
  );
}

export default TemporalView;
