import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';

export function SettingsPage() {
  const {
    health,
    persistPersonalSession,
    setPersistPersonalSession,
    resetWorkspace,
    profileMode,
  } = useWorkspace();

  return (
    <WorkspaceLayout breadcrumb="Workspace / Settings" stagePill="Privacy & Runtime">
      <div className="max-w-3xl flex flex-col gap-unit-6">
        <h1 className="font-headline text-headline-lg">Workspace settings &amp; privacy</h1>

        <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
          <div className="flex justify-between items-center">
            <div>
              <strong className="block">Semantic retrieval &amp; ranking runtime</strong>
              <span className="font-body text-body-sm text-light-on-surface-variant">
                {health
                  ? `Active mode: ${health.rankMode} · Model: ${health.modelVersion} · Release: ${health.catalogRelease}`
                  : 'Checking API health...'}
              </span>
            </div>
            <span
              className={`px-unit-2.5 py-unit-1 rounded-full font-mono text-mono-sm ${
                health?.semanticReady
                  ? 'bg-success-container text-on-success-container'
                  : 'bg-info-container text-on-info-container'
              }`}
            >
              {health?.semanticReady ? 'Semantic Ready' : 'Lexical Mode'}
            </span>
          </div>
        </div>

        <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex items-center justify-between gap-unit-4">
          <div>
            <strong className="block">Opt-in tab storage for custom profiles</strong>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Sample mode caches non-sensitive sample data per tab. Custom personal profiles remain strictly in memory unless you opt into sessionStorage here.
            </span>
          </div>
          <input
            type="checkbox"
            checked={persistPersonalSession}
            disabled={profileMode === 'sample'}
            onChange={(e) => setPersistPersonalSession(e.target.checked)}
            className="h-5 w-5 rounded border-light-outline text-light-primary"
          />
        </div>

        <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex items-center justify-between gap-unit-4">
          <div>
            <strong className="block">Reset browser workspace</strong>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Clears all confirmed profile facts, drafts, approval receipts, captured events, and session storage keys immediately.
            </span>
          </div>
          <button
            type="button"
            onClick={resetWorkspace}
            className="px-unit-4 py-unit-2 rounded bg-error text-on-error font-label text-label-sm shrink-0"
          >
            Reset workspace
          </button>
        </div>
      </div>
    </WorkspaceLayout>
  );
}
