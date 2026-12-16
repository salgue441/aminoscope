import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { RampLegend } from "@/components/atoms/ramp-legend";
import { StatFigure } from "@/components/atoms/stat-figure";
import { Swatch } from "@/components/atoms/swatch";
import { Wordmark } from "@/components/atoms/wordmark";

describe("Wordmark", () => {
  it("shows the name and hides the decorative glyph from assistive tech", () => {
    const { container } = render(<Wordmark />);
    expect(screen.getByText("Aminoscope")).toBeInTheDocument();
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });
});

describe("RampLegend", () => {
  it("describes the gradient for screen readers and labels both ends", () => {
    render(<RampLegend low="Flexible" high="Constrained" description="Residue constraint" />);
    expect(screen.getByRole("img", { name: "Residue constraint, from Flexible to Constrained" })).toBeInTheDocument();
    expect(screen.getByText("Flexible")).toBeInTheDocument();
    expect(screen.getByText("Constrained")).toBeInTheDocument();
  });
});

describe("Swatch", () => {
  it("pairs a colour chip with its label", () => {
    const { container } = render(<Swatch color="rgb(1 2 3)" label="N-terminus" />);
    expect(screen.getByText("N-terminus")).toBeInTheDocument();
    expect(container.querySelector("[data-swatch]")).toHaveStyle({ backgroundColor: "rgb(1, 2, 3)" });
  });
});

describe("StatFigure", () => {
  it("renders a value with its caption", () => {
    render(<StatFigure value="41.2M" label="clusters seen" />);
    expect(screen.getByText("41.2M")).toBeInTheDocument();
    expect(screen.getByText("clusters seen")).toBeInTheDocument();
  });
});
