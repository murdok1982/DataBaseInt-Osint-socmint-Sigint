"use client";

/** GEOINT — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import GeointView from "@/components/command/views/GeointView";

export default function GeointViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <GeointView />
    </CommandCenterShell>
  );
}
