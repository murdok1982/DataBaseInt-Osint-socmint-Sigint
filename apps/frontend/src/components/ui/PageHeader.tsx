/** Cabecera de vista con breadcrumb, título y acciones. */
import type { ReactElement, ReactNode } from "react";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow: string;
  title: string;
  description: string;
  actions?: ReactNode;
}): ReactElement {
  return (
    <header className="flex flex-col gap-3 border-b border-base-700 pb-5 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-neon-cyan">{eyebrow}</p>
        <h1 className="mt-1 truncate text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">{title}</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-400">{description}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export default PageHeader;
