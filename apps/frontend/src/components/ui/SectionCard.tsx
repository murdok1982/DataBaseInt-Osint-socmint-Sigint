/** Contenedor de sección con título y acciones. */
import type { ReactElement, ReactNode } from "react";

export function SectionCard({
  title,
  subtitle,
  actions,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}): ReactElement {
  return (
    <section className={`rounded-xl border border-base-700 bg-base-900/70 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-base-700 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
          {subtitle ? <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p> : null}
        </div>
        {actions}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export default SectionCard;
