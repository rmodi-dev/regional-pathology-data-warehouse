"""Declared clinical constraints for the synthetic model. All data is synthetic.

docs/lab-domain-constraints.md is the authority; this module is its executable form.
The generator draws specimen types from here rather than the whole vocabulary, a
contract test pins the matrix against the panel and specimen catalogues, and a DQA
rule enforces it at runtime. This is a deliberately simplified model of laboratory
practice, not a clinical reference.
"""

from __future__ import annotations

# Panel -> permitted specimen types. Sorted keys and sorted tuples so the declaration
# is deterministic and a diff shows a real change rather than reordering.
#   FBC: cell counts need intact cells in EDTA whole blood; serum and plasma have none.
#   EUC/BMP: central-laboratory chemistry runs on serum or lithium-heparin plasma.
# UR is a valid vocabulary member with no panel using it in v1; a dimension may carry
# unused members, and adding a urinary panel is a later enhancement.
PANEL_SPECIMEN_TYPES: dict[str, tuple[str, ...]] = {
    "BMP": ("PLA", "SER"),
    "EUC": ("PLA", "SER"),
    "FBC": ("WB",),
}


def valid_specimen_types(panel_code: str) -> tuple[str, ...]:
    """The permitted specimen types for a panel. Raises on an undeclared panel.

    A KeyError is deliberate: a new panel must be given a constraint, not silently
    allowed to draw from the whole vocabulary, which is the defect this module fixes.
    """
    return PANEL_SPECIMEN_TYPES[panel_code]
