import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { MimeViewer } from '../components/MimeViewer';
import { TierChip } from '../components/TierChip';
import { PageHeader } from '../components/PageHeader';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { copyText, downloadText, stripCitations } from '../lib/draftText';
import { ApiClientError, api } from '../services/api';
import { useWorkspace } from '../state/workspaceContext';
import type { CaptureResponse, ClaimClause } from '../types/api';

type Step = 'verify' | 'approved' | 'captured';

function useCountdown(expiresAt: string | null | undefined): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!expiresAt) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [expiresAt]);
  if (!expiresAt) return null;
  return Math.max(0, Math.floor((new Date(expiresAt).getTime() - now) / 1000));
}

function Stepper({ step }: { step: Step }) {
  const steps: Array<{ id: Step; label: string }> = [
    { id: 'verify', label: 'Verify claims' },
    { id: 'approved', label: 'Approve exact text' },
    { id: 'captured', label: 'Capture test email' },
  ];
  // `step` is the state reached; once approved, the capture step is the one in progress.
  const current = { verify: 0, approved: 2, captured: 3 }[step];
  return (
    <ol className="flex flex-wrap items-center gap-unit-2 font-label text-label-md" aria-label="Review progress">
      {steps.map((s, i) => {
        const state = i < current ? 'done' : i === current ? 'current' : 'todo';
        return (
          <li key={s.id} className="flex items-center gap-unit-2" aria-current={state === 'current' ? 'step' : undefined}>
            <span
              className={`w-6 h-6 rounded-full inline-flex items-center justify-center font-mono text-mono-sm ${
                state === 'done'
                  ? 'bg-light-primary text-light-on-primary'
                  : state === 'current'
                    ? 'border-2 border-light-primary text-light-primary'
                    : 'border border-light-outline-variant text-light-on-surface-variant'
              }`}
            >
              {state === 'done' ? '✓' : i + 1}
            </span>
            <span className={state === 'todo' ? 'text-light-on-surface-variant' : ''}>{s.label}</span>
            {i < steps.length - 1 && <span className="hidden sm:inline-block w-6 h-px bg-light-outline-variant mx-unit-1" aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}

export function DraftReviewPage() {
  const { id } = useParams<{ id: string }>();
  const { facts, draftsByAff, saveDraft, setDraftApproval, recordCapturedEvent, outreachEvents } = useWorkspace();
  const draft = id ? draftsByAff[id] : undefined;
  const { companies } = useCatalogCompanies();

  const [reviewing, setReviewing] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [unresolved, setUnresolved] = useState<ClaimClause[]>([]);
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [captureResult, setCaptureResult] = useState<CaptureResponse | null>(null);
  const [copied, setCopied] = useState(false);

  const secondsLeft = useCountdown(draft?.approval?.expiresAt);
  const expired = secondsLeft === 0;
  const existingCapture = useMemo(
    () => outreachEvents.find((e) => draft && e.draftId === draft.draftId && e.revision === draft.revision) ?? null,
    [outreachEvents, draft],
  );
  const shownCapture = captureResult ?? (existingCapture ? { mime: existingCapture.mime, captureId: existingCapture.captureId, emlFilename: existingCapture.emlFilename } : null);

  const runReview = async (extraConfirmed: string[] = []) => {
    if (!draft) return;
    setReviewing(true);
    setErrorMsg(null);
    setErrorCode(null);
    setUnresolved([]);
    const confirmed = Array.from(new Set([...draft.confirmedUserClauses, ...extraConfirmed]));
    try {
      const approval = await api.postDraftReview({
        draftId: draft.draftId,
        revision: draft.revision,
        affiliationId: draft.affiliationId,
        profileVersion: draft.profileVersion,
        catalogRelease: draft.catalogRelease,
        subject: draft.subject,
        body: draft.body,
        generatedClaimMap: draft.generatedClaimMap,
        confirmedUserClauses: confirmed,
        confirmedFacts: facts,
      });
      saveDraft({ ...draft, confirmedUserClauses: confirmed, approval });
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorCode(err.code);
        if (err.code === 'UNRESOLVED_CLAIMS') {
          setUnresolved((err.details?.evaluatedClaims ?? []).filter((c) => c.status === 'unresolved'));
        }
        setErrorMsg(err.status === 0 ? 'The review service is offline. Start the backend or retry once it wakes up.' : err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Unable to review the draft.');
      }
      setDraftApproval(draft.affiliationId, null);
    } finally {
      setReviewing(false);
    }
  };

  useEffect(() => {
    if (draft && !draft.approval && !existingCapture) void runReview();
    // Review once per draft revision, not on every approval update.
  }, [draft?.draftId, draft?.revision]);

  const removeClause = (text: string) => {
    if (!draft) return;
    const body = draft.body
      .split('\n')
      .map((line) => line.replace(text, '').replace(/\s{2,}/g, ' ').trimEnd())
      .join('\n')
      .replace(/\n{3,}/g, '\n\n');
    saveDraft({ ...draft, body, revision: draft.revision + 1, approval: null });
  };

  const handleCapture = async () => {
    if (!draft?.approval) return;
    setCapturing(true);
    setErrorMsg(null);
    setErrorCode(null);
    try {
      const cap = await api.postCapture({
        draftId: draft.draftId,
        revision: draft.revision,
        affiliationId: draft.affiliationId,
        profileVersion: draft.profileVersion,
        catalogRelease: draft.catalogRelease,
        subject: draft.subject,
        body: draft.body,
        canonicalDigest: draft.approval.canonicalDigest,
        approvalToken: draft.approval.approvalToken,
      });
      setCaptureResult(cap);
      recordCapturedEvent({
        captureId: cap.captureId,
        draftId: draft.draftId,
        affiliationId: draft.affiliationId,
        founderName: draft.founderName,
        companyName: draft.companyName,
        subject: draft.subject,
        revision: cap.revision,
        state: 'TEST_CAPTURED',
        capturedAt: cap.capturedAt,
        fixedCaptureSink: cap.fixedCaptureSink,
        emlFilename: cap.emlFilename,
        mime: cap.mime,
        note: '',
      });
    } catch (err) {
      setErrorCode(err instanceof ApiClientError ? err.code : null);
      setErrorMsg(err instanceof Error ? err.message : 'Capture failed. It is safe to retry.');
    } finally {
      setCapturing(false);
    }
  };

  if (!draft) {
    return (
      <WorkspaceLayout breadcrumb="Workspace / Review" stagePill="Step 3 · Review">
        <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3 items-start">
          <p className="font-body text-body-md">There&apos;s no draft for this founder in this tab.</p>
          <Link to={`/drafts/${id || ''}`} className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md">
            Open the studio
          </Link>
        </div>
      </WorkspaceLayout>
    );
  }

  const tier = companies.flatMap((c) => c.founders).find((f) => f.affiliationId === draft.affiliationId)?.contactTier;
  const step: Step = shownCapture ? 'captured' : draft.approval && !expired ? 'approved' : 'verify';
  const allChecked = unresolved.length > 0 && unresolved.every((c) => checked[c.text]);
  const mm = secondsLeft !== null ? String(Math.floor(secondsLeft / 60)).padStart(2, '0') : '--';
  const ss = secondsLeft !== null ? String(secondsLeft % 60).padStart(2, '0') : '--';

  return (
    <WorkspaceLayout breadcrumb="Workspace / Review & capture" stagePill={`Step 3 · rev ${draft.revision}`}>
      <div className="max-w-3xl flex flex-col gap-unit-6">
        <div className="flex flex-col gap-unit-5">
          <PageHeader
            eyebrow="Before anything is captured"
            title="Review &amp;"
            accent="capture"
            back={
              <Link to={`/drafts/${draft.affiliationId}`} className="self-start font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface">
                ← Back to the studio
              </Link>
            }
            description="Every claim is checked before a test capture. Nothing is sent to the founder."
          />
          <Stepper step={step} />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-unit-4">
          <div className="p-unit-4 rounded bg-light-surface-container-low border border-light-outline-variant">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block">INTENDED RECIPIENT</span>
            <strong>
              {draft.founderName} · {draft.companyName}
            </strong>
            {tier && (
              <div className="mt-unit-1.5">
                <TierChip tier={tier} />
              </div>
            )}
            <span className="block font-body text-body-sm text-light-on-surface-variant mt-unit-1">Not contacted by this app.</span>
          </div>
          <div className="p-unit-4 rounded bg-light-surface-container border border-light-primary/40">
            <span className="font-mono text-mono-sm text-light-primary block">TEST CAPTURE GOES TO</span>
            <strong className="font-mono break-all">capture-sink@example.invalid</strong>
            <span className="block font-body text-body-sm text-light-on-surface-variant mt-unit-1">A reserved address no mail server accepts.</span>
          </div>
        </div>

        <section className="p-unit-5 sm:p-unit-6 rounded bg-light-surface-container-low border border-light-outline-variant">
          <span className="font-mono text-mono-sm text-light-on-surface-variant block mb-unit-1">EXACT TEXT · REVISION {draft.revision}</span>
          <strong className="block mb-unit-3 font-title text-title-md">{draft.subject}</strong>
          <p className="font-body text-body-md whitespace-pre-line">{stripCitations(draft.body)}</p>
        </section>

        {reviewing && (
          <p className="font-mono text-mono-sm text-light-on-surface-variant" role="status">
            Re-checking every claim against your profile and the live catalog…
          </p>
        )}

        {unresolved.length > 0 && (
          <section className="p-unit-5 rounded-md bg-warning-container/60 border border-warning/40 flex flex-col gap-unit-3" aria-labelledby="unresolved-title">
            <h2 id="unresolved-title" className="font-title text-title-md text-on-warning-container">
              {unresolved.length} sentence{unresolved.length === 1 ? '' : 's'} aren&apos;t backed by your profile or the catalog
            </h2>
            <p className="font-body text-body-sm text-on-warning-container">
              Confirm each one is true, or remove it. Confirmed sentences are labelled as your own claims, never as catalog-verified.
            </p>
            <ul className="flex flex-col gap-unit-2">
              {unresolved.map((cl) => (
                <li key={cl.clauseId} className="p-unit-3 rounded bg-light-surface border border-light-outline-variant flex flex-wrap items-start justify-between gap-unit-3">
                  <label className="flex items-start gap-unit-2.5 cursor-pointer flex-1 min-w-[200px]">
                    <input
                      type="checkbox"
                      checked={Boolean(checked[cl.text])}
                      onChange={(e) => setChecked((prev) => ({ ...prev, [cl.text]: e.target.checked }))}
                      className="mt-1 rounded-[4px] border-light-outline text-light-primary"
                    />
                    <span className="font-body text-body-sm">
                      <span className="sr-only">I confirm this is true: </span>
                      {cl.text}
                    </span>
                  </label>
                  <button type="button" onClick={() => removeClause(cl.text)} className="font-label text-label-sm text-light-on-surface-variant hover:text-error">
                    Remove from draft
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              disabled={reviewing || !allChecked}
              onClick={() => void runReview(unresolved.filter((c) => checked[c.text]).map((c) => c.text))}
              className="self-start px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-50"
            >
              Confirm and approve
            </button>
          </section>
        )}

        {errorMsg && unresolved.length === 0 && (
          <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm flex flex-wrap items-center justify-between gap-unit-3" role="alert">
            <span>{errorMsg}</span>
            {errorCode?.startsWith('STALE_') ? (
              <Link to={`/drafts/${draft.affiliationId}`} className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
                Regenerate in the studio
              </Link>
            ) : (
              <button type="button" disabled={reviewing} onClick={() => void runReview()} className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
                Verify again
              </button>
            )}
          </div>
        )}

        {draft.approval && !shownCapture && (
          <section className={`p-unit-4 rounded border flex flex-col gap-unit-2 ${expired ? 'bg-warning-container/50 border-warning/40' : 'bg-success-container/40 border-success/30'}`}>
            <div className="flex flex-wrap items-center justify-between gap-unit-2">
              <strong className="font-title text-title-md">{expired ? 'Approval expired' : 'Approved for test capture'}</strong>
              <span className="font-mono text-mono-sm tabular-nums" aria-live="off">
                {expired ? 'Verify again to continue' : `expires in ${mm}:${ss}`}
              </span>
            </div>
            <p className="font-mono text-mono-sm">
              {draft.approval.claimSummary.sourceSupported} grounded · {draft.approval.claimSummary.userConfirmed} confirmed by you · 0 unresolved
            </p>
            <p className="font-mono text-mono-sm text-light-on-surface-variant truncate" title={draft.approval.canonicalDigest}>
              Signed digest {draft.approval.canonicalDigest.slice(0, 16)}… binds this exact text, its claims and the test sink.
            </p>
            {expired && (
              <button type="button" onClick={() => void runReview()} className="self-start px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm">
                Verify again
              </button>
            )}
          </section>
        )}

        {shownCapture && (
          <section className="p-unit-5 rounded-md bg-success-container/30 border border-success/40 flex flex-col gap-unit-4">
            <div className="flex flex-wrap items-center justify-between gap-unit-2">
              <h2 className="font-title text-title-md text-on-success-container">Test email captured · {shownCapture.captureId}</h2>
              <div className="flex gap-unit-2">
                <button
                  type="button"
                  onClick={() => downloadText(shownCapture.emlFilename, shownCapture.mime, 'message/rfc822')}
                  className="px-unit-3.5 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
                >
                  Download .eml
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    setCopied(await copyText(`Subject: ${draft.subject}\n\n${stripCitations(draft.body)}`));
                    window.setTimeout(() => setCopied(false), 2500);
                  }}
                  className="px-unit-3.5 py-unit-1.5 rounded border border-light-outline-variant bg-light-surface font-label text-label-sm"
                >
                  {copied ? 'Copied ✓' : 'Copy note'}
                </button>
              </div>
            </div>
            <MimeViewer mime={shownCapture.mime} />
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Nothing was sent. To reach out for real, copy the note and send it from your own email, then mark it{' '}
              <strong>Sent by me</strong> in the tracker. Re-capturing this approval returns the same message, so duplicate clicks
              are harmless.
            </p>
            <Link to="/outreach" className="self-start font-label text-label-md text-light-primary underline">
              Open the outreach tracker →
            </Link>
          </section>
        )}

        {!shownCapture && (
          <div className="flex justify-end">
            <button
              type="button"
              disabled={!draft.approval || expired || capturing || reviewing}
              onClick={() => void handleCapture()}
              className="px-unit-6 py-unit-3 rounded bg-light-primary text-light-on-primary font-label text-label-lg disabled:opacity-50"
            >
              {capturing ? 'Capturing…' : 'Capture test email'}
            </button>
          </div>
        )}
      </div>
    </WorkspaceLayout>
  );
}
