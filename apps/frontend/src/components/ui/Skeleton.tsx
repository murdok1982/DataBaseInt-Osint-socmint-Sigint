/** Primitiva de carga: skeleton estructural (nunca pantalla en blanco). */
import type { ReactElement } from "react";

export function Skeleton({ lines = 3, className = "" }: { lines?: number; className?: string }): ReactElement {
  return (
    <div className={`animate-pulse space-y-3 ${className}`} aria-busy="true" aria-label="Cargando contenido">
      {Array.from({ length: lines }).map((_, index) => (
        <div
          key={index}
          className="h-3 rounded bg-base-700/80"
          style={{ width: `${Math.max(35, 100 - index * 12)}%` }}
        />
      ))}
    </div>
  );
}

export default Skeleton;
