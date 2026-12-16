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
