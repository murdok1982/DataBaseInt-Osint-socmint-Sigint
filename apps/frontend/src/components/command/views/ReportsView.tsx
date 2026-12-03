"use client";

/** Intelligence Reporting — informe reproducible con manifiesto y citas. */
import type { ReactElement } from "react";
import { useState } from "react";

import { api } from "@/services/api";
import type { ReportResponse } from "@/services/api";

import ErrorBanner from "@/components/ui/ErrorBanner";
import PageHeader from "@/components/ui/PageHeader";
import SectionCard from "@/components/ui/SectionCard";

const DEFAULT_FORM = {
  title: "Informe de inteligencia",
  mission_id: "m-1",
  executive_summary: "Resumen ejecutivo basado en la evidencia disponible.",
  scope: "Alcance autorizado de la misión.",
  methodology: "Metodología OSINT documentada y revisable.",
  finding: "Hallazgo principal con evidencia citada.",
  evidence_id: "ev-1",
  evidence_sha: "a".repeat(64),
};

export function ReportsView(): ReactElement {
  const [form, setForm] = useState(DEFAULT_FORM);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setReport(null);
    try {
      setReport(
        await api.generateReport({
          title: form.title,
          mission_id: form.mission_id,
          executive_summary: form.executive_summary,
          scope: form.scope,
          methodology: form.methodology,
          findings: [form.finding],
          key_judgments: [
            {
              text: form.finding,
              assertion_type: "FACT",
              evidence_ids: [form.evidence_id],
            },
          ],
          evidence: [{ evidence_id: form.evidence_id, sha256: form.evidence_sha, tlp: "TLP:GREEN" }],
          sources: [{ source_id: "src-1", name: "Registro público", reliability: "B" }],
          model_versions: { ui: "v3.2" },
          tlp: "TLP:GREEN",
        }),
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo generar el informe");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Intelligence Reporting Engine"
        title="Informes reproducibles"
        description="Secciones obligatorias, manifiesto de fuentes/evidencia y hash del informe. Un juicio factual sin evidencia se rechaza."
      />
      <SectionCard title="Parámetros" subtitle="El ejemplo genera un juicio FACT con evidencia; cambia el SHA-256 para probar la validación.">
        <form className="grid gap-3 md:grid-cols-2" onSubmit={submit}>
          {([
            ["title", "Título"],
            ["mission_id", "Misión"],
            ["evidence_id", "ID de evidencia"],
            ["evidence_sha", "SHA-256 de evidencia"],
          ] as const).map(([key, label]) => (
            <label key={key} className="text-sm">
              <span className="mb-1 block text-slate-300">{label}</span>
              <input value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2 font-mono text-xs" />
            </label>
          ))}
          {([
            ["executive_summary", "Resumen ejecutivo"],
            ["scope", "Alcance"],
            ["methodology", "Metodología"],
            ["finding", "Hallazgo"],
          ] as const).map(([key, label]) => (
            <label key={key} className="text-sm md:col-span-2">
              <span className="mb-1 block text-slate-300">{label}</span>
              <textarea rows={2} value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} className="w-full rounded-lg border border-base-600 bg-base-950 px-3 py-2" />
            </label>
          ))}
          <div className="md:col-span-2">
            <button type="submit" disabled={busy} aria-busy={busy} className="rounded-lg bg-neon-emerald px-4 py-2 text-sm font-semibold text-base-950 disabled:opacity-50">
              {busy ? "Generando…" : "Generar informe"}
            </button>
          </div>
        </form>
      </SectionCard>

      {error ? <ErrorBanner message={error} /> : null}

      {report ? (
        <SectionCard title="Informe generado" subtitle="Markdown reproducible; el hash aparece en la cabecera.">
          <pre className="max-h-[32rem] overflow-auto rounded-lg border border-base-700 bg-base-950 p-4 whitespace-pre-wrap font-mono text-[11px] leading-relaxed text-slate-300">
            {report.markdown}
          </pre>
        </SectionCard>
      ) : null}
    </div>
  );
}

export default ReportsView;
