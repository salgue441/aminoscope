"""Bake the viewer into a static site: a few proteins x every checkpoint, no server needed."""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from pathlib import Path

from plm.viewer.profile import ProfileService
from plm.viewer.structure import Structure, parse_ca_trace

_PACKAGE = Path(__file__).parent
STATIC_DIR = _PACKAGE / "static"
EXAMPLES_DIR = _PACKAGE / "examples"


def load_examples(directory: Path = EXAMPLES_DIR) -> dict[str, Structure]:
    return {p.stem: parse_ca_trace(p.read_text()) for p in sorted(Path(directory).glob("*.pdb"))}


def build_site_data(service: ProfileService, structures: Mapping[str, Structure]) -> dict:
    """Everything the viewer needs: checkpoints plus, per protein, a profile per checkpoint."""
    checkpoints = service.checkpoints()
    proteins = []
    for name, structure in structures.items():
        if len(structure.sequence) > service.max_residues:
            continue
        unit = structure.normalized()
        profiles = {
            str(c["step"]): [
                round(v, 3) for v in service.profile(structure.sequence, c["step"])["normalized"]
            ]
            for c in checkpoints
        }
        proteins.append(
            {
                "name": name,
                "sequence": structure.sequence,
                "coords": [[round(float(x), 3) for x in row] for row in unit.coords],
                "profiles": profiles,
            }
        )
    return {"checkpoints": checkpoints, "proteins": proteins}


def export_site(
    service: ProfileService, structures: Mapping[str, Structure], out_dir: Path
) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for asset in STATIC_DIR.iterdir():
        shutil.copy(asset, out_dir / asset.name)
    data = build_site_data(service, structures)
    (out_dir / "data.json").write_text(json.dumps(data, separators=(",", ":")))
