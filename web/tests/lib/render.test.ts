import { describe, expect, it, vi } from "vitest";

import { chainColor, constraintColor } from "@/lib/color";
import type { View } from "@/lib/geometry";
import { INK, renderScene } from "@/lib/render";
import type { Vec3 } from "@/lib/types";

function fakeContext() {
  const styles: string[] = [];
  const ctx = {
    clearRect: vi.fn(),
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    stroke: vi.fn(() => styles.push(String(ctx.strokeStyle))),
    lineCap: "",
    lineWidth: 0,
    strokeStyle: "" as string,
  };
  return { ctx: ctx as unknown as CanvasRenderingContext2D, raw: ctx, styles };
}

const VIEW: View = { yaw: 0.3, pitch: -0.2, zoom: 1, width: 300, height: 200 };
const coords: Vec3[] = [
  [-0.6, 0, 0],
  [0, 0.3, 0.2],
  [0.6, 0, -0.2],
];
const colors = coords.map((_, i) => constraintColor(i / 2));

describe("renderScene", () => {
  it("clears the canvas and strokes a halo plus a colour pass per segment", () => {
    const { ctx, raw } = fakeContext();
    renderScene(ctx, { coords, colors, view: VIEW, hover: null });
    expect(raw.clearRect).toHaveBeenCalledWith(0, 0, 300, 200);
    const segments = (coords.length - 1) * 5;
    expect(raw.stroke).toHaveBeenCalledTimes(segments * 2);
    expect(raw.lineCap).toBe("round");
  });

  it("returns one screen position per residue for hit testing", () => {
    const { ctx } = fakeContext();
    const projected = renderScene(ctx, { coords, colors, view: VIEW, hover: null });
    expect(projected).toHaveLength(coords.length);
    expect(projected[1].x).toBeGreaterThan(0);
  });

  it("draws the hovered residue in ink", () => {
    const { ctx, styles } = fakeContext();
    renderScene(ctx, { coords, colors, view: VIEW, hover: 1 });
    expect(styles.some((s) => s === INK)).toBe(true);
    const plain = fakeContext();
    renderScene(plain.ctx, { coords, colors, view: VIEW, hover: null });
    expect(plain.styles.some((s) => s === INK)).toBe(false);
  });

  it("draws nothing for an empty protein", () => {
    const { ctx, raw } = fakeContext();
    expect(renderScene(ctx, { coords: [], colors: [], view: VIEW, hover: null })).toEqual([]);
    expect(raw.stroke).not.toHaveBeenCalled();
  });

  it("colours segments from the per-residue colours", () => {
    const { ctx, styles } = fakeContext();
    renderScene(ctx, { coords, colors: coords.map(() => chainColor(0)), view: VIEW, hover: null });
    expect(styles.some((s) => s.startsWith("rgb(47 128 160"))).toBe(true);
  });
});
