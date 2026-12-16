import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { CheckpointControl } from "@/components/molecules/checkpoint-control";
import { ColorModeToggle } from "@/components/molecules/color-mode-toggle";
import { ErrorNotice } from "@/components/molecules/error-notice";
import { ProteinPicker } from "@/components/molecules/protein-picker";
import { ResidueReadout } from "@/components/molecules/residue-readout";

const proteins = [
  { name: "1PGA", title: "Protein G B1 domain", length: 56 },
  { name: "1EMA", title: "Green fluorescent protein", length: 238 },
];

describe("ProteinPicker", () => {
  it("marks the selected protein and reports a new choice", async () => {
    const onChange = vi.fn();
    render(<ProteinPicker proteins={proteins} value="1PGA" onChange={onChange} />);
    expect(screen.getByRole("button", { name: /1PGA/ })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /1EMA/ }));
    expect(onChange).toHaveBeenCalledWith("1EMA");
  });

  it("shows the title and length of the selected protein", () => {
    render(<ProteinPicker proteins={proteins} value="1EMA" onChange={() => {}} />);
    expect(screen.getByText("Green fluorescent protein")).toBeInTheDocument();
    expect(screen.getByText("238 residues")).toBeInTheDocument();
  });

  it("keeps the selection when the selected item is clicked again", async () => {
    const onChange = vi.fn();
    render(<ProteinPicker proteins={proteins} value="1PGA" onChange={onChange} />);
    await userEvent.click(screen.getByRole("button", { name: /1PGA/ }));
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe("ColorModeToggle", () => {
  it("offers both stains and reports the choice", async () => {
    const onChange = vi.fn();
    render(<ColorModeToggle value="constraint" onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Constraint" })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "Chain position" }));
    expect(onChange).toHaveBeenCalledWith("chain");
  });
});

const checkpoints = [
  { step: 1, valLoss: null, valPerplexity: null },
  { step: 737, valLoss: 2.7, valPerplexity: 14.9 },
  { step: 20000, valLoss: 2.59, valPerplexity: 13.4 },
];

describe("CheckpointControl", () => {
  it("shows the step and validation perplexity of the selected checkpoint", () => {
    render(<CheckpointControl checkpoints={checkpoints} index={2} onIndexChange={() => {}} playing={false} onTogglePlay={() => {}} />);
    expect(screen.getByText("20,000")).toBeInTheDocument();
    expect(screen.getByText("13.40")).toBeInTheDocument();
  });

  it("shows a dash for perplexity before it was measured", () => {
    render(<CheckpointControl checkpoints={checkpoints} index={0} onIndexChange={() => {}} playing={false} onTogglePlay={() => {}} />);
    expect(screen.getByText("–")).toBeInTheDocument();
  });

  it("moves between checkpoints with the keyboard", async () => {
    const onIndexChange = vi.fn();
    render(<CheckpointControl checkpoints={checkpoints} index={0} onIndexChange={onIndexChange} playing={false} onTogglePlay={() => {}} />);
    // Base UI hides the thumb until it has been measured, which jsdom cannot do.
    screen.getByRole("slider", { hidden: true }).focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(onIndexChange).toHaveBeenCalledWith(1);
  });

  it("toggles playback and labels the button for the next action", async () => {
    const onTogglePlay = vi.fn();
    const { rerender } = render(
      <CheckpointControl checkpoints={checkpoints} index={0} onIndexChange={() => {}} playing={false} onTogglePlay={onTogglePlay} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Play training" }));
    expect(onTogglePlay).toHaveBeenCalled();
    rerender(<CheckpointControl checkpoints={checkpoints} index={0} onIndexChange={() => {}} playing onTogglePlay={onTogglePlay} />);
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
  });

  it("disables itself while there is nothing to choose", () => {
    render(<CheckpointControl checkpoints={[]} index={0} onIndexChange={() => {}} playing={false} onTogglePlay={() => {}} />);
    expect(screen.getByRole("button", { name: "Play training" })).toBeDisabled();
  });
});

describe("ResidueReadout", () => {
  it("invites the user to hover when nothing is selected", () => {
    render(<ResidueReadout sequence="MKV" residueNumbers={[1, 2, 3]} index={null} constraint={undefined} />);
    expect(screen.getByText(/hover the chain/i)).toBeInTheDocument();
  });

  it("names the residue and its constraint as a percentage", () => {
    render(<ResidueReadout sequence="MKV" residueNumbers={[10, 11, 12]} index={1} constraint={0.834} />);
    expect(screen.getByText("K11")).toBeInTheDocument();
    expect(screen.getByText("83%")).toBeInTheDocument();
  });

  it("omits the constraint while the profile is still loading", () => {
    render(<ResidueReadout sequence="MKV" residueNumbers={[10, 11, 12]} index={0} constraint={undefined} />);
    expect(screen.getByText("M10")).toBeInTheDocument();
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();
  });
});

describe("ErrorNotice", () => {
  it("states the problem and offers a retry", async () => {
    const onRetry = vi.fn();
    render(<ErrorNotice title="Checkpoints did not load" message="Try again shortly." onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Checkpoints did not load");
    expect(screen.getByText("Try again shortly.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalled();
  });

  it("omits the retry button when there is nothing to retry", () => {
    render(<ErrorNotice title="Not found" message="No such protein." />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
