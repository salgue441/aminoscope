import { RAMP_CSS } from "@/lib/color";

interface Props {
  low: string;
  high: string;
  description: string;
}

export function RampLegend({ low, high, description }: Props) {
  return (
    <div className="w-full max-w-xs">
      <div
        role="img"
        aria-label={`${description}, from ${low} to ${high}`}
        className="h-2.5 w-full rounded-full"
        style={{ backgroundImage: RAMP_CSS }}
      />
      <div className="mt-1.5 flex justify-between text-xs text-muted-foreground">
        <span>{low}</span>
        <span>{high}</span>
      </div>
    </div>
  );
}
