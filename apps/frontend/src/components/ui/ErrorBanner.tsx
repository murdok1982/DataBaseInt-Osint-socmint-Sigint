/** Banner de error recuperable con reintento. */
import type { ReactElement } from "react";

export function ErrorBanner({
  message,
  onRetry,
  title = "No se pudo completar la operación",
}: {
  message: string;
  onRetry?: () => void;
  title?: string;
}): ReactElement {
  return (
    <div role="alert" className="rounded-xl border border-neon-crimson/50 bg-neon-crimson/10 p-4">
      <p className="text-sm font-semibold text-neon-crimson">{title}</p>
      <p className="mt-1 text-sm text-slate-300">{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md border border-neon-crimson/60 px-3 py-1.5 text-xs font-semibold text-neon-crimson hover:bg-neon-crimson/15 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neon-cyan"
        >
          Reintentar
        </button>
      ) : null}
    </div>
  );
}

export default ErrorBanner;
