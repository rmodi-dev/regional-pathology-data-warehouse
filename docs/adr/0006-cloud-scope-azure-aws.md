# ADR 0006 — Cloud scope: Azure primary and AWS secondary in Terraform; GCP and Oracle excluded

Status: Accepted
Date: 2026-12-14

## Context

The reproducible path is local Hyper-V at $0. Cloud is a demonstration path with explicit cost and expiry caveats. Verified 2026-12-14: Azure's 12-month free VM sizes (B1s, B2ts/B2ats/B2pts v2) are all 1 GiB RAM — below this project's 4 GB minimum — so a viable Azure demo runs a 2 vCPU / 4 GiB size (B2als_v2 or classic B2s) inside the $200, 30-day credit (<https://azure.microsoft.com/en-us/pricing/free-services>; <https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/basv2-series>). AWS accounts created after 2025-07-15 receive $100 plus up to $100 in credits over a free plan of at most six months that closes automatically (<https://aws.amazon.com/free/>), which fits a t3.medium (2 vCPU, 4 GiB).

## Decision

One Terraform module supports Azure (primary — the target market is a Microsoft stack) and AWS (secondary), both feeding the same `infra/cloud-init/user-data.yml`. GCP is excluded because its always-free e2-micro is 1 GiB RAM, starved for a SQL Server container. Oracle is excluded because its generous Always Free tier is Ampere ARM — SQL Server on Linux has no ARM build — and its AMD micro is 1 GiB, starved.

## Consequences

`terraform validate` and `plan` are the mandatory gates; `apply` transcripts exist only when free credits are actually exercised (D6). No always-on cloud cost exists. The cloud route is never presented as the reproducible path.
