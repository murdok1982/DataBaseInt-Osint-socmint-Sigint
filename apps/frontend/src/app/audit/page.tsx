"use client";

/** Auditoría — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import AuditView from "@/components/command/views/AuditView";

export default function AuditViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <AuditView />
    </CommandCenterShell>
  );
}
