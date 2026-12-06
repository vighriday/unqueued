interface FitMeterProps {
  floor: number;
  upper: number;
  coverage: number;
  compact?: boolean;
}

/**
 * Supported fit floor, the unknown headroom above it, and evidence coverage.
 * It shows bounds from evidence, not a probability of getting hired.
 */
export function FitMeter({ floor, upper, coverage, compact = false }: FitMeterProps) {
  const lo = Math.round(floor);
  const hi = Math.round(upper);
  const cov = Math.round(coverage);
  const label = `${lo} supported fit, could be up to ${hi} if unknowns resolve; ${cov}% of the score is backed by evidence`;
  return (
    <div className={`flex flex-col ${compact ? 'gap-unit-1' : 'gap-unit-1.5'}`} title={label}>
      <div className="flex items-baseline gap-unit-1.5">
        <span className={`font-display ${compact ? 'text-[1.5rem]' : 'text-[1.875rem]'} leading-none text-light-primary tabular-nums`}>{lo}</span>
        <span className="font-mono text-mono-sm text-light-on-surface-variant">supported fit</span>
      </div>
      <div className="relative h-1.5 w-full min-w-[120px] rounded-full bg-light-surface-container overflow-hidden" role="img" aria-label={label}>
        <div className="absolute inset-y-0 left-0 bg-light-primary rounded-full" style={{ width: `${lo}%` }} />
        <div
          className="absolute inset-y-0 bg-light-primary/25"
          style={{ left: `${lo}%`, width: `${Math.max(0, hi - lo)}%` }}
        />
      </div>
      <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
        range {lo}–{hi} · {cov}% evidence coverage
      </span>
    </div>
  );
}
