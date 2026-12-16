<div align="center">

# 🔬 aminoscope

**Protein language models trained from scratch, with evaluation you can trust.**

![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c?logo=pytorch&logoColor=white)
![Status](https://img.shields.io/badge/status-first%20model%20trained-blue)
![Data](https://img.shields.io/badge/data-UniRef50%20%C2%B7%20ProteinGym-2ea44f)

<img src="assets/chain.svg" alt="Animated protein chain coloured from N to C terminus" width="100%">

<sub>Illustration only: a stylised residue chain, coloured N → C terminus. Real 3D structures arrive with the viewer.</sub>

</div>

---

## What is this?

Aminoscope trains small ESM-style protein language models on UniRef50, then asks two honest questions:

1. **How well do they predict the effect of mutations?** Scored on [ProteinGym](https://github.com/OATML-Markslab/ProteinGym), always reported *with and without* homolog removal so leakage can't flatter the numbers.
2. **What did they actually learn?** Probes on frozen hidden states, each with a random-init and a shuffled-label control, tracked across training checkpoints.

Results are served through a CPU-only API and a 3D web viewer with a checkpoint slider.

## Highlights

- **From scratch, end to end:** tokenizer, sharded data pipeline, rotary-embedding encoder, resumable trainer, evaluation harness.
- **Leakage-controlled:** cluster-level validation split plus MMseqs2 homolog removal at 30% and 50% identity.
- **Reproducible by construction:** every run is fixed by a config, a git commit, a seed and a hashed data manifest.
- **Survives preemption:** rolling and log-spaced checkpoints with data position and RNG state, so a resumed run follows the same data order.
- **Runs anywhere:** the whole pipeline works on CPU, CUDA or Apple MPS in a debug configuration.

## Results

Measured on one laptop GPU; full detail and caveats in [docs/RESULTS.md](docs/RESULTS.md).

| Model | Params | Tokens | Val. perplexity | ProteinGym Spearman (all) | Spearman (homologs removed) |
|-------|-------:|-------:|----------------:|--------------------------:|----------------------------:|
| Random init | 7.9M | 0 | – | 0.016 | ⏳ |
| BLOSUM62 baseline | – | – | – | 0.202 | – |
| aminoscope-XS (20k steps) | 7.9M | ~0.3B | 13.40 | 0.034 | ⏳ |
| aminoscope-S | ~25M | ⏳ | ⏳ | ⏳ | ⏳ |
| aminoscope-M | ~85M | ⏳ | ⏳ | ⏳ | ⏳ |

The first model is **undertrained** (about 3% of one epoch): it beats an untrained network but loses
clearly to BLOSUM62. Homolog-removed numbers need the MMseqs2 search and a retrain, which have not run yet.

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 0 | Scaffold, tooling, CI, hardware probe | ✅ |
| 1 | Data pipeline: tokenizer, filters, split, leakage tooling, shards, dataset | ✅ full UniRef50 sharded |
| 2 | Encoder, trainer, checkpoints, exact resume | ✅ XS trained |
| 3 | ProteinGym evaluation and baselines | ✅ |
| 4 | Probes with controls | ✅ composition probes (saturated, see results) |
| 5 | Homolog-removed runs, scaling grid (S, M), structure-based probes | ⬜ |
| 6 | CPU API and 3D viewer | ⬜ |

## Quick start

```bash
git clone https://github.com/salgue441/aminoscope && cd aminoscope
make setup      # uv sync + pre-commit hooks
make test       # unit + integration tests, fails under 95% coverage
make smoke      # end-to-end CPU run on synthetic data

plm build-data --fasta data/raw/uniref50.fasta.gz --out data/shards/uniref50
plm train --data data/shards/uniref50 --out runs/xs
plm eval  --run runs/xs --zip data/raw/DMS_ProteinGym_substitutions.zip --reference data/raw/DMS_substitutions.csv
plm probe --run runs/xs --data data/shards/uniref50
plm find-homologs --data data/shards/uniref50 --reference data/raw/DMS_substitutions.csv \
    --out runs/exclusions --workdir runs/mmseqs      # then: plm train --exclude runs/exclusions/exclude_30.txt
```

Requires [uv](https://docs.astral.sh/uv/) and, for leakage removal, [MMseqs2](https://github.com/soedinglab/MMseqs2).
Datasets live under `data/` and are git-ignored; only manifests are committed.

## Layout

```
src/plm/        tokenizer, data pipeline, model, trainer, evaluation
configs/        YAML configs: data, model, train, eval
data/manifests/ committed manifests: release id, filters, counts, shard hashes
docs/           lab log, results, architecture notes
tests/          unit, property and integration tests
```

## Method

Built test-first. Pure logic in `plm` never touches the network, the cloud or a specific tracker; storage, tracking and device selection sit behind small ports.

## Data and credits

- [UniRef50](https://www.uniprot.org/help/uniref) (release 2026_04), © UniProt Consortium, CC BY 4.0.
- [ProteinGym](https://github.com/OATML-Markslab/ProteinGym) v1.3; check its licenses before reuse.

Predictions are research outputs about mutation effects, **not clinical advice**.
