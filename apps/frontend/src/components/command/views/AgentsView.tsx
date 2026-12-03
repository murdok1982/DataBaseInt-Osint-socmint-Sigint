"use client";

/** Agent Control Center — perfiles, allowlist y presupuesto. */
import type { ReactElement } from "react";

import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { AgentProfileSummary } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

function AgentCard({ profile }: { profile: AgentProfileSummary }): ReactElement {
  return (
    <article className="rounded-xl border border-base-700 bg-base-950/60 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">{profile.name}</h3>
          <p className="font-mono text-[10px] uppercase tracking-wider text-neon-cyan">{profile.role}</p>
        </div>
        <StatusPill tone="info">{profile.prompt_version}</StatusPill>
      </div>
      <p className="mt-2 text-xs text-slate-400">{profile.description}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-[11px] text-slate-500">
        <div><dt>Modelo</dt><dd className="text-slate-300">{profile.model}</dd></div>
        <div><dt>Presupuesto</dt><dd className="tabular-nums text-slate-300">{profile.budget_tokens_per_run} tok</dd></div>
        <div><dt>Timeout</dt><dd className="tabular-nums text-slate-300">{profile.timeout_s}s</dd></div>
        <div><dt>Rate limit</dt><dd className="tabular-nums text-slate-300">{profile.rate_limit_per_min}/min</dd></div>
      </dl>
      <div className="mt-3">
        <p className="text-[10px] uppercase tracking-wider text-slate-500">Herramientas autorizadas</p>
        <ul className="mt-1 flex flex-wrap gap-1">
          {profile.allowed_tools.length === 0 ? <li className="text-xs text-slate-500">Ninguna</li> : profile.allowed_tools.map((tool) => (
            <li key={tool}><span className="rounded border border-base-600 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">{tool}</span></li>
          ))}
        </ul>
      </div>
      <p className="mt-3 border-t border-base-800 pt-2 text-[10px] text-slate-600">Sin permiso de escritura en el grafo validado.</p>
    </article>
  );
}

export function AgentsView(): ReactElement {
  const { role } = useAuth();
  const { data, loading, error, reload } = useAsync(
    () => (role === "ADMIN" ? api.listAgentProfiles() : Promise.reject(new Error("Solo ADMIN puede listar perfiles de agentes."))),
    [role],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="AI Orchestrator · Agent Control"
        title="Perfiles de agentes"
        description="Identidad, permisos, herramientas, modelo, versión de prompt y presupuesto. Ningún agente escribe el grafo validado."
      />
      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      {loading ? <Skeleton lines={6} /> : null}
      {!loading && !error && (data?.agents.length ?? 0) === 0 ? (
        <EmptyState title="Sin perfiles" description="El registro de perfiles está vacío; revisa la configuración del orquestador." />
      ) : null}
      {data ? (
        <SectionCard title={`${data.count} perfiles registrados`} subtitle="La allowlist se valida en el backend antes de cualquier llamada.">
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.agents.map((profile) => <AgentCard key={profile.agent_id} profile={profile} />)}
          </div>
        </SectionCard>
      ) : null}
    </div>
  );
}

export default AgentsView;
