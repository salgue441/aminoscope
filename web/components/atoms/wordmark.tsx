export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg aria-hidden="true" viewBox="0 0 24 24" className="size-6" fill="none">
        <circle cx="12" cy="12" r="10.5" stroke="currentColor" strokeWidth="1.5" />
        <path
          d="M5.5 14.5c2.2-5.2 4.2-6.3 6.1-3.2 1.7 2.8 3.4 2.2 6.9-2.8"
          stroke="var(--stain-deep)"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
      <span className="font-heading text-lg font-semibold tracking-tight">Aminoscope</span>
    </span>
  );
}
