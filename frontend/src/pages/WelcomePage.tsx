import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../components/Drawer';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';

type Choice = 'sample' | 'custom';

export function WelcomePage() {
  const navigate = useNavigate();
  const { loadSampleProfile, startCustomProfile, health, profileMode, facts, draftsByAff } = useWorkspace();
  const [pending, setPending] = useState<Choice | null>(null);

  const draftCount = Object.keys(draftsByAff).length;
  const factCount = facts.skills.length + facts.projects.length + facts.pastEmployers.length + facts.institutions.length;
  // Sample data is disposable; a custom profile or any draft is work worth confirming before replacing.
  const hasWork = draftCount > 0 || (profileMode === 'custom' && factCount > 0);

  const start = (choice: Choice) => {
    if (choice === 'sample') loadSampleProfile();
    else startCustomProfile();
    navigate('/profile');
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Overview" stagePill="Profile → Discover → Draft → Track">
      <div className="max-w-3xl flex flex-col gap-unit-8">
        <div>
          <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg mb-unit-2">Start with what&apos;s true about your work.</h1>
          <p className="font-body text-body-lg text-light-on-surface-variant">
            Try the sample candidate, or read your own CV inside this browser. Every match and draft traces back to facts you confirm.
          </p>
        </div>

        {hasWork && (
          <div className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-primary flex flex-wrap items-center justify-between gap-unit-3">
            <div>
              <h2 className="font-title text-title-md">Continue where you left off</h2>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                {profileMode === 'sample' ? 'Sample profile' : 'Your profile'} · {factCount} confirmed fact(s) · {draftCount} draft(s)
              </p>
            </div>
            <div className="flex gap-unit-2">
              <Link to="/profile" className="px-unit-4 py-unit-2 rounded border border-light-outline-variant font-label text-label-sm hover:bg-light-surface-container">
                Edit profile
              </Link>
              <Link to="/discover" className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm">
                Open Discover →
              </Link>
            </div>
          </div>
        )}

        <div className="p-unit-4 rounded bg-info-container/70 text-on-info-container font-body text-body-sm">
          <strong>Privacy &amp; capture guarantee:</strong> your PDF never leaves the browser. Only confirmed facts reach the stateless
          matching API, and test emails are captured to <code className="font-mono">capture-sink@example.invalid</code>; nothing is sent to
          a founder.
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-6">
          <button
            type="button"
            onClick={() => (hasWork ? setPending('sample') : start('sample'))}
            className="text-left p-unit-6 rounded-lg bg-light-surface-container-low border-2 border-light-primary hover:bg-light-surface-container/60 flex flex-col gap-unit-3 transition-colors"
          >
            <span className="px-unit-2.5 py-unit-0.5 self-start rounded-full bg-success-container text-on-success-container font-label text-label-sm">
              Fastest path · about a minute
            </span>
            <span className="font-headline text-headline-md">Use the sample candidate</span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Aarav: Python, FastAPI and PostgreSQL projects with preferences, ready to rank against {health?.companyCount ?? 30} curated
              Indian startups.
            </span>
          </button>

          <button
            type="button"
            onClick={() => (hasWork ? setPending('custom') : start('custom'))}
            className="text-left p-unit-6 rounded-lg bg-light-surface-container-low border border-light-outline-variant hover:border-light-primary flex flex-col gap-unit-3 transition-colors"
          >
            <span className="px-unit-2.5 py-unit-0.5 self-start rounded-full bg-light-surface-container font-label text-label-sm">
              Browser-only extraction
            </span>
            <span className="font-headline text-headline-md">Build my own profile</span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Drop a PDF CV or paste text. Skills, past employers and projects are proposed for you to confirm; nothing is uploaded.
            </span>
          </button>
        </div>
      </div>

      <ConfirmDialog
        open={pending !== null}
        title={pending === 'sample' ? 'Switch to the sample profile?' : 'Start a new profile?'}
        body={`Your current profile and ${draftCount} draft(s) are replaced. Tracker entries and captured test emails are kept.`}
        confirmLabel={pending === 'sample' ? 'Load sample' : 'Start fresh'}
        tone="danger"
        onCancel={() => setPending(null)}
        onConfirm={() => {
          const choice = pending;
          setPending(null);
          if (choice) start(choice);
        }}
      />
    </WorkspaceLayout>
  );
}
