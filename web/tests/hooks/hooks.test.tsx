import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { SWRConfig } from "swr";
import { describe, expect, it, vi } from "vitest";

import { useAutoplay } from "@/hooks/use-autoplay";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import {
  useCheckpoints,
  useProfile,
  useProtein,
  useProteinList,
  useResults,
} from "@/hooks/use-viewer-data";
import { DataSourceProvider } from "@/lib/data-source-context";
import type { ViewerDataSource } from "@/lib/types";

describe("useAutoplay", () => {
  it("advances one checkpoint per interval and stops at the end", () => {
    vi.useFakeTimers();
    const onChange = vi.fn();
    const { result } = renderHook(() => useAutoplay({ index: 0, length: 3, onChange, intervalMs: 100 }));
    act(() => result.current.toggle());
    expect(result.current.playing).toBe(true);
    act(() => void vi.advanceTimersByTime(100));
    expect(onChange).toHaveBeenLastCalledWith(1);
  });

  it("stops by itself on the last checkpoint", () => {
    vi.useFakeTimers();
    const { result, rerender } = renderHook(
      ({ index }) => useAutoplay({ index, length: 2, onChange: () => {}, intervalMs: 50 }),
      { initialProps: { index: 0 } },
    );
    act(() => result.current.toggle());
    rerender({ index: 1 });
    act(() => void vi.advanceTimersByTime(60));
    expect(result.current.playing).toBe(false);
  });

  it("restarts from the first checkpoint when played at the end", () => {
    const onChange = vi.fn();
    const { result, rerender } = renderHook(({ index }) => useAutoplay({ index, length: 3, onChange }), {
      initialProps: { index: 2 },
    });
    act(() => result.current.toggle());
    expect(onChange).toHaveBeenCalledWith(0);
    rerender({ index: 0 }); // the parent applies the change
    expect(result.current.playing).toBe(true);
  });

  it("pauses when toggled again and when the user takes over", () => {
    vi.useFakeTimers();
    const onChange = vi.fn();
    const { result } = renderHook(() => useAutoplay({ index: 0, length: 5, onChange, intervalMs: 100 }));
    act(() => result.current.toggle());
    act(() => result.current.toggle());
    act(() => void vi.advanceTimersByTime(500));
    expect(onChange).not.toHaveBeenCalled();
    act(() => result.current.toggle());
    act(() => result.current.pause());
    expect(result.current.playing).toBe(false);
  });
});

describe("useReducedMotion", () => {
  it("reflects the media query and reacts to changes", () => {
    let listener: (() => void) | undefined;
    const mql = {
      matches: true,
      addEventListener: (_: string, l: () => void) => (listener = l),
      removeEventListener: vi.fn(),
    };
    vi.spyOn(window, "matchMedia").mockReturnValue(mql as unknown as MediaQueryList);
    const { result } = renderHook(() => useReducedMotion());
    expect(result.current).toBe(true);
    mql.matches = false;
    act(() => listener?.());
    expect(result.current).toBe(false);
  });
});

const source: ViewerDataSource = {
  checkpoints: vi.fn(async () => [{ step: 1, valLoss: null, valPerplexity: null }]),
  proteins: vi.fn(async () => [{ name: "P", title: "Protein", length: 2 }]),
  protein: vi.fn(async (name: string) => ({ name, title: "Protein", sequence: "MK", coords: [], residueNumbers: [] })),
  profile: vi.fn(async () => [0.2, 0.8]),
  results: vi.fn(async () => ({ updated: "d", hardware: "h", data: {} as never, models: [], notes: ["x"] })),
};

const wrapper = ({ children }: { children: ReactNode }) => (
  <SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>
    <DataSourceProvider source={source}>{children}</DataSourceProvider>
  </SWRConfig>
);

describe("viewer data hooks", () => {
  it("load checkpoints, proteins, a protein and a profile from the provided source", async () => {
    const { result } = renderHook(
      () => ({
        checkpoints: useCheckpoints(),
        proteins: useProteinList(),
        protein: useProtein("P"),
        profile: useProfile("P", 1),
        results: useResults(),
      }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.checkpoints.data?.[0].step).toBe(1));
    await waitFor(() => expect(result.current.proteins.data?.[0].name).toBe("P"));
    await waitFor(() => expect(result.current.protein.data?.sequence).toBe("MK"));
    await waitFor(() => expect(result.current.profile.data).toEqual([0.2, 0.8]));
    await waitFor(() => expect(result.current.results.data?.notes).toEqual(["x"]));
  });

  it("stay idle until a protein and step are chosen", () => {
    const protein = renderHook(() => useProtein(null), { wrapper });
    const profile = renderHook(() => useProfile("P", null), { wrapper });
    expect(protein.result.current.data).toBeUndefined();
    expect(profile.result.current.isLoading).toBe(false);
  });

  it("surface errors from the source", async () => {
    const failing: ViewerDataSource = { ...source, checkpoints: async () => Promise.reject(new Error("down")) };
    const failWrapper = ({ children }: { children: ReactNode }) => (
      <SWRConfig value={{ provider: () => new Map(), shouldRetryOnError: false }}>
        <DataSourceProvider source={failing}>{children}</DataSourceProvider>
      </SWRConfig>
    );
    const { result } = renderHook(() => useCheckpoints(), { wrapper: failWrapper });
    await waitFor(() => expect(result.current.error?.message).toBe("down"));
  });

  it("throws a helpful error without a provider", () => {
    expect(() => renderHook(() => useCheckpoints())).toThrow(/DataSourceProvider/);
  });
});
