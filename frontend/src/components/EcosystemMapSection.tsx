import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { formatCoordinates, HUBS } from '../lib/geo';
import { signalLabel, toneClass } from '../lib/labels';
import { IndiaHubMap, type HubStat } from './IndiaHubMap';

export function EcosystemMapSection() {
  const { companies, loading, source } = useCatalogCompanies();
  const [hubName, setHubName] = useState<string>('Hyderabad');
  const hub = HUBS.find((h) => h.name === hubName) ?? HUBS[0];

  const stats = useMemo(() => {
    const out: Record<string, HubStat> = {};
    for (const c of companies) {
      const entry = (out[c.hub] ??= { companies: 0, hiring: 0 });
      entry.companies += 1;
      if (c.primarySignal && !c.primarySignal.isStale && c.primarySignal.kind === 'open_role') entry.hiring += 1;
    }
    return out;
  }, [companies]);

  const hubCompanies = useMemo(
    () =>
      companies
        .filter((c) => c.hub === hub.name)
        .sort((a, b) => Number(b.primarySignal?.kind === 'open_role') - Number(a.primarySignal?.kind === 'open_role') || a.name.localeCompare(b.name)),
    [companies, hub.name],
  );
  const totalCompanies = companies.length;
  const founderCount = hubCompanies.reduce((n, c) => n + c.founders.length, 0);

  return (
    <section id="ecosystem" className="bg-light-surface-container py-unit-20 border-t border-light-outline-variant scroll-mt-20">
      <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8">
        <div className="flex flex-col gap-unit-5 mb-unit-8">
          <div className="max-w-2xl">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block mb-unit-2">
              02 · GEOGRAPHIC DISCOVERY
            </span>
            <h2 className="font-headline text-headline-lg-mobile sm:text-headline-lg text-light-on-surface">
              India&apos;s startup hubs
            </h2>
            <p className="font-body text-body-md text-light-on-surface-variant mt-unit-2">
              {totalCompanies > 0
                ? `${totalCompanies} curated startups across ${Object.keys(stats).length} hubs, each verified from official sources. Pick a hub to see who is building there.`
                : 'Curated startups across India’s hubs, each verified from official sources.'}
            </p>
          </div>
          <div className="flex flex-wrap gap-unit-2" role="group" aria-label="Choose a startup hub">
            {HUBS.map((h) => {
              const active = hub.name === h.name;
              const count = stats[h.name]?.companies ?? 0;
              return (
                <button
                  key={h.name}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setHubName(h.name)}
                  className={`px-unit-3 py-unit-1.5 rounded font-mono text-mono-sm border transition-colors duration-feedback focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-light-primary ${
                    active
                      ? 'bg-light-primary text-light-on-primary border-light-primary'
                      : 'bg-light-surface-container-low border-light-outline-variant text-light-on-surface hover:border-light-primary'
                  }`}
                >
                  {h.name}
                  {count > 0 && <span className={`ml-unit-1.5 ${active ? 'text-signal-mint' : 'text-light-on-surface-variant'}`}>{count}</span>}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6 items-start">
          <div className="lg:col-span-5 min-w-0 bg-dark-surface text-dark-on-surface rounded-lg p-unit-5 sm:p-unit-6 border border-dark-outline-variant">
            <div className="flex items-center justify-between gap-unit-3 mb-unit-3">
              <span className="font-mono text-mono-sm text-signal-mint">HUB · {hub.name.toUpperCase()}</span>
              <span className="font-mono text-mono-sm text-dark-on-surface-variant tabular-nums">
                {formatCoordinates(hub.lat, hub.lon)}
              </span>
            </div>
            <div className="mx-auto max-w-[420px]">
              <IndiaHubMap stats={stats} selected={hub.name} onSelect={setHubName} />
            </div>
            <div className="mt-unit-3 flex flex-wrap items-center justify-between gap-unit-2 font-mono text-mono-sm text-dark-on-surface-variant">
              <span>Pin size = curated startups · arcs connect hubs</span>
              <span>Boundary: Natural Earth (India view)</span>
            </div>
          </div>

          <div className="lg:col-span-7 min-w-0 flex flex-col gap-unit-4">
            <div className="flex flex-wrap items-center justify-between gap-unit-3">
              <p className="font-body text-body-md text-light-on-surface" aria-live="polite">
                <strong>{hubCompanies.length}</strong> startup{hubCompanies.length === 1 ? '' : 's'} ·{' '}
                <strong>{founderCount}</strong> founder{founderCount === 1 ? '' : 's'} in {hub.name}
                {hub.cities.length > 1 && (
                  <span className="text-light-on-surface-variant"> ({hub.cities.join(', ')})</span>
                )}
              </p>
              <Link
                to={`/discover?hub=${encodeURIComponent(hub.name)}`}
                className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md hover:bg-light-primary/90"
              >
                Rank {hub.name} for my profile →
              </Link>
            </div>

            {loading && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-unit-3" aria-hidden="true">
                {[0, 1, 2, 3].map((i) => (
                  <div key={i} className="h-28 rounded-md bg-light-surface-container-low border border-light-outline-variant animate-pulse" />
                ))}
              </div>
            )}

            {!loading && hubCompanies.length === 0 && (
              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant font-body text-body-sm text-light-on-surface-variant">
                {source === 'unavailable'
                  ? 'The catalog is unavailable right now. Start the local backend or reload to try again.'
                  : `No curated startups in ${hub.name} yet.`}
              </div>
            )}

            <ul className="grid grid-cols-1 sm:grid-cols-2 gap-unit-3">
              {hubCompanies.map((c) => {
                const sig = c.primarySignal && !c.primarySignal.isStale ? signalLabel(c.primarySignal.kind) : null;
                const lead = c.founders[0];
                const investor = c.discovery[0]?.investor;
                return (
                  <li key={c.id} className="anim-stage-enter">
                    <Link
                      to={lead ? `/people/${lead.affiliationId}` : '/discover'}
                      className="group h-full p-unit-4 rounded-md bg-light-surface-container-low border border-light-outline-variant hover:border-light-primary flex flex-col gap-unit-2 transition-colors duration-feedback"
                    >
                      <div className="flex items-start justify-between gap-unit-2">
                        <h3 className="font-title text-title-md text-light-on-surface group-hover:text-light-primary">{c.name}</h3>
                        {sig && (
                          <span className={`shrink-0 px-unit-2 py-unit-0.5 rounded-full font-mono text-mono-sm ${toneClass(sig.tone)}`}>
                            {sig.label}
                          </span>
                        )}
                      </div>
                      <p className="font-body text-body-sm text-light-on-surface-variant line-clamp-2">{c.summary}</p>
                      <div className="mt-auto flex flex-wrap gap-x-unit-3 gap-y-unit-1 font-mono text-mono-sm text-light-on-surface-variant">
                        <span>{c.sector}</span>
                        <span>{c.stage ?? 'Stage unknown'}</span>
                        <span>
                          {c.founders.length} founder{c.founders.length === 1 ? '' : 's'}
                        </span>
                        {investor && <span>via {investor}</span>}
                        {c.city !== hub.name && <span>{c.city}</span>}
                      </div>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}
