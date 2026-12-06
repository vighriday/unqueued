import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../components/Drawer';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { copyText, countWords, stripCitations } from '../lib/draftText';
import { formatDate, hostOf, PREDICATE_LABEL } from '../lib/labels';
import { ApiClientError, api } from '../services/api';
import { previewClaimDiff } from '../services/claimDiff';
import { useWorkspace } from '../state/workspaceContext';
import type { OutreachAngle, PersonDossierResponse } from '../types/api';

const ANGLES: Array<{ value: OutreachAngle; label: string; hint: string }> = [
  { value: 'builder_proof_of_work', label: 'Proof of work', hint: 'Lead with what you built' },
  { value: 'product_insight', label: 'Product insight', hint: 'Lead with their product' },
  { value: 'direct_role_ask', label: 'Role ask', hint: 'Lead with an open role, or ask to explore' },
];

export function DraftStudioPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { candidateName, profileVersion, facts, draftsByAff, saveDraft, setDraftApproval } = useWorkspace();

  const [dossier, setDossier] = useState<PersonDossierResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingAngle, setPendingAngle] = useState<OutreachAngle | 'regenerate' | null>(null);
  const [copied, setCopied] = useState(false);

  const existing = id ? draftsByAff[id] : undefined;
  const edited = Boolean(existing && existing.revision > 1);
  const profileChanged = Boolean(existing && existing.profileVersion !== profileVersion);

  const generateDraft = async (targetId: string, angle: OutreachAngle, person?: PersonDossierResponse) => {
    setLoading(true);
    setError(null);
    try {
      const health = await api.getHealth();
      const d = person ?? dossier ?? (await api.getPersonDossier(targetId));
      if (!dossier) setDossier(d);
      const resp = await api.postDrafts({
        affiliationId: targetId,
        profileVersion,
        catalogRelease: health.catalogRelease,
        angle,
        candidateName: candidateName.trim() || 'Candidate',
        confirmedFacts: facts,
      });
      saveDraft({
        draftId: resp.draftId,
        revision: resp.revision,
        affiliationId: targetId,
        founderName: d.displayName,
        companyName: d.company.name,
        profileVersion: resp.profileVersion,
        catalogRelease: resp.catalogRelease,
        angle: resp.angle,
        subject: resp.subject,
        body: resp.body,
        generatedClaimMap: resp.claimMap,
        confirmedUserClauses: [],
        warnings: resp.warnings,
        approval: null,
      });
    } catch (err) {
      setError(
        err instanceof ApiClientError && err.status === 0
          ? 'The drafting service is offline. Drafts need the backend; start it locally or retry once the server wakes up.'
          : err instanceof Error
            ? err.message
            : 'Unable to generate a grounded draft.',
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!id) return;
    setDossier(null);
    setError(null);
    api
      .getPersonDossier(id)
      .then((d) => {
        setDossier(d);
        if (!draftsByAff[id]) void generateDraft(id, 'builder_proof_of_work', d);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Founder not found.'));
    // Refetch per founder; drafting reads the latest workspace state itself.
  }, [id]);

  const diff = useMemo(
    () => (existing ? previewClaimDiff(existing.body, existing.generatedClaimMap) : { supported: 0, edited: [] as string[] }),
    [existing],
  );
  const evidenceById = useMemo(() => new Map((dossier?.evidence ?? []).map((e) => [e.id, e])), [dossier]);
  const projectById = useMemo(() => new Map(facts.projects.map((p) => [p.id, p])), [facts.projects]);

  if (!id) return null;

  const words = existing ? countWords(existing.body) : 0;
  const subject = existing?.subject ?? '';
  const misleadingSubject = /^(re|fwd)\s*:/i.test(subject.trim());
  const subjectTooLong = subject.trim().length > 70;
  const canReview = Boolean(existing) && !loading && !subjectTooLong && !misleadingSubject && subject.trim().length > 0;

  const edit = (patch: { subject?: string; body?: string }) => {
    if (!existing) return;
    saveDraft({ ...existing, ...patch, revision: existing.revision + 1, approval: null });
  };

  const goToReview = () => {
    if (!existing || !canReview) return;
    setDraftApproval(existing.affiliationId, null);
    navigate(`/drafts/${id}/review`);
  };

  const requestAngle = (angle: OutreachAngle | 'regenerate') => {
    if (edited) setPendingAngle(angle);
    else void generateDraft(id, angle === 'regenerate' ? existing?.angle ?? 'builder_proof_of_work' : angle);
  };

  const onCopy = async () => {
    if (!existing) return;
    const ok = await copyText(`Subject: ${existing.subject}\n\n${stripCitations(existing.body)}`);
    setCopied(ok);
    window.setTimeout(() => setCopied(false), 2500);
  };

  const wordTone = words >= 70 && words <= 130 ? 'text-success' : 'text-warning';

  return (
    <WorkspaceLayout breadcrumb="Workspace / Outreach studio" stagePill="Step 3 · Grounded draft">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-end justify-between gap-unit-4">
          <div className="min-w-0">
            <Link to={`/people/${id}`} className="font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface">
              ← {dossier ? `${dossier.displayName}'s dossier` : 'Founder dossier'}
            </Link>
            <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg mt-unit-1">Outreach studio</h1>
            <p className="font-mono text-mono-sm text-light-on-surface-variant">
              {dossier ? `${dossier.displayName} · ${dossier.role} · ${dossier.company.name}` : 'Loading founder…'}
              {existing ? ` · rev ${existing.revision}` : ''}
            </p>
          </div>
          <div className="flex flex-wrap gap-unit-2">
            <button
              type="button"
              disabled={!existing}
              onClick={() => void onCopy()}
              className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md hover:bg-light-surface-container disabled:opacity-50"
            >
              {copied ? 'Copied ✓' : 'Copy without citations'}
            </button>
            <button
              type="button"
              disabled={loading || !dossier}
              onClick={() => requestAngle('regenerate')}
              className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md hover:bg-light-surface-container disabled:opacity-50"
            >
              {loading ? 'Generating…' : 'Regenerate'}
            </button>
            <button
              type="button"
              disabled={!canReview}
              onClick={goToReview}
              title="Ctrl/⌘ + Enter"
              className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md disabled:opacity-50"
            >
              Review &amp; verify →
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-unit-2" role="radiogroup" aria-label="Outreach angle">
          {ANGLES.map((a) => {
            const active = existing?.angle === a.value;
            return (
              <button
                key={a.value}
                type="button"
                role="radio"
                aria-checked={active}
                disabled={loading || !dossier}
                onClick={() => !active && requestAngle(a.value)}
                className={`px-unit-3.5 py-unit-2 rounded border text-left transition-colors disabled:opacity-60 ${
                  active ? 'bg-light-primary text-light-on-primary border-light-primary' : 'bg-light-surface-container-low border-light-outline-variant hover:border-light-primary'
                }`}
              >
                <span className="font-label text-label-md block">{a.label}</span>
                <span className={`font-mono text-mono-sm ${active ? 'text-signal-mint' : 'text-light-on-surface-variant'}`}>{a.hint}</span>
              </button>
            );
          })}
        </div>

        {profileChanged && (
          <div className="p-unit-4 rounded bg-warning-container/70 text-on-warning-container font-body text-body-sm flex flex-wrap items-center justify-between gap-unit-3" role="status">
            <span>Your profile changed after this draft was written. Regenerate so every claim is grounded in your current facts.</span>
            <button type="button" onClick={() => requestAngle('regenerate')} className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
              Regenerate
            </button>
          </div>
        )}

        {error && (
          <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm" role="alert">
            {error}
          </div>
        )}

        {!existing && !error && (
          <div className="h-72 rounded-md bg-light-surface-container-low border border-light-outline-variant animate-pulse" aria-busy="true" aria-label="Generating draft" />
        )}

        {existing && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
            <div
              className="lg:col-span-7 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-5 sm:p-unit-6 flex flex-col gap-unit-4"
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                  e.preventDefault();
                  goToReview();
                }
              }}
            >
              <label className="flex flex-col gap-unit-1">
                <span className="flex justify-between font-label text-label-sm">
                  <span>Subject</span>
                  <span className={`font-mono ${subjectTooLong ? 'text-error' : 'text-light-on-surface-variant'}`}>{subject.length}/70</span>
                </span>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => edit({ subject: e.target.value })}
                  aria-invalid={subjectTooLong || misleadingSubject}
                  className="rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant text-body-md"
                />
                {misleadingSubject && <span className="text-error font-mono text-mono-sm">Remove the RE:/FWD: prefix; it misleads the reader.</span>}
              </label>

              <label className="flex flex-col gap-unit-1">
                <span className="flex justify-between font-label text-label-sm">
                  <span>Message</span>
                  <span className={`font-mono ${wordTone}`}>{words} words · aim for 70–130</span>
                </span>
                <textarea
                  rows={14}
                  value={existing.body}
                  onChange={(e) => edit({ body: e.target.value })}
                  className="rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant leading-relaxed text-body-md font-body [field-sizing:content] min-h-[20rem]"
                />
              </label>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                <span className="font-mono">[1]</span> marks claims backed by catalog evidence, <span className="font-mono">[2]</span> claims from your
                confirmed profile. Markers are stripped from the captured email and when you copy. New or changed factual sentences need your
                confirmation at review.
              </p>

              {existing.warnings.length > 0 && (
                <ul className="p-unit-3 rounded bg-warning-container/60 text-on-warning-container text-body-sm list-disc pl-unit-6">
                  {existing.warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              )}
            </div>

            <aside className="lg:col-span-5 flex flex-col gap-unit-4 self-start lg:sticky lg:top-unit-6">
              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-5 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Claim meter</h2>
                <div className="flex flex-wrap gap-unit-2 font-mono text-mono-sm" aria-live="polite">
                  <span className="px-unit-2 py-unit-0.5 rounded bg-success-container text-on-success-container">{diff.supported} grounded</span>
                  <span className={`px-unit-2 py-unit-0.5 rounded ${diff.edited.length ? 'bg-warning-container text-on-warning-container' : 'bg-light-surface-container text-light-on-surface-variant'}`}>
                    {diff.edited.length} need your confirmation
                  </span>
                </div>
                {diff.edited.length > 0 && (
                  <ul className="flex flex-col gap-unit-1.5 font-body text-body-sm">
                    {diff.edited.map((ed, i) => (
                      <li key={`${i}-${ed}`} className="p-unit-2 rounded bg-warning-container/40 text-on-warning-container">
                        {ed}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-5 flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Where each sentence comes from</h2>
                <ol className="flex flex-col gap-unit-3">
                  {existing.generatedClaimMap.map((cl) => (
                    <li key={cl.clauseId} className="p-unit-3 rounded bg-light-surface border border-light-outline-variant flex flex-col gap-unit-1.5 text-body-sm">
                      <p className="text-light-on-surface">{stripCitations(cl.text)}</p>
                      <div className="flex flex-col gap-unit-1 font-mono text-mono-sm text-light-on-surface-variant">
                        {cl.evidenceIds.map((eid) => {
                          const ev = evidenceById.get(eid);
                          return ev ? (
                            <a key={eid} href={ev.sourceUrl} target="_blank" rel="noopener noreferrer" className="text-light-primary hover:underline">
                              [1] {PREDICATE_LABEL[ev.predicate] ?? ev.predicate} · {hostOf(ev.sourceUrl)} · seen {formatDate(ev.observedAt)} ↗
                            </a>
                          ) : (
                            <span key={eid}>[1] catalog evidence {eid}</span>
                          );
                        })}
                        {cl.candidateFactIds.map((fid) => {
                          const project = projectById.get(fid);
                          const label = project
                            ? `your project “${project.title}”`
                            : fid.startsWith('skill:')
                              ? `your skill ${fid.slice(6)}`
                              : fid === 'profile:common_ground'
                                ? 'your confirmed background'
                                : 'your profile';
                          return <span key={fid}>[2] from {label}</span>;
                        })}
                        {cl.evidenceIds.length === 0 && cl.candidateFactIds.length === 0 && <span>No factual claim (closing line)</span>}
                      </div>
                    </li>
                  ))}
                </ol>
              </section>
            </aside>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={pendingAngle !== null}
        title="Replace your edited draft?"
        body="Generating again replaces your edits with a fresh grounded draft. Copy anything you want to keep first."
        confirmLabel="Replace draft"
        tone="danger"
        onCancel={() => setPendingAngle(null)}
        onConfirm={() => {
          const target = pendingAngle === 'regenerate' ? existing?.angle ?? 'builder_proof_of_work' : pendingAngle;
          setPendingAngle(null);
          if (target) void generateDraft(id, target);
        }}
      />
    </WorkspaceLayout>
  );
}
