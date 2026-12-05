import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useWorkspace } from '../state/workspaceContext';
import { BrandMark } from './BrandMark';
import { MatchDrawer } from './MatchDrawer';

interface WorkspaceLayoutProps {
  breadcrumb: string;
  stagePill: string;
  children: React.ReactNode;
}

export function WorkspaceLayout({ breadcrumb, stagePill, children }: WorkspaceLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const { candidateName, profileMode, matches, draftsByAff } = useWorkspace();

  const firstDraftId =
    Object.keys(draftsByAff)[0] ||
    matches?.results[0]?.affiliationId ||
    'aff_bluecopa_satya_buddhavarapu';

  const navItems = [
    { to: '/welcome', prefix: '/welcome', icon: 'explore', label: 'Overview' },
    { to: '/profile', prefix: '/profile', icon: 'person', label: 'My profile' },
    { to: '/discover', prefix: '/discover', icon: 'travel_explore', label: 'Discover' },
    { to: `/drafts/${firstDraftId}`, prefix: '/drafts', icon: 'edit_note', label: 'Drafts' },
    { to: '/outreach', prefix: '/outreach', icon: 'send', label: 'Outreach' },
    { to: '/data', prefix: '/data', icon: 'analytics', label: 'Data transparency' },
  ];

  const initials =
    candidateName
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0]?.toUpperCase() || '')
      .join('') || 'U';

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-light-surface text-light-on-surface">
      <aside className="w-full lg:w-[248px] shrink-0 bg-light-surface-container-low border-b lg:border-b-0 lg:border-r border-light-outline-variant flex flex-col justify-between">
        <div>
          <div className="px-unit-5 py-unit-4 border-b border-light-outline-variant flex items-center justify-between">
            <BrandMark variant="light" to="/" />
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-expanded={mobileOpen}
              aria-label="Toggle workspace navigation"
              className="lg:hidden p-unit-1.5 rounded border border-light-outline-variant"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                menu
              </span>
            </button>
          </div>

          <nav
            aria-label="Workspace navigation"
            className={`${mobileOpen ? 'flex' : 'hidden'} lg:flex flex-col gap-unit-1 p-unit-3`}
          >
            {navItems.map((item) => {
              const active = location.pathname.startsWith(item.prefix);
              return (
                <Link
                  key={item.prefix}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-unit-3 px-unit-3 py-unit-2 rounded font-label text-label-md transition-colors ${
                    active
                      ? 'bg-light-primary-container/50 text-light-on-primary-container'
                      : 'text-light-on-surface-variant hover:bg-light-surface-container'
                  }`}
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className={`${mobileOpen ? 'flex' : 'hidden'} lg:flex flex-col gap-unit-2 p-unit-3 border-t border-light-outline-variant`}>
          <Link
            to="/settings"
            onClick={() => setMobileOpen(false)}
            className={`flex items-center gap-unit-3 px-unit-3 py-unit-2 rounded font-label text-label-md ${
              location.pathname === '/settings'
                ? 'bg-light-primary-container/50 text-light-on-primary-container'
                : 'text-light-on-surface-variant hover:bg-light-surface-container'
            }`}
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              settings
            </span>
            <span>Workspace settings</span>
          </Link>
          <div
            className={`px-unit-3 py-unit-2 rounded font-mono text-mono-sm ${
              profileMode === 'sample'
                ? 'bg-warning-container/70 text-on-warning-container'
                : 'bg-success-container/60 text-on-success-container'
            }`}
          >
            {profileMode === 'sample' ? 'Sample profile · Capture-only' : 'Custom browser profile · Capture-only'}
          </div>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-light-surface-container-low border-b border-light-outline-variant px-unit-4 sm:px-unit-8 py-unit-3.5 flex flex-wrap items-center justify-between gap-unit-4">
          <div className="flex items-center gap-unit-3">
            <span className="font-mono text-mono-sm text-light-on-surface-variant">{breadcrumb}</span>
            <span className="px-unit-2.5 py-unit-0.5 rounded-full bg-light-surface-container border border-light-outline-variant font-mono text-mono-sm text-light-primary">
              {stagePill}
            </span>
          </div>
          <div className="flex items-center gap-unit-3">
            <Link to="/" className="font-label text-label-sm text-light-on-surface-variant hover:text-light-on-surface">
              Landing page
            </Link>
            <span className="font-label text-label-md text-light-on-surface">{candidateName}</span>
            <span className="w-8 h-8 rounded-full bg-light-primary text-light-on-primary inline-flex items-center justify-center font-mono text-mono-sm">
              {initials}
            </span>
          </div>
        </header>

        <main className="flex-1 max-w-6xl w-full mx-auto px-unit-4 sm:px-unit-8 py-unit-8">{children}</main>
      </div>

      <MatchDrawer />
    </div>
  );
}
