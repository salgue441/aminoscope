import { describe, expect, it } from "vitest";

import { formatPerplexity, formatStep, formatTokens, residueLabel } from "@/lib/format";

describe("format", () => {
  it("groups step digits", () => {
    expect(formatStep(20000)).toBe("20,000");
    expect(formatStep(1)).toBe("1");
  });

  it("rounds perplexity to two decimals and shows a dash when unknown", () => {
    expect(formatPerplexity(13.4042)).toBe("13.40");
    expect(formatPerplexity(null)).toBe("–");
  });

  it("abbreviates token counts", () => {
    expect(formatTokens(300_000_000)).toBe("0.3B");
    expect(formatTokens(1_500_000_000)).toBe("1.5B");
    expect(formatTokens(250_000)).toBe("0.25M");
    expect(formatTokens(0)).toBe("0");
    expect(formatTokens(null)).toBe("–");
  });

  it("labels a residue by letter and 1-based number", () => {
    expect(residueLabel("MKV", 1)).toBe("K2");
    expect(residueLabel("MKV", 9)).toBe("");
  });
});

import { formatParams, formatSpearman } from "@/lib/format";

describe("model figures", () => {
  it("abbreviates parameter counts", () => {
    expect(formatParams(7_895_552)).toBe("7.9M");
    expect(formatParams(650_000_000)).toBe("650M");
    expect(formatParams(null)).toBe("–");
  });

  it("shows correlations to three decimals", () => {
    expect(formatSpearman(0.0341)).toBe("0.034");
    expect(formatSpearman(null)).toBe("–");
  });
});

import { formatCount } from "@/lib/format";

describe("formatCount", () => {
  it("abbreviates large counts to one decimal and groups small ones", () => {
    expect(formatCount(10_312_641_476)).toBe("10.3B");
    expect(formatCount(41_243_524)).toBe("41.2M");
    expect(formatCount(375_925)).toBe("375,925");
  });
});
