import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ArticleTemplate } from "@/components/templates/article-template";
import { WorkbenchTemplate } from "@/components/templates/workbench-template";

describe("WorkbenchTemplate", () => {
  it("places the controls, the stage and the readout in named regions", () => {
    render(<WorkbenchTemplate controls={<p>controls</p>} stage={<p>stage</p>} readout={<p>readout</p>} />);
    expect(screen.getByRole("region", { name: "Controls" })).toHaveTextContent("controls");
    expect(screen.getByRole("region", { name: "Viewer" })).toHaveTextContent("stage");
    expect(screen.getByText("readout")).toBeInTheDocument();
  });
});

describe("ArticleTemplate", () => {
  it("gives the page one heading, an introduction and its content", () => {
    render(
      <ArticleTemplate title="Results" intro="What the models score.">
        <p>body</p>
      </ArticleTemplate>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Results" })).toBeInTheDocument();
    expect(screen.getByText("What the models score.")).toBeInTheDocument();
    expect(screen.getByText("body")).toBeInTheDocument();
  });
});
