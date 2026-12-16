import { describe, expect, it } from "vitest";

import {
  buildSegments,
  catmullRom,
  nearestResidue,
  project,
  rotate,
  type View,
} from "@/lib/geometry";
import type { Vec3 } from "@/lib/types";

const VIEW: View = { yaw: 0, pitch: 0, zoom: 1, width: 400, height: 400 };
const line: Vec3[] = [
  [-0.5, 0, 0],
  [0, 0.2, 0.1],
  [0.5, 0, -0.1],
];

describe("catmullRom", () => {
  it("passes through every control point", () => {
    const out = catmullRom(line, 4);
    expect(out).toHaveLength((line.length - 1) * 4 + 1);
    line.forEach((p, i) => {
      const hit = out.find((s) => s.residue === i)!;
      expect(hit.point).toEqual(p);
    });
  });

  it("keeps fractional residue positions in order", () => {
    const residues = catmullRom(line, 5).map((s) => s.residue);
    expect(residues).toEqual([...residues].sort((a, b) => a - b));
  });

  it("handles one and two points", () => {
    expect(catmullRom([[1, 2, 3]], 4)).toEqual([{ residue: 0, point: [1, 2, 3] }]);
    expect(catmullRom([[0, 0, 0], [1, 1, 1]], 2)).toHaveLength(3);
    expect(catmullRom([], 4)).toEqual([]);
  });
});

describe("rotate", () => {
  it("is the identity at zero angles and preserves length", () => {
    expect(rotate([1, 2, 3], 0, 0)).toEqual([1, 2, 3]);
    const r = rotate([1, 2, 3], 0.7, -0.4);
    expect(Math.hypot(...r)).toBeCloseTo(Math.hypot(1, 2, 3), 10);
  });
});

describe("project", () => {
  it("maps the origin to the canvas centre", () => {
    const p = project([0, 0, 0], VIEW);
    expect([p.x, p.y]).toEqual([200, 200]);
  });

  it("zooming moves points away from the centre", () => {
    const near = project([0.5, 0, 0], VIEW);
    const zoomed = project([0.5, 0, 0], { ...VIEW, zoom: 2 });
    expect(zoomed.x - 200).toBeGreaterThan(near.x - 200);
  });

  it("makes nearer points larger", () => {
    const far = project([0, 0, -0.8], VIEW);
    const near = project([0, 0, 0.8], VIEW);
    expect(near.scale).toBeGreaterThan(far.scale);
    expect(near.depth).toBeGreaterThan(far.depth);
  });
});

describe("buildSegments", () => {
  it("returns one segment per spline gap, ordered far to near", () => {
    const segments = buildSegments(line, VIEW, 3);
    expect(segments).toHaveLength((line.length - 1) * 3);
    const depths = segments.map((s) => s.from.depth + s.to.depth);
    expect(depths).toEqual([...depths].sort((a, b) => a - b));
  });

  it("labels each segment with the residue it belongs to", () => {
    const segments = buildSegments(line, VIEW, 3);
    expect(Math.min(...segments.map((s) => s.residue))).toBe(0);
    expect(Math.max(...segments.map((s) => s.residue))).toBe(line.length - 1);
  });
});

describe("nearestResidue", () => {
  const projected = [
    { x: 10, y: 10, depth: 0, scale: 1 },
    { x: 100, y: 100, depth: 0, scale: 1 },
  ];

  it("finds the closest residue within the radius", () => {
    expect(nearestResidue(projected, 98, 103, 14)).toBe(1);
  });

  it("returns null when nothing is close enough or there are no residues", () => {
    expect(nearestResidue(projected, 50, 50, 14)).toBeNull();
    expect(nearestResidue([], 0, 0, 14)).toBeNull();
  });
});
