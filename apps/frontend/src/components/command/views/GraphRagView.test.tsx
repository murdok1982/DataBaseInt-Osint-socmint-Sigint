import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/services/api";

import GraphRagView from "./GraphRagView";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("GraphRagView", () => {
  it("presenta la abstención como resultado válido, no como fallo", async () => {
    vi.spyOn(api, "answerRag").mockResolvedValue({
      answer: "No hay evidencia verificable suficiente para responder.",
      abstained: true,
      query_type: "FACTUAL",
      citations: [],
      invalid_citations: [],
      unsupported_claims: [],
      contradictions: [],
      evidence_count: 0,
      evidence_strength: { hits: 0 },
      confidence: null,
    });

    render(<GraphRagView />);
    fireEvent.change(screen.getByLabelText("Pregunta"), { target: { value: "consulta" } });
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));

    expect(await screen.findByText("ABSTENCIÓN")).toBeInTheDocument();
    expect(screen.getByText(/No hay evidencia verificable/)).toBeInTheDocument();
    expect(screen.getByText("Ninguna cita verificable.")).toBeInTheDocument();
    await waitFor(() => expect(api.answerRag).toHaveBeenCalledTimes(1));
  });
});
