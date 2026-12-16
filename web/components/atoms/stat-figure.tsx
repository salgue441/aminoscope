export function StatFigure({ value, label }: { value: string; label: string }) {
  return (
    <div>
      <div className="font-heading text-3xl font-semibold tabular-nums tracking-tight">{value}</div>
      <div className="mt-0.5 text-sm text-muted-foreground">{label}</div>
    </div>
  );
}
