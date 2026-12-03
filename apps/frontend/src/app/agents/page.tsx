"use client";

/** Agentes — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import AgentsView from "@/components/command/views/AgentsView";

export default function AgentsViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <AgentsView />
    </CommandCenterShell>
  );
}
