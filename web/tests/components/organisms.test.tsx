import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { SWRConfig } from "swr";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Eyepiece } from "@/components/organisms/eyepiece";
import { ResultsPanel } from "@/components/organisms/results-panel";
import { SiteHeader } from "@/components/organisms/site-header";
import { Workbench } from "@/components/organisms/workbench";
import { DataSourceProvider } from "@/lib/data-source-context";
import type { Results, ViewerDataSource } from "@/lib/types";

import { fakeContext } from "../support/canvas";

const pathname = vi.hoisted(() => ({ value: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => pathname.value }));

beforeEach(() => {
  Object.values(fakeContext).forEach((v) => typeof v === "function" && "mockClear" in v && v.mockClear());
});

const coords: [number, number, number][] = [
  [0, 0, 0],
  [0.9, 0, 0],
  [-0.9, 0, 0],
];
const colors = coords.map(() => [100, 50, 150] as [number, number, number]);

describe("Eyepiece", () => {
  it("is a labelled, focusable image of the chain and draws it", () => {
    render(<Eyepiece coords={coords} colors={colors} label="Protein G, as stained by constraint" onHover={() => {}} />);
    const canvas = screen.getByRole("img", { name: "Protein G, as stained by constraint" });
    expect(canvas).toHaveAttribute("tabindex", "0");
    expect(fakeContext.stroke).toHaveBeenCalled();
  });

  it("reports the residue under the pointer, and none once it moves away or leaves", () => {
    const onHover = vi.fn();
    render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={onHover} />);
    const canvas = screen.getByRole("img");
    fireEvent.pointerMove(canvas, { clientX: 240, clientY: 240 });
    expect(onHover).toHaveBeenLastCalledWith(0);
    fireEvent.pointerMove(canvas, { clientX: 5, clientY: 5 });
    expect(onHover).toHaveBeenLastCalledWith(null);
    fireEvent.pointerMove(canvas, { clientX: 240, clientY: 240 });
    fireEvent.pointerLeave(canvas);
    expect(onHover).toHaveBeenLastCalledWith(null);
  });

  it("does not repeat identical hover reports", () => {
    const onHover = vi.fn();
    render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={onHover} />);
    const canvas = screen.getByRole("img");
    fireEvent.pointerMove(canvas, { clientX: 240, clientY: 240 });
    fireEvent.pointerMove(canvas, { clientX: 241, clientY: 240 });
    expect(onHover).toHaveBeenCalledTimes(1);
  });

  it("redraws when dragged, zoomed or steered with the keyboard", () => {
    render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={() => {}} />);
    const canvas = screen.getByRole("img");
    const draws = () => fakeContext.clearRect.mock.calls.length;

    let before = draws();
    fireEvent.pointerDown(canvas, { clientX: 100, clientY: 100, pointerId: 1 });
    fireEvent.pointerMove(canvas, { clientX: 140, clientY: 120, pointerId: 1 });
    fireEvent.pointerUp(canvas, { pointerId: 1 });
    expect(draws()).toBeGreaterThan(before);

    before = draws();
    fireEvent.wheel(canvas, { deltaY: -120 });
    expect(draws()).toBeGreaterThan(before);

    before = draws();
    fireEvent.keyDown(canvas, { key: "ArrowLeft" });
    fireEvent.keyDown(canvas, { key: "ArrowUp" });
    fireEvent.keyDown(canvas, { key: "+" });
    fireEvent.keyDown(canvas, { key: "-" });
    expect(draws()).toBeGreaterThan(before);
  });

  it("slowly turns by itself unless the user prefers reduced motion", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame");
    const { unmount } = render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={() => {}} />);
    expect(raf).toHaveBeenCalled();
    unmount();

    raf.mockClear();
    vi.spyOn(window, "matchMedia").mockReturnValue({
      matches: true,
      addEventListener: () => {},
      removeEventListener: () => {},
    } as unknown as MediaQueryList);
    render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={() => {}} />);
    expect(raf).not.toHaveBeenCalled();
    vi.restoreAllMocks();
  });

  it("stops its animation loop when removed", () => {
    const cancel = vi.spyOn(window, "cancelAnimationFrame");
    render(<Eyepiece coords={coords} colors={colors} label="chain" onHover={() => {}} />).unmount();
    expect(cancel).toHaveBeenCalled();
  });
});

