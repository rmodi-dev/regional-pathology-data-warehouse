# Security Policy

## Scope

This repository is a portfolio data-warehouse project. All data is synthetic; there is no real patient data and no PHI anywhere. The runtime posture is documented in docs/architecture.md and infra/README.md: SQL Server publishes loopback-only, remote access is an SSH local-port-forward over a private mesh, and no TDS port is exposed publicly.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting: open the repository's Security tab and choose "Report a vulnerability". Do not open a public issue for a suspected vulnerability.

## Supported versions

The default branch (`main`) is the only supported line; releases are tagged from it.
