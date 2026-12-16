"use client";

import { useMemo, useState } from "react";

import { RampLegend } from "@/components/atoms/ramp-legend";
import { Swatch } from "@/components/atoms/swatch";
import { CheckpointControl } from "@/components/molecules/checkpoint-control";
import { ColorModeToggle, type ColorMode } from "@/components/molecules/color-mode-toggle";
import { ErrorNotice } from "@/components/molecules/error-notice";
import { ProteinPicker } from "@/components/molecules/protein-picker";
import { ResidueReadout } from "@/components/molecules/residue-readout";
import { Eyepiece } from "@/components/organisms/eyepiece";
import { Skeleton } from "@/components/ui/skeleton";
import { WorkbenchTemplate } from "@/components/templates/workbench-template";
import { useAutoplay } from "@/hooks/use-autoplay";
import { useCheckpoints, useProfile, useProtein, useProteinList } from "@/hooks/use-viewer-data";
import { chainColor, constraintColor, toRgb, type Rgb } from "@/lib/color";
import { formatStep } from "@/lib/format";

const UNSTAINED: Rgb = [190, 190, 208];

/** Wires the data hooks to the controls and the eyepiece. All state that matters lives here. */
export function Workbench() {
  const proteins = useProteinList();
  const checkpoints = useCheckpoints();
  const [chosenProtein, setChosenProtein] = useState<string | null>(null);
  const [chosenIndex, setChosenIndex] = useState<number | null>(null);
  const [mode, setMode] = useState<ColorMode>("constraint");
  const [hover, setHover] = useState<number | null>(null);

  const proteinName = chosenProtein ?? proteins.data?.[0]?.name ?? null;
  const steps = checkpoints.data ?? [];
  const index = chosenIndex ?? Math.max(steps.length - 1, 0);
  const step = steps[index]?.step ?? null;

  const protein = useProtein(proteinName);
  const profile = useProfile(proteinName, step);

  const autoplay = useAutoplay({ index, length: steps.length, onChange: setChosenIndex });

  const coords = protein.data?.coords;
  const colors = useMemo<Rgb[]>(() => {
    if (!coords) return [];
    if (mode === "chain") return coords.map((_, i) => chainColor(i / Math.max(coords.length - 1, 1)));
    const values = profile.data;
    return coords.map((_, i) => (values?.[i] === undefined ? UNSTAINED : constraintColor(values[i])));
  }, [coords, mode, profile.data]);

  const failure = proteins.error ?? checkpoints.error ?? protein.error;
  if (failure) {
    return (
      <ErrorNotice
        title="The viewer could not load"
        message={failure.message}
        onRetry={() => void Promise.all([proteins.mutate(), checkpoints.mutate(), protein.mutate()])}
      />
    );
  }

  const stain = mode === "constraint" ? "residue constraint" : "chain position";
  const label =
    protein.data && step !== null
      ? `${protein.data.title}, coloured by ${stain} at training step ${formatStep(step)}`
      : "Loading structure";

  const controls = (
    <>
      {proteins.data && proteinName ? (
        <ProteinPicker proteins={proteins.data} value={proteinName} onChange={(name) => { setChosenProtein(name); setHover(null); }} />
      ) : (
        <Skeleton className="h-24 w-full" />
      )}
      <CheckpointControl
        checkpoints={steps}
        index={index}
        onIndexChange={(next) => {
          autoplay.pause();
          setChosenIndex(next);
        }}
        playing={autoplay.playing}
        onTogglePlay={autoplay.toggle}
      />
      <div className="space-y-4">
        <ColorModeToggle value={mode} onChange={setMode} />
        {mode === "constraint" ? (
          <RampLegend low="Flexible" high="Constrained" description="Residue constraint" />
        ) : (
          <div className="flex gap-5">
            <Swatch color={toRgb(chainColor(0))} label="N-terminus" />
            <Swatch color={toRgb(chainColor(1))} label="C-terminus" />
          </div>
        )}
      </div>
    </>
  );

  const stage = protein.data ? (
    <Eyepiece coords={protein.data.coords} colors={colors} label={label} onHover={setHover} />
  ) : (
    <Skeleton className="aspect-square w-full max-w-[34rem] rounded-full" />
  );

  const readout = protein.data ? (
    <ResidueReadout
      sequence={protein.data.sequence}
      residueNumbers={protein.data.residueNumbers}
      index={hover}
      constraint={hover === null ? undefined : profile.data?.[hover]}
    />
  ) : null;

  return <WorkbenchTemplate controls={controls} stage={stage} readout={readout} />;
}
