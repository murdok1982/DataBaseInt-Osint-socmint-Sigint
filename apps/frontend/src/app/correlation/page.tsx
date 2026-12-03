"use client";

/** Correlación — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import CorrelationView from "@/components/command/views/CorrelationView";

export default function CorrelationViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <CorrelationView />
    </CommandCenterShell>
  );
}
