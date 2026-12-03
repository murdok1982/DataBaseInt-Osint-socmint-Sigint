/** Etiqueta de estado con color semántico y texto (no solo color). */
import type { ReactElement } from "react";

const TONE: Record<string, string> = {
  success: "border-neon-emerald/50 bg-neon-emerald/10 text-neon-emerald",
  warning: "border-neon-amber/50 bg-neon-amber/10 text-neon-amber",
  danger: "border-neon-crimson/50 bg-neon-crimson/10 text-neon-crimson",
  info: "border-neon-cyan/50 bg-neon-cyan/10 text-neon-cyan",
  neutral: "border-base-600 bg-base-800 text-slate-300",
};

export function StatusPill({
  tone = "neutral",
  children,
}: {
  tone?: keyof typeof TONE;
  children: string;
}): ReactElement {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${TONE[tone] ?? TONE.neutral}`}>
      {children}
    </span>
  );
}

export default StatusPill;
