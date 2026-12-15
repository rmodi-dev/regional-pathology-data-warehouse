
# Stage 0 — Gate Transcript

Observed output, not paraphrase. CI observations were read from the GitHub API. Counts are observed; the single prediction miss is recorded with its reconciliation probe.

## Toolchain (observed)

```text
uv 0.13.10 (e3e7c1eac 2026-11-24 x86_64-pc-windows-msvc)
CPython 3.12.16
ruff 0.17.7
pyright 1.1.414
pre-commit 4.7.0
pytest 9.2.0
rpdw 0.0.0 (editable, file:///C:/Fieldr/Projects/Portifolio/regional-pathology-data-warehouse)
```

## Environment repair (pyright trampoline fault)

`uv run pyright --version` first failed with `error: uv trampoline failed to canonicalize script path`. Remedy: remove `.venv`, recreate, re-sync. Root cause (stale absolute paths consistent with a project-directory change) was not pursued, per operator direction. Status: resolved.

```text
Remove-Item -LiteralPath .\.venv -Recurse -Force -ErrorAction SilentlyContinue
uv venv --clear --python 3.12
Using CPython 3.12.16
Creating virtual environment at: .venv
uv sync --python 3.12
Resolved 20 packages in 6ms
Installed 20 packages in 2.98s
uv run pyright --version
pyright 1.1.414
```

## Windows gate sequence (observed)

```text
uv run python scripts/tidy.py
tidied .github/workflows/ci-cd.yml
1 file(s) changed
uv run ruff format .
16 files left unchanged
uv run ruff check .
All checks passed!
uv run pyright
0 errors, 0 warnings, 0 informations
uv run pytest tests/unit
collected 1 item
tests\unit\test_version.py .                                             [100%]
1 passed in 0.03s
uv run --no-dev --frozen python -c "import rpdw; print('prod-import-ok')"
prod-import-ok
uv run pre-commit install
pre-commit installed at .git\hooks\pre-commit
uv run pre-commit run --all-files
fix end of files.........................................................Passed
trim trailing whitespace.................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
ruff format..............................................................Passed
ruff check...............................................................Passed
pyright..................................................................Passed
uv run python scripts/tidy.py
0 file(s) changed
git status --porcelain
 M .github/workflows/ci-cd.yml
git commit -m "chore(ci): bump actions to Node 24 majors (checkout v7, setup-python v7)"
[main 17031a7] chore(ci): bump actions to Node 24 majors (checkout v7, setup-python v7)
 1 file changed, 3 insertions(+), 3 deletions(-)
git push
   81287d3..17031a7  main -> main
```

The scaffold commit `81287d3` (28 files, 920 insertions) was pushed earlier; its manifest matched the intended staging list plus LICENSE.

## CI observations (GitHub API)

```text
Run #1  https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49257332006
run_number 1 · event push · status completed · conclusion success
head_sha 81287d3e04e62b14d93468fad3002e0117620187

Run #2  https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49474706532
run_number 2 · event push · status completed · conclusion success
head_sha 17031a723e8858ffd8eae598cd1b1f82b49c0fb5
hygiene job 152303347484: success (checkout@v7, setup-python@v7 steps success)
integration job: skipped (dormant)
check-run annotations: []  (Node 20 deprecation warning cleared)
```

## Count reconciliation (open)

ruff format: predicted 3 files, observed 16. Tracked Python files = 3 (commit manifest). Reconciliation probe `uv run ruff check . --show-files` is included in the hygiene-commit gate; its output will be appended here. Not a gate failure — all checks passed on the discovered set.

## Verification note (read fidelity)

A drift finding — "flattened cross-reference links" in README.md and docs/architecture.md — was a false positive. The web extractor used for HEAD reads rendered Markdown and stripped link syntax, and that rendered output was mistaken for file bytes. Byte-level verification via the GitHub contents API (base64 decoded in the sandbox; decoded sizes 2593 and 2023 match the API size fields) confirms all links were intact at HEAD, so no link-restoration edit was required and docs/architecture.md is unchanged. HEAD reads that inform edits are now verified at byte level before an edit is sanctioned.

## Pending at authoring

Hygiene and evidence commit CI runs (observed at closure); About/topics/private-vulnerability-reporting application confirmation.
