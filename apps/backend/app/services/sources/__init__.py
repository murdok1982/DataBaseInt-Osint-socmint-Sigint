"""Source Intelligence Engine (v3.2).

Regla clave: diez páginas que reproducen la misma noticia **no** son diez
confirmaciones independientes. El motor agrupa republicaciones, detecta
dependencia de una fuente primaria común y puntúa frescura, fiabilidad,
disponibilidad, cobertura y sesgo sin colapsar todo en un único número opaco.
"""

from app.services.sources.independence import (
    IndependenceReport,
    ReportReference,
    compute_independence,
)
from app.services.sources.quality import (
    SourceQuality,
    SourceQualityScore,
    evaluate_source,
)
from app.services.sources.registry import (
    SourceCategory,
    SourceProfile,
    SourceRegistry,
)

__all__ = [
    "IndependenceReport",
    "ReportReference",
    "SourceCategory",
    "SourceProfile",
    "SourceQuality",
    "SourceQualityScore",
    "SourceRegistry",
    "compute_independence",
    "evaluate_source",
]
