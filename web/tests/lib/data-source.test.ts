import { describe, expect, it, vi } from "vitest";

import {
  ApiError,
  createHttpSource,
  createLazySource,
  createStaticSource,
  loadStaticSource,
  type StaticData,
} from "@/lib/data-source";
import type { Results } from "@/lib/types";

const RESULTS: Results = {
  updated: "2026-12-16",
  hardware: "GPU",
  data: { release: "r", clustersSeen: 1, train: 1, validation: 1, trainResidues: 1, homologsExcluded30: 1, homologsExcluded50: 1 },
  models: [],
  notes: ["n"],
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("createHttpSource", () => {
  it("requests the gateway endpoints and returns parsed bodies", async () => {
    const fetchMock = vi.fn(async (url: string) => {
      if (url.endsWith("/checkpoints")) return jsonResponse([{ step: 1, valLoss: null, valPerplexity: null }]);
      if (url.endsWith("/proteins")) return jsonResponse([{ name: "1PGA", title: "GB1", length: 56 }]);
      if (url.endsWith("/proteins/1PGA")) return jsonResponse({ name: "1PGA", sequence: "M", coords: [], residueNumbers: [], title: "GB1" });
      return jsonResponse({ step: 1, sensitivity: [1], normalized: [0.5] });
    });
    const source = createHttpSource("/api/gateway", fetchMock as unknown as typeof fetch);
    expect((await source.checkpoints())[0].step).toBe(1);
    expect((await source.proteins())[0].name).toBe("1PGA");
    expect((await source.protein("1PGA")).name).toBe("1PGA");
    expect(await source.profile("1PGA", 1)).toEqual([0.5]);
    expect(fetchMock).toHaveBeenCalledWith("/api/gateway/proteins/1PGA/profile?step=1", expect.anything());
  });

  it("reads the results document", async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => jsonResponse(RESULTS));
    const source = createHttpSource("/g", fetchMock as unknown as typeof fetch);
    expect((await source.results()).hardware).toBe("GPU");
    expect(fetchMock.mock.calls[0][0]).toBe("/g/results");
  });

  it("encodes protein names in the path", async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => jsonResponse({ name: "a b", sequence: "", coords: [], residueNumbers: [], title: "" }));
    await createHttpSource("/g", fetchMock as unknown as typeof fetch).protein("a b");
    expect(fetchMock.mock.calls[0][0]).toBe("/g/proteins/a%20b");
  });

  it("turns the gateway's error envelope into an ApiError", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ error: { code: "model_unavailable", message: "try again shortly" } }, 503));
    const source = createHttpSource("/g", fetchMock as unknown as typeof fetch);
    await expect(source.checkpoints()).rejects.toMatchObject({ status: 503, code: "model_unavailable", message: "try again shortly" });
  });

  it("copes with non-JSON error bodies and network failures", async () => {
    const html = vi.fn(async () => new Response("<h1>bad gateway</h1>", { status: 502 }));
    await expect(createHttpSource("/g", html as unknown as typeof fetch).checkpoints()).rejects.toBeInstanceOf(ApiError);
    const down = vi.fn(async () => {
      throw new TypeError("fetch failed");
    });
    await expect(createHttpSource("/g", down as unknown as typeof fetch).checkpoints()).rejects.toMatchObject({ code: "network" });
  });
});

const STATIC: StaticData = {
  checkpoints: [
    { step: 1, valLoss: null, valPerplexity: null },
    { step: 9, valLoss: 2.5, valPerplexity: 12.2 },
  ],
  proteins: [
    {
      name: "1PGA",
      title: "GB1",
      sequence: "MK",
      coords: [[0, 0, 0], [1, 0, 0]],
      residueNumbers: [1, 2],
      profiles: { "1": [0, 1], "9": [1, 0] },
    },
  ],
};

describe("createStaticSource", () => {
  const source = createStaticSource(STATIC, RESULTS);

  it("serves everything from the baked document", async () => {
    expect(await source.checkpoints()).toHaveLength(2);
    expect((await source.proteins())[0]).toEqual({ name: "1PGA", title: "GB1", length: 2 });
    expect((await source.protein("1PGA")).sequence).toBe("MK");
    expect(await source.profile("1PGA", 9)).toEqual([1, 0]);
    expect((await source.results()).notes).toEqual(["n"]);
  });

  it("rejects unknown proteins and steps with a 404 ApiError", async () => {
    await expect(source.protein("nope")).rejects.toMatchObject({ status: 404, code: "protein_not_found" });
    await expect(source.profile("1PGA", 5)).rejects.toMatchObject({ status: 404, code: "step_not_found" });
    await expect(source.profile("nope", 1)).rejects.toMatchObject({ code: "protein_not_found" });
  });
});

describe("loadStaticSource", () => {
  it("fetches both documents in parallel and builds a source", async () => {
    const fetchMock = vi.fn(async (url: string) => jsonResponse(url.includes("results") ? RESULTS : STATIC));
    const source = await loadStaticSource("/demo-data.json", "/results.json", fetchMock as unknown as typeof fetch);
    expect((await source.checkpoints())[1].step).toBe(9);
    expect((await source.results()).updated).toBe("2026-12-16");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("fails clearly when a document is missing", async () => {
    const fetchMock = vi.fn(async () => new Response("", { status: 404 }));
    await expect(
      loadStaticSource("/demo-data.json", "/results.json", fetchMock as unknown as typeof fetch),
    ).rejects.toMatchObject({ status: 404 });
  });
});

describe("createLazySource", () => {
  it("loads once on first use and shares the result", async () => {
    const load = vi.fn(async () => createStaticSource(STATIC, RESULTS));
    const source = createLazySource(load);
    expect(load).not.toHaveBeenCalled();
    await Promise.all([source.checkpoints(), source.proteins(), source.results()]);
    expect((await source.protein("1PGA")).name).toBe("1PGA");
    expect(await source.profile("1PGA", 1)).toEqual([0, 1]);
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("retries after a failed load", async () => {
    const load = vi
      .fn<() => Promise<ReturnType<typeof createStaticSource>>>()
      .mockRejectedValueOnce(new ApiError(0, "network", "offline"))
      .mockResolvedValue(createStaticSource(STATIC, RESULTS));
    const source = createLazySource(load);
    await expect(source.checkpoints()).rejects.toMatchObject({ code: "network" });
    expect(await source.checkpoints()).toHaveLength(2);
  });
});
