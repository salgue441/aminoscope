import type { Vec3 } from "@/lib/types";

export interface View {
  yaw: number;
  pitch: number;
  zoom: number;
  width: number;
  height: number;
}

export interface Projected {
  x: number;
  y: number;
  /** Positive is toward the viewer. */
  depth: number;
  /** Perspective scale: above 1 is closer than the origin. */
  scale: number;
}

export interface Segment {
  from: Projected;
  to: Projected;
  residue: number;
}

export interface SplineSample {
  residue: number;
  point: Vec3;
}

/** Catmull-Rom spline through the C-alpha positions: a smooth tube instead of a zig-zag. */
export function catmullRom(points: Vec3[], subdivisions: number): SplineSample[] {
  if (points.length === 0) return [];
  const out: SplineSample[] = [];
  const last = points.length - 1;
  for (let i = 0; i < last; i++) {
    const p0 = points[Math.max(i - 1, 0)];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[Math.min(i + 2, last)];
    for (let s = 0; s < subdivisions; s++) {
      const t = s / subdivisions;
      const t2 = t * t;
      const t3 = t2 * t;
      const point = [0, 1, 2].map(
        (k) =>
          0.5 *
          (2 * p1[k] +
            (-p0[k] + p2[k]) * t +
            (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
            (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3),
      ) as Vec3;
      out.push({ residue: i + t, point });
    }
  }
  out.push({ residue: last, point: points[last] });
  return out;
}

export function rotate([x, y, z]: Vec3, yaw: number, pitch: number): Vec3 {
  const cy = Math.cos(yaw);
  const sy = Math.sin(yaw);
  const cp = Math.cos(pitch);
  const sp = Math.sin(pitch);
  const x1 = x * cy + z * sy;
  const z1 = -x * sy + z * cy;
  return [x1, y * cp - z1 * sp, y * sp + z1 * cp];
}

export function project(point: Vec3, view: View): Projected {
  const [x, y, z] = rotate(point, view.yaw, view.pitch);
  const unit = Math.min(view.width, view.height) * 0.46 * view.zoom;
  const scale = 1 / (1 - z * 0.35);
  return { x: view.width / 2 + x * unit * scale, y: view.height / 2 + y * unit * scale, depth: z, scale };
}

/** Spline segments projected to the screen and sorted far to near (painter's algorithm). */
export function buildSegments(points: Vec3[], view: View, subdivisions = 5): Segment[] {
  const samples = catmullRom(points, subdivisions).map((s) => ({ ...s, screen: project(s.point, view) }));
  const lastResidue = points.length - 1;
  const segments: Segment[] = [];
  for (let i = 0; i < samples.length - 1; i++) {
    const a = samples[i];
    const b = samples[i + 1];
    segments.push({
      from: a.screen,
      to: b.screen,
      residue: Math.min(Math.round((a.residue + b.residue) / 2), lastResidue),
    });
  }
  return segments.sort((a, b) => a.from.depth + a.to.depth - (b.from.depth + b.to.depth));
}

/** Index of the residue nearest to (x, y) within `radius` pixels, or null. */
export function nearestResidue(projected: Projected[], x: number, y: number, radius: number): number | null {
  let best: number | null = null;
  let bestDistance = radius;
  projected.forEach((p, i) => {
    const d = Math.hypot(p.x - x, p.y - y);
    if (d < bestDistance) {
      bestDistance = d;
      best = i;
    }
  });
  return best;
}
