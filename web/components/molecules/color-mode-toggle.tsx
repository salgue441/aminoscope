"use client";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

export type ColorMode = "constraint" | "chain";

const OPTIONS: { value: ColorMode; label: string }[] = [
  { value: "constraint", label: "Constraint" },
  { value: "chain", label: "Chain position" },
];

export function ColorModeToggle({ value, onChange }: { value: ColorMode; onChange: (mode: ColorMode) => void }) {
  return (
    <ToggleGroup
      aria-label="Colour by"
      variant="outline"
      value={[value]}
      onValueChange={(next) => {
        const [mode] = next.filter((m) => m !== value);
        if (mode) onChange(mode as ColorMode);
      }}
    >
      {OPTIONS.map((o) => (
        <ToggleGroupItem key={o.value} value={o.value}>
          {o.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}
