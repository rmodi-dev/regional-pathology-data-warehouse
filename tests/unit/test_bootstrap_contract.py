"""Contract tests for the shared cloud-init bootstrap template.

Assertions target the template's structure and controls — the renderer placeholder
contract, the fail-fast spec gate, and the absence of literal secrets — never prose.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import cast

import yaml

TEMPLATE = Path(__file__).resolve().parents[2] / "infra" / "cloud-init" / "user-data.yml"
PLACEHOLDERS = {
    "timezone",
    "operator_username",
    "ssh_authorized_keys_json",
    "tailscale_auth_key",
    "swap_size_gb",
    "min_vcpu",
    "min_ram_gb",
    "min_disk_gb",
}


def _raw() -> str:
    return TEMPLATE.read_text(encoding="utf-8")


def _data() -> dict[str, object]:
    loaded = yaml.safe_load(_raw())
    assert isinstance(loaded, dict)
    return cast(dict[str, object], loaded)


def _scripts() -> dict[str, str]:
    entries = _data()["write_files"]
    assert isinstance(entries, list)
    out: dict[str, str] = {}
    for entry in cast(list[object], entries):
        item = cast(dict[str, object], entry)
        out[str(item["path"])] = str(item["content"])
    return out


def _runcmd() -> list[str]:
    cmds = _data()["runcmd"]
    assert isinstance(cmds, list)
    return [str(c) for c in cast(list[object], cmds)]


def test_first_line_is_cloud_config() -> None:
    assert _raw().splitlines()[0] == "#cloud-config"


def test_parses_to_mapping() -> None:
    assert isinstance(_data(), dict)


def test_placeholder_contract_is_exact() -> None:
    assert set(re.findall(r"\$\{([a-z_]+)\}", _raw())) == PLACEHOLDERS


def test_no_literal_secrets() -> None:
    raw = _raw()
    assert "tskey-auth-" not in raw
    assert "ssh-ed25519 AAAA" not in raw


def test_operator_user_contract() -> None:
    users = _data()["users"]
    assert isinstance(users, list)
    user = cast(dict[str, object], cast(list[object], users)[0])
    assert user["name"] == "${operator_username}"
    assert user["lock_passwd"] is True
    assert user["ssh_authorized_keys"] == "${ssh_authorized_keys_json}"
    assert user["sudo"] == "ALL=(ALL) NOPASSWD:ALL"


def test_toolchain_declared() -> None:
    packages = cast(list[object], _data()["packages"])
    for pkg in ("cryptsetup", "linux-cloud-tools-virtual", "python3.12", "lsb-release"):
        assert pkg in packages
    joined = "\n".join(_runcmd()) + "\n".join(_scripts().values())
    assert "docker-ce" in joined
    assert "docker-compose-plugin" in joined
    assert "tailscale.com/install.sh" in joined
    assert "astral.sh/uv/install.sh" in joined


def test_success_signal_gated_on_spec_check() -> None:
    last = _runcmd()[-1]
    assert "rpdw-spec-check.sh" in last
    assert "rpdw-signal.sh ok" in last
    assert "rpdw-signal.sh failed" in last
    scripts = _scripts()
    assert "/usr/local/sbin/rpdw-spec-check.sh" in scripts
    assert "/usr/local/sbin/rpdw-signal.sh" in scripts
    assert "/usr/local/sbin/rpdw-setup-swap.sh" in scripts


def test_machine_values_parameterised() -> None:
    assert _data()["timezone"] == "${timezone}"
    scripts = _scripts()
    assert "${swap_size_gb}" in scripts["/usr/local/sbin/rpdw-setup-swap.sh"]
    spec = scripts["/usr/local/sbin/rpdw-spec-check.sh"]
    assert "${min_vcpu}" in spec
    assert "${min_ram_gb}" in spec
    assert "${min_disk_gb}" in spec
