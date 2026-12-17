# Lab log

## 2026-12-15 — Phase 0: scaffold and tooling

**Hardware.** Fedora, 16 CPUs, 62 GB RAM, 1.2 TB free disk, RTX 3060 Laptop (6 GB), CUDA available.
`python -m plm.utils.hardware` -> `device=cuda (NVIDIA GeForce RTX 3060 Laptop GPU) cpus=16 ram=62.5GB matmul=5866 GFLOP/s`

**Tools.** Python 3.12.12, uv 0.13.9, torch 2.15.0+cu132, Go 1.27.4, MMseqs2 release 20.ae60e (conda env `aminoscope`).

**Data sources (pinned).** UniRef50 release 2026_04 (41,243,524 clusters, ~9.2 GB gz).
ProteinGym v1.3 substitutions (~43 MB) plus reference table. Both downloaded on the owner's instruction.

**Decisions.** Repo `aminoscope`, package `plm`. Commits carry a GitHub noreply address.
Method: test-driven development, clean code, SOLID where classes are used.

## 2026-12-15 — Datasets pulled and verified

- UniRef50 release 2026_04: `data/raw/uniref50.fasta.gz`, 9,182,717,121 bytes, `gzip -t` OK,
  MD5 `0dd988dc772143255691f30c0fb9e396` matches UniProt's RELEASE.metalink.
- ProteinGym v1.3 substitutions: `data/raw/DMS_ProteinGym_substitutions.zip`, `unzip -t` OK,
  SHA-256 `3a83766254ac9ac9984ec25cb73c6e010ea4418f5e35f143933e6b6e6473b921`.
  Reference table: `data/raw/DMS_substitutions.csv`.
- Both files are git-ignored; the pinned release ids and hashes live here and in the manifest.

## 2026-12-15/16 — Pipeline built, first model trained

- Built test-first (180 tests, 99.4% branch coverage, 95% gate in pytest and CI).
- An independent review found real defects, all fixed with failing tests first: milestone
  checkpoints were never written; resume accepted a changed schedule; `singles_only` dropped
  whole assays; MMseqs defaults would have truncated homolog hits; streaming/memory hazards.
- Full UniRef50 sharded in 29 min: 39,486,845 train / 198,359 val clusters, 10.31B residues.
  Note: the UniRef50 file is ordered longest-first, so `--limit` gives a biased slice.
- XS (7.9M params) trained 20k steps in 2h04m: val perplexity 13.40 (unigram baseline 18.04).
- ProteinGym mean Spearman: model 0.034, random-init 0.016, BLOSUM62 0.202. Undertrained.
- Known gaps: no homolog-removed run yet; `build-data` is not resumable and keeps all ids in
  memory; composition probes are saturated by random-init features.

## 2026-12-16 — Homolog search, API and 3D viewer

- MMseqs2 (-s 6, max-seqs 1,000,000, one run at 30% serving both thresholds): 35 min.
  375,925 training sequences (0.95%) >=30% identical to a ProteinGym target; 67,356 (0.17%) >=50%.
- Long XS run (60k steps, `configs/train/xs-long.yaml`) started; the homolog-removed retrain waits for it.
- Added the CPU-only API (`plm serve`), the dependency-free 3D viewer with a checkpoint slider, and a static
  export (`plm export-viewer`, `make demo`) baked from the first XS run into `docs/demo`.
- Viewer caveat recorded in the UI: an untrained network also yields a colour pattern; the profile is a
  diagnostic, and it has not been validated against ProteinGym per-position data.

## 2026-12-16: gateway, web app, Python reduced to the model service

- Moved the public API to Go (`gateway/`): structures, results, caching, rate limiting, CORS, request
  ids, OpenAPI. Python keeps `/internal/{health,checkpoints,profile}` and nothing else.
- Replaced the vanilla-JS viewer with a Next.js app (`web/`) built in five component levels on shadcn/ui.
  The same app also builds as a static site from `demo-data.json`, baked by `gateway export`.
- Python 204 tests at 99.5%; Go 97 tests at 96.9% with `-race`; web 90 tests at 98.8% of lines.
- Training is unaffected: the 60k-step run continues; the homolog-removed retrain starts after it.


## 2026-12-16: 60k-step runs and homolog removal finished

- Leaky 60k run: 7h17m, validation perplexity 12.86, ProteinGym mean Spearman 0.046.
- Homolog-removed 60k run (30% list, 375,925 ids): 6h58m, perplexity 12.77, Spearman 0.054.
- BLOSUM62 stays far ahead at 0.202. Removal did not lower the score; single seed, so no leakage
  effect is measurable at this scale. Probes on the new checkpoints were not rerun.
