# Infrastructure

This document is the design of record for provisioning; the scripts and module it describes are delivered at stage 1 and first exercised there. The reproducible path is local Hyper-V at $0; cloud is a demonstration path with the caveats below.

## VM specification

Provisioning validates this specification and fails fast — a starved VM must never surface later as an ETL mystery. Hyper-V scripts default to the Recommended column (amendment D8); Minimum is the fail-fast floor.

| Resource | Minimum | Recommended (Hyper-V default) | Rationale |
| --- | --- | --- | --- |
| vCPU | 2 | 4 | SQL Server container + dbt + Python concurrently |
| RAM | 4 GB | 8 GB | Express caps the buffer pool, but container + OS + dbt + Python need headroom |
| OS disk | 40 GB | 64 GB | Image, Docker layers, warehouse files, backups |
| Swap | 2 GB | 4 GB (encrypted) | OOM protection during dbt runs |
| Architecture | x86_64 | x86_64 | SQL Server on Linux has no ARM build |
| OS | Ubuntu 24.04 LTS | Ubuntu 24.04 LTS | Current LTS, first-class Docker and cloud-init support |
| Toolchain | Docker CE + Compose v2, Python 3.12, uv, Tailscale | same | Installed idempotently by the shared bootstrap |

## Validation — three layers, all fail-fast

1. Host pre-flight in `provision-vm.ps1`: free RAM against the assignment, static memory, VHDX resized to at least the disk floor, Generation 2 with the Microsoft UEFI CA Secure Boot template for Ubuntu — checked before anything is created.
2. In-guest assertions in the shared bootstrap: `nproc`, MemTotal, root-disk size, architecture and swap creation are verified, and the success KVP is written only if every assertion passes; a starved VM times out loudly at the provision script.
3. Terraform preconditions: an allowed-size map validates vCPU/RAM/disk at plan time and rejects ARM and sub-minimum sizes.

## Reachability matrix

| Source | Destination | Port | Path | Public exposure |
| --- | --- | --- | --- | --- |
| Windows host | VM sshd | 22 | Tailscale mesh only | none |
| Windows host | SQL Server | 1433 | SSH local-forward → VM loopback → Compose loopback bind | none |
| VM processes | SQL Server | 1433 | 127.0.0.1 (Compose bind) | none |
| Internet | anything | — | no inbound rules | none |

Docker-published ports bypass host firewalls, so the `127.0.0.1` bind in Compose — not the firewall — is the control. This is the cybersecurity posture and ADR 0005 records it.

## Seed handling

`infra/cloud-init/user-data.yml` is the single bootstrap source of truth: Docker CE + Compose plugin, Python 3.12, uv and Tailscale installed idempotently; timezone from a parameter, never hardcoded; a non-root operator user with ed25519 keys. `build-seed.ps1` packages it into a seed disk; `provision-vm.ps1` prompts for the Ubuntu cloud-image VHDX path and a single-use, short-lived Tailscale auth key — never hardcoded — creates the next free VM name (a rebuilt seed never reconfigures a live VM), waits for bootstrap confirmation, then hot-adds the management NIC. Seed material and provisioning logs are local-only and gitignored (`infra/seed/`, `infra/logs/`).

## Cloud demonstration caveats (verified 2026-12-14)

Azure: the 12-month free VM sizes (B1s, B2ts/B2ats/B2pts v2, 750 h/month) are all 1 GiB RAM — below the floor here — so the demo runs a 2 vCPU / 4 GiB size (B2als_v2 or B2s) inside the $200 credit valid 30 days; free-tier continuation requires converting to pay-as-you-go within 30 days. AWS: accounts created after 2025-07-15 get $100 plus up to $100 in credits over a free plan of at most six months; the account closes automatically at expiry or credit exhaustion, and a t3.medium (2 vCPU, 4 GiB) fits the credits. Both routes are demonstrations with expiry; neither is the reproducible path. Sources: <https://azure.microsoft.com/en-us/pricing/free-services>, <https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/basv2-series>, <https://aws.amazon.com/free/>.

GCP is out of scope: its always-free e2-micro is 1 GiB RAM, starved for a SQL Server container. Oracle is out of scope: its generous Always Free tier is ARM (no SQL Server on Linux ARM build) and its AMD micro is 1 GiB, starved.

## Base image (Hyper-V)

Canonical publishes no native VHDX for noble; the `.img` is qcow2 and an Azure VHD is published. Zero-tooling path: download `noble-server-cloudimg-amd64-azure.vhd.tar.gz` from <https://cloud-images.ubuntu.com/noble/current/>, extract with `tar -xzf`, then convert to a dynamic VHDX with Hyper-V's own cmdlet: `Convert-VHD -Path noble-server-cloudimg-amd64.vhd -DestinationPath noble-24.04.vhdx -VHDType Dynamic`. Alternative: `qemu-img convert -f qcow2 -O vhdx -o subformat=dynamic noble-server-cloudimg-amd64.img noble-24.04.vhdx`. The provision script prompts for the resulting VHDX path; it is never committed.

## Bring-up procedure

Run in an elevated PowerShell on the Hyper-V host. Generate a single-use, short-lived Tailscale auth key and have an ed25519 public key ready. `provision-vm.ps1` calls `build-seed.ps1` for you:

```powershell
.\infra\hyperv\provision-vm.ps1 -BaseVhdxPath <path-to-noble-24.04.vhdx> -SwitchName <external-or-nat-switch> -Timezone Australia/Adelaide -OperatorUsername <operator> -SshPublicKeyPath <path-to-id_ed25519.pub> -TailscaleAuthKey <tskey-auth-...>
```

Defaults are the Recommended specification (D8). The script validates host capacity and the spec floors, copies and resizes the OS disk, builds the CIDATA seed, creates the Gen2 VM with the Ubuntu Secure Boot template, re-grants the per-VM SID ACE, starts the VM, waits for the `rpdw_bootstrap` KVP, then hot-adds the management NIC. The transcript lands in `infra/logs/` (gitignored); commit the observed bring-up transcript to `docs/evidence/stage-01-bringup.md`.

## Verification

Observe, in order: host pre-flight passes; `spec-check: OK` in the guest console; `rpdw_bootstrap=ok` KVP; management NIC present; `tailscale status` shows the VM; `ssh <operator>@<vm>` over the tailnet succeeds; `docker --version`, `docker compose version`, `python3.12 --version`, `uv --version` respond; `swapon --show` lists `/dev/mapper/rpdw-swap`.

## Troubleshooting

| Symptom | Cause | Remedy |
| --- | --- | --- |
| `Start-VM` fails 0x80070005 after a seed rebuild | rebuilt VHDX lost the per-VM SID ACE | the script re-grants it; re-run provisioning |
| KVP not present at first probe | bootstrap still installing | wait; or read `ip -4 addr` from the console and use the tailnet name |
| Management IP unreachable right after bring-up | NIC is hot-added only after confirmation | expected until the KVP-gated step completes |
| Rebuilt seed does not reconfigure a live VM | cloud-init runs once per instance-id | provision the next free VM name (the script does) |
| Native stderr becomes a terminating error (PS 5.1) | `EAP=Stop` around native probes | the `Invoke-Native` guard wraps probes; keep it when editing |
