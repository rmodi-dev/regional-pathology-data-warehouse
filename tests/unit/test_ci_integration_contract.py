"""Contract tests for the CI integration job."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci-cd.yml"


def _workflow() -> dict[str, object]:
    loaded = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, object], loaded)


def _jobs() -> dict[str, object]:
    jobs = _workflow()["jobs"]
    assert isinstance(jobs, dict)
    return cast(dict[str, object], jobs)


def _integration() -> dict[str, object]:
    job = _jobs()["integration"]
    assert isinstance(job, dict)
    return cast(dict[str, object], job)


def _steps() -> list[dict[str, object]]:
    steps = _integration()["steps"]
    assert isinstance(steps, list)
    return [cast(dict[str, object], step) for step in cast(list[object], steps)]


def _rendered() -> str:
    return "\n".join(
        str(step.get("run", "")) + "\n" + str(step.get("uses", "")) for step in _steps()
    )


def test_integration_job_runs_on_ubuntu() -> None:
    assert _integration()["runs-on"] == "ubuntu-latest"


def test_integration_job_generates_and_masks_password() -> None:
    rendered = _rendered()
    assert "openssl rand" in rendered
    assert "::add-mask::" in rendered
    assert "GITHUB_ENV" in rendered


def test_integration_job_starts_sql_server_as_a_step_not_a_service() -> None:
    job = _integration()
    assert "services" not in job
    rendered = _rendered()
    assert "docker run" in rendered
    assert "mcr.microsoft.com/mssql/server:2022-latest" in rendered
    assert "MSSQL_PID=Express" in rendered


def test_integration_job_installs_odbc_driver_and_runs_integration_suite() -> None:
    rendered = _rendered()
    assert "msodbcsql18" in rendered
    assert "pytest tests/integration -m integration" in rendered
