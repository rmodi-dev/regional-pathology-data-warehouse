"""Contract tests for the shared cloud-init bootstrap template (adopted automation).

Assertions target the template's structure and controls — the renderer token contract,
the spec-gated bootstrap marker, the static management netplan, and the absence of
literal secrets — never prose.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import cast

import yaml

TEMPLATE = Path(__file__).resolve().parents[2] / "infra" / "cloud-init" / "user-data.yml"
TOKENS = {
    "__TIMEZONE__",
    "__OPERATOR_USERNAME__",
    "__SSH_PUBLIC_KEY__",
    "__TS_AUTHKEY__",
    "__CONSOLE_PASSWORD_HASH__",
    "__MGMT_MAC__",
    "__MGMT_IP__",
    "__MGMT_PREFIX__",
    "__SWAP_BYTES__",
    "__MIN_VCPU__",
    "__MIN_RAM_GB__",
    "__MIN_DISK_GB__",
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


def test_token_contract_is_exact() -> None:
    assert set(re.findall(r"__[A-Z0-9_]+__", _raw())) == TOKENS


def test_no_literal_secrets() -> None:
    raw = _raw()
    assert "tskey-auth-" not in raw
    assert "ssh-ed25519 AAAA" not in raw
    assert "$6$" not in raw


def test_operator_user_contract() -> None:
    users = _data()["users"]
    assert isinstance(users, list)
    user = cast(dict[str, object], cast(list[object], users)[0])
    assert user["name"] == "__OPERATOR_USERNAME__"
    assert user["lock_passwd"] is False
    assert user["passwd"] == "__CONSOLE_PASSWORD_HASH__"
    assert user["ssh_authorized_keys"] == ["__SSH_PUBLIC_KEY__"]


def test_toolchain_declared() -> None:
    packages = cast(list[object], _data()["packages"])
    for pkg in ("cryptsetup", "linux-cloud-tools-virtual", "lsb-release"):
        assert pkg in packages
    joined = "\n".join(_runcmd()) + "\n".join(_scripts().values())
    assert "docker-ce" in joined
    assert "docker-compose-plugin" in joined
    assert "tailscale.com/install.sh" in joined
    assert "astral.sh/uv/install.sh" in joined
    assert "uv python install 3.12" in joined


def test_bootstrap_marker_gated_on_spec_check() -> None:
    scripts = _scripts()
    fin = scripts["/usr/local/sbin/rpdw-finalize.sh"]
    assert "rpdw-spec-check.sh" in fin
    assert "PLATFORM BOOTSTRAP OK" in fin
    assert "cloud-init.disabled" in fin
    assert _runcmd()[-1] == "/usr/local/sbin/rpdw-finalize.sh"


def test_mgmt_netplan_and_swap_parameterised() -> None:
    scripts = _scripts()
    netplan = scripts["/etc/netplan/60-rpdw-mgmt.yaml"]
    assert "__MGMT_MAC__" in netplan
    assert "__MGMT_IP__/__MGMT_PREFIX__" in netplan
    assert "__SWAP_BYTES__" in scripts["/usr/local/sbin/rpdw-setup-swap.sh"]
    assert _data()["timezone"] == "__TIMEZONE__"


def test_odbc_driver_install_is_bootstrapped() -> None:
    scripts = _scripts()
    installer = scripts["/usr/local/sbin/rpdw-install-mssql-tools.sh"]
    assert "msodbcsql18" in installer
    assert "ACCEPT_EULA=Y" in installer
    assert "unixodbc-dev" in installer
    assert "/usr/local/sbin/rpdw-install-mssql-tools.sh" in _runcmd()
