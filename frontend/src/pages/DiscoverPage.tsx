import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { api } from '../services/api';
import { useWorkspace } from '../state/workspaceContext';
import type { MatchesResponse } from '../types/api';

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
    profileVersion,
    facts,
    preferences,
    filters,
    updateFilters,
    matches,
    matchesLoading,
    matchesError,
    runMatches,
    setActiveDrawerMatch,
  } = useWorkspace();

  const [query, setQuery] = useState('');
  const [staticReplay, setStaticReplay] = useState<MatchesResponse | null>(null);

  useEffect(() => {
    setStaticReplay(null);
    void runMatches();
  }, [filters.city, filters.sector, filters.nonBengaluruOnly, filters.nonYcOnly, filters.limit]);

  const activeData = staticReplay ?? matches;

  const activateStaticReplay = async () => {
    const resp = await api.staticFallback.postMatches({
      profileVersion,
      confirmedFacts: facts,
      preferences,
      filters,
    });
    setStaticReplay(resp);
  };

  const visibleResults = (activeData?.results ?? []).filter((item) => {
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
              {activeData ? (
                <>
                  Mode: <strong className="text-light-primary">{activeData.mode}</strong> · Release {activeData.catalogRelease}
                </>
              ) : (
                'Connecting to catalog...'
              )}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setStaticReplay(null);
              void runMatches();
            }}
            disabled={matchesLoading}
            className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-60"
          >
            {matchesLoading ? 'Ranking...' : 'Refresh matches'}
          </button>
        </div>

        {staticReplay && (
          <div className="p-unit-3 rounded bg-warning-container/70 text-on-warning-container font-mono text-mono-sm">
            Static Replay Mode active (client-side lexical fallback; start local backend for FastEmbed semantic ranking and `.eml` capture).
          </div>
        )}

        {/* Filters */}
        <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-4 flex flex-wrap items-center gap-unit-3">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search startup, founder, sector..."
            className="flex-1 min-w-[180px] rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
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
          <select
            value={filters.sector || ''}
            onChange={(e) => updateFilters({ ...filters, sector: e.target.value || null })}
            className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
          >
            <option value="">All sectors</option>
            <option value="AI">AI &amp; Dev Tools</option>
            <option value="Fintech">Fintech &amp; FinOps</option>
            <option value="Voice">Voice &amp; Speech AI</option>
            <option value="Cloud">Cloud &amp; Edge</option>
            <option value="Climate">Climate &amp; EV</option>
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

        {matchesError && !staticReplay && (
          <div className="p-unit-6 rounded-md bg-error-container/50 text-on-error-container border border-error/30 flex flex-wrap items-center justify-between gap-unit-4">
            <div>
              <strong className="block font-title text-title-md">Unable to reach matching API</strong>
              <p className="font-body text-body-sm mt-unit-1">{matchesError}</p>
            </div>
            <button
              type="button"
              onClick={() => void activateStaticReplay()}
              className="px-unit-4 py-unit-2 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface"
            >
              Load static replay snapshot
            </button>
          </div>
        )}

        {!matchesLoading && !matchesError && visibleResults.length === 0 && (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">No matching founders</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Hard preferences and active filters are never silently relaxed. Clear filters or review your profile constraints.
            </p>
            <button
              type="button"
              onClick={() => {
                setQuery('');
                updateFilters({ city: null, sector: null, nonBengaluruOnly: false, nonYcOnly: false, limit: 15 });
              }}
              className="px-unit-4 py-unit-2 rounded border border-light-outline-variant font-label text-label-sm"
            >
              Clear filters
            </button>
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

              {p.hardUnknownFlags.length > 0 && (
                <div className="p-unit-2.5 rounded bg-warning-container/60 text-on-warning-container font-mono text-mono-sm">
                  {p.hardUnknownFlags.join(' · ')}
                </div>
              )}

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
