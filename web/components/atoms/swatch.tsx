export function Swatch({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-xs text-muted-foreground">
      <span data-swatch className="size-3 rounded-full" style={{ backgroundColor: color }} />
      {label}
    </span>
  );
}
