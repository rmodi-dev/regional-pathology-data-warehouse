# VM Infrastructure

Hyper-V provisioning for the project's Ubuntu 26.04 VM. Two PowerShell scripts build a cloud-init seed and create the machine; the guest configures itself on first boot. Nothing here is required to run the Python package — it exists so the platform is reproducible at $0.

## What gets built

A Generation 2 VM named `rpdw-u2604-aNN` (next free name; `a01…a99`, then `b01…`), 8 GB static RAM, 4 vCPU, a 64 GB dynamic OS disk grown by cloud-init, a fixed 4 GB disk used for encrypted swap, and a small FAT disk labelled `CIDATA` carrying the cloud-init seed. The guest user is `rpdw`; console login is available as a break-glass path.

First boot installs Docker CE + the Compose v2 plugin, uv (which manages Python 3.12), and Tailscale, and sets up encrypted swap. Node.js and ufw are deliberately not installed: the warehouse's published ports bind `127.0.0.1` only, and because Docker-published ports bypass host firewalls, the loopback bind — not a firewall — is the control.

## VM specification

Provisioning validates this and fails fast; a starved VM must never surface later as an ETL mystery. Scripts default to the Recommended column; Minimum is the floor.

| Resource     | Minimum          | Recommended (default) | Rationale                                                                     |
| ------------ | ---------------- | --------------------- | ----------------------------------------------------------------------------- |
| vCPU         | 2                | 4                     | SQL Server container + dbt + Python concurrently                              |
| RAM          | 4 GB             | 8 GB                  | Express caps the buffer pool, but container + OS + dbt + Python need headroom |
| OS disk      | 40 GB            | 64 GB                 | Image, Docker layers, warehouse files, backups                                |
| Swap         | 2 GB             | 4 GB (encrypted)      | OOM protection during dbt runs                                                |
| Architecture | x86_64           | x86_64                | SQL Server on Linux has no ARM build                                          |
| OS           | Ubuntu 26.04 LTS | Ubuntu 26.04 LTS      | Current LTS; Docker/cloud-init first-class; Python 3.12 via uv                |

## Reachability

| Path                      | Address                                   | Available when                           |
| ------------------------- | ----------------------------------------- | ---------------------------------------- |
| LAN (phone, laptop, host) | management IP, e.g. `192.168.0.250`     | VM up; works even if the tailnet is down |
| Anywhere                  | tailnet hostname, e.g. `rpdw-u2604-a01` | tailnet joined                           |
| Host console              | Hyper-V console + break-glass password    | always (SSH broken or network dead)      |

The management NIC is a second, bridged adapter on the same external vSwitch as the primary NIC. It carries a static address in the LAN subnet, discovered from the host routing table at seed-build time and probed for occupancy before use. It has no gateway and no DNS of its own, so the default route — and therefore bootstrap, internet and tailnet traffic — stays on the DHCP-configured primary NIC.

The NIC is hot-added after the guest reports `PLATFORM BOOTSTRAP OK`. cloud-init writes its netplan file once, at first boot, from the interfaces it sees; adding the second NIC later means that file only ever describes the primary NIC, and the static configuration arrives as a separate drop-in (`/etc/netplan/60-rpdw-mgmt.yaml`) matched by the MAC the scripts assign. No config merge is involved.

### About "safe" static addresses

Subnet and gateway discovery are exact. Occupancy probing (ping to trigger ARP, then read the neighbour table) is exact at build time and catches devices that ignore ICMP. No client-side method can guarantee the router will never lease the address later; the scripts therefore probe the top of the subnet (home DHCP pools rarely reach it), and you can pin a router-reserved address with `-MgmtIp`, which skips probing. Reserving the MAC at your router remains the belt-and-braces option.

## SSH keys

The guest account is `rpdw`. SSH authenticates by key, so your local username and your key's filename do not need to match anything — an ed25519 key you already use is enough. `build-seed.ps1` scans `%USERPROFILE%\.ssh` for `*.pub` files holding an ed25519 key, uses the single match automatically, and asks you to choose when there are several. Nothing is generated unless you ask for it.

- No ed25519 key yet: run `.\build-seed.ps1 -GenerateSshKey` once; it creates `%USERPROFILE%\.ssh\id_ed25519`.
- Prefer a particular key: `.\build-seed.ps1 -SshPublicKeyPath <path-to-file.pub>`.
- RSA-only keys are not accepted; the standard is ed25519.

Connect using the remote account name:

```text
ssh rpdw@<mgmt-ip>                     # from any LAN device
ssh rpdw@rpdw-u2604-aNN                # from anywhere on the tailnet
ssh -i ~/.ssh/<your-key> rpdw@<addr>   # if you selected a non-default key
```

## Prerequisites

