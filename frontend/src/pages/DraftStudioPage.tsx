import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { api } from '../services/api';
import { useWorkspace } from '../state/workspaceContext';
import type { OutreachAngle, PersonDossierResponse } from '../types/api';

const ANGLES: Array<{ value: OutreachAngle; label: string; hint: string }> = [
  { value: 'builder_proof_of_work', label: 'Builder proof-of-work', hint: 'Leads with your technical project' },
  { value: 'product_insight', label: 'Product insight', hint: 'Leads with company product focus' },
  { value: 'direct_role_ask', label: 'Direct role ask', hint: 'Leads with active hiring signal or exploration' },
];

function normalizeClauseText(text: string): string {
  return text.replace(/\[\d+\]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
}

function isStructuralGreetingOrSignoff(text: string): boolean {
  const norm = text.trim().toLowerCase();
  if (norm.startsWith('hi ') && norm.endsWith(',')) return true;
  if (norm === 'best,' || norm === 'thanks,' || norm === 'warm regards,' || norm === 'regards,') {
    return true;
  }
  const words = norm.split(/\s+/).filter(Boolean);
  return words.length <= 3 && !norm.includes(',') && !norm.includes('.') && !/\d/.test(norm);
}

export function DraftStudioPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const {
    candidateName,
    profileVersion,
    facts,
    health,
    draftsByAff,
    saveDraft,
    setDraftApproval,
  } = useWorkspace();

  const [dossier, setDossier] = useState<PersonDossierResponse | null>(null);
  const [angle, setAngle] = useState<OutreachAngle>('builder_proof_of_work');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const existing = id ? draftsByAff[id] : undefined;

  const generateDraft = async (targetId: string, chosenAngle: OutreachAngle, persDossier?: PersonDossierResponse) => {
    setLoading(true);
    setError(null);
    try {
      const liveHealth = await api.getHealth();
      const release = liveHealth.catalogRelease || health?.catalogRelease || 'unreleased';
      const d = persDossier || dossier || (await api.getPersonDossier(targetId));
      if (!dossier) setDossier(d);
      const resp = await api.postDrafts({
        affiliationId: targetId,
        profileVersion,
        catalogRelease: release,
        angle: chosenAngle,
        candidateName,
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
      setError(err instanceof Error ? err.message : 'Unable to generate grounded draft.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!id) return;
    setDossier(null);
    setError(null);
    api.getPersonDossier(id).then((d) => {
      setDossier(d);
      if (!existing || existing.profileVersion !== profileVersion) {
        void generateDraft(id, angle, d);
      } else {
        setAngle(existing.angle);
      }
    }).catch((err) => setError(err instanceof Error ? err.message : 'Affiliation not found.'));
  }, [id]);

  // Live local diff preview showing which edited clauses will require confirmation on review
  const liveDiffPreview = useMemo(() => {
    if (!existing) return { supported: 0, edited: [] as string[] };
    const genSet = new Set(existing.generatedClaimMap.map((c) => normalizeClauseText(c.text)));
    const segments = existing.body
      .split(/(?<=[.!?])\s+|\n+/)
      .map((s) => s.trim())
      .filter(Boolean);
    let supported = 0;
    const edited: string[] = [];
    for (const seg of segments) {
      if (isStructuralGreetingOrSignoff(seg)) {
        continue;
      }
      if (genSet.has(normalizeClauseText(seg))) {
        supported += 1;
      } else {
        edited.push(seg);
      }
    }
    return { supported, edited };
  }, [existing]);

  if (!id) return null;

  const wordCount = existing ? existing.body.trim().split(/\s+/).filter(Boolean).length : 0;
  const misleadingSubject = existing ? /^(re|fwd)\s*:/i.test(existing.subject.trim()) : false;
  const subjectTooLong = existing ? existing.subject.trim().length > 70 : false;

  const evidenceById = new Map((dossier?.evidence ?? []).map((e) => [e.id, e]));

  const handleEditSubject = (nextSubj: string) => {
    if (!existing) return;
    saveDraft({
      ...existing,
      subject: nextSubj,
      revision: existing.revision + 1,
      approval: null,
    });
  };

  const handleEditBody = (nextBody: string) => {
    if (!existing) return;
    saveDraft({
      ...existing,
      body: nextBody,
      revision: existing.revision + 1,
      approval: null,
    });
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Outreach Studio" stagePill="Stage 3: Grounded Draft">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-center justify-between gap-unit-4">
          <div>
            <Link to={`/people/${id}`} className="font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface">
              ← Back to founder dossier
            </Link>
            <h1 className="font-headline text-headline-lg mt-unit-1">Outreach Studio</h1>
            <p className="font-mono text-mono-sm text-light-on-surface-variant">
              {dossier ? `${dossier.displayName} · ${dossier.company.name}` : id} · Revision rev_{existing?.revision ?? 1}
            </p>
          </div>
          <div className="flex flex-wrap gap-unit-3">
            <button
              type="button"
              disabled={loading}
              onClick={() => void generateDraft(id, angle)}
              className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md hover:bg-light-surface-container"
            >
              {loading ? 'Generating...' : 'Regenerate'}
            </button>
            <button
              type="button"
              disabled={!existing || loading || subjectTooLong || misleadingSubject}
              onClick={() => {
                if (existing) setDraftApproval(existing.affiliationId, null);
                navigate(`/drafts/${id}/review`);
              }}
              className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md disabled:opacity-50"
            >
              Review &amp; verify claims →
            </button>
          </div>
        </div>

        {/* Angle Selector */}
        <div className="flex flex-wrap gap-unit-2">
          {ANGLES.map((a) => {
            const active = angle === a.value;
            return (
              <button
                key={a.value}
                type="button"
                disabled={loading}
                onClick={() => {
                  setAngle(a.value);
                  void generateDraft(id, a.value);
                }}
                className={`px-unit-3.5 py-unit-2 rounded border text-left transition-colors ${
                  active
                    ? 'bg-light-primary text-light-on-primary border-light-primary'
                    : 'bg-light-surface-container-low border-light-outline-variant'
                }`}
              >
                <span className="font-label text-label-md block">{a.label}</span>
                <span className={`font-mono text-mono-sm ${active ? 'text-signal-mint' : 'text-light-on-surface-variant'}`}>
                  {a.hint}
                </span>
              </button>
            );
          })}
        </div>

        {error && (
          <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm">
            {error}
          </div>
        )}

        {existing && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
            <div className="lg:col-span-7 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
              <label className="flex flex-col gap-unit-1">
                <div className="flex justify-between font-label text-label-sm">
                  <span>Subject (no RE:/FWD:, max 70 chars)</span>
                  <span className={subjectTooLong ? 'text-error font-mono' : 'font-mono text-light-on-surface-variant'}>
                    {existing.subject.length}/70
                  </span>
                </div>
                <input
                  type="text"
                  value={existing.subject}
                  onChange={(e) => handleEditSubject(e.target.value)}
                  className="rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant text-body-md"
                />
                {misleadingSubject && (
                  <span className="text-error font-mono text-mono-sm">Remove RE: or FWD: prefix before review.</span>
                )}
              </label>

              <label className="flex flex-col gap-unit-1">
                <div className="flex justify-between font-label text-label-sm">
                  <span>Message body (target 70–130 words)</span>
                  <span className="font-mono text-light-on-surface-variant">{wordCount} words</span>
                </div>
                <textarea
                  rows={12}
                  value={existing.body}
                  onChange={(e) => handleEditBody(e.target.value)}
                  className="rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant leading-relaxed text-body-md"
                />
              </label>

              {existing.warnings.length > 0 && (
                <div className="p-unit-3 rounded bg-warning-container/60 text-on-warning-container text-body-sm">
                  {existing.warnings.map((w) => (
                    <div key={w}>{w}</div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4 self-start">
              <div>
                <h2 className="font-title text-title-md">Evidence &amp; claim meter</h2>
                <div className="flex flex-wrap gap-unit-2 mt-unit-2 font-mono text-mono-sm">
                  <span className="px-unit-2 py-unit-0.5 rounded bg-success-container text-on-success-container">
                    {liveDiffPreview.supported} source-supported
                  </span>
                  <span
                    className={`px-unit-2 py-unit-0.5 rounded ${
                      liveDiffPreview.edited.length > 0
                        ? 'bg-warning-container text-on-warning-container'
                        : 'bg-light-surface-container text-light-on-surface-variant'
                    }`}
                  >
                    {liveDiffPreview.edited.length} edited / unreviewed
                  </span>
                </div>
              </div>

              {liveDiffPreview.edited.length > 0 && (
                <div className="p-unit-3 rounded bg-warning-container/50 text-on-warning-container text-body-sm">
                  <strong className="block mb-unit-1">Edited clauses detected:</strong>
                  <ul className="list-disc pl-unit-4">
                    {liveDiffPreview.edited.map((ed, i) => (
                      <li key={i}>{ed}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex flex-col gap-unit-3">
                {existing.generatedClaimMap.map((cl) => (
                  <div key={cl.clauseId} className="p-unit-3 rounded bg-light-surface border border-light-outline-variant text-body-sm">
                    <div className="flex items-center justify-between font-mono text-mono-sm mb-unit-1">
                      <span className="text-success font-medium">
                        {cl.citation || 'CTA'} · {cl.status}
                      </span>
                    </div>
                    <p className="text-light-on-surface">{cl.text}</p>
                    {cl.evidenceIds.length > 0 && (
                      <div className="flex flex-wrap gap-unit-2 mt-unit-1.5 font-mono text-mono-sm">
                        {cl.evidenceIds.map((eid) => {
                          const ev = evidenceById.get(eid);
                          return ev ? (
                            <a
                              key={eid}
                              href={ev.sourceUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-light-primary hover:underline"
                            >
                              {eid} ↗
                            </a>
                          ) : (
                            <span key={eid} className="text-light-on-surface-variant">{eid}</span>
                          );
                        })}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </WorkspaceLayout>
  );
}
