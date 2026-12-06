import { useState, type ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { rankModeLabel } from '../lib/labels';
import { useWorkspace } from '../state/workspaceContext';
import { BrandMark } from './BrandMark';
import { MatchDrawer } from './MatchDrawer';

interface WorkspaceLayoutProps {
  breadcrumb: string;
  stagePill: string;
  children: ReactNode;
}

function RuntimeStatus() {
  const { health, healthStatus, refreshHealth } = useWorkspace();
  const base = 'inline-flex items-center gap-unit-1.5 px-unit-2.5 py-unit-1 rounded-full font-mono text-mono-sm whitespace-nowrap';
  if (healthStatus === 'online' && health) {
    const semantic = health.rankMode === 'hybrid_semantic';
    return (
      <span
        className={`${base} ${semantic ? 'bg-success-container text-on-success-container' : 'bg-info-container text-on-info-container'}`}
        title={`Catalog ${health.catalogRelease} · ${health.modelVersion}`}
      >
        <span className="w-1.5 h-1.5 rounded-full bg-current" aria-hidden="true" />
        <span>
          Live<span className="sr-only sm:not-sr-only"> · {rankModeLabel(health.rankMode).toLowerCase()}</span>
        </span>
      </span>
    );
  }
  if (healthStatus === 'offline') {
    return (
      <span className={`${base} bg-warning-container text-on-warning-container`}>
        <span>
          API offline<span className="sr-only sm:not-sr-only"> · snapshot mode</span>
        </span>
        <button type="button" onClick={refreshHealth} className="underline underline-offset-2">
          Retry
        </button>
      </span>
    );
  }
  return (
    <span className={`${base} bg-light-surface-container text-light-on-surface-variant`} role="status">
      <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" aria-hidden="true" />
      {healthStatus === 'waking' ? (
        <span>
          Waking server<span className="sr-only sm:not-sr-only"> (cold start)</span>…
        </span>
      ) : (
        'Connecting…'
      )}
    </span>
  );
}

export function WorkspaceLayout({ breadcrumb, stagePill, children }: WorkspaceLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const { candidateName, profileMode, draftsByAff, outreachEvents, shortlist } = useWorkspace();

  const draftCount = Object.keys(draftsByAff).length;
  const navItems = [
    { to: '/welcome', prefix: '/welcome', icon: 'explore', label: 'Overview', badge: 0 },
    { to: '/profile', prefix: '/profile', icon: 'person', label: 'My profile', badge: 0 },
    { to: '/discover', prefix: '/discover', icon: 'travel_explore', label: 'Discover', badge: shortlist.length },
    { to: '/drafts', prefix: '/drafts', icon: 'edit_note', label: 'Drafts', badge: draftCount },
    { to: '/outreach', prefix: '/outreach', icon: 'send', label: 'Outreach', badge: outreachEvents.length },
    { to: '/data', prefix: '/data', icon: 'analytics', label: 'Data transparency', badge: 0 },
  ];

  const displayName = candidateName.trim() || 'Your profile';
  const initials =
    candidateName
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0]?.toUpperCase() || '')
      .join('') || 'U';

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-light-surface text-light-on-surface">
      <a href="#main" className="skip-link px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md">
        Skip to main content
      </a>
      <aside className="material-glass-light w-full lg:w-[248px] shrink-0 border-b lg:border-b-0 lg:border-r border-light-outline-variant flex flex-col justify-between lg:sticky lg:top-0 lg:h-screen">
        <div>
          <div className="px-unit-4 py-unit-2.5 lg:px-unit-5 lg:py-unit-4 border-b border-light-outline-variant flex items-center justify-between">
            <BrandMark variant="light" to="/" />
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-expanded={mobileOpen}
              aria-controls="workspace-nav"
              aria-label={mobileOpen ? 'Close workspace navigation' : 'Open workspace navigation'}
              className="lg:hidden p-unit-1.5 rounded border border-light-outline-variant"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {mobileOpen ? 'close' : 'menu'}
              </span>
            </button>
          </div>

          <nav
            id="workspace-nav"
            aria-label="Workspace navigation"
            className={`${mobileOpen ? 'flex' : 'hidden'} lg:flex flex-col gap-unit-1 p-unit-3`}
          >
            {navItems.map((item) => {
              const active = location.pathname.startsWith(item.prefix);
              return (
                <Link
                  key={item.prefix}
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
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
                  <span className="flex-1">{item.label}</span>
                  {item.badge > 0 && (
                    <span className="min-w-[20px] px-unit-1.5 rounded-full bg-light-surface-container border border-light-outline-variant font-mono text-mono-sm text-center tabular-nums">
                      {item.badge}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className={`${mobileOpen ? 'flex' : 'hidden'} lg:flex flex-col gap-unit-2 p-unit-3 border-t border-light-outline-variant`}>
          <Link
            to="/settings"
            aria-current={location.pathname === '/settings' ? 'page' : undefined}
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
            {profileMode === 'sample' ? 'Sample profile' : 'Your profile'} · test capture only
          </div>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="material-glass-light lg:sticky lg:top-0 z-30 border-b border-light-outline-variant px-unit-4 sm:px-unit-8 py-unit-2 sm:py-unit-3 flex items-center justify-between gap-unit-3">
          <div className="flex items-center gap-unit-3 min-w-0">
            <span className="font-mono text-mono-sm text-light-on-surface-variant truncate">{breadcrumb}</span>
            <span className="hidden sm:inline-flex shrink-0 px-unit-2.5 py-unit-0.5 rounded-full bg-light-surface-container border border-light-outline-variant font-mono text-mono-sm text-light-primary">
              {stagePill}
            </span>
          </div>
          <div className="flex items-center gap-unit-3 shrink-0">
            <RuntimeStatus />
            <Link to="/profile" className="hidden sm:inline font-label text-label-md text-light-on-surface hover:text-light-primary">
              {displayName}
            </Link>
            <span
              aria-hidden="true"
              className="hidden sm:inline-flex w-8 h-8 rounded-full bg-light-primary text-light-on-primary items-center justify-center font-mono text-mono-sm"
            >
              {initials}
            </span>
          </div>
        </header>

        <main id="main" tabIndex={-1} className="flex-1 max-w-6xl w-full mx-auto px-unit-4 sm:px-unit-8 py-unit-8 outline-none">
          {children}
        </main>
      </div>

      <MatchDrawer />
    </div>
  );
}