- Windows with the Hyper-V role enabled, and an elevated PowerShell session.
- An Ubuntu 26.04 cloud image in VHDX form (the path is prompted; nothing is hard-coded).
- A Tailscale auth key created in the admin console with single use, 1-day expiry, and ephemeral off.
- `openssl` available (Git Bash is fine) to generate the console password hash.

## Usage

```powershell
# Gate A - parse both scripts BEFORE running them (syntax only, no execution)
foreach ($f in '.\infra\hyperv\build-seed.ps1', '.\infra\hyperv\provision-vm.ps1') {
  $errs = $null
  [System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $f), [ref]$null, [ref]$errs) | Out-Null
  if ($errs) { Write-Host "PARSE ERRORS in $f" -ForegroundColor Red; $errs | Format-List }
  else { Write-Host "PARSE OK: $f" -ForegroundColor Green }
}
# Optional lint (free, PSGallery)
Install-Module PSScriptAnalyzer -Scope CurrentUser -Force
Invoke-ScriptAnalyzer -Path .\infra\hyperv -Severity Warning, Error

# Gate B - plan only, safe to run first
.\infra\hyperv\build-seed.ps1 -DryRun
.\infra\hyperv\provision-vm.ps1 -DryRun

# Build the seed (reuses an existing ed25519 key; add -GenerateSshKey if you have none)
.\infra\hyperv\build-seed.ps1

# Create and start the VM (use the name printed by build-seed)
.\infra\hyperv\provision-vm.ps1 -VMName rpdw-u2604-a01
```

`build-seed.ps1` prompts, hidden, for the Tailscale auth key and the console password hash (`openssl passwd -6`). Secrets are written only into the seed VHDX. Pass `-SkipTailscale` to join the tailnet manually after first login, `-Timezone <Region/City>` to override the default (`Africa/Kampala`), `-MgmtIp <addr>` to pin the management address, and `-Force` to rebuild an existing seed.

`provision-vm.ps1` prompts for the cloud-image path, reuses an external vSwitch that has a default route (asking you to choose if several qualify), and creates `rpdw-external` only when none qualifies. It waits for the bootstrap marker over SSH before hot-adding the management NIC; pass `-SkipMgmtNic` to defer that, `-NoStart` to leave the VM powered off, and `-Yes` to accept prompts non-interactively. Pass `-KeepSeed` to retain the seed for debugging. Storage defaults to the Hyper-V host paths and can be overridden with `-VhdDir` / `-VMPath`.

Both scripts are idempotent: existing disks and VMs are reused rather than overwritten, and each run writes a transcript to `infra/logs/`.

## Platform gate (run on the VM after SSH)

The bootstrap marker is necessary but not sufficient: it is written after the resource spec check, so the toolchain must be verified explicitly. Run:

```bash
mkdir -p ~/evidence && cd ~/evidence
{
  echo "=== cloud-init ==="
  sudo cloud-init status --long
  echo "=== spec check ==="
  sudo /usr/local/sbin/rpdw-spec-check.sh
  echo "=== bootstrap markers ==="
  echo "OK markers: $(sudo grep -c 'PLATFORM BOOTSTRAP OK' /var/log/rpdw-bootstrap.log)"
  echo "FAIL markers: $(sudo grep -c 'PLATFORM BOOTSTRAP FAILED' /var/log/rpdw-bootstrap.log)"
  sudo tail -n 20 /var/log/rpdw-bootstrap.log
  echo "=== toolchain ==="
  docker --version; docker compose version; uv --version
  uv python list --only-installed
  echo "=== docker daemon smoke ==="
  docker run --rm hello-world
  echo "=== storage / memory ==="
  lsblk; df -h /; swapon --show; free -h
  echo "=== network / time ==="
  ip -brief address; sudo ss -tlnp
  tailscale status; tailscale ip -4; timedatectl
} 2>&1 | tee ~/evidence/platform-gate-$(date +%Y%m%d-%H%M).log
```

Pass criteria (all required):

- `cloud-init status` reports `errors: []`. Before seed cleanup the state is `done`; after cleanup the intended state is `disabled` (`disabled-by-marker-file`), because the bootstrap writes `/etc/cloud/cloud-init.disabled` to make seed removal safe. `spec-check: OK`.
- `OK markers: 1`, `FAIL markers: 0`.
- `docker --version` and `docker compose version` (v2+) respond; `docker run --rm hello-world` succeeds (proves daemon + group membership; log out/in once if it fails).
- `uv --version` responds and `uv python list --only-installed` lists a 3.12.x interpreter.
- `swapon --show` lists the encrypted swap (`/dev/mapper/rpdw-swap`, shown as `/dev/dm-0`) at ≈4 G; `df -h /` ≈61 G.
- `tailscale ip -4` returns a `100.x` address (if an auth key was supplied) and `ssh rpdw@rpdw-u2604-a01` works from the host over the tailnet.
- `timedatectl` shows `Africa/Kampala` (+03) and NTP synchronised.
- `sudo ss -tlnp` shows no world-open application ports (SSH on 22 is intended; warehouse ports will bind loopback only).

