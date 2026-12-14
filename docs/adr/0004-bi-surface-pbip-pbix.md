# ADR 0004 — BI surface and artifacts: .pbip committed, .pbix as Release artifact

Status: Accepted
Date: 2026-12-14

## Context

Power BI Projects (.pbip) are generally available, with PBIR the default report format; report and semantic-model definitions are plain-text folders designed for Git (<https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview>, verified 2026-12-14). A compiled .pbix is a binary that bloats history, yet reviewers need a downloadable dashboard.

## Decision

Commit the `.pbip` project folder, including Desktop's generated `.gitignore` for `cache.abf` and `localSettings.json`. Compile the `.pbix` via Power BI Desktop's Save As — the only conversion path; no programmatic PBIP-to-PBIX conversion exists — and attach it to GitHub Releases: a pre-release when the dashboard stage closes (D4), refreshed on the final tag. Screenshots are committed to `docs/evidence/`.

## Consequences

The release compile is a manual Windows gate with its SHA256 recorded in the evidence ledger. Git line-ending handling (`autocrlf`) and the 260-character path limit are documented in the runbook when the BI stages land; object names stay short. The Power BI Desktop version used for authoring and compile is pinned in the runbook.