describe("SiteHeader", () => {
  it("links to every page and marks the current one", () => {
    pathname.value = "/results";
    render(<SiteHeader />);
    expect(screen.getByRole("link", { name: "Viewer" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "Results" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Method" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: /Aminoscope/ })).toHaveAttribute("href", "/");
  });
});

const RESULTS: Results = {
  updated: "2026-12-16",
  hardware: "RTX 3060 Laptop, 6 GB",
  data: {
    release: "UniRef50 2026_04",
    clustersSeen: 41_243_524,
    train: 39_486_845,
    validation: 198_359,
    trainResidues: 10_312_641_476,
    homologsExcluded30: 375_925,
    homologsExcluded50: 67_356,
  },
  models: [
    { name: "BLOSUM62", params: null, tokens: null, valPerplexity: null, spearman: 0.202, spearmanHomologsRemoved: null, status: "measured" },
    { name: "XS, 60k steps", params: 7_895_552, tokens: null, valPerplexity: null, spearman: null, spearmanHomologsRemoved: null, status: "training" },
  ],
  notes: ["The first model is undertrained."],
};

function source(overrides: Partial<ViewerDataSource> = {}): ViewerDataSource {
  return {
    checkpoints: async () => [
      { step: 1, valLoss: null, valPerplexity: null },
      { step: 737, valLoss: 2.7, valPerplexity: 14.9 },
      { step: 20000, valLoss: 2.59, valPerplexity: 13.4 },
    ],
    proteins: async () => [
      { name: "1PGA", title: "Protein G B1 domain", length: 3 },
      { name: "1EMA", title: "Green fluorescent protein", length: 3 },
    ],
    protein: async (name) => ({ name, title: `${name} title`, sequence: "MKV", coords, residueNumbers: [1, 2, 3] }),
    profile: async (_name, step) => (step === 20000 ? [0.1, 0.9, 0.5] : [0.5, 0.5, 0.5]),
    results: async () => RESULTS,
    ...overrides,
  };
}

function withSource(s: ViewerDataSource, node: ReactNode) {
  return (
    <SWRConfig value={{ provider: () => new Map(), shouldRetryOnError: false, dedupingInterval: 0 }}>
      <DataSourceProvider source={s}>{node}</DataSourceProvider>
    </SWRConfig>
  );
}

describe("ResultsPanel", () => {
  it("shows the data counts, every model row and the notes", async () => {
    render(withSource(source(), <ResultsPanel />));
    expect(await screen.findByText("41.2M")).toBeInTheDocument();
    expect(screen.getByRole("row", { name: /BLOSUM62.*0\.202/ })).toBeInTheDocument();
    expect(screen.getByRole("row", { name: /XS, 60k steps.*7\.9M.*Training/ })).toBeInTheDocument();
    expect(screen.getByText("The first model is undertrained.")).toBeInTheDocument();
  });

  it("explains the failure and retries", async () => {
    const results = vi.fn().mockRejectedValueOnce(new Error("gateway down")).mockResolvedValue(RESULTS);
    render(withSource(source({ results }), <ResultsPanel />));
    expect(await screen.findByRole("alert")).toHaveTextContent("gateway down");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("41.2M")).toBeInTheDocument();
  });

  it("shows placeholders while loading", () => {
    render(withSource(source({ results: () => new Promise(() => {}) }), <ResultsPanel />));
    expect(screen.getByTestId("results-loading")).toBeInTheDocument();
  });
});

describe("Workbench", () => {
  it("loads the first protein at the latest checkpoint and stains it", async () => {
    render(withSource(source(), <Workbench />));
    expect(await screen.findByRole("img", { name: /1PGA title.*step 20,000/ })).toBeInTheDocument();
    expect(screen.getByText("13.40")).toBeInTheDocument();
    await waitFor(() => expect(fakeContext.stroke).toHaveBeenCalled());
    expect(screen.getByRole("img", { name: /Residue constraint/ })).toBeInTheDocument();
  });

  it("switches protein", async () => {
    render(withSource(source(), <Workbench />));
    await screen.findByRole("img", { name: /1PGA title/ });
    await userEvent.click(screen.getByRole("button", { name: /1EMA/ }));
    expect(await screen.findByRole("img", { name: /1EMA title/ })).toBeInTheDocument();
  });

  it("switches to chain colouring and swaps the legend", async () => {
    render(withSource(source(), <Workbench />));
    await screen.findByRole("img", { name: /1PGA title/ });
    await userEvent.click(screen.getByRole("button", { name: "Chain position" }));
    expect(screen.getByText("N-terminus")).toBeInTheDocument();
    expect(screen.getByText("C-terminus")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: /Residue constraint/ })).not.toBeInTheDocument();
  });

  it("changes the displayed checkpoint from the slider", async () => {
    render(withSource(source(), <Workbench />));
    await screen.findByRole("img", { name: /step 20,000/ });
    const slider = screen.getByRole("slider", { hidden: true });
    slider.focus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(await screen.findByRole("img", { name: /step 737/ })).toBeInTheDocument();
    expect(screen.getByText("14.90")).toBeInTheDocument();
  });

  it("plays training from the first checkpoint", async () => {
    render(withSource(source(), <Workbench />));
    await screen.findByRole("img", { name: /step 20,000/ });
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await userEvent.click(screen.getByRole("button", { name: "Play training" }));
    expect(await screen.findByRole("img", { name: /step 1$/ })).toBeInTheDocument();
    await act(async () => void vi.advanceTimersByTime(1000));
    expect(await screen.findByRole("img", { name: /step 737/ })).toBeInTheDocument();
  });

  it("reads out the hovered residue", async () => {
    render(withSource(source(), <Workbench />));
    const canvas = await screen.findByRole("img", { name: /1PGA title/ });
    await waitFor(() => expect(screen.getByText(/hover the chain/i)).toBeInTheDocument());
    fireEvent.pointerMove(canvas, { clientX: 240, clientY: 240 });
    expect(await screen.findByText("M1")).toBeInTheDocument();
  });

  it("explains when the model service is unavailable and recovers on retry", async () => {
    const checkpoints = vi
      .fn()
      .mockRejectedValueOnce(new Error("The model service is not responding."))
      .mockResolvedValue([{ step: 1, valLoss: null, valPerplexity: null }]);
    render(withSource(source({ checkpoints }), <Workbench />));
    expect(await screen.findByRole("alert")).toHaveTextContent("The model service is not responding.");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("img", { name: /1PGA title/ })).toBeInTheDocument();
  });

  it("reports a structure that failed to load", async () => {
    render(withSource(source({ protein: async () => Promise.reject(new Error("No protein named 1PGA.")) }), <Workbench />));
    expect(await screen.findByRole("alert")).toHaveTextContent("No protein named 1PGA.");
  });
});
