# ADR 0005 — Remote warehouse access: SSH local-port-forward over Tailscale; no public TDS

Status: Accepted
Date: 2026-12-14

## Context

Power BI Desktop is Windows-only; the warehouse runs on a Linux VM with SQL Server published loopback-only inside Compose. Docker-published ports bypass host firewalls, so the `127.0.0.1` bind — not the firewall — is the control that keeps TDS off every public interface.

## Decision

Join the Windows host and the VM to a Tailscale mesh (Personal plan, $0 — <https://tailscale.com/pricing>, verified 2026-12-14). Reach the warehouse with `ssh -N -L 1433:127.0.0.1:1433 <operator>@<tailnet-name>`; Power BI connects to `localhost,1433`. ODBC Driver 18 encrypts by default, so the container's self-signed certificate is handled with TrustServerCertificate — documented as a development-only posture, never a production pattern. Provisioning uses ed25519 keys and a single-use, short-lived Tailscale auth key, prompted at runtime.

## Consequences

No 1433 hole exists in any NSG or firewall. The forward must be up during authoring and refresh, which the runbook states. Import mode avoids any on-premises data gateway. The audit trail and reachability matrix in `infra/README.md` document the posture as the security boundary it is.
