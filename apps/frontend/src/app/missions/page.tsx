"use client";

/** Misiones — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import MissionsView from "@/components/command/views/MissionsView";

export default function MissionsViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <MissionsView />
    </CommandCenterShell>
  );
}
