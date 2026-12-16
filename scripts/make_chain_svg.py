"""Generate the animated residue-chain illustration used in the README."""

import colorsys
import math
from pathlib import Path

N = 48
W, H = 900, 260


def residue_position(i: int) -> tuple[float, float]:
    t = i / (N - 1)
    x = 40 + t * (W - 80)
    y = H / 2 + 55 * math.sin(t * 5.5 * math.pi) * (0.55 + 0.45 * math.sin(t * math.pi))
    return x, y


def colour(i: int) -> str:
    hue = 0.62 - 0.62 * i / (N - 1)  # blue (N-terminus) to red (C-terminus)
    r, g, b = colorsys.hsv_to_rgb(hue, 0.72, 0.95)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def build() -> str:
    pts = [residue_position(i) for i in range(N)]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="Animated illustration of a protein chain coloured from N to C terminus">',
        '<defs><filter id="glow"><feGaussianBlur stdDeviation="3"/></filter></defs>',
        f'<rect width="{W}" height="{H}" rx="16" fill="#0d1117"/>',
        f'<path d="{path}" fill="none" stroke="#30363d" stroke-width="3" stroke-linecap="round"/>',
    ]
    for i, (x, y) in enumerate(pts):
        delay = -3.2 * i / N
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{colour(i)}">'
            f'<animate attributeName="r" values="6;10;6" dur="3.2s" begin="{delay:.2f}s" '
            f'repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.65;1;0.65" dur="3.2s" '
            f'begin="{delay:.2f}s" repeatCount="indefinite"/></circle>'
        )
    parts.append(
        f'<text x="40" y="{H - 14}" fill="#8b949e" font-family="monospace" font-size="12">'
        "N-terminus</text>"
        f'<text x="{W - 40}" y="{H - 14}" fill="#8b949e" font-family="monospace" '
        'font-size="12" text-anchor="end">C-terminus</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


if __name__ == "__main__":
    Path("assets/chain.svg").write_text(build(), encoding="utf-8")
