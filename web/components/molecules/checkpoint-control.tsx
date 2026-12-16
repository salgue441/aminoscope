"use client";

import { Pause, Play } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { formatPerplexity, formatStep } from "@/lib/format";
import type { Checkpoint } from "@/lib/types";

interface Props {
  checkpoints: Checkpoint[];
  index: number;
  onIndexChange: (index: number) => void;
  playing: boolean;
  onTogglePlay: () => void;
}

export function CheckpointControl({ checkpoints, index, onIndexChange, playing, onTogglePlay }: Props) {
  const current = checkpoints[index];
  const empty = checkpoints.length === 0;
  return (
    <div className="space-y-3">
      <div className="flex items-end justify-between gap-4">
        <div>
          <div className="text-xs text-muted-foreground">Training step</div>
          <div className="font-heading text-2xl font-semibold tabular-nums">{current ? formatStep(current.step) : "–"}</div>
        </div>
        <div className="text-right">
          <div className="text-xs text-muted-foreground">Validation perplexity</div>
          <div className="font-heading text-2xl font-semibold tabular-nums">
            {formatPerplexity(current?.valPerplexity ?? null)}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <Button
          variant="outline"
          size="icon"
          disabled={empty}
          onClick={onTogglePlay}
          aria-label={playing ? "Pause" : "Play training"}
        >
          {playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
        </Button>
        <Slider
          aria-label="Training checkpoint"
          min={0}
          max={Math.max(checkpoints.length - 1, 0)}
          step={1}
          disabled={empty}
          value={[index]}
          onValueChange={(next) => onIndexChange(Array.isArray(next) ? next[0] : next)}
        />
      </div>
    </div>
  );
}
