"use client";

/** System Health — salud pública, versión y límites conocidos. */
import type { ReactElement } from "react";

import { api } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

const CHECKS = [
  ["Backend FastAPI", "El contrato se valida con auditoría SDD 15/15."],
  ["PostgreSQL/PostGIS", "RLS y migración se verifican en CI con Testcontainers; localmente pueden omitirse."],
  ["Frontend", "tsc + Vitest + build + Playwright en CI."],
  ["Dependencias", "pip-audit sin vulnerabilidades conocidas tras la actualización."],
] as const;

export function HealthView(): ReactElement {
  const { data, loading, error, reload } = useAsync(() => api.getInfo(), []);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="System Health"
        title="Estado del servicio"
        description="Este panel es informativo. No declara verde un test que no se haya ejecutado en infraestructura real."
      />
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard label="API" value={data?.status ?? "—"} tone={data?.status === "ok" ? "success" : "warning"} />
        <StatCard label="Versión" value={data?.version ?? "—"} />
        <StatCard label="Contrato" value="v3.2.0" hint="Provisional; requiere ratificación" tone="warning" />
      </div>
      {loading ? <Skeleton lines={4} /> : null}
      <SectionCard title="Comprobaciones" subtitle="Distingue PASS, SKIPPED y NOT_EXECUTED; un skip no es un test superado.">
        {!data && !loading ? (
          <EmptyState title="Sin respuesta de salud" description="El endpoint público /info no respondió. Revisa el proxy y el backend." />
        ) : (
          <ul className="space-y-2">
            {CHECKS.map(([title, detail]) => (
              <li key={title} className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-base-700 bg-base-950/60 px-3 py-2">
                <div><p className="text-sm text-slate-200">{title}</p><p className="text-xs text-slate-500">{detail}</p></div>
                <StatusPill tone="info">DOCUMENTADO</StatusPill>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>
    </div>
  );
}

export default HealthView;
