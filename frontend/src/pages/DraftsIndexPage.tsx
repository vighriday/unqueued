import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../components/Drawer';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';
import type { WorkspaceDraftState } from '../types/api';

const ANGLE_LABEL: Record<string, string> = {
  builder_proof_of_work: 'Proof of work',
  product_insight: 'Product insight',
  direct_role_ask: 'Role ask',
};

type DraftStage = 'captured' | 'reviewed' | 'draft';

function stageOf(draft: WorkspaceDraftState, capturedDrafts: Set<string>): DraftStage {
  if (capturedDrafts.has(`${draft.draftId}:${draft.revision}`)) return 'captured';
  if (draft.approval && new Date(draft.approval.expiresAt).getTime() > Date.now()) return 'reviewed';
  return 'draft';
}

const STAGE_META: Record<DraftStage, { label: string; className: string }> = {
  draft: { label: 'Draft', className: 'bg-light-surface-container text-light-on-surface-variant' },
  reviewed: { label: 'Reviewed · ready to capture', className: 'bg-info-container text-on-info-container' },
  captured: { label: 'Test captured', className: 'bg-success-container text-on-success-container' },
};

export function DraftsIndexPage() {
  const { draftsByAff, outreachEvents, removeDraft, profileVersion } = useWorkspace();
  const [pendingDelete, setPendingDelete] = useState<WorkspaceDraftState | null>(null);
  const drafts = Object.values(draftsByAff);
  const captured = new Set(outreachEvents.map((e) => `${e.draftId}:${e.revision}`));

  return (
    <WorkspaceLayout breadcrumb="Workspace / Drafts" stagePill="Step 3 · Grounded drafts">
      <div className="flex flex-col gap-unit-6">
        <div>
          <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg">Drafts</h1>
          <p className="font-body text-body-md text-light-on-surface-variant mt-unit-1 max-w-2xl">
            One working draft per founder, stored in this tab only. Review verifies every claim before a test capture.
          </p>
        </div>

        {drafts.length === 0 ? (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">No drafts yet</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Pick a founder in Discover and choose “Draft note”. Drafts are grounded in your confirmed facts and the
              founder&apos;s reviewed evidence.
            </p>
            <Link to="/discover" className="px-unit-5 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md">
              Open Discover
            </Link>
          </div>
        ) : (
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-unit-4">
            {drafts.map((d) => {
              const stage = stageOf(d, captured);
              const outdated = d.profileVersion !== profileVersion;
              const words = d.body.trim().split(/\s+/).filter(Boolean).length;
              return (
                <li key={d.affiliationId} className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                  <div className="flex flex-wrap items-start justify-between gap-unit-2">
                    <div className="min-w-0">
                      <h2 className="font-title text-title-md">{d.founderName}</h2>
                      <p className="font-body text-body-sm text-light-on-surface-variant">{d.companyName}</p>
                    </div>
                    <span className={`px-unit-2 py-unit-0.5 rounded-full font-mono text-mono-sm ${STAGE_META[stage].className}`}>
                      {STAGE_META[stage].label}
                    </span>
                  </div>
                  <p className="font-label text-label-lg truncate" title={d.subject}>
                    {d.subject}
                  </p>
                  <p className="font-body text-body-sm text-light-on-surface-variant line-clamp-3 whitespace-pre-line">
                    {d.body.split('\n').slice(2).join(' ')}
                  </p>
                  <div className="flex flex-wrap gap-x-unit-3 gap-y-unit-1 font-mono text-mono-sm text-light-on-surface-variant">
                    <span>{ANGLE_LABEL[d.angle] ?? d.angle}</span>
                    <span>rev {d.revision}</span>
                    <span>{words} words</span>
                    {outdated && <span className="text-warning">profile changed since drafting</span>}
                  </div>
                  <div className="mt-auto flex flex-wrap items-center justify-between gap-unit-2 pt-unit-3 border-t border-light-outline-variant">
                    <button
                      type="button"
                      onClick={() => setPendingDelete(d)}
                      className="font-label text-label-sm text-light-on-surface-variant hover:text-error"
                    >
                      Discard
                    </button>
                    <div className="flex gap-unit-2">
                      <Link to={`/drafts/${d.affiliationId}`} className="px-unit-3.5 py-unit-1.5 rounded border border-light-outline-variant font-label text-label-sm hover:bg-light-surface-container">
                        Edit
                      </Link>
                      <Link to={`/drafts/${d.affiliationId}/review`} className="px-unit-3.5 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm">
                        {stage === 'draft' ? 'Review' : 'Open review'}
                      </Link>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Discard this draft?"
        body={pendingDelete ? `Your edits to the note for ${pendingDelete.founderName} will be removed from this tab. Captured test messages stay in the tracker.` : ''}
        confirmLabel="Discard draft"
        tone="danger"
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          if (pendingDelete) removeDraft(pendingDelete.affiliationId);
          setPendingDelete(null);
        }}
      />
    </WorkspaceLayout>
  );
}
