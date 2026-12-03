"""Evidence Vault v3.2 — custodia verificable de evidencia.

Separación estricta (``.factory/ARCHITECTURE.md`` ADR-002):

- **ORIGINAL**: bytes exactos capturados; inmutable.
- **ACQUISITION_METADATA**: procedencia, sensor/fuente, finalidad y TLP.
- **EXTRACTION**: entidades/relaciones derivadas por NLP (nunca sobrescribe).
- **ANNOTATION**: notas del analista.
- **PROPOSAL**: propuesta de cambio al grafo validado.

Cada eslabón encadena ``prev_hash`` (SHA-256 del eslabón anterior) con el
manifiesto canónico del registro. Alterar un byte o un metadato rompe la cadena
y :meth:`EvidenceVault.verify` devuelve el primer eslabón inválido.
"""

from app.services.evidence_vault.chain import (
    GENESIS_HASH,
    EvidenceVault,
    VerificationResult,
)
from app.services.evidence_vault.manifest import (
    Checkpoint,
    CheckpointRegistry,
    Manifest,
    SignedManifest,
    build_manifest,
    sign_manifest,
    verify_manifest,
)
from app.services.evidence_vault.models import (
    EvidenceKind,
    EvidenceRecord,
    EvidenceVaultError,
)
from app.services.evidence_vault.store import JsonlVaultStore, MemoryVaultStore, VaultStore

__all__ = [
    "GENESIS_HASH",
    "Checkpoint",
    "CheckpointRegistry",
    "EvidenceKind",
    "EvidenceRecord",
    "EvidenceVault",
    "EvidenceVaultError",
    "JsonlVaultStore",
    "Manifest",
    "MemoryVaultStore",
    "SignedManifest",
    "VaultStore",
    "VerificationResult",
    "build_manifest",
    "sign_manifest",
    "verify_manifest",
]
