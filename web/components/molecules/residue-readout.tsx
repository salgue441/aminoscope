import { residueLabel } from "@/lib/format";

interface Props {
  sequence: string;
  residueNumbers: number[];
  index: number | null;
  /** Rank of the residue's constraint within the protein, 0 to 1. */
  constraint: number | undefined;
}

export function ResidueReadout({ sequence, residueNumbers, index, constraint }: Props) {
  if (index === null) {
    return <p className="text-sm text-muted-foreground">Hover the chain to read a residue.</p>;
  }
  const label = `${sequence[index]}${residueNumbers[index] ?? index + 1}`;
  return (
    <div aria-live="polite" className="flex items-baseline gap-4">
      <span className="font-heading text-2xl font-semibold">{label || residueLabel(sequence, index)}</span>
      {constraint === undefined ? null : (
        <span className="text-sm text-muted-foreground">
          more constrained than <span className="font-medium text-foreground tabular-nums">{Math.round(constraint * 100)}%</span>{" "}
          of this protein
        </span>
      )}
    </div>
  );
}
