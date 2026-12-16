"use client";

import { ErrorNotice } from "@/components/molecules/error-notice";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto max-w-2xl px-5 py-12">
      <ErrorNotice title="Something went wrong" message="The page failed to render." onRetry={reset} />
    </div>
  );
}
