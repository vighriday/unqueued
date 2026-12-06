import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { TierChip } from '../components/TierChip';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import {
  CONTACT_LABEL,
  DNS_LABEL,
  formatDate,
  hostOf,
  MAILBOX_LABEL,
  PREDICATE_LABEL,
  PRESENCE_LABEL,
  signalLabel,
  SOURCE_FAMILY_LABEL,
  toneClass,
} from '../lib/labels';
import { api } from '../services/api';
import { useWorkspace } from '../state/workspaceContext';
import type { PersonDossierResponse } from '../types/api';

/** Steps that confirm nothing (a guessed pattern, a mailbox left unconfirmed, company-level context) get a muted marker instead of the primary one. */
const UNCONFIRMED_RECEIPTS = new Set(['format_prior', 'catch_all', 'blocked', 'mailbox_rejected', 'mail_domain']);

function Chips({ items, empty }: { items: string[]; empty: string }) {
  if (items.length === 0) return <span className="font-body text-body-sm text-light-on-surface-variant">{empty}</span>;
  return (
    <ul className="flex flex-wrap gap-unit-1.5">
      {items.map((i) => (
        <li key={i} className="px-unit-2.5 py-unit-0.5 rounded-full bg-light-surface-container border border-light-outline-variant font-mono text-mono-sm">
          {i}
        </li>
      ))}
    </ul>
  );
}

