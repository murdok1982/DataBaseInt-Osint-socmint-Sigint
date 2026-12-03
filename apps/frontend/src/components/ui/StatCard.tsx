/** Tarjeta de métrica con etiqueta, valor y nota de incertidumbre. */
import type { ReactElement } from "react";

export function StatCard({
  label,
  value,
  hint,
  tone = "info",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "info" | "success" | "warning" | "danger";
}): ReactElement {
  const color =
    tone === "success"
      ? "text-neon-emerald"
      : tone === "warning"
        ? "text-neon-amber"
        : tone === "danger"
          ? "text-neon-crimson"
          : "text-neon-cyan";
  return (
    <div className="rounded-xl border border-base-700 bg-base-900/70 p-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">{label}</p>
      <p className={`mt-2 text-2xl font-semibold tabular-nums ${color}`}>{value}</p>
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}

export default StatCard;
