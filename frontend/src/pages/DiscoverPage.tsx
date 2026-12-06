import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { FitMeter } from '../components/FitMeter';
import { TierChip } from '../components/TierChip';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { HUBS } from '../lib/geo';
import { CONTACT_LABEL, rankModeLabel } from '../lib/labels';
import { api } from '../services/api';
import { DEFAULT_FILTERS, useWorkspace } from '../state/workspaceContext';
import type { MatchesResponse, MatchResultItem } from '../types/api';

/** Theme filters; each is offered only when it matches at least one catalog sector. */
const THEMES = ['AI', 'Fintech', 'Voice', 'Developer Tools', 'Cloud', 'SaaS', 'Climate', 'HealthTech', 'Logistics', 'PropTech'];

const words = (text: string) => text.toLowerCase().match(/[a-z0-9][a-z0-9.+#-]*/g) ?? [];
const themeMatches = (theme: string, sector: string) => {
  const have = new Set(words(sector));
  return words(theme).every((w) => have.has(w));
};

const CONTACT_BADGE: Record<string, string> = {
  published_named: 'bg-success-container text-on-success-container',
  published_shared: 'bg-info-container text-on-info-container',
  unresolved: 'bg-unknown-container text-on-unknown-container',
  invalid: 'bg-error-container text-on-error-container',
};

interface CompanyGroup {
  companyId: string;
  lead: MatchResultItem;
  others: MatchResultItem[];
  rank: number;
}

function groupByCompany(results: MatchResultItem[]): CompanyGroup[] {
  const groups: CompanyGroup[] = [];
  const index = new Map<string, CompanyGroup>();
  for (const item of results) {
    const existing = index.get(item.companyId);
    if (existing) existing.others.push(item);
    else {
      const group = { companyId: item.companyId, lead: item, others: [], rank: groups.length + 1 };
      index.set(item.companyId, group);
      groups.push(group);
    }
  }
  return groups;
}

function SkeletonCard() {
  return (
    <div className="h-64 rounded-md bg-light-surface-container-low border border-light-outline-variant p-unit-6 flex flex-col gap-unit-3 animate-pulse" aria-hidden="true">
      <div className="h-5 w-1/2 rounded bg-light-surface-container" />
      <div className="h-4 w-1/3 rounded bg-light-surface-container" />
      <div className="h-3 w-full rounded bg-light-surface-container mt-unit-4" />
      <div className="h-3 w-5/6 rounded bg-light-surface-container" />
      <div className="h-3 w-2/3 rounded bg-light-surface-container" />
    </div>
  );
}

function MatchCard({ group, onExplain }: { group: CompanyGroup; onExplain: (m: MatchResultItem) => void }) {
  const { shortlist, toggleShortlist, draftsByAff } = useWorkspace();
  const [showOthers, setShowOthers] = useState(false);
  const p = group.lead;
  const starred = shortlist.includes(p.affiliationId);
  const hasDraft = Boolean(draftsByAff[p.affiliationId]);
  const whyFit = p.reasons.filter((r) => r !== p.whyNow);

  return (
    <article className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-5 sm:p-unit-6 flex flex-col gap-unit-4 hover:border-light-primary/50 transition-colors">
      <div className="flex flex-wrap justify-between gap-unit-4">
        <div className="min-w-0 flex gap-unit-3">
          <span className="font-mono text-mono-sm text-light-on-surface-variant pt-unit-1 tabular-nums" aria-label={`Rank ${group.rank}`}>
            #{group.rank}
          </span>
          <div className="min-w-0">
            <h2 className="font-title text-title-lg">
              <Link to={`/people/${p.affiliationId}`} className="hover:text-light-primary">
                {p.founderName}
              </Link>
            </h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              {p.founderRole} · <strong className="text-light-on-surface">{p.companyName}</strong> · {p.city}
            </p>
            <div className="flex flex-wrap gap-unit-1.5 mt-unit-2">
              <span className="px-unit-2 py-unit-0.5 rounded bg-light-surface-container font-mono text-mono-sm">{p.sector}</span>
              <span className="px-unit-2 py-unit-0.5 rounded bg-light-surface-container font-mono text-mono-sm">{p.stage ?? 'Stage unknown'}</span>
              {p.contactTier ? (
                <TierChip tier={p.contactTier} />
              ) : (
                <span
                  className={`px-unit-2 py-unit-0.5 rounded font-mono text-mono-sm ${CONTACT_BADGE[p.contactCategory] ?? CONTACT_BADGE.unresolved}`}
                  title={CONTACT_LABEL[p.contactCategory].detail}
                >
                  {CONTACT_LABEL[p.contactCategory].label}
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="flex items-start gap-unit-3">
          <div className="w-[170px]">
            <FitMeter floor={p.floor} upper={p.upper} coverage={p.coverage} compact />
          </div>
          <button
            type="button"
            onClick={() => toggleShortlist(p.affiliationId)}
            aria-pressed={starred}
            aria-label={starred ? `Remove ${p.founderName} from shortlist` : `Add ${p.founderName} to shortlist`}
            className={`p-unit-1.5 rounded border ${starred ? 'border-light-primary text-light-primary bg-light-primary-container/40' : 'border-light-outline-variant text-light-on-surface-variant hover:text-light-primary'}`}
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true" style={{ fontVariationSettings: `'FILL' ${starred ? 1 : 0}` }}>
              star
            </span>
          </button>
        </div>
      </div>

      <dl className="grid grid-cols-1 md:grid-cols-3 gap-unit-4 font-body text-body-sm">
        <div>
          <dt className="font-mono text-mono-sm text-light-primary mb-unit-1">WHY FIT</dt>
          <dd>
            {whyFit.length > 0 ? (
              <ul className="flex flex-col gap-unit-1">
                {whyFit.slice(0, 3).map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            ) : (
              <span className="text-light-on-surface-variant">Add skills or a project to see why.</span>
            )}
          </dd>
        </div>
        <div>
          <dt className="font-mono text-mono-sm text-light-primary mb-unit-1">WHY NOW</dt>
          <dd className={p.whyNow ? '' : 'text-light-on-surface-variant'}>
            {p.whyNow ?? 'No fresh dated signal: an exploratory note.'}
          </dd>
        </div>
        <div>
          <dt className="font-mono text-mono-sm text-light-primary mb-unit-1">COMMON GROUND</dt>
          <dd>
            {p.commonGround.length > 0 ? (
              <ul className="flex flex-wrap gap-unit-1.5">
                {p.commonGround.map((cg) => (
                  <li key={cg} className="px-unit-2 py-unit-0.5 rounded-full bg-success-container/60 text-on-success-container font-mono text-mono-sm">
                    {cg.replace(/^.*?: /, '')}
                  </li>
                ))}
              </ul>
            ) : (
              <span className="text-light-on-surface-variant">None verified. We never assume shared background.</span>
            )}
          </dd>
        </div>
      </dl>

      {p.hardUnknownFlags.length > 0 && (
        <p className="p-unit-2.5 rounded bg-warning-container/60 text-on-warning-container font-mono text-mono-sm">
          Unverified hard preference: {p.hardUnknownFlags.join(' · ')}
        </p>
      )}

      {group.others.length > 0 && (
        <div className="border-t border-light-outline-variant pt-unit-3">
          <button
            type="button"
            onClick={() => setShowOthers((v) => !v)}
            aria-expanded={showOthers}
            className="font-label text-label-md text-light-on-surface-variant hover:text-light-primary"
          >
            {showOthers ? 'Hide' : 'Show'} {group.others.length} other founder{group.others.length === 1 ? '' : 's'} at {p.companyName}
          </button>
          {showOthers && (
            <ul className="mt-unit-2 flex flex-col gap-unit-2">
              {group.others.map((o) => (
                <li key={o.affiliationId} className="flex flex-wrap items-center justify-between gap-unit-2 p-unit-3 rounded bg-light-surface border border-light-outline-variant">
                  <span className="font-body text-body-sm">
                    <strong>{o.founderName}</strong> · {o.founderRole}
                    <span className="font-mono text-mono-sm text-light-on-surface-variant"> · fit {o.displayFloor}</span>
                  </span>
                  <span className="flex gap-unit-2">
                    <Link to={`/people/${o.affiliationId}`} className="font-label text-label-sm text-light-primary hover:underline">
                      Dossier
                    </Link>
                    <Link to={`/drafts/${o.affiliationId}`} className="font-label text-label-sm text-light-primary hover:underline">
                      Draft
                    </Link>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-unit-3 pt-unit-3 border-t border-light-outline-variant">
        <button type="button" onClick={() => onExplain(p)} className="font-label text-label-md text-light-primary hover:underline">
          Explain fit
        </button>
        <div className="flex gap-unit-2">
          <Link to={`/people/${p.affiliationId}`} className="px-unit-3.5 py-unit-1.5 rounded border border-light-outline-variant font-label text-label-sm hover:bg-light-surface-container">
            Dossier
          </Link>
          <Link to={`/drafts/${p.affiliationId}`} className="px-unit-4 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm">
            {hasDraft ? 'Continue draft' : 'Draft note'}
          </Link>
        </div>
      </div>
    </article>
  );
}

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
    shortlist,
    loadSampleProfile,
  } = useWorkspace();
  const { companies } = useCatalogCompanies();
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = useState('');
  const [grouped, setGrouped] = useState(true);
  const [shortlistOnly, setShortlistOnly] = useState(false);
  const [staticReplay, setStaticReplay] = useState<MatchesResponse | null>(null);
  const profileEmpty = facts.skills.length === 0 && facts.projects.length === 0;

  // Deep links (e.g. from the hub map) set filters once on arrival.
  useEffect(() => {
    const hub = searchParams.get('hub');
    const theme = searchParams.get('theme');
    if (hub !== null || theme !== null) {
      updateFilters({ ...filters, hub: hub || null, sector: theme || null, city: null });
    }
    // Apply deep-link filters once on arrival; later changes come from the filter UI.
  }, []);

  useEffect(() => {
    setStaticReplay(null);
    if (!profileEmpty) void runMatches();
    const next = new URLSearchParams();
    if (filters.hub) next.set('hub', filters.hub);
    if (filters.sector) next.set('theme', filters.sector);
    setSearchParams(next, { replace: true });
    // Re-rank only when a filter field or the profile revision changes.
  }, [filters.hub, filters.sector, filters.nonBengaluruOnly, filters.nonYcOnly, filters.limit, profileVersion]);

  const activeData = staticReplay ?? matches;
  const hubCounts = useMemo(() => {
    const out: Record<string, number> = {};
    for (const c of companies) out[c.hub] = (out[c.hub] ?? 0) + 1;
    return out;
  }, [companies]);
  const themes = useMemo(
    () =>
      THEMES.map((t) => ({ theme: t, count: companies.filter((c) => themeMatches(t, c.sector)).length })).filter(
        (t) => companies.length === 0 || t.count > 0,
      ),
    [companies],
  );

  const visible = (activeData?.results ?? []).filter((item) => {
    if (shortlistOnly && !shortlist.includes(item.affiliationId)) return false;
    if (!query.trim()) return true;
    const q = query.trim().toLowerCase();
    return [item.companyName, item.founderName, item.sector, item.city].some((v) => v.toLowerCase().includes(q));
  });
  const groups = grouped
    ? groupByCompany(visible)
    : visible.map((item, i) => ({ companyId: item.affiliationId, lead: item, others: [], rank: i + 1 }));

  const activateStaticReplay = async () => {
    const resp = await api.staticFallback.postMatches({ profileVersion, confirmedFacts: facts, preferences, filters });
    setStaticReplay(resp);
  };

  const filtersActive =
    Boolean(filters.hub || filters.sector || filters.city || filters.nonBengaluruOnly || filters.nonYcOnly) ||
    shortlistOnly ||
    Boolean(query.trim());
  const clearFilters = () => {
    setQuery('');
    setShortlistOnly(false);
    updateFilters(DEFAULT_FILTERS);
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Discover" stagePill="Step 2 · Ranked feed">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-end justify-between gap-unit-4">
          <div className="min-w-0">
            <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg">
              {candidateName.trim() ? `Ranked for ${candidateName.trim().split(/\s+/)[0]}` : 'Your ranked founders'}
            </h1>
            <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">
              {profileMode === 'sample' ? 'Sample profile' : 'Your profile'} · {facts.skills.length} skills · {facts.projects.length} projects ·{' '}
              <Link to="/profile" className="text-light-primary hover:underline">
                edit
              </Link>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-unit-3">
            {activeData && (
              <span
                className={`px-unit-2.5 py-unit-1 rounded-full font-mono text-mono-sm ${
                  activeData.mode === 'hybrid_semantic' ? 'bg-success-container text-on-success-container' : 'bg-info-container text-on-info-container'
                }`}
                title={activeData.modeReason ?? `Catalog ${activeData.catalogRelease}`}
              >
                {staticReplay ? 'Snapshot replay' : rankModeLabel(activeData.mode)} · {activeData.totalEligible} eligible
              </span>
            )}
            <button
              type="button"
              onClick={() => {
                setStaticReplay(null);
                void runMatches();
              }}
              disabled={matchesLoading || profileEmpty}
              className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-60"
            >
              {matchesLoading ? 'Ranking…' : 'Refresh'}
            </button>
          </div>
        </div>

        {activeData?.modeReason && !staticReplay && (
          <p className="p-unit-3 rounded bg-info-container/60 text-on-info-container font-body text-body-sm" role="status">
            {activeData.modeReason} Scores use keyword overlap for project relevance until the model is back.
          </p>
        )}
        {staticReplay && (
          <p className="p-unit-3 rounded bg-warning-container/70 text-on-warning-container font-body text-body-sm" role="status">
            Snapshot replay: ranked in your browser from the bundled catalog using tags and timing only. Start the backend
            for semantic ranking, drafts and capture.
          </p>
        )}

        <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-4 flex flex-col gap-unit-3">
          <div className="flex flex-wrap items-end gap-unit-3">
            <label className="flex-1 min-w-[200px] flex flex-col gap-unit-1">
              <span className="font-label text-label-sm text-light-on-surface-variant">Search results</span>
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Startup, founder, sector or city"
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
            </label>
            <label className="flex flex-col gap-unit-1">
              <span className="font-label text-label-sm text-light-on-surface-variant">Hub</span>
              <select
                value={filters.hub || ''}
                onChange={(e) => updateFilters({ ...filters, hub: e.target.value || null, city: null })}
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              >
                <option value="">All hubs</option>
                {HUBS.map((h) => (
                  <option key={h.name} value={h.name}>
                    {h.name}
                    {hubCounts[h.name] ? ` (${hubCounts[h.name]})` : ''}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-unit-1">
              <span className="font-label text-label-sm text-light-on-surface-variant">Theme</span>
              <select
                value={filters.sector || ''}
                onChange={(e) => updateFilters({ ...filters, sector: e.target.value || null })}
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              >
                <option value="">All themes</option>
                {themes.map((t) => (
                  <option key={t.theme} value={t.theme}>
                    {t.theme}
                    {t.count ? ` (${t.count})` : ''}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="flex flex-wrap items-center gap-x-unit-5 gap-y-unit-2 font-label text-label-sm">
            {[
              { label: 'Outside Bengaluru', checked: Boolean(filters.nonBengaluruOnly), set: (v: boolean) => updateFilters({ ...filters, nonBengaluruOnly: v }) },
              { label: 'Exclude YC companies', checked: Boolean(filters.nonYcOnly), set: (v: boolean) => updateFilters({ ...filters, nonYcOnly: v }) },
              { label: `Shortlisted only (${shortlist.length})`, checked: shortlistOnly, set: setShortlistOnly },
              { label: 'Group founders by company', checked: grouped, set: setGrouped },
            ].map((opt) => (
              <label key={opt.label} className="inline-flex items-center gap-unit-2 cursor-pointer">
                <input type="checkbox" checked={opt.checked} onChange={(e) => opt.set(e.target.checked)} className="rounded-[4px] border-light-outline text-light-primary" />
                <span>{opt.label}</span>
              </label>
            ))}
            {filtersActive && (
              <button type="button" onClick={clearFilters} className="ml-auto text-light-primary hover:underline">
                Clear filters
              </button>
            )}
          </div>
        </div>

        <p className="font-body text-body-sm text-light-on-surface-variant">
          Only your confirmed facts and preferences are sent to the matching API; your CV file never leaves the browser.
        </p>

        {profileEmpty && (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">Add a few facts to rank founders</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Confirm at least one skill or project from your CV, or try the sample candidate.
            </p>
            <div className="flex flex-wrap justify-center gap-unit-3">
              <Link to="/profile" className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm">
                Build my profile
              </Link>
              <button type="button" onClick={loadSampleProfile} className="px-unit-4 py-unit-2 rounded border border-light-outline-variant font-label text-label-sm">
                Use sample profile
              </button>
            </div>
          </div>
        )}

        {matchesError && !staticReplay && !profileEmpty && (
          <div className="p-unit-6 rounded-md bg-error-container/50 text-on-error-container border border-error/30 flex flex-wrap items-center justify-between gap-unit-4" role="alert">
            <div>
              <strong className="block font-title text-title-md">Couldn&apos;t reach the matching service</strong>
              <p className="font-body text-body-sm mt-unit-1">{matchesError}</p>
            </div>
            <div className="flex gap-unit-2">
              <button type="button" onClick={() => void runMatches()} className="px-unit-4 py-unit-2 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
                Try again
              </button>
              <button type="button" onClick={() => void activateStaticReplay()} className="px-unit-4 py-unit-2 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
                Use snapshot replay
              </button>
            </div>
          </div>
        )}

        {matchesLoading && !activeData && (
          <div className="grid grid-cols-1 gap-unit-4" aria-busy="true" aria-label="Ranking founders">
            {[0, 1, 2].map((i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        )}

        {activeData && !profileEmpty && groups.length === 0 && (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">No founders match these filters</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Hard preferences and filters are never relaxed silently. Clear filters or loosen a hard preference in your profile.
            </p>
            <button type="button" onClick={clearFilters} className="px-unit-4 py-unit-2 rounded border border-light-outline-variant font-label text-label-sm">
              Clear filters
            </button>
          </div>
        )}

        {groups.length > 0 && (
          <>
            <p className="font-mono text-mono-sm text-light-on-surface-variant" aria-live="polite">
              Showing {groups.length} {grouped ? 'compan' + (groups.length === 1 ? 'y' : 'ies') : 'founder' + (groups.length === 1 ? '' : 's')}
              {matchesLoading ? ' · updating…' : ''}
            </p>
            <div className={`grid grid-cols-1 gap-unit-4 ${matchesLoading ? 'opacity-60' : ''}`}>
              {groups.map((g) => (
                <MatchCard key={g.companyId} group={g} onExplain={setActiveDrawerMatch} />
              ))}
            </div>
          </>
        )}
      </div>
    </WorkspaceLayout>
  );
}
