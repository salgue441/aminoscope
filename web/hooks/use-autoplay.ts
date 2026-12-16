"use client";

import { useCallback, useEffect, useState } from "react";

interface Options {
  index: number;
  length: number;
  onChange: (index: number) => void;
  intervalMs?: number;
}

/** Steps through checkpoints on a timer and stops by itself at the last one. */
export function useAutoplay({ index, length, onChange, intervalMs = 900 }: Options) {
  const [requested, setRequested] = useState(false);
  const playing = requested && index < length - 1;

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      onChange(index + 1);
      if (index + 1 >= length - 1) setRequested(false);
    }, intervalMs);
    return () => clearTimeout(timer);
  }, [playing, index, length, intervalMs, onChange]);

  const toggle = useCallback(() => {
    if (playing) {
      setRequested(false);
      return;
    }
    if (index >= length - 1) onChange(0);
    setRequested(true);
  }, [playing, index, length, onChange]);

  const pause = useCallback(() => setRequested(false), []);
  return { playing, toggle, pause };
}
