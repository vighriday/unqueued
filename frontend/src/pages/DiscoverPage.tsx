import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';

const CONTACT_BADGE: Record<string, string> = {
  published_named: 'bg-success-container text-on-success-container',
  published_shared: 'bg-info-container text-on-info-container',
  unresolved: 'bg-unknown-container text-on-unknown-container',
  invalid: 'bg-error-container text-on-error-container',
};

export function DiscoverPage() {
  const {
    candidateName,
    profileMode,
    facts,
    filters,
    updateFilters,
    matches,
    matchesLoading,
    matchesError,
    runMatches,
    setActiveDrawerMatch,
  } = useWorkspace();

  const [query, setQuery] = useState('');

  useEffect(() => {
    void runMatches();
  }, [filters.city, filters.nonBengaluruOnly, filters.nonYcOnly, filters.limit]);

  const visibleResults = (matches?.results ?? []).filter((item) => {
    if (!query.trim()) return true;
    const q = query.trim().toLowerCase();
    return (
      item.companyName.toLowerCase().includes(q) ||
      item.founderName.toLowerCase().includes(q) ||
      item.sector.toLowerCase().includes(q) ||
      item.city.toLowerCase().includes(q)
    );
  });

  return (
    <WorkspaceLayout breadcrumb="Workspace / Discover" stagePill="Stage 2: Ranked Feed">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-end justify-between gap-unit-4">
          <div>
            <h1 className="font-headline text-headline-lg">
              Ranked opportunities for {candidateName}
            </h1>
            <p className="font-mono text-mono-sm text-light-on-surface-variant mt-unit-1">
              {profileMode === 'sample' ? 'Sample profile' : 'Custom profile'} ·{' '}
              {facts.skills.length} skills · {facts.projects.length} projects ·{' '}
              {matches ? (
                <>
                  Mode: <strong className="text-light-primary">{matches.mode}</strong> · Release {matches.catalogRelease}
                </>
              ) : (
                'Connecting to catalog...'
              )}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void runMatches()}
            disabled={matchesLoading}
            className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-60"
          >
            {matchesLoading ? 'Ranking...' : 'Refresh matches'}
          </button>
        </div>

        {/* Filters */}
        <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-4 flex flex-wrap items-center gap-unit-3">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search startup, founder, sector..."
            className="flex-1 min-w-[200px] rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
          />
          <select
            value={filters.city || ''}
            onChange={(e) => updateFilters({ ...filters, city: e.target.value || null })}
            className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
          >
            <option value="">All cities</option>
            <option value="Bengaluru">Bengaluru</option>
            <option value="Hyderabad">Hyderabad</option>
            <option value="Mumbai">Mumbai</option>
            <option value="Pune">Pune</option>
            <option value="Chennai">Chennai</option>
            <option value="Noida">Noida</option>
            <option value="Gurugram">Gurugram</option>
            <option value="New Delhi">New Delhi</option>
          </select>
          <label className="inline-flex items-center gap-unit-2 font-label text-label-sm cursor-pointer">
            <input
              type="checkbox"
              checked={Boolean(filters.nonBengaluruOnly)}
              onChange={(e) => updateFilters({ ...filters, nonBengaluruOnly: e.target.checked })}
              className="rounded border-light-outline text-light-primary"
            />
            <span>Non-Bengaluru only</span>
          </label>
          <label className="inline-flex items-center gap-unit-2 font-label text-label-sm cursor-pointer">
            <input
              type="checkbox"
              checked={Boolean(filters.nonYcOnly)}
              onChange={(e) => updateFilters({ ...filters, nonYcOnly: e.target.checked })}
              className="rounded border-light-outline text-light-primary"
            />
            <span>Non-YC only</span>
          </label>
        </div>

        {matchesError && (
          <div className="p-unit-6 rounded-md bg-error-container/50 text-on-error-container border border-error/30">
            <strong className="block font-title text-title-md">Unable to reach matching API</strong>
            <p className="font-body text-body-sm mt-unit-1">{matchesError}</p>
          </div>
        )}

        {!matchesLoading && !matchesError && visibleResults.length === 0 && (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center">
            <h2 className="font-title text-title-lg">No matching founders</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">
              Hard preferences and filters are never silently relaxed. Clear filters or confirm additional profile skills.
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-6">
          {visibleResults.map((p) => (
            <article
              key={p.affiliationId}
              className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col justify-between gap-unit-4"
            >
              <div className="flex justify-between gap-unit-4">
                <div>
                  <h2 className="font-title text-title-lg">{p.founderName}</h2>
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    {p.founderRole} · <strong>{p.companyName}</strong> ({p.city})
                  </p>
                  <div className="flex flex-wrap gap-unit-1.5 mt-unit-2">
                    <span className="px-unit-2 py-unit-0.5 rounded bg-light-surface-container font-mono text-mono-sm">
                      {p.sector}
                    </span>
                    <span
                      className={`px-unit-2 py-unit-0.5 rounded font-mono text-mono-sm ${
                        CONTACT_BADGE[p.contactCategory] || CONTACT_BADGE.unresolved
                      }`}
                    >
                      {p.contactCategory.replace('_', ' ')}
                    </span>
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <span className="font-mono text-mono-md text-light-primary block">
                    {p.displayFloor} fit
                  </span>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant block">
                    Range {p.displayFloor}–{p.displayUpper}
                  </span>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant">
                    Cov {Math.round(p.coverage)}%
                  </span>
                </div>
              </div>

              <ul className="list-disc pl-unit-4 font-body text-body-sm flex flex-col gap-unit-1">
                {p.reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>

              {p.commonGround.length > 0 && (
                <div className="flex flex-wrap gap-unit-1.5">
                  {p.commonGround.map((cg) => (
                    <span key={cg} className="px-unit-2.5 py-unit-0.5 rounded-full bg-success-container/50 text-on-success-container font-mono text-mono-sm">
                      {cg}
                    </span>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between pt-unit-3 border-t border-light-outline-variant">
                <button
                  type="button"
                  onClick={() => setActiveDrawerMatch(p)}
                  className="font-label text-label-md text-light-primary hover:underline"
                >
                  Explain fit
                </button>
                <div className="flex gap-unit-2">
                  <Link
                    to={`/people/${p.affiliationId}`}
                    className="px-unit-3.5 py-unit-1.5 rounded border border-light-outline-variant font-label text-label-sm"
                  >
                    Dossier
                  </Link>
                  <Link
                    to={`/drafts/${p.affiliationId}`}
                    className="px-unit-4 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
                  >
                    Draft note
                  </Link>
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>
    </WorkspaceLayout>
  );
}
