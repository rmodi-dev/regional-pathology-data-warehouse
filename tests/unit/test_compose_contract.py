"""Contract tests for compose.yaml. Assertions target controls, not prose."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import yaml

COMPOSE = Path(__file__).resolve().parents[2] / "compose.yaml"


def _data() -> dict[str, object]:
    loaded = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, object], loaded)


def _mssql() -> dict[str, object]:
    services = _data()["services"]
    assert isinstance(services, dict)
    mssql = cast(dict[str, object], services)["mssql"]
    assert isinstance(mssql, dict)
    return cast(dict[str, object], mssql)


def test_mssql_service_pins_express_image_and_pid() -> None:
    service = _mssql()
    assert service["image"] == "mcr.microsoft.com/mssql/server:2022-latest"
    environment = service["environment"]
    assert isinstance(environment, dict)
    env = cast(dict[str, object], environment)
    assert env["ACCEPT_EULA"] == "Y"
    assert env["MSSQL_PID"] == "Express"


def test_tds_port_binds_loopback_only() -> None:
    assert _mssql()["ports"] == ["127.0.0.1:1433:1433"]


def test_healthcheck_uses_sqlcmd_with_env_password() -> None:
    healthcheck = _mssql()["healthcheck"]
    assert isinstance(healthcheck, dict)
    config = cast(dict[str, object], healthcheck)
    test = config["test"]
    assert isinstance(test, list)
    rendered = " ".join(str(part) for part in cast(list[object], test))
    assert "/opt/mssql-tools18/bin/sqlcmd" in rendered
    assert "$$MSSQL_SA_PASSWORD" in rendered
    assert "-C" in rendered
    assert "-N" in rendered
    assert "-b" in rendered
    assert "SELECT 1" in rendered


def test_memory_limit_and_volume_are_explicit() -> None:
    service = _mssql()
    assert service["mem_limit"] == "2g"
    assert service["volumes"] == ["mssql-data:/var/opt/mssql"]
    root_volumes = _data()["volumes"]
    assert isinstance(root_volumes, dict)
    assert "mssql-data" in cast(dict[str, object], root_volumes)
