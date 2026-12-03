"use client";

/** Evidence Vault — Intelligence Command Center (v3.2). */
import type { ReactElement } from "react";

import CommandCenterShell from "@/components/command/CommandCenterShell";
import EvidenceVaultView from "@/components/command/views/EvidenceVaultView";

export default function EvidenceVaultViewPage(): ReactElement {
  return (
    <CommandCenterShell>
      <EvidenceVaultView />
    </CommandCenterShell>
  );
}
