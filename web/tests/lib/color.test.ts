import { describe, expect, it } from "vitest";

import { chainColor, constraintColor, RAMP_CSS, toRgb } from "@/lib/color";

const luminance = ([r, g, b]: [number, number, number]) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

describe("constraintColor", () => {
  it("runs from pale eosin to deep hematoxylin", () => {
    const flexible = constraintColor(0);
    const constrained = constraintColor(1);
    expect(flexible[0]).toBeGreaterThan(200); // pink
    expect(constrained[2]).toBeGreaterThan(constrained[0]); // indigo
    expect(luminance(constrained)).toBeLessThan(luminance(flexible) / 2);
  });

  it("clamps out-of-range input", () => {
    expect(constraintColor(-3)).toEqual(constraintColor(0));
    expect(constraintColor(7)).toEqual(constraintColor(1));
  });

  it("gets monotonically darker as constraint rises", () => {
    let previous = Infinity;
    for (let t = 0; t <= 1.0001; t += 0.05) {
      const l = luminance(constraintColor(t));
      expect(l).toBeLessThanOrEqual(previous + 1e-9);
      previous = l;
    }
  });

  it("hits the middle stop exactly at 0.5", () => {
    const mid = constraintColor(0.5);
    expect(mid.every((v) => Number.isInteger(v))).toBe(true);
  });
});

describe("chainColor", () => {
  it("has distinct ends", () => {
    expect(chainColor(0)).not.toEqual(chainColor(1));
    expect(chainColor(-1)).toEqual(chainColor(0));
  });
});

describe("toRgb", () => {
  it("formats opaque and translucent colours", () => {
    expect(toRgb([10, 20, 30])).toBe("rgb(10 20 30)");
    expect(toRgb([10, 20, 30], 0.5)).toBe("rgb(10 20 30 / 0.5)");
  });
});

describe("RAMP_CSS", () => {
  it("is a left-to-right gradient through three stops", () => {
    expect(RAMP_CSS.startsWith("linear-gradient(90deg")).toBe(true);
    expect(RAMP_CSS.match(/rgb\(/g)).toHaveLength(3);
  });
});
