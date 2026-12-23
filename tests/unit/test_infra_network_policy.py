"""Static checks: provisioning must not let systemd-networkd own Docker's links."""

from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[2] / "infra" / "cloud-init" / "user-data.yml"


def test_docker_links_are_marked_unmanaged() -> None:
    raw = TEMPLATE.read_text(encoding="utf-8")
    assert "/etc/systemd/network/10-docker-unmanaged.network" in raw
    assert "Name=docker0 br-* veth*" in raw
    assert "Unmanaged=yes" in raw


def test_docker_restarts_after_netplan_apply() -> None:
    raw = TEMPLATE.read_text(encoding="utf-8")
    assert raw.index("netplan apply") < raw.index("systemctl restart docker")
