import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { api } from '../services/api';
import type { PersonDossierResponse } from '../types/api';

export function PersonDossierPage() {
  const { id } = useParams<{ id: string }>();
  const [dossier, setDossier] = useState<PersonDossierResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isStaticReplay, setIsStaticReplay] = useState(false);

  useEffect(() => {
    if (!id) return;
    setError(null);
    setIsStaticReplay(false);
    api
      .getPersonDossier(id)
      .then(setDossier)
      .catch(async () => {
        try {
          const fallback = await api.staticFallback.getDossier(id);
          setDossier(fallback);
          setIsStaticReplay(true);
        } catch (err) {
          setError(err instanceof Error ? err.message : 'Unable to load founder dossier.');
        }
      });
  }, [id]);

  return (
    <WorkspaceLayout breadcrumb="Workspace / Founder dossier" stagePill="Stage 2: Intelligence">
      {error && (
        <div className="p-unit-6 rounded-md bg-error-container/50 text-on-error-container">
          <strong className="block">{error}</strong>
          <Link to="/discover" className="underline text-label-sm mt-unit-2 inline-block">
            ← Back to Discover
          </Link>
        </div>
      )}

      {!dossier && !error && (
        <div className="p-unit-8 text-light-on-surface-variant font-mono text-mono-sm">
          Loading verified dossier...
        </div>
      )}

      {dossier && (
        <div className="flex flex-col gap-unit-6">
          {isStaticReplay && (
            <div className="p-unit-3 rounded bg-warning-container/70 text-on-warning-container font-mono text-mono-sm">
              Static Replay Mode — showing exported read-only snapshot.
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-unit-4">
            <div>
              <Link to="/discover" className="font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface">
                ← Back to Discover
              </Link>
              <h1 className="font-headline text-headline-lg mt-unit-1">{dossier.displayName}</h1>
              <p className="font-body text-body-md text-light-on-surface-variant">
                {dossier.role} · <strong>{dossier.company.name}</strong> ({dossier.company.city} · {dossier.company.indiaPresenceType})
              </p>
            </div>
            <Link
              to={`/drafts/${dossier.affiliationId}`}
              className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md"
            >
              Create grounded draft →
            </Link>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
            <div className="lg:col-span-7 flex flex-col gap-unit-6">
              <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-lg">Company &amp; founder context</h2>
                <p className="font-body text-body-md">{dossier.company.summary}</p>
                <p className="font-body text-body-sm text-light-on-surface-variant">{dossier.background.summary}</p>
                <div className="flex flex-wrap gap-unit-2 pt-unit-2">
                  {dossier.company.skillTags.map((tag) => (
                    <span key={tag} className="px-unit-2.5 py-unit-1 rounded-full bg-light-surface-container font-mono text-mono-sm">
                      {tag}
                    </span>
                  ))}
                </div>
              </div>

              <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
                <h2 className="font-title text-title-lg">Verified evidence trail ({dossier.evidence.length})</h2>
                {dossier.evidence.map((ev) => (
                  <div key={ev.id} className="p-unit-4 rounded bg-light-surface border border-light-outline-variant flex flex-col gap-unit-1">
                    <div className="flex flex-wrap items-center justify-between gap-unit-2 font-mono text-mono-sm">
                      <span className="text-light-primary">{ev.predicate}</span>
                      <span className={ev.isStale ? 'text-warning' : 'text-success'}>
                        {ev.isStale ? 'Stale' : 'Fresh'} · {ev.sourceFamily}
                      </span>
                    </div>
                    <p className="font-body text-body-sm">{ev.summary}</p>
                    <div className="flex flex-wrap items-center justify-between gap-unit-2 pt-unit-1 font-mono text-mono-sm text-light-on-surface-variant">
                      <span>Observed {ev.observedAt.slice(0, 10)}</span>
                      <a
                        href={ev.sourceUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-light-primary hover:underline truncate max-w-xs"
                      >
                        {ev.sourceUrl} ↗
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-5 flex flex-col gap-unit-6">
              <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Sanitized contact status</h2>
                <div className="flex items-center justify-between font-mono text-mono-sm">
                  <span className="px-unit-2.5 py-unit-1 rounded bg-light-surface-container">
                    {dossier.contact.category}
                  </span>
                  <span>DNS: {dossier.contact.dnsStatus}</span>
                </div>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  {dossier.contact.guidance}
                </p>
              </div>

              <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Opportunity signals ({dossier.signals.length})</h2>
                {dossier.signals.length === 0 ? (
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    No active dated signals recorded; exploratory pitch only.
                  </p>
                ) : (
                  dossier.signals.map((sig) => (
                    <div key={sig.id} className="p-unit-3 rounded bg-light-surface border border-light-outline-variant">
                      <span className="font-mono text-mono-sm text-light-primary block">
                        {sig.kind} · {sig.isStale ? 'Stale' : 'Active'}
                      </span>
                      <strong className="font-title text-title-md block mt-unit-0.5">{sig.title}</strong>
                      <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">{sig.summary}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}
