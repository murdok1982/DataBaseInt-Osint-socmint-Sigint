"use client";

/** Salud — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import HealthView from "@/components/command/views/HealthView";

export default function HealthViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <HealthView />
    </CommandCenterShell>
  );
}
