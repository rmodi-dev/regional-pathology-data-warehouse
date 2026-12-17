# Stage 1 — Hyper-V bring-up and platform gate

Reproducible local platform at $0. The seed is built, the VM provisioned, the guest bootstraps itself, the management NIC is hot-added after bootstrap confirmation, and the seed is detached and deleted once the guest confirms the cloud-init disable marker. The platform gate below is the observed verification of the resulting machine.

## Provision (provision-vm.ps1)

```text
Switch (reused): RM-VS001
Host RAM: 31.8 GB | VM static RAM: 8 GB | vCPU: 4
Copied pristine cloud image. Resized OS VHDX to 64 GB.
Created fixed 4 GB swap VHDX. Created Generation 2 VM.
Bootstrap confirmed via rpdw-u2604-a01
Hot-added management NIC.
Management IP live: 192.168.0.250
Bootstrap + cloud-init disable confirmed; stopping VM...
Seed disk detached. Seed VHDX deleted. VM restarted without the seed.
PROVISION OK
```

## Platform gate (observed on the guest)

```text
=== cloud-init ===
status: disabled            # intended post-cleanup state (disable marker present)
boot_status_code: disabled-by-marker-file
errors: []
=== spec check ===
spec-check: OK
=== bootstrap markers ===
OK markers: 1
FAIL markers: 0
PLATFORM BOOTSTRAP OK
=== toolchain ===
Docker version 29.10.2, build 57d3ebd
Docker Compose version v5.8.1
uv 0.13.17
cpython-3.12.16-linux-x86_64-gnu  (uv-managed)
=== docker daemon smoke ===
Hello from Docker!            # docker run --rm hello-world
=== storage / memory ===
sda 64G; /dev/sda1 61G mounted /
sdb 4G -> rpdw-swap (crypt) [SWAP]
swapon: /dev/dm-0 partition 4G
Mem: 7.7Gi total
=== network / time ===
eth0        192.168.0.106/24   (primary, DHCP)
rpdwmgmt0   192.168.0.250/24   (static management NIC)
tailscale0  100.76.204.62/32
ss -tlnp: sshd :22; resolved loopback; tailscaled on tailscale0 — no world-open app ports
tailscale ip -4: 100.76.204.62 (rpdw-u2604-a01)
Time zone: Africa/Kampala (EAT, +0300); System clock synchronized: yes
```

All pass criteria in `infra/README.md` are met. The Hyper-V path of stage 1 is closed; the Terraform cloud module (1C) remains.

## Terraform cloud module (1C)

```text
terraform validate
Success! The configuration is valid.
```

`terraform validate` is the credential-free gate and passed. `plan`/`apply` require provider authentication and available credits; with none available they are deferred (D28), keeping the $0 constraint. The cloud module stands as validated infrastructure-as-code; the reproducible path remains Hyper-V.
