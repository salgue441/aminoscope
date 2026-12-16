import { vi } from "vitest";

/** A recording stand-in for CanvasRenderingContext2D (jsdom has no canvas). */
export function createFakeContext() {
  return {
    clearRect: vi.fn(),
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    stroke: vi.fn(),
    setTransform: vi.fn(),
    lineCap: "",
    lineWidth: 0,
    strokeStyle: "",
  };
}

export const fakeContext = createFakeContext();

export function installFakeCanvas() {
  HTMLCanvasElement.prototype.getContext = vi.fn(() => fakeContext) as unknown as typeof HTMLCanvasElement.prototype.getContext;
}
