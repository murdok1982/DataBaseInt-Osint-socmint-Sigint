/**
 * E2E del Intelligence Command Center v3.2 (SPEC-05).
 * La API se simula en el navegador; no requiere backend ni base de datos.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page, type Route } from "@playwright/test";

const TOKEN = { access_token: "e2e-access", token_type: "bearer", expires_in: 900 };
const ADMIN = { id: "u-admin", username: "admin.e2e", role: "ADMIN" };
const WCAG_22_AA = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

function json(route: Route, status: number, body: unknown): Promise<void> {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

const EMPTY: Record<string, unknown> = {
  "/api/v1/missions": { missions: [], count: 0 },
  "/api/v1/sources": { sources: [], count: 0 },
  "/api/v1/evidence/vault": {
    records: [],
    count: 0,
    chain: {
      valid: true,
      records_checked: 0,
      first_invalid_index: null,
      first_invalid_evidence_id: null,
      reason: "",
      blob_mismatches: [],
    },
  },
  "/api/v1/agents": { agents: [], count: 0 },
  "/api/v1/analyses": { items: [], count: 0 },
  "/api/v1/info": { status: "ok", version: "3.2.0" },
  "/api/v1/sigint/sensors": { sensors: [], count: 0 },
};

async function login(page: Page): Promise<void> {
  let authenticated = false;
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/\/$/, "");
    if (path === "/api/v1/auth/refresh") {
      return authenticated
        ? json(route, 200, TOKEN)
        : json(route, 401, { error: { code: "UNAUTHORIZED", message: "sin sesión" } });
    }
    if (path === "/api/v1/auth/login") {
      authenticated = true;
      return json(route, 200, TOKEN);
    }
    if (path === "/api/v1/auth/me") return json(route, 200, ADMIN);
    if (path.endsWith("/tasks")) return json(route, 200, { tasks: [], count: 0 });
    if (path.endsWith("/audit")) return json(route, 200, { events: [], count: 0 });
    if (path === "/api/v1/rag/answer") {
      return json(route, 200, {
        answer: "No hay evidencia verificable suficiente para responder.",
        abstained: true,
        query_type: "FACTUAL",
        citations: [],
        invalid_citations: [],
        unsupported_claims: [],
        contradictions: [],
        evidence_count: 0,
        evidence_strength: {},
        confidence: null,
      });
    }
    if (path in EMPTY) return json(route, 200, EMPTY[path]);
    return json(route, 404, { error: { code: "NOT_FOUND", message: "mock" } });
  });
  await page.goto("/login");
  await page.getByLabel("Operador").fill("admin.e2e");
  await page.getByLabel("Contraseña").fill("contraseña-de-prueba");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByText("admin.e2e")).toBeVisible();
}

const ROUTES: Array<[string, string]> = [
  ["/missions", "Misiones de inteligencia"],
  ["/sources", "Calidad e independencia de fuentes"],
  ["/evidence", "Cadena de evidencia"],
  ["/correlation", "Correlación de observaciones"],
  ["/graphrag", "Consola de recuperación fundamentada"],
  ["/reports", "Informes reproducibles"],
  ["/geoint", "Áreas de precisión, no puntos exactos"],
  ["/hypotheses", "Hipótesis y tesis analíticas"],
  ["/temporal", "Línea de tiempo de misiones"],
  ["/agents", "Perfiles de agentes"],
  ["/audit", "Trazabilidad y controles"],
  ["/health", "Estado del servicio"],
];

test("las 12 vistas del Command Center renderizan su cabecera", async ({ page }) => {
  await login(page);
  for (const [path, heading] of ROUTES) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  }
});

test("las vistas no tienen scroll horizontal a 375 px", async ({ page }) => {
  await login(page);
  await page.setViewportSize({ width: 375, height: 800 });
  for (const [path] of ROUTES) {
    await page.goto(path);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `overflow en ${path}`).toBeLessThanOrEqual(1);
  }
});

test("misiones y vault no violan WCAG 2.2 AA en estado vacío", async ({ page }) => {
  await login(page);
  for (const path of ["/missions", "/evidence"]) {
    await page.goto(path);
    const results = await new AxeBuilder({ page }).withTags(WCAG_22_AA).analyze();
    expect(results.violations, `violaciones en ${path}`).toEqual([]);
  }
});
