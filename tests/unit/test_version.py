"""The package version must agree with the installed distribution metadata."""

from importlib.metadata import version

import rpdw


def test_version_matches_installed_metadata() -> None:
    assert rpdw.__version__ == version("rpdw")
