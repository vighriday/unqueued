import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { ApiClientError, api } from '../services/api';
import { useWorkspace } from '../state/workspaceContext';
import type { CaptureResponse, ClaimClause } from '../types/api';

export function DraftReviewPage() {
  const { id } = useParams<{ id: string }>();
  const {
    facts,
    draftsByAff,
    saveDraft,
    setDraftApproval,
    recordCapturedEvent,
  } = useWorkspace();

  const draft = id ? draftsByAff[id] : undefined;

  const [reviewing, setReviewing] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [unresolvedClauses, setUnresolvedClauses] = useState<ClaimClause[]>([]);
  const [checkedTexts, setCheckedTexts] = useState<Record<string, boolean>>({});
  const [captureResult, setCaptureResult] = useState<CaptureResponse | null>(null);

  const runReview = async (extraConfirmed: string[] = []) => {
    if (!draft) return;
    setReviewing(true);
    setErrorMsg(null);
    setErrorCode(null);
    setUnresolvedClauses([]);
    const mergedConfirmed = Array.from(new Set([...draft.confirmedUserClauses, ...extraConfirmed]));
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
        confirmedUserClauses: mergedConfirmed,
        confirmedFacts: facts,
      });
      saveDraft({
        ...draft,
        confirmedUserClauses: mergedConfirmed,
        approval,
      });
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorCode(err.code);
        if (err.code === 'UNRESOLVED_CLAIMS') {
          const evalClaims = err.details?.evaluatedClaims ?? [];
          setUnresolvedClauses(evalClaims.filter((c) => c.status === 'unresolved'));
        }
        setErrorMsg(err.message);
      } else {
        setErrorCode(null);
        setErrorMsg(err instanceof Error ? err.message : 'Unable to review draft.');
      }
      setDraftApproval(draft.affiliationId, null);
    } finally {
      setReviewing(false);
    }
  };

  useEffect(() => {
    if (draft && !draft.approval && !captureResult) {
      void runReview();
    }
  }, [draft?.draftId, draft?.revision]);

  const handleConfirmUnresolved = () => {
    const newlyConfirmed = unresolvedClauses
      .filter((c) => checkedTexts[c.text])
      .map((c) => c.text);
    void runReview(newlyConfirmed);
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
        revision: cap.revision,
        state: 'TEST_CAPTURED',
        capturedAt: cap.capturedAt,
        fixedCaptureSink: cap.fixedCaptureSink,
        emlFilename: cap.emlFilename,
        mime: cap.mime,
        manualOutcome: 'Not contacted (capture only)',
        note: `Captured at ${cap.fixedCaptureSink}`,
      });
        } catch (err) {
      setErrorCode(err instanceof ApiClientError ? err.code : null);
      setErrorMsg(err instanceof Error ? err.message : 'Capture failed.');
    } finally {
      setCapturing(false);
    }
  };

  const downloadEml = () => {
    if (!captureResult) return;
    const blob = new Blob([captureResult.mime], { type: 'message/rfc822' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = captureResult.emlFilename;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!draft) {
    return (
      <WorkspaceLayout breadcrumb="Workspace / Final review" stagePill="Stage 3: Approval">
        <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant">
          <p className="font-body text-body-md">No active draft found for this affiliation.</p>
          <Link to={`/drafts/${id || ''}`} className="text-light-primary underline mt-unit-2 inline-block">
            Open Outreach Studio →
          </Link>
        </div>
      </WorkspaceLayout>
    );
  }

  return (
    <WorkspaceLayout breadcrumb="Workspace / Final review" stagePill={`Stage 3: Approval · rev_${draft.revision}`}>
      <div className="max-w-3xl flex flex-col gap-unit-6">
        <div className="p-unit-4 rounded bg-info-container text-on-info-container font-body text-body-sm">
          <strong>Controlled capture mode:</strong> The public web app never connects to SMTP and never sends mail to real founders. Approved drafts capture deterministically as RFC 5322 <code className="font-mono">.eml</code> artifacts addressed to <code className="font-mono">capture-sink@example.invalid</code>.
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-4">
          <div className="p-unit-4 rounded bg-light-surface-container-low border border-light-outline-variant">
            <span className="font-mono text-mono-sm text-light-on-surface-variant block">INTENDED FOUNDER</span>
            <strong>
              {draft.founderName} · {draft.companyName}
            </strong>
          </div>
          <div className="p-unit-4 rounded bg-light-surface-container border border-light-primary/40">
            <span className="font-mono text-mono-sm text-light-primary block">LOCKED CAPTURE SINK</span>
            <strong className="font-mono">capture-sink@example.invalid</strong>
          </div>
        </div>

        <div className="p-unit-6 rounded bg-light-surface-container-low border border-light-outline-variant">
          <span className="font-mono text-mono-sm text-light-on-surface-variant block mb-unit-1">
            EXACT REVISION {draft.revision}
          </span>
          <strong className="block mb-unit-2">{draft.subject}</strong>
          <p className="font-body text-body-sm whitespace-pre-line">{draft.body}</p>
        </div>

        {unresolvedClauses.length > 0 && (
          <div className="p-unit-5 rounded-md bg-warning-container/60 border border-warning/40 flex flex-col gap-unit-3">
            <strong className="font-title text-title-md text-on-warning-container">
              Edited factual clauses require your confirmation
            </strong>
            <p className="font-body text-body-sm text-on-warning-container">
              {errorMsg}
            </p>
            <div className="flex flex-col gap-unit-2">
              {unresolvedClauses.map((cl) => (
                <label key={cl.clauseId} className="flex items-start gap-unit-2.5 p-unit-3 rounded bg-light-surface border border-light-outline-variant cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(checkedTexts[cl.text])}
                    onChange={(e) =>
                      setCheckedTexts((prev) => ({ ...prev, [cl.text]: e.target.checked }))
                    }
                    className="mt-1 rounded border-light-outline text-light-primary"
                  />
                  <span className="font-body text-body-sm">{cl.text}</span>
                </label>
              ))}
            </div>
            <button
              type="button"
              disabled={reviewing || !unresolvedClauses.every((c) => checkedTexts[c.text])}
              onClick={handleConfirmUnresolved}
              className="self-start px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-50"
            >
              Confirm edited claims &amp; mint token
            </button>
          </div>
        )}

        {errorMsg && unresolvedClauses.length === 0 && (
          <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm flex flex-wrap items-center justify-between gap-unit-3">
            <span>{errorMsg}</span>
            <div className="flex flex-wrap gap-unit-2">
              {errorCode?.startsWith('STALE_') ? (
                <Link
                  to={`/drafts/${draft.affiliationId}`}
                  className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface"
                >
                  Return to studio to regenerate
                </Link>
              ) : (
                <button
                  type="button"
                  disabled={reviewing}
                  onClick={() => void runReview()}
                  className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface"
                >
                  Re-verify &amp; mint fresh token
                </button>
              )}
            </div>
          </div>
        )}

        {draft.approval && !captureResult && (
          <div className="p-unit-4 rounded bg-success-container/40 border border-success/30 flex flex-col gap-unit-1 font-mono text-mono-sm text-on-success-container">
            <div>
              <strong>Approval verified:</strong> {draft.approval.claimSummary.sourceSupported} source-supported ·{' '}
              {draft.approval.claimSummary.userConfirmed} user-confirmed · 0 unresolved
            </div>
            <div className="truncate">Digest: {draft.approval.canonicalDigest}</div>
            <div>Token expires: {draft.approval.expiresAt}</div>
          </div>
        )}

        {captureResult && (
          <div className="p-unit-5 rounded-md bg-success-container/40 border border-success/40 flex flex-col gap-unit-3">
            <div className="flex flex-wrap items-center justify-between gap-unit-2">
              <strong className="text-on-success-container font-title text-title-md">
                {captureResult.state} ({captureResult.captureId})
              </strong>
              <button
                type="button"
                onClick={downloadEml}
                className="px-unit-3.5 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
              >
                Download .eml
              </button>
            </div>
            <pre className="p-unit-3 rounded bg-dark-surface text-dark-on-surface font-mono text-mono-sm overflow-x-auto max-h-60">
              {captureResult.mime}
            </pre>
            <Link to="/outreach" className="underline font-label text-label-md text-light-primary">
              View in Outreach Tracker →
            </Link>
          </div>
        )}

        <div className="flex justify-between items-center">
          <Link to={`/drafts/${draft.affiliationId}`} className="font-label text-label-md text-light-on-surface-variant">
            ← Edit message
          </Link>
          {!captureResult && (
            <button
              type="button"
              disabled={!draft.approval || capturing || reviewing}
              onClick={handleCapture}
              className="px-unit-6 py-unit-3 rounded bg-light-primary text-light-on-primary font-label text-label-lg disabled:opacity-50"
            >
              {capturing ? 'Capturing MIME...' : 'Capture test email (.eml)'}
            </button>
          )}
        </div>
      </div>
    </WorkspaceLayout>
  );
}
