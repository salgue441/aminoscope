<div align="center">

# 🔬 aminoscope

**Protein language models trained from scratch, with evaluation you can trust.**

![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c?logo=pytorch&logoColor=white)
![Status](https://img.shields.io/badge/status-foundation%20in%20progress-orange)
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

> Training has not started yet. This section fills in as runs complete; nothing here is estimated or invented.

| Model | Params | Tokens | Val. loss | ProteinGym Spearman (all) | Spearman (homologs removed) |
|-------|-------:|-------:|----------:|--------------------------:|----------------------------:|
| Random init | – | – | ⏳ | ⏳ | ⏳ |
| BLOSUM62 baseline | – | – | – | ⏳ | ⏳ |
| aminoscope-XS | ~8M | ⏳ | ⏳ | ⏳ | ⏳ |
| aminoscope-S | ~25M | ⏳ | ⏳ | ⏳ | ⏳ |
| aminoscope-M | ~85M | ⏳ | ⏳ | ⏳ | ⏳ |

Planned figures: scaling curves, probe emergence across checkpoints, and per-residue mutation heatmaps drawn on the 3D chain.

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 0 | Scaffold, tooling, CI, hardware probe | ✅ done locally, CI pending first push |
| 1 | Data pipeline: tokenizer, filters, split, leakage removal, shards, dataset | 🔨 next |
| 2 | Encoder, trainer, checkpoints, resume | ⬜ |
| 3 | ProteinGym evaluation and baselines | ⬜ |
| 4+ | Scaling grid, probes, API, 3D viewer, write-up | ⬜ |

## Quick start

```bash
git clone https://github.com/salgue441/aminoscope && cd aminoscope
make setup      # uv sync + pre-commit hooks
make test       # unit tests
make smoke      # report device and memory
```

Requires [uv](https://docs.astral.sh/uv/) and, for leakage removal, [MMseqs2](https://github.com/soedinglab/MMseqs2).

## Layout

```
src/plm/        tokenizer, data pipeline, model, trainer, evaluation
configs/        YAML configs: data, model, train, eval
data/manifests/ committed manifests: release id, filters, counts, shard hashes
docs/           lab log (LOG.md) and data provenance
tests/          unit, property and integration tests
```

## Method

Built test-first. Pure logic in `plm` never touches the network, the cloud or a specific tracker; storage, tracking and device selection sit behind small ports.

## Data and credits

- [UniRef50](https://www.uniprot.org/help/uniref) (release 2026_04), © UniProt Consortium, CC BY 4.0.
- [ProteinGym](https://github.com/OATML-Markslab/ProteinGym) v1.3; check its licenses before reuse.

Predictions are research outputs about mutation effects, **not clinical advice**.
