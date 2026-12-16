export function formatStep(step: number): string {
  return step.toLocaleString("en-US");
}

export function formatPerplexity(value: number | null): string {
  return value === null ? "–" : value.toFixed(2);
}

export function formatTokens(tokens: number | null): string {
  if (tokens === null) return "–";
  if (tokens === 0) return "0";
  const trim = (n: number) => String(Number(n.toFixed(2)));
  return tokens >= 1e8 ? `${trim(tokens / 1e9)}B` : `${trim(tokens / 1e6)}M`;
}

/** "K2" for the second residue of a sequence starting MK…; empty when out of range. */
export function residueLabel(sequence: string, index: number): string {
  const letter = sequence[index];
  return letter ? `${letter}${index + 1}` : "";
}

export function formatParams(params: number | null): string {
  if (params === null) return "–";
  return `${Number((params / 1e6).toFixed(params >= 1e8 ? 0 : 1))}M`;
}

export function formatSpearman(value: number | null): string {
  return value === null ? "–" : value.toFixed(3);
}

/** Dataset sizes: 41.2M, 10.3B, or the plain grouped number when small. */
export function formatCount(n: number): string {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  return n.toLocaleString("en-US");
}
