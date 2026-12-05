import { useEffect, useState } from 'react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { api } from '../services/api';
import type { CatalogStatsResponse } from '../types/api';

export function DataTransparencyPage() {
  const [stats, setStats] = useState<CatalogStatsResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .getCatalogStats()
      .then(setStats)
      .catch(async () => {
        try {
          const fallback = await api.staticFallback.getStats();
          setStats(fallback);
        } catch (e) {
          setErr(e instanceof Error ? e.message : 'Unable to load catalog stats.');
        }
      });
  }, []);

  return (
    <WorkspaceLayout breadcrumb="Workspace / Data transparency" stagePill="Catalog & Audit Rigor">
      <div className="flex flex-col gap-unit-6">
        <div>
          <h1 className="font-headline text-headline-lg">Data transparency &amp; pilot audit</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            {stats
              ? `Live catalog release: ${stats.catalogRelease} · Built ${stats.generatedAt}`
              : 'Loading live catalog metrics...'}
          </p>
        </div>

        {err && (
          <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm">{err}</div>
        )}

        {stats && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-unit-4">
              <div className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant">
                <span className="font-mono text-mono-sm text-light-on-surface-variant block">Active startups</span>
                <strong className="font-mono text-headline-md">{stats.counts.companies}</strong>
              </div>
              <div className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant">
                <span className="font-mono text-mono-sm text-light-on-surface-variant block">Current affiliations</span>
                <strong className="font-mono text-headline-md">{stats.counts.affiliations}</strong>
              </div>
              <div className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant">
                <span className="font-mono text-mono-sm text-light-on-surface-variant block">Reviewed evidence</span>
                <strong className="font-mono text-headline-md">{stats.counts.reviewedEvidence}</strong>
              </div>
              <div className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant">
                <span className="font-mono text-mono-sm text-light-on-surface-variant block">Non-Bengaluru / Non-YC</span>
                <strong className="font-mono text-title-lg text-light-primary">
                  {Math.round(stats.diversityMetrics.nonBengaluruCompanyShare * 100)}% /{' '}
                  {Math.round(stats.diversityMetrics.nonYcCompanyShare * 100)}%
                </strong>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-unit-6">
              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Cities ({stats.diversityMetrics.distinctCities} hubs)</h2>
                <div className="flex flex-col gap-unit-2 font-mono text-mono-sm">
                  {Object.entries(stats.cities).map(([city, cnt]) => (
                    <div key={city} className="flex justify-between">
                      <span>{city}</span>
                      <span className="text-light-primary">{cnt}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Sectors &amp; Source Families</h2>
                <div className="flex flex-col gap-unit-1.5 font-mono text-mono-sm">
                  {Object.entries(stats.sectors).slice(0, 8).map(([sec, cnt]) => (
                    <div key={sec} className="flex justify-between gap-unit-2">
                      <span className="truncate">{sec}</span>
                      <span className="text-light-primary shrink-0">{cnt}</span>
                    </div>
                  ))}
                </div>
                <div className="pt-unit-3 border-t border-light-outline-variant flex flex-col gap-unit-1.5 font-mono text-mono-sm">
                  {Object.entries(stats.sourceFamilies).map(([sf, cnt]) => (
                    <div key={sf} className="flex justify-between">
                      <span className="text-light-on-surface-variant">{sf}</span>
                      <span>{cnt} ev.</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <div className="flex justify-between items-center">
                  <h2 className="font-title text-title-md">Contact audit pilot</h2>
                  <span className="px-unit-2 py-unit-0.5 rounded bg-success-container text-on-success-container font-mono text-mono-sm">
                    {stats.contactAuditSummary.isMeasured ? 'Measured' : 'Not measured'}
                  </span>
                </div>
                <div className="flex flex-col gap-unit-2 font-mono text-mono-sm">
                  <div className="flex justify-between"><span>Total attempted</span><span>{stats.contactAuditSummary.attempted}</span></div>
                  <div className="flex justify-between"><span>Published named + MX</span><span className="text-success">{stats.contactAuditSummary.publishedNamed}</span></div>
                  <div className="flex justify-between"><span>Published shared routes</span><span>{stats.contactAuditSummary.publishedShared}</span></div>
                  <div className="flex justify-between"><span>Unresolved (no public email)</span><span>{stats.contactAuditSummary.unresolved}</span></div>
                  <div className="flex justify-between"><span>Invalid / null MX</span><span>{stats.contactAuditSummary.invalid}</span></div>
                </div>
                <div className="pt-unit-3 border-t border-light-outline-variant font-body text-body-sm text-light-on-surface-variant">
                  <strong>{stats.costEstimates.isAssumption ? 'Cost Assumption:' : 'Measured Cost:'}</strong> {stats.costEstimates.notes}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </WorkspaceLayout>
  );
}
