import type { ReactNode } from "react";

interface Props {
  controls: ReactNode;
  stage: ReactNode;
  readout: ReactNode;
}

/** Controls in a narrow column beside a large stage; they stack on small screens. */
export function WorkbenchTemplate({ controls, stage, readout }: Props) {
  return (
    <div className="grid gap-x-12 gap-y-8 lg:grid-cols-[19rem_minmax(0,1fr)]">
      <section aria-label="Controls" className="space-y-8 lg:order-1">
        {controls}
      </section>
      <div className="space-y-5 lg:order-2">
        <section aria-label="Viewer" className="flex justify-center lg:justify-start">
          {stage}
        </section>
        <div className="min-h-9">{readout}</div>
      </div>
    </div>
  );
}