export function PersonDossierPage() {
  const { id } = useParams<{ id: string }>();
  const { facts, shortlist, toggleShortlist, draftsByAff } = useWorkspace();
  const [dossier, setDossier] = useState<PersonDossierResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isStaticReplay, setIsStaticReplay] = useState(false);

  useEffect(() => {
    if (!id) return;
    setDossier(null);
    setError(null);
    setIsStaticReplay(false);
    api
      .getPersonDossier(id)
      .then(setDossier)
      .catch(async () => {
        try {
          setDossier(await api.staticFallback.getDossier(id));
          setIsStaticReplay(true);
        } catch {
          setError('This founder isn’t in the current catalog. They may have been removed after a review.');
        }
      });
  }, [id]);

  const overlap = useMemo(() => {
    if (!dossier) return null;
    const lower = (xs: string[]) => new Set(xs.map((x) => x.trim().toLowerCase()));
    const mySkills = lower(facts.skills);
    const sharedSkills = dossier.company.skillTags.filter((t) => mySkills.has(t.toLowerCase()) || mySkills.has(t.replace(/-/g, ' ').toLowerCase()));
    const myInst = lower(facts.institutions);
    const myEmp = lower(facts.pastEmployers);
    const myInt = lower(facts.interests);
    const common = [
      ...dossier.background.institutions.filter((x) => myInst.has(x.toLowerCase())).map((x) => `Studied at ${x}`),
      ...dossier.background.pastEmployers.filter((x) => myEmp.has(x.toLowerCase())).map((x) => `Worked at ${x}`),
      ...dossier.background.interests.filter((x) => myInt.has(x.toLowerCase())).map((x) => `Interest in ${x}`),
    ];
    return { sharedSkills, common };
  }, [dossier, facts]);

  const freshSignals = dossier?.signals.filter((s) => !s.isStale) ?? [];
  const openRole = freshSignals.find((s) => s.kind === 'open_role');
  const discovery = dossier?.evidence.filter((e) => e.predicate === 'discovery_listing') ?? [];
  const trail = dossier?.evidence.filter((e) => e.predicate !== 'contact_category' && e.predicate !== 'discovery_listing') ?? [];
  const starred = id ? shortlist.includes(id) : false;
  const receipts = dossier?.contact.receipts ?? [];

  return (
    <WorkspaceLayout breadcrumb="Workspace / Founder dossier" stagePill="Step 2 · Dossier">
      {error && (
        <div className="p-unit-6 rounded-md bg-error-container/50 text-on-error-container flex flex-col gap-unit-2 items-start" role="alert">
          <strong>{error}</strong>
          <Link to="/discover" className="underline font-label text-label-md">
            ← Back to Discover
          </Link>
        </div>
      )}

      {!dossier && !error && <div className="h-80 rounded-md bg-light-surface-container-low border border-light-outline-variant animate-pulse" aria-busy="true" aria-label="Loading founder dossier" />}

      {dossier && (
        <div className="flex flex-col gap-unit-6">
          {isStaticReplay && (
            <p className="p-unit-3 rounded bg-warning-container/70 text-on-warning-container font-body text-body-sm" role="status">
              Showing the bundled catalog snapshot because the API is unreachable. Freshness flags reflect the snapshot date.
            </p>
          )}

          <div className="flex flex-wrap items-end justify-between gap-unit-4">
            <div className="min-w-0">
              <Link to="/discover" className="font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface">
                ← Discover
              </Link>
              <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg mt-unit-1">{dossier.displayName}</h1>
              <p className="font-body text-body-md text-light-on-surface-variant">
                {dossier.role} at{' '}
                <a href={`https://${dossier.company.canonicalDomain}`} target="_blank" rel="noopener noreferrer" className="text-light-on-surface font-medium hover:text-light-primary">
                  {dossier.company.name} ↗
                </a>
              </p>
            </div>
            <div className="flex flex-wrap gap-unit-2">
              <button
                type="button"
                onClick={() => id && toggleShortlist(id)}
                aria-pressed={starred}
                className={`px-unit-4 py-unit-2.5 rounded border font-label text-label-md ${starred ? 'border-light-primary text-light-primary bg-light-primary-container/40' : 'border-light-outline-variant hover:bg-light-surface-container'}`}
              >
                {starred ? '★ Shortlisted' : '☆ Shortlist'}
              </button>
              <Link to={`/drafts/${dossier.affiliationId}`} className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md">
                {id && draftsByAff[id] ? 'Continue draft →' : 'Draft a grounded note →'}
              </Link>
            </div>
          </div>

          <div
            className={`p-unit-4 rounded-md border font-body text-body-sm ${openRole ? 'bg-success-container/40 border-success/30' : 'bg-light-surface-container border-light-outline-variant'}`}
          >
            <strong className="block font-title text-title-md">{openRole ? 'Open roles right now' : 'Exploratory pitch'}</strong>
            {openRole
              ? `${openRole.title} — seen ${formatDate(openRole.observedAt ?? null)} on an official source. Roles can close; check the careers page before writing.`
              : 'No fresh open-role evidence. A note here should ask about future fit rather than apply to a role.'}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
            <div className="lg:col-span-7 flex flex-col gap-unit-6">
              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
                <h2 className="font-title text-title-lg">Company</h2>
                <p className="font-body text-body-md">{dossier.company.summary}</p>
                <dl className="grid grid-cols-2 sm:grid-cols-3 gap-unit-3 font-body text-body-sm">
                  {[
                    ['City', dossier.company.city],
                    ['India presence', PRESENCE_LABEL[dossier.company.indiaPresenceType] ?? dossier.company.indiaPresenceType],
                    ['Sector', dossier.company.sector],
                    ['Stage', dossier.company.stage ?? 'Unknown (not published)'],
                    ['Status', dossier.company.activeStatus === 'active' ? 'Active' : dossier.company.activeStatus],
                    ['Domain', dossier.company.canonicalDomain],
                  ].map(([k, v]) => (
                    <div key={k}>
                      <dt className="font-mono text-mono-sm text-light-on-surface-variant">{k}</dt>
                      <dd className={v.startsWith('Unknown') ? 'text-light-on-surface-variant italic' : ''}>{v}</dd>
                    </div>
                  ))}
                </dl>
                <div>
                  <h3 className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1.5">Reviewed stack</h3>
                  <Chips items={dossier.company.skillTags} empty="No reviewed stack tags." />
                </div>
              </section>

              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
                <h2 className="font-title text-title-lg">Founder background</h2>
                <p className="font-body text-body-md">{dossier.background.summary}</p>
                <dl className="flex flex-col gap-unit-3">
                  <div>
                    <dt className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1">Education</dt>
                    <dd><Chips items={dossier.background.institutions} empty="Not published in reviewed sources." /></dd>
                  </div>
                  <div>
                    <dt className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1">Earlier companies</dt>
                    <dd><Chips items={dossier.background.pastEmployers} empty="Not published in reviewed sources." /></dd>
                  </div>
                  <div>
                    <dt className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1">Professional interests</dt>
                    <dd><Chips items={dossier.background.interests} empty="None recorded." /></dd>
                  </div>
                </dl>
              </section>

              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-lg">Evidence trail ({trail.length})</h2>
                <ul className="flex flex-col gap-unit-3">
                  {trail.map((ev) => (
                    <li key={ev.id} className="p-unit-4 rounded bg-light-surface border border-light-outline-variant flex flex-col gap-unit-1">
                      <div className="flex flex-wrap items-center justify-between gap-unit-2 font-mono text-mono-sm">
                        <span className="text-light-primary">{PREDICATE_LABEL[ev.predicate] ?? ev.predicate}</span>
                        <span className={ev.isStale ? 'text-warning' : 'text-success'}>{ev.isStale ? 'Needs recheck' : 'Fresh'}</span>
                      </div>
                      <p className="font-body text-body-sm">{ev.summary}</p>
                      <div className="flex flex-wrap items-center justify-between gap-unit-2 font-mono text-mono-sm text-light-on-surface-variant">
                        <span>
                          {SOURCE_FAMILY_LABEL[ev.sourceFamily] ?? ev.sourceFamily} · seen {formatDate(ev.observedAt)}
                          {ev.publishedAt ? ` · published ${formatDate(ev.publishedAt)}` : ''}
                        </span>
                        <a href={ev.sourceUrl} target="_blank" rel="noopener noreferrer" className="text-light-primary hover:underline truncate max-w-[16rem]">
                          {hostOf(ev.sourceUrl)} ↗
                        </a>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            </div>

            <div className="lg:col-span-5 flex flex-col gap-unit-6">
              {overlap && (
                <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                  <h2 className="font-title text-title-md">Your overlap</h2>
                  <div>
                    <h3 className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1.5">Skills in their stack</h3>
                    <Chips items={overlap.sharedSkills} empty="None of your confirmed skills match their reviewed stack." />
                  </div>
                  <div>
                    <h3 className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-1.5">Verified common ground</h3>
                    <Chips items={overlap.common} empty="None verified. Drafts won’t claim shared background." />
                  </div>
                </section>
              )}

              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Signals ({dossier.signals.length})</h2>
                {dossier.signals.length === 0 ? (
                  <p className="font-body text-body-sm text-light-on-surface-variant">No dated signals recorded.</p>
                ) : (
                  <ul className="flex flex-col gap-unit-3">
                    {dossier.signals.map((sig) => {
                      const meta = signalLabel(sig.kind);
                      return (
                        <li key={sig.id} className="p-unit-3 rounded bg-light-surface border border-light-outline-variant flex flex-col gap-unit-1">
                          <div className="flex flex-wrap items-center gap-unit-2">
                            <span className={`px-unit-2 py-unit-0.5 rounded-full font-mono text-mono-sm ${toneClass(meta.tone)}`}>{meta.label}</span>
                            <span className="font-mono text-mono-sm text-light-on-surface-variant">
                              {sig.isStale ? 'expired' : `fresh until ${formatDate(sig.expiresAt)}`}
                            </span>
                          </div>
                          <strong className="font-title text-title-md">{sig.title}</strong>
                          <p className="font-body text-body-sm text-light-on-surface-variant">{sig.summary}</p>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </section>

              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-2">
                <h2 className="font-title text-title-md">Contact route</h2>
                {dossier.contact.tier ? (
                  <div className="self-start">
                    <TierChip tier={dossier.contact.tier} large />
                  </div>
                ) : (
                  <strong className="font-body text-body-md">{CONTACT_LABEL[dossier.contact.category].label}</strong>
                )}
                <p className="font-body text-body-sm text-light-on-surface-variant">{dossier.contact.guidance}</p>
                <dl className="font-mono text-mono-sm text-light-on-surface-variant grid grid-cols-[auto_1fr] gap-x-unit-3 gap-y-unit-1">
                  {dossier.contact.tier && (
                    <>
                      <dt>Company&apos;s published route</dt>
                      <dd>{CONTACT_LABEL[dossier.contact.category].label}</dd>
                    </>
                  )}
                  {dossier.contact.mailbox && (
                    <>
                      <dt>Mailbox</dt>
                      <dd>{MAILBOX_LABEL[dossier.contact.mailbox]}</dd>
                    </>
                  )}
                  <dt>Domain mail</dt>
                  <dd>{DNS_LABEL[dossier.contact.dnsStatus]}</dd>
                  <dt>Checked</dt>
                  <dd>
                    {formatDate(dossier.contact.checkedAt)}
                    {dossier.contact.isStale ? ' · due for recheck' : ''}
                  </dd>
                </dl>
                {receipts.length > 0 && (
                  <div className="mt-unit-2">
                    <h3 className="font-mono text-mono-sm text-light-on-surface-variant mb-unit-2">How we found and checked it</h3>
                    <ol aria-label="How this route was found and checked" className="ml-unit-1.5 border-l border-light-outline-variant flex flex-col gap-unit-3">
                      {receipts.map((r, i) => (
                        <li key={`${r.kind}-${i}`} className="relative pl-unit-4">
                          <span
                            aria-hidden="true"
                            className={`absolute -left-[5px] top-[7px] h-[9px] w-[9px] rounded-full ring-2 ring-light-surface-container-low ${UNCONFIRMED_RECEIPTS.has(r.kind) ? 'bg-light-outline' : 'bg-light-primary'}`}
                          />
                          <p className="font-body text-body-sm">{r.label}</p>
                          <time dateTime={r.observedAt} className="font-mono text-mono-sm text-light-on-surface-variant">
                            {formatDate(r.observedAt)}
                          </time>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Addresses are never shown publicly. The app captures test emails to a sink; nothing is sent to founders.
                </p>
              </section>

              {discovery.length > 0 && (
                <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-2">
                  <h2 className="font-title text-title-md">How we found {dossier.company.name}</h2>
                  {discovery.map((d) => (
                    <p key={d.id} className="font-body text-body-sm">
                      {d.summary}{' '}
                      <a href={d.sourceUrl} target="_blank" rel="noopener noreferrer" className="text-light-primary hover:underline">
                        {hostOf(d.sourceUrl)} ↗
                      </a>
                    </p>
                  ))}
                </section>
              )}
            </div>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}
