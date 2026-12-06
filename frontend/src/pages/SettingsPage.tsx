import { useId, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../components/Drawer';
import { PageHeader } from '../components/PageHeader';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { toneClass } from '../lib/labels';
import { useWorkspace } from '../state/workspaceContext';

export function SettingsPage() {
  const navigate = useNavigate();
  const { health, persistPersonalSession, setPersistPersonalSession, resetWorkspace, profileMode, draftsByAff, outreachEvents } =
    useWorkspace();
  const [confirmingReset, setConfirmingReset] = useState(false);
  const storageId = useId();
  const storageHelpId = useId();
  const draftCount = Object.keys(draftsByAff).length;

  return (
    <WorkspaceLayout breadcrumb="Workspace / Settings" stagePill="Privacy & runtime">
      <div className="max-w-3xl flex flex-col gap-unit-6">
        <PageHeader
          eyebrow="Your data"
          title="Settings &amp;"
          accent="privacy"
          description="Choose what this tab keeps, check what the ranking service is running, or erase the workspace."
        />

        <section className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-wrap justify-between items-start gap-unit-3">
          <div className="min-w-0">
            <h2 className="font-title text-title-md">Ranking runtime</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant break-words">
              {health
                ? `Mode ${health.rankMode} · model ${health.modelVersion} · catalog ${health.catalogRelease}`
                : 'Checking the API…'}
            </p>
            {health && !health.semanticReady && (
              <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">
                The embedding model isn&apos;t loaded, so ranking uses lexical matching. Scores stay explainable either way.
              </p>
            )}
          </div>
          <span className={`px-unit-2.5 py-unit-1 rounded-full font-mono text-mono-sm ${toneClass(health?.semanticReady ? 'success' : 'info')}`}>
            {health?.semanticReady ? 'Semantic ready' : 'Lexical mode'}
          </span>
        </section>

        <section className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex items-start justify-between gap-unit-4">
          <div>
            <label htmlFor={storageId} className="font-title text-title-md block cursor-pointer">
              Keep my own profile when this tab reloads
            </label>
            <p id={storageHelpId} className="font-body text-body-sm text-light-on-surface-variant">
              {profileMode === 'sample'
                ? 'The sample profile is always kept for this tab. This switch applies once you build your own profile.'
                : 'Off by default: your profile, drafts and tracker live only in memory. On: they are saved in this tab’s sessionStorage and cleared when the tab closes. Nothing is ever sent to a server for storage.'}
            </p>
          </div>
          <input
            id={storageId}
            type="checkbox"
            role="switch"
            aria-describedby={storageHelpId}
            checked={persistPersonalSession}
            disabled={profileMode === 'sample'}
            onChange={(e) => setPersistPersonalSession(e.target.checked)}
            className="mt-unit-1 h-5 w-5 shrink-0 rounded-[4px] border-light-outline text-light-primary disabled:opacity-50"
          />
        </section>

        <section className="p-unit-6 rounded-md bg-light-surface-container-low border border-error/40 flex flex-wrap items-center justify-between gap-unit-4">
          <div className="min-w-0">
            <h2 className="font-title text-title-md">Reset this workspace</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Clears your profile, {draftCount} draft(s), approval receipts, {outreachEvents.length} tracker entr
              {outreachEvents.length === 1 ? 'y' : 'ies'} and this tab&apos;s saved session.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setConfirmingReset(true)}
            className="px-unit-4 py-unit-2 rounded bg-error text-on-error font-label text-label-sm shrink-0"
          >
            Reset workspace
          </button>
        </section>
      </div>

      <ConfirmDialog
        open={confirmingReset}
        title="Reset the whole workspace?"
        body="Your profile, drafts, approval receipts and tracker entries are erased from this tab. Download any .eml files you want to keep first. This can’t be undone."
        confirmLabel="Erase everything"
        tone="danger"
        onCancel={() => setConfirmingReset(false)}
        onConfirm={() => {
          resetWorkspace();
          setConfirmingReset(false);
          navigate('/welcome');
        }}
      />
    </WorkspaceLayout>
  );
}
