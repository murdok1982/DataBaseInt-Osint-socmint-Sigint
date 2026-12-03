"use client";

/**
 * Shell del Intelligence Command Center — navegación, identidad y layout
 * responsive (375/768/1440). La seguridad real vive en el backend; este shell
 * solo oculta rutas de administración en la UI.
 */
import type { ReactElement, ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/context/AuthContext";

export interface CommandNavItem {
  href: string;
  label: string;
  glyph: string;
  adminOnly?: boolean;
}

export const COMMAND_NAV: readonly CommandNavItem[] = [
  { href: "/", label: "Panel táctico", glyph: "◎" },
  { href: "/missions", label: "Misiones", glyph: "◇" },
  { href: "/sources", label: "Fuentes", glyph: "◈" },
  { href: "/evidence", label: "Evidence Vault", glyph: "▣" },
  { href: "/correlation", label: "Correlación", glyph: "⌘" },
  { href: "/graphrag", label: "GraphRAG", glyph: "⌕" },
  { href: "/reports", label: "Informes", glyph: "▤" },
  { href: "/geoint", label: "GEOINT", glyph: "◉" },
  { href: "/hypotheses", label: "Hipótesis", glyph: "◌" },
  { href: "/temporal", label: "Temporal", glyph: "↔" },
  { href: "/agents", label: "Agentes", glyph: "⬡", adminOnly: true },
  { href: "/audit", label: "Auditoría", glyph: "⚖" },
  { href: "/health", label: "Salud", glyph: "♥" },
];

export function CommandCenterShell({ children }: { children: ReactNode }): ReactElement {
  const { status, user, role, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
  }, [status, router]);

  if (status !== "authenticated") {
    return (
      <main className="grid min-h-screen place-items-center bg-base-950 p-6">
        <p role="status" className="font-mono text-sm text-slate-400">
          Verificando sesión…
        </p>
      </main>
    );
  }

  const visibleNav = COMMAND_NAV.filter((item) => !item.adminOnly || role === "ADMIN");

  return (
    <div className="min-h-screen bg-base-950 text-slate-100">
      <a
        href="#command-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-neon-cyan focus:px-3 focus:py-2 focus:text-base-950"
      >
        Saltar al contenido
      </a>
      <div className="mx-auto flex min-h-screen max-w-[1600px] flex-col lg:flex-row">
        <aside className="border-b border-base-700 bg-base-900/80 lg:w-64 lg:border-b-0 lg:border-r">
          <div className="flex items-center justify-between gap-3 px-4 py-4 lg:block">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-neon-cyan">OSINT NEXUS</p>
              <p className="text-sm font-semibold text-slate-100">Intelligence Command Center</p>
            </div>
            <div className="text-right lg:mt-3 lg:text-left">
              <p className="truncate text-xs text-slate-400">{user?.username ?? "operador"}</p>
              <p className="font-mono text-[10px] uppercase tracking-widest text-neon-amber">{role}</p>
            </div>
          </div>
          <nav aria-label="Navegación principal" className="px-2 pb-3">
            <ul className="flex gap-1 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible lg:pb-0">
              {visibleNav.map((item) => {
                const active = pathname === item.href;
                return (
                  <li key={item.href} className="shrink-0 lg:shrink">
                    <Link
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition-colors ${
                        active
                          ? "border border-neon-cyan/40 bg-neon-cyan/10 text-neon-cyan"
                          : "border border-transparent text-slate-400 hover:bg-base-800 hover:text-slate-100"
                      }`}
                    >
                      <span aria-hidden="true" className="w-4 text-center font-mono">
                        {item.glyph}
                      </span>
                      <span className="whitespace-nowrap">{item.label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </nav>
          <div className="hidden border-t border-base-700 p-3 lg:block">
            <button
              type="button"
              onClick={() => void logout()}
              className="w-full rounded-lg border border-base-600 px-3 py-2 text-left text-xs font-semibold text-slate-300 hover:border-neon-crimson/60 hover:text-neon-crimson"
            >
              Cerrar sesión
            </button>
            <p className="mt-3 text-[10px] leading-relaxed text-slate-600">
              Evidencia primero · Control humano · TLP por dato. La UI no es un control de acceso.
            </p>
          </div>
        </aside>
        <main id="command-content" className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}

export default CommandCenterShell;
