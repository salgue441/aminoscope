"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Rgb } from "@/lib/color";
import { nearestResidue, type Projected, type View } from "@/lib/geometry";
import { renderScene } from "@/lib/render";
import type { Vec3 } from "@/lib/types";
import { useReducedMotion } from "@/hooks/use-reduced-motion";

interface Props {
  coords: Vec3[];
  colors: Rgb[];
  label: string;
  onHover: (residue: number | null) => void;
}

const FALLBACK_SIZE = 480;
const HIT_RADIUS = 14;
const SPIN_PER_FRAME = 0.0035;
const KEY_STEP = 0.15;

/** The circular field of view: a canvas the chain turns inside, like a specimen on a stage. */
export function Eyepiece({ coords, colors, label, onHover }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const projected = useRef<Projected[]>([]);
  const hover = useRef<number | null>(null);
  const drag = useRef<{ x: number; y: number } | null>(null);
  const rotation = useRef({ yaw: 0.6, pitch: -0.25, zoom: 1 });
  const [size, setSize] = useState(FALLBACK_SIZE);
  const reduceMotion = useReducedMotion();

  const draw = useCallback(() => {
    const element = canvas.current;
    const ctx = element?.getContext("2d");
    if (!element || !ctx) return;
    const ratio = window.devicePixelRatio || 1;
    if (element.width !== Math.round(size * ratio)) {
      element.width = element.height = Math.round(size * ratio);
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const view: View = { ...rotation.current, width: size, height: size };
    projected.current = renderScene(ctx, { coords, colors, view, hover: hover.current });
  }, [coords, colors, size]);

  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width > 0) setSize(width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  // Turn slowly by itself unless the user prefers otherwise or is holding the chain.
  useEffect(() => {
    draw();
    if (reduceMotion) return;
    let id = 0;
    const tick = () => {
      if (!drag.current) rotation.current.yaw += SPIN_PER_FRAME;
      draw();
      id = window.requestAnimationFrame(tick);
    };
    id = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(id);
  }, [draw, reduceMotion]);

  const report = (residue: number | null) => {
    if (residue === hover.current) return;
    hover.current = residue;
    onHover(residue);
    draw();
  };

  const local = (event: { clientX: number; clientY: number }) => {
    const box = canvas.current!.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };

  const steer = (dYaw: number, dPitch: number, dZoom = 0) => {
    const r = rotation.current;
    r.yaw += dYaw;
    r.pitch = Math.max(-1.4, Math.min(1.4, r.pitch + dPitch));
    r.zoom = Math.max(0.6, Math.min(3, r.zoom + dZoom));
    draw();
  };

  return (
    <div
      ref={frame}
      className="relative aspect-square w-full max-w-[34rem] overflow-hidden rounded-full bg-[var(--field)] shadow-[inset_0_0_0_1px_var(--field-edge),inset_0_0_80px_var(--field-edge)]"
    >
      <Graticule />
      <canvas
        ref={canvas}
        role="img"
        aria-label={label}
        tabIndex={0}
        className="absolute inset-0 size-full cursor-grab touch-none outline-none focus-visible:ring-4 focus-visible:ring-ring/60 active:cursor-grabbing"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture?.(e.pointerId);
          drag.current = { x: e.clientX, y: e.clientY };
        }}
        onPointerMove={(e) => {
          if (drag.current) {
            steer((e.clientX - drag.current.x) * 0.01, (e.clientY - drag.current.y) * 0.01);
            drag.current = { x: e.clientX, y: e.clientY };
            return;
          }
          const { x, y } = local(e);
          report(nearestResidue(projected.current, x, y, HIT_RADIUS));
        }}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
        onPointerLeave={() => report(null)}
        onWheel={(e) => steer(0, 0, -e.deltaY * 0.001)}
        onKeyDown={(e) => {
          const moves: Record<string, [number, number, number]> = {
            ArrowLeft: [-KEY_STEP, 0, 0],
            ArrowRight: [KEY_STEP, 0, 0],
            ArrowUp: [0, -KEY_STEP, 0],
            ArrowDown: [0, KEY_STEP, 0],
            "+": [0, 0, 0.15],
            "=": [0, 0, 0.15],
            "-": [0, 0, -0.15],
          };
          const move = moves[e.key];
          if (!move) return;
          e.preventDefault();
          steer(...move);
        }}
      />
    </div>
  );
}

/** Fine cross-hairs and rings, as on a microscope's reticle. Purely decorative. */
function Graticule() {
  return (
    <svg aria-hidden="true" viewBox="0 0 100 100" className="pointer-events-none absolute inset-0 size-full text-white/15">
      <g fill="none" stroke="currentColor" strokeWidth="0.25">
        <circle cx="50" cy="50" r="49.5" />
        <circle cx="50" cy="50" r="33" strokeDasharray="0.6 1.4" />
        <circle cx="50" cy="50" r="16.5" />
        <path d="M50 0v100M0 50h100" />
      </g>
    </svg>
  );
}
