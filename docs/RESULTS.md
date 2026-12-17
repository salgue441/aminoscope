# Results

All numbers below were produced by the commands shown, on one RTX 3060 Laptop (6 GB), seed 0.
Nothing is estimated except where marked.

## Data

UniRef50 release 2026_04: 41,243,524 clusters seen, 1,558,320 dropped by filters
(length 30-1022, <=5% ambiguous), **39,486,845 train / 198,359 validation** clusters,
10.31 B training residues. Build: `plm build-data` (29 min).

## aminoscope-XS (7.9 M parameters, context 512)

`plm train --train-config configs/train/xs.yaml`: 20,000 steps x 64 sequences, 2 h 04 min.
About 0.3 B tokens (estimated from the 261-residue mean length); that is ~3% of one epoch.

| Step | Validation loss | Perplexity |
|-----:|----------------:|-----------:|
| 1,000 | 2.650 | 14.15 |
| 5,000 | 2.623 | 13.77 |
| 9,000 | 2.611 | 13.62 |
| 13,000 | 2.603 | 13.51 |
| 17,000 | 2.598 | 13.44 |
| 20,000 | 2.595 | 13.40 |

Validation is a fixed 1,000-sequence subsample of the held-out clusters.

## ProteinGym v1.3 (217 substitution assays, single mutants, zero-shot)

`plm eval`: masked-marginal scoring, mean per-assay Spearman.

| Model | Assays | Mean Spearman |
|-------|-------:|--------------:|
| aminoscope-XS (20k steps) | 217 | 0.034 |
| aminoscope-XS (60k steps) | 217 | 0.046 |
| aminoscope-XS (60k steps, homologs removed at 30%) | 217 | 0.054 |
| random-init (same architecture) | 217 | 0.016 |
| BLOSUM62 | 217 | 0.202 |

**Reading this honestly.** The model is better than an untrained network but far worse than
the BLOSUM62 baseline. At ~0.3 B tokens it has learned little beyond residue frequencies
(perplexity 13.4 against 18.04 for an amino-acid-frequency model, measured on 50k validation sequences), which is not enough
context to rank mutations. These are undertrained models, not finished ones; moving to the S/M presets is the next experiment.

## Longer runs and homolog removal

`configs/train/xs-long.yaml`: 60,000 steps x 64 sequences, about 1.0 B tokens (about 10% of one
epoch). The leaky run took 7 h 17 min (validation perplexity 12.86); the homolog-removed run
(`--exclude runs/exclusions/exclude_30.txt`, 375,925 sequences removed) took 6 h 58 min
(12.77). `plm find-homologs` used MMseqs2 at 30% identity, which also covers the 50% list.

Tripling the steps raised mean Spearman from 0.034 to 0.046, still far below BLOSUM62 (0.202).
The homolog-removed model scored 0.054, slightly **above** the unfiltered one. I expected the
opposite if leakage were inflating scores. With a single seed and a 0.008 gap, this shows no
measurable leakage effect at this scale; it does not show that removal helps. A model that
barely beats a random network has little to leak, so the control becomes informative only
once a larger model scores well. Multiple seeds would be needed to say more.

## Probes (frozen features, mean-pooled, ridge, held-out R^2, 1,500 validation sequences)

`plm probe --target hydrophobic_fraction | net_charge`.

| Target | Random-init | Model, step 1 | Model, step 20,000 | Shuffled labels |
|--------|------------:|--------------:|-------------------:|----------------:|
| Hydrophobic fraction | 0.914 | 0.914 | 0.992 | -0.59 |
| Net charge | 0.941 | 0.941 | 0.943 | -0.53 |

The hydrophobic-fraction probe improves from 0.914 to 0.992 over training and the shuffled
control stays below zero. But both targets are *composition* statistics that mean-pooled
embeddings of even a random network already encode (R^2 > 0.9), so these probes are
saturated and say little about what the model learned. Informative probes need targets that
depend on context (secondary structure, contacts), which requires structure data not yet
in this repo.
