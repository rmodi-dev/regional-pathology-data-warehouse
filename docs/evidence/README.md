# Evidence Ledger

Every closed stage indexes its artifacts here: the behaviour commit SHA, the observed CI run number, the transcript or screenshot paths, and the gate outcome. Run numbers and counts are observed, never predicted; hashes accompany release artifacts. Transcripts are committed artifacts, not summaries.

Convention: the ledger indexes a stage's behaviour commits and their observed CI runs. The evidence-recording commit's own run is observed at closure and reported in the stage-closure note; it is not a behaviour commit.

| Stage | Commits | CI runs (observed) | Artifacts | Outcome |
| --- | --- | --- | --- | --- |
| 0 | 81287d3 (scaffold); 17031a7 (CI Node 24 bump); 884cdaf (hygiene); 792e0cac (evidence) | [#1 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49257332006); [#2 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49474706532); [#3 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49492483450); [#4 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49493164844) | [stage-00-gates.md](stage-00-gates.md) | Closed — Windows + CI #1–#4 green; About/topics/private-vulnerability-reporting applied |
| 1 | 1af1deab (1A); 59fcda11 (lean 1B); rework (run #7); 35b91294 (1C); 6b6cbe70 (1C fix) | [#6 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49510026179); [#7 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50051752629); [#14 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50109491197); [#15 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50119616070) | [stage-01-bringup.md](stage-01-bringup.md) | Closed — Hyper-V bring-up + platform gate observed; Terraform validate green; plan/apply deferred (no credits) |
