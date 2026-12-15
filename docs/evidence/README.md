# Evidence Ledger

Every closed stage indexes its artifacts here: the behaviour commit SHA, the observed CI run number, the transcript or screenshot paths, and the gate outcome. Run numbers and counts are observed, never predicted; hashes accompany release artifacts. Transcripts are committed artifacts, not summaries.

Convention: the ledger indexes a stage's behaviour commits and their observed CI runs. The evidence-recording commit's own run is observed at closure and reported in the stage-closure note; it is not a behaviour commit.

| Stage | Commits | CI runs (observed) | Artifacts | Outcome |
| --- | --- | --- | --- | --- |
| 0 | 81287d3 (scaffold); 17031a7 (CI Node 24 bump) | [#1 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49257332006); [#2 success](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/49474706532) | [stage-00-gates.md](stage-00-gates.md) | Gates met (Windows + CI #1/#2); closure recorded after hygiene/evidence runs observed |
