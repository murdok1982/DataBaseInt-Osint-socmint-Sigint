"use client";

/** Fuentes — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import SourcesView from "@/components/command/views/SourcesView";

export default function SourcesViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <SourcesView />
    </CommandCenterShell>
  );
}
