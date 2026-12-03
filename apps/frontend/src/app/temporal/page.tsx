"use client";

/** Temporal — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import TemporalView from "@/components/command/views/TemporalView";

export default function TemporalViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <TemporalView />
    </CommandCenterShell>
  );
}
