import { afterEach, describe, expect, it, vi } from "vitest";

import { chooseSource } from "@/lib/default-source";

afterEach(() => vi.unstubAllGlobals());

describe("chooseSource", () => {
  it("talks to the gateway through the Next rewrite by default", async () => {
    const fetchMock = vi.fn(async () => new Response("[]"));
    vi.stubGlobal("fetch", fetchMock);
    await chooseSource(undefined).checkpoints();
    expect(fetchMock).toHaveBeenCalledWith("/api/gateway/checkpoints", expect.anything());
  });

  it("reads the baked documents in static mode, and only when first used", async () => {
    const fetchMock = vi.fn(async () => new Response("{}"));
    vi.stubGlobal("fetch", fetchMock);
    const source = chooseSource("static");
    expect(fetchMock).not.toHaveBeenCalled();
    await source.checkpoints().catch(() => undefined);
    const urls = fetchMock.mock.calls.map((c) => (c as unknown[])[0]);
    expect(urls).toEqual(expect.arrayContaining(["/demo-data.json", "/results.json"]));
  });
});
