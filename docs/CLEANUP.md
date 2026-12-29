# Cleanup manifest

The release starts from phase4-indian-ml at cb1715a. The separate pre-release directory contains snapshot/ with the full working copy, Git metadata, virtual environment, configuration, datasets, models and SQLite files. SHA256SUMS covers 18,886 files and 1,666,285,642 bytes verified at backup. clinic-consistent.db is an additional SQLite backup. Access to this entire directory must be restricted.

## Archived outside the checkout

archive/transfers.jsonl records each original path, SHA-256 and byte count. All 290 entries (9,022,402 bytes) were checked against the archived copies. Preserve both the manifest and the originals. Restore to a fresh directory to avoid overwriting new data.

| Original paths | Reason |
|---|---|
| TASK.md, private/backup-before-bdhs, private/phase3-backup, private/publication-check | Earlier implementation brief, previous snapshots and publication checks |
| private/tmp, private/release, root and phase4 bytecode caches, private and private/phase4 log and error files | Disposable experiments, earlier test runs and generated caches |
| private/{audit-public,check,finish,integrate,p3docs,p3eval,p3patch,public-docs,quality}.py | One-time maintenance tools outside runtime imports |
| references/child-undernutrition duplicate reviewer document, analysis R script and six Figure 1–3 JPG/TIF copies | Byte-identical counterparts retained in the local reference collection |

The first fictional seed was preserved separately in archive/first-fictional-seed before improving scenario coverage. Final QA included the staged checkout, browser captures, logs and disposable test stores. All 155 scratch files moved to archive/final-qa with a verified final-qa.json inventory. The previous README and dashboard screenshot remain in the snapshot and Git history.

## Retained

- Root application modules, schema, Windows scripts, environment template, dependency manifests, tests, browser checks and licensing files remain at stable paths. Research instructions moved from the README to docs/RESEARCH.md.
- templates/ and static/ supply the browser client. docs/ holds operator and research guides and synthetic screenshots.
- reference/ contains required WHO tables and attribution. models/ retains published aggregate evaluation outputs, the legacy example and local optional inference bundle. phase4/ and top-level research reports preserve reproducibility. The older NHANES scripts are referenced by the legacy study.
- Local-only private/ contains the original clinic, the separate demo, datasets, Phase 4 outputs, validation sources and browser tooling. references/ retains upstream materials and permissions. wheels/ and .venv/ support offline installation and current execution. No patient database, trained pipeline, source dataset, license or Git branch was removed.
