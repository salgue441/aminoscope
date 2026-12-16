import type { Rgb } from "@/lib/color";
import { toRgb } from "@/lib/color";
import { buildSegments, project, type Projected, type View } from "@/lib/geometry";
import type { Vec3 } from "@/lib/types";

export const INK = "rgb(21 23 42)";
const HALO = "rgb(255 255 255 / 0.55)";

export interface Scene {
  coords: Vec3[];
  /** One stain colour per residue. */
  colors: Rgb[];
  view: View;
  /** Residue under the pointer, drawn in ink. */
  hover: number | null;
}

/**
 * Draws the C-alpha trace as a smooth tube and returns each residue's screen position,
 * which the caller keeps for hit testing.
 */
export function renderScene(ctx: CanvasRenderingContext2D, scene: Scene): Projected[] {
  const { coords, colors, view, hover } = scene;
  ctx.clearRect(0, 0, view.width, view.height);
  if (coords.length === 0) return [];

  ctx.lineCap = "round";
  const segments = buildSegments(coords, view);
  const widthOf = (scale: number) => Math.max(2, 5.5 * scale * view.zoom);

  // Two passes keep the pale halo under every colour stroke, so near strands read as in front.
  for (const segment of segments) {
    ctx.beginPath();
    ctx.moveTo(segment.from.x, segment.from.y);
    ctx.lineTo(segment.to.x, segment.to.y);
    ctx.lineWidth = widthOf((segment.from.scale + segment.to.scale) / 2) + 2.5;
    ctx.strokeStyle = HALO;
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(segment.from.x, segment.from.y);
    ctx.lineTo(segment.to.x, segment.to.y);
    ctx.lineWidth = widthOf((segment.from.scale + segment.to.scale) / 2);
    ctx.strokeStyle = segment.residue === hover ? INK : toRgb(colors[segment.residue]);
    ctx.stroke();
  }
  return coords.map((point) => project(point, view));
}
