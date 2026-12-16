import { createHttpSource, createLazySource, loadStaticSource } from "@/lib/data-source";
import type { ViewerDataSource } from "@/lib/types";

/**
 * `gateway` (default): browser → Next rewrite → Go gateway.
 * `static`: everything baked into /demo-data.json and /results.json, no backend at all.
 */
export function chooseSource(mode: string | undefined): ViewerDataSource {
  if (mode === "static") {
    return createLazySource(() => loadStaticSource("/demo-data.json", "/results.json"));
  }
  return createHttpSource("/api/gateway");
}

export const DEFAULT_SOURCE = chooseSource(process.env.NEXT_PUBLIC_DATA_MODE);
