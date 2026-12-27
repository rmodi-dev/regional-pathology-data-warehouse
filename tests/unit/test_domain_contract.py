"""Contract checks for the declared clinical constraints. All data is synthetic."""

from __future__ import annotations

from rpdw import synth
from rpdw.domain import PANEL_SPECIMEN_TYPES, valid_specimen_types


def test_panel_specimen_matrix_covers_the_catalogue_and_the_vocabulary() -> None:
    panels = {panel.panel_code for panel in synth.PANEL_VERSIONS}
    vocabulary = {kind.specimen_type_code for kind in synth.SPECIMEN_TYPES}
    assert set(PANEL_SPECIMEN_TYPES) == panels
    for panel, allowed in PANEL_SPECIMEN_TYPES.items():
        assert allowed, panel
        assert list(allowed) == sorted(set(allowed)), panel
        assert set(allowed) <= vocabulary, panel
        assert valid_specimen_types(panel) == allowed
