"use client";

/** Hipótesis — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import HypothesesView from "@/components/command/views/HypothesesView";

export default function HypothesesViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <HypothesesView />
    </CommandCenterShell>
  );
}
