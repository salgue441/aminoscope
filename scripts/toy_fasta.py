"""Write a small synthetic FASTA file for the end-to-end smoke test."""

import random
import sys
from pathlib import Path

AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"


def main(path: str, n: int = 400, seed: int = 0) -> None:
    rng = random.Random(seed)
    lines = []
    for i in range(n):
        seq = "".join(rng.choice(AMINO_ACIDS) for _ in range(rng.randint(40, 120)))
        lines.append(f">UniRef50_TOY{i} toy protein\n{seq}\n")
    Path(path).write_text("".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
