import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useWorkspace } from '../state/workspaceContext';

function FeatureRow({
  label,
  weight,
  score,
  known,
  knownWeight,
}: {
  label: string;
  weight: number;
  score: number | null;
  known: boolean;
  knownWeight?: number | null;
}) {
  const effectiveWeight = knownWeight ?? weight;
  const pts = known && score !== null ? (effectiveWeight * score).toFixed(1) : null;
  return (
    <div className="flex flex-col gap-unit-1">
      <div className="flex justify-between text-body-sm">
        <span>{label}</span>
        {known && pts !== null ? (
          <span className="font-mono text-light-primary">
            {pts} / {effectiveWeight}
          </span>
        ) : (
          <span className="font-mono text-light-on-surface-variant">Unknown ({weight}w open)</span>
        )}
      </div>
      <div className="h-1.5 w-full rounded bg-light-surface-container overflow-hidden">
        <div
          className={`h-full ${known ? 'bg-light-primary' : 'bg-light-outline-variant'}`}
          style={{ width: `${known && score !== null ? Math.round(score * 100) : 0}%` }}
        />
      </div>
    </div>
  );
}

export function MatchDrawer() {
  const { activeDrawerMatch, setActiveDrawerMatch } = useWorkspace();

  useEffect(() => {
    if (!activeDrawerMatch) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setActiveDrawerMatch(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeDrawerMatch, setActiveDrawerMatch]);

  if (!activeDrawerMatch) return null;

  const m = activeDrawerMatch;
  return (
    <div
      className="fixed inset-0 z-50 bg-obsidian/40 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="drawer-title"
      onClick={() => setActiveDrawerMatch(null)}
    >
      <div
        className="w-full max-w-lg bg-light-surface-container-low border-l border-light-outline-variant p-unit-6 sm:p-unit-8 overflow-y-auto flex flex-col gap-unit-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-unit-4 border-b border-light-outline-variant pb-unit-4">
          <div>
            <span className="font-mono text-mono-sm text-light-primary block">EXPLAINABLE MATCH BREAKDOWN</span>
            <h2 id="drawer-title" className="font-headline text-headline-md text-light-on-surface mt-unit-1">
              {m.founderName} · {m.companyName}
            </h2>
            <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">
              {m.founderRole} · {m.city} · {m.sector}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setActiveDrawerMatch(null)}
            aria-label="Close match breakdown"
            className="p-unit-2 rounded border border-light-outline-variant hover:bg-light-surface-container"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              close
            </span>
          </button>
        </div>

        <div className="grid grid-cols-3 gap-unit-3">
          <div className="p-unit-3 rounded bg-light-surface border border-light-outline-variant">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block">Floor</span>
            <span className="font-mono text-title-lg text-light-primary">{m.floor.toFixed(1)}/100</span>
          </div>
          <div className="p-unit-3 rounded bg-light-surface border border-light-outline-variant">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block">Coverage</span>
            <span className="font-mono text-title-lg">{Math.round(m.coverage)}%</span>
          </div>
          <div className="p-unit-3 rounded bg-light-surface border border-light-outline-variant">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block">Range</span>
            <span className="font-mono text-title-lg">
              {m.displayFloor}–{m.displayUpper}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-unit-3 font-body">
          <FeatureRow label="Skills & role (35%)" {...m.features.skillsAndRole} />
          <FeatureRow label="Projects & semantic fit (30%)" {...m.features.projectRelevance} />
          <FeatureRow label="Opportunity timing (15%)" {...m.features.timing} />
          <FeatureRow label="Preference alignment (15%)" {...m.features.preferences} />
          <FeatureRow label="Verified common ground (5%)" {...m.features.commonGround} />
        </div>

        {m.commonGround.length > 0 && (
          <div className="p-unit-4 rounded bg-success-container/40 text-on-success-container text-body-sm">
            <strong className="block mb-unit-1">Common ground</strong>
            <ul className="list-disc pl-unit-4">
              {m.commonGround.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
        )}

        {m.hardUnknownFlags.length > 0 && (
          <div className="p-unit-4 rounded bg-warning-container/60 text-on-warning-container text-body-sm">
            <strong className="block mb-unit-1">Unverified hard preferences</strong>
            <ul className="list-disc pl-unit-4">
              {m.hardUnknownFlags.map((flag) => (
                <li key={flag}>{flag}</li>
              ))}
            </ul>
          </div>
        )}

        <p className="font-body text-body-sm text-light-on-surface-variant bg-light-surface-container p-unit-4 rounded">
          Supported evidence bounds, not a hiring probability. Unknown attributes stay explicit rather than collapsing to zero.
        </p>

        <div className="mt-auto flex gap-unit-3">
          <Link
            to={`/people/${m.affiliationId}`}
            onClick={() => setActiveDrawerMatch(null)}
            className="flex-1 text-center px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md"
          >
            Open founder dossier
          </Link>
          <Link
            to={`/drafts/${m.affiliationId}`}
            onClick={() => setActiveDrawerMatch(null)}
            className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md"
          >
            Draft note
          </Link>
        </div>
      </div>
    </div>
  );
}
