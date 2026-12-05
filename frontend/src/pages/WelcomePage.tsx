import { useNavigate } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';

export function WelcomePage() {
  const navigate = useNavigate();
  const { loadSampleProfile, startCustomProfile, health } = useWorkspace();

  const handleSample = () => {
    loadSampleProfile();
    navigate('/profile');
  };

  const handleCustom = () => {
    startCustomProfile();
    navigate('/profile');
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Overview" stagePill="Profile → Discover → Connect → Track">
      <div className="max-w-3xl flex flex-col gap-unit-8">
        <div>
          <h1 className="font-headline text-headline-lg mb-unit-2">Start with what&apos;s true about your work.</h1>
          <p className="font-body text-body-lg text-light-on-surface-variant">
            Load the sample candidate profile or extract your own CV locally inside a browser Web Worker.
          </p>
        </div>

        <div className="p-unit-4 rounded bg-info-container/70 text-on-info-container font-body text-body-sm">
          <strong>Privacy &amp; Capture Guarantee:</strong> Raw PDF files never upload to the server. Only confirmed facts reach the stateless matching API, and test emails capture strictly to <code className="font-mono">capture-sink@example.invalid</code>.
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-6">
          <button
            type="button"
            onClick={handleSample}
            className="text-left p-unit-6 rounded-lg bg-light-surface-container-low border-2 border-light-primary hover:bg-light-surface-container/60 flex flex-col gap-unit-3 transition-colors"
          >
            <span className="px-unit-2.5 py-unit-0.5 self-start rounded-full bg-success-container text-on-success-container font-label text-label-sm">
              Sample profile · Fastest path
            </span>
            <h2 className="font-headline text-headline-md">Use sample candidate (Aarav)</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Pre-loaded with Python, FastAPI, PostgreSQL projects and preferences ready to rank against the live {health?.companyCount ?? 30}-startup catalog.
            </p>
          </button>

          <button
            type="button"
            onClick={handleCustom}
            className="text-left p-unit-6 rounded-lg bg-light-surface-container-low border border-light-outline-variant hover:border-light-primary flex flex-col gap-unit-3 transition-colors"
          >
            <span className="px-unit-2.5 py-unit-0.5 self-start rounded-full bg-light-surface-container font-label text-label-sm">
              Browser-only extraction
            </span>
            <h2 className="font-headline text-headline-md">Build my own profile</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Extract text locally with PDF.js or enter skills &amp; projects manually. In-memory by default unless saved in Settings.
            </p>
          </button>
        </div>
      </div>
    </WorkspaceLayout>
  );
}
