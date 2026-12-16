/** Histology palette: the viewer stains residues the way a pathologist stains a slide. */

export type Rgb = [number, number, number];

/** Flexible (eosin) → constrained (hematoxylin). */
const CONSTRAINT_STOPS: [Rgb, Rgb, Rgb] = [
  [238, 160, 184],
  [162, 78, 150],
  [38, 24, 104],
];

/** N-terminus (methylene blue) → C-terminus (amber). */
const CHAIN_STOPS: [Rgb, Rgb] = [
  [47, 128, 160],
  [217, 130, 43],
];

const clamp01 = (t: number) => Math.min(1, Math.max(0, t));
const mix = (a: Rgb, b: Rgb, t: number): Rgb => [
  Math.round(a[0] + (b[0] - a[0]) * t),
  Math.round(a[1] + (b[1] - a[1]) * t),
  Math.round(a[2] + (b[2] - a[2]) * t),
];

export function constraintColor(t: number): Rgb {
  const x = clamp01(t);
  const [low, mid, high] = CONSTRAINT_STOPS;
  return x < 0.5 ? mix(low, mid, x * 2) : mix(mid, high, (x - 0.5) * 2);
}

export function chainColor(t: number): Rgb {
  return mix(CHAIN_STOPS[0], CHAIN_STOPS[1], clamp01(t));
}

export function toRgb([r, g, b]: Rgb, alpha?: number): string {
  return alpha === undefined ? `rgb(${r} ${g} ${b})` : `rgb(${r} ${g} ${b} / ${alpha})`;
}

/** CSS gradient of the constraint ramp, for legends. */
export const RAMP_CSS = `linear-gradient(90deg, ${CONSTRAINT_STOPS.map((c) => toRgb(c)).join(", ")})`;
