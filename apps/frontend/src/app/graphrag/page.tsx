"use client";

/** GraphRAG — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import GraphRagView from "@/components/command/views/GraphRagView";

export default function GraphRagViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <GraphRagView />
    </CommandCenterShell>
  );
}
