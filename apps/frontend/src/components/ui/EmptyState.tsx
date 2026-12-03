/** Estado vacío con CTA primario (obligatorio en toda vista de datos). */
import type { ReactElement, ReactNode } from "react";

export function EmptyState({
  title,
  description,
  action,
  icon = "◌",
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: string;
}): ReactElement {
  return (
    <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed border-base-600 bg-base-900/60 p-8">
      <span aria-hidden="true" className="text-2xl text-neon-cyan">
        {icon}
      </span>
      <h3 className="text-base font-semibold text-slate-100">{title}</h3>
      <p className="max-w-prose text-sm text-slate-400">{description}</p>
      {action}
    </div>
  );
}

export default EmptyState;