## Finding the VM

The scripts report the guest IPv4 through Hyper-V key-value pair integration, then the static management IP once the second NIC is up. If neither appears, open the console in Hyper-V Manager and run `ip -4 addr` in the guest, or connect over the tailnet once it has joined. ARP match on the VM MAC (`Get-NetNeighbor`) and `tailscale status` are the durable answers after a network change.

## Troubleshooting

| Symptom                                                | Cause / fix                                                                                                                                                                     |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Console login prompt reads `ubuntu login:`           | Seed not consumed. Check the seed disk is attached, label is exactly `CIDATA`, and `user-data`/`meta-data` are extensionless at the volume root. Rebuild with `-Force`. |
| `command not found` for a tool that is installed     | Invisible/zero-width characters pasted into the terminal. Re-type the command cleanly.                                                                                          |
| `docker: permission denied`                          | Group membership needs a fresh login: exit SSH and reconnect.                                                                                                                   |
| `Start-VM` fails `0x80070005` after a seed rebuild | Rebuilt VHDX lost the per-VM SID ACE. Both scripts re-grant it.                                                                                                                 |
| No 4294967296-byte data disk found                     | Swap VHDX missing or not exactly 4 GB. Re-run the provisioner.                                                                                                                  |
| WARNING: tailnet join failed                           | Auth key spent/expired. Run `sudo tailscale up` and approve the URL.                                                                                                          |
| Provisioner: switch not found                          | Re-run with `-SwitchName 'Default Switch'`.                                                                                                                                   |
| BUILD-SEED FAILED: console hash required               | Generate it: Git Bash → `openssl passwd -6`, then re-run.                                                                                                                    |
| Management IP unreachable right after bring-up         | NIC is hot-added only after bootstrap confirmation; expected until that step completes.                                                                                         |

## Security notes

SSH is key-only; the console break-glass password is a recovery path, not network password auth. The seed VHDX holds a spendable Tailscale auth key until first boot and a console password hash — keep it private, never commit it. Application ports bind `127.0.0.1` in Compose; Docker-published ports bypass host firewalls, so loopback binding, not the firewall, is the real control. If you typed a secret inline, clear `(Get-PSReadLineOption).HistorySavePath`.

## Local-only paths

`infra/**/logs/`, `infra/**/seed/` and `infra/**/*.vhdx` are gitignored. Transcripts and real seeds stay on the machine that built them.

## Cloud demonstration caveat

The reproducible path is local Hyper-V at $0. Azure's 12-month free VM sizes are 1 GiB RAM (below the floor), so a cloud demo runs a 2 vCPU/4 GiB size inside the $200/30-day credit; AWS's post-2025-07-15 free plan is $100–$200 credits over ≤6 months. Both are demonstrations with expiry, never the reproducible path. GCP is out of scope (always-free e2-micro is 1 GiB, RAM-starved); Oracle is out of scope (generous Always Free tier is ARM, and SQL Server on Linux has no ARM build).

## Terraform cloud module (demonstration path)

`infra/cloud/` feeds the same `infra/cloud-init/user-data.yml` via literal token replacement. Select the platform with `-var platform=azure|aws`; supply `ssh_public_key`, `admin_cidr`, and (optionally) `tailscale_auth_key` / `console_password_hash` via a gitignored `terraform.tfvars` or environment — never committed. Sizes are validated against the 2 vCPU / 4 GB floor at plan time.

```text
cd infra/cloud
terraform init -backend=false
terraform validate
terraform plan -var platform=azure -var ssh_public_key="$(cat ~/.ssh/id_ed25519.pub)" -var admin_cidr=<your-cidr>/32
```

`terraform validate` is credential-free and is the mandatory gate; `plan`/`apply` require provider credentials and are exercised only when free credits are used. No TDS port is opened inbound on either cloud; management is over the tailnet.

## Appendix — console break-glass password

Generate the hash once in Git Bash: `openssl passwd -6` (prompts twice; prints `$6$<salt>$<86 chars>`). Supply it at the hidden prompt when building the seed. Use a long passphrase and store it in a password manager. The hash lives on the seed VHDX and in the guest's `/etc/shadow`; a SHA-512 crypt hash is offline-crackable if leaked, so treat the seed as sensitive. To disable later: set `lock_passwd: true`, remove the hash, rebuild the seed, and provision a new VM name.
