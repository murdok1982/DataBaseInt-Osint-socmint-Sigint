import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import EmptyState from "./EmptyState";
import ErrorBanner from "./ErrorBanner";
import Skeleton from "./Skeleton";
import StatusPill from "./StatusPill";

afterEach(cleanup);

describe("UI primitives", () => {
  it("Skeleton marca aria-busy y no deja la vista vacía", () => {
    render(<Skeleton lines={4} />);
    expect(screen.getByLabelText("Cargando contenido")).toHaveAttribute("aria-busy", "true");
  });

  it("EmptyState muestra título, descripción y CTA", () => {
    const onClick = vi.fn();
    render(
      <EmptyState
        title="Sin misiones"
        description="Crea la primera misión"
        action={<button type="button" onClick={onClick}>Crear</button>}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Crear" }));
    expect(onClick).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Sin misiones")).toBeInTheDocument();
  });

  it("ErrorBanner expone role=alert y reintento", () => {
    const onRetry = vi.fn();
    render(<ErrorBanner message="fallo controlado" onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("fallo controlado");
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("StatusPill no depende solo del color", () => {
    render(<StatusPill tone="danger">CANCELADA</StatusPill>);
    expect(screen.getByText("CANCELADA")).toBeInTheDocument();
  });
});
