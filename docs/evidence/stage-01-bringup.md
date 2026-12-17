# Stage 1 — Hyper-V bring-up transcript

Observed output (no paraphrase) .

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

## Toolchain and Swap (Over SSH)

```text
docker --version        -> Docker version 29.10.2, build 57d3ebd
docker compose version  -> Docker Compose version v5.8.1
python3.12 --version    -> Python 3.12.16   (uv-managed)
uv --version            -> uv 0.13.17
swapon --show           -> /dev/dm-0 partition 4G  (== /dev/mapper/rpdw-swap)
```

## Pending

The full platform gate (infra/README.md "Platform gate") is to be run and its log appended here before the Hyper-V path is called closed.
