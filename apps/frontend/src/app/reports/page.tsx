"use client";

/** Informes — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import ReportsView from "@/components/command/views/ReportsView";

export default function ReportsViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <ReportsView />
    </CommandCenterShell>
  );
}
