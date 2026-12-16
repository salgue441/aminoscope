"use client";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import type { ProteinSummary } from "@/lib/types";

interface Props {
  proteins: ProteinSummary[];
  value: string;
  onChange: (name: string) => void;
}

export function ProteinPicker({ proteins, value, onChange }: Props) {
  const selected = proteins.find((p) => p.name === value);
  return (
    <div className="space-y-2">
      <ToggleGroup
        aria-label="Protein"
        variant="outline"
        value={[value]}
        onValueChange={(next) => {
          const [name] = next.filter((n) => n !== value);
          if (name) onChange(name);
        }}
      >
        {proteins.map((p) => (
          <ToggleGroupItem key={p.name} value={p.name} aria-label={`${p.name}, ${p.title}`}>
            {p.name}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      {selected ? (
        <p className="text-sm leading-snug">
          <span className="block font-medium">{selected.title}</span>
          <span className="text-muted-foreground">{selected.length} residues</span>
        </p>
      ) : null}
    </div>
  );
}
