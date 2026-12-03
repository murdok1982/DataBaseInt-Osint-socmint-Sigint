"use client";

/** Evidence Vault — cadena de custodia, hashes y manifiestos firmados. */
import type { ReactElement } from "react";
import { useState } from "react";

import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import type { VaultEvidenceResponse } from "@/services/api";

import EmptyState from "@/components/ui/EmptyState";
import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import StatusPill from "@/components/ui/StatusPill";
import useAsync from "@/components/command/useAsync";

export function EvidenceVaultView(): ReactElement {
  const { can } = useAuth();
  const canWrite = can("analysis:write");
  const { data, loading, error, reload } = useAsync(() => api.listVaultEvidence({ limit: 200 }), []);
  const [selected, setSelected] = useState<string[]>([]);
  const [manifest, setManifest] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const payload: VaultEvidenceResponse | null = data;
  const records = payload?.records ?? [];

  function toggle(id: string): void {
    setSelected((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  async function signManifest(): Promise<void> {
    if (!payload || selected.length === 0) return;
    setBusy(true);
    setActionError(null);
    try {
      const missionId = payload.records.find((record) => record.evidence_id === selected[0])?.mission_id ?? "";
      const result = await api.createEvidenceManifest({ mission_id: missionId, evidence_ids: selected, model_versions: { ui: "v3.2" } });
      setManifest(result);
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "No se pudo firmar el manifiesto");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Evidence Vault · Custodia"
        title="Cadena de evidencia"
        description="Cada eslabón encadena SHA-256 y metadatos canónicos. Una alteración rompe la cadena y se señala el primer eslabón inválido."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard label="Eslabones" value={records.length} />
        <StatCard label="Cadena" value={payload ? (payload.chain.valid ? "VÁLIDA" : "ROTA") : "—"} tone={payload?.chain.valid ? "success" : "danger"} hint={payload?.chain.reason || "Verificación de bytes y metadatos"} />
        <StatCard label="Seleccionados" value={selected.length} tone="warning" hint="Para el manifiesto" />
      </div>

      {error ? <ErrorBanner message={error} onRetry={reload} /> : null}
      {actionError ? <ErrorBanner message={actionError} onRetry={signManifest} /> : null}

      <SectionCard
        title="Registro append-only"
        subtitle="El original nunca se modifica; las correcciones se añaden como nuevas capas."
        actions={
          canWrite ? (
            <button type="button" onClick={() => void signManifest()} disabled={busy || selected.length === 0} aria-busy={busy} className="rounded-lg bg-neon-emerald px-3 py-2 text-xs font-semibold text-base-950 disabled:opacity-40">
              {busy ? "Firmando…" : `Firmar manifiesto (${selected.length})`}
            </button>
          ) : null
        }
      >
        {loading ? (
          <Skeleton lines={5} />
        ) : records.length === 0 ? (
          <EmptyState title="Vault vacío" description="Añade evidencia mediante la API (POST /evidence/vault) o el pipeline de ingesta. La cadena se verifica al listar." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-left text-sm">
              <thead className="border-b border-base-700 text-[11px] uppercase tracking-wider text-slate-500">
                <tr><th className="py-2 pr-3">Sel.</th><th className="py-2 pr-3">Evidencia</th><th className="py-2 pr-3">Tipo</th><th className="py-2 pr-3">TLP</th><th className="py-2 pr-3">SHA-256</th><th className="py-2">Bytes</th></tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.evidence_id} className="border-b border-base-800">
                    <td className="py-2 pr-3">
                      <input type="checkbox" aria-label={`Seleccionar ${record.evidence_id}`} checked={selected.includes(record.evidence_id)} onChange={() => toggle(record.evidence_id)} />
                    </td>
                    <td className="py-2 pr-3"><span className="font-mono text-xs text-slate-300">{record.evidence_id}</span><p className="text-[10px] text-slate-500">{record.mime_type}</p></td>
                    <td className="py-2 pr-3 text-slate-400">{record.kind}</td>
                    <td className="py-2 pr-3"><StatusPill tone={record.tlp === "TLP:RED" ? "danger" : "info"}>{record.tlp}</StatusPill></td>
                    <td className="py-2 pr-3 font-mono text-[10px] text-slate-500">{record.content_sha256.slice(0, 16)}…</td>
                    <td className="py-2 tabular-nums text-slate-400">{record.size_bytes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {manifest ? (
        <SectionCard title="Manifiesto firmado" subtitle="La firma HMAC cubre el hash canónico; la clave no se guarda con los datos.">
          <pre className="max-h-80 overflow-auto rounded-lg border border-base-700 bg-base-950 p-3 font-mono text-[11px] leading-relaxed text-slate-300">
            {JSON.stringify(manifest, null, 2)}
          </pre>
        </SectionCard>
      ) : null}
    </div>
  );
}

export default EvidenceVaultView;
