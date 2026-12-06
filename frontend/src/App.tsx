import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { LandingPage } from './pages/LandingPage';
import { WorkspaceProvider } from './state/workspaceContext';

// Workspace screens load on demand so the landing page stays light.
const WelcomePage = lazy(() => import('./pages/WelcomePage').then((m) => ({ default: m.WelcomePage })));
const ProfilePage = lazy(() => import('./pages/ProfilePage').then((m) => ({ default: m.ProfilePage })));
const DiscoverPage = lazy(() => import('./pages/DiscoverPage').then((m) => ({ default: m.DiscoverPage })));
const PersonDossierPage = lazy(() => import('./pages/PersonDossierPage').then((m) => ({ default: m.PersonDossierPage })));
const DraftsIndexPage = lazy(() => import('./pages/DraftsIndexPage').then((m) => ({ default: m.DraftsIndexPage })));
const DraftStudioPage = lazy(() => import('./pages/DraftStudioPage').then((m) => ({ default: m.DraftStudioPage })));
const DraftReviewPage = lazy(() => import('./pages/DraftReviewPage').then((m) => ({ default: m.DraftReviewPage })));
const OutreachPage = lazy(() => import('./pages/OutreachPage').then((m) => ({ default: m.OutreachPage })));
const DataTransparencyPage = lazy(() =>
  import('./pages/DataTransparencyPage').then((m) => ({ default: m.DataTransparencyPage })),
);
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage })));

const TITLES: Array<[RegExp, string]> = [
  [/^\/$/, "unqueued. — Don't wait for the opening."],
  [/^\/welcome/, 'Get started · unqueued.'],
  [/^\/profile/, 'My profile · unqueued.'],
  [/^\/discover/, 'Discover · unqueued.'],
  [/^\/people\//, 'Founder dossier · unqueued.'],
  [/^\/drafts\/[^/]+\/review/, 'Review & capture · unqueued.'],
  [/^\/drafts\/.+/, 'Outreach studio · unqueued.'],
  [/^\/drafts/, 'Drafts · unqueued.'],
  [/^\/outreach/, 'Outreach tracker · unqueued.'],
  [/^\/data/, 'Data transparency · unqueued.'],
  [/^\/settings/, 'Settings · unqueued.'],
];

/** Keep the document title in sync and move focus to new content on navigation. */
function RouteEffects() {
  const { pathname } = useLocation();
  useEffect(() => {
    document.title = TITLES.find(([re]) => re.test(pathname))?.[1] ?? 'Page not found · unqueued.';
    if (pathname !== '/') {
      window.scrollTo(0, 0);
      document.getElementById('main')?.focus({ preventScroll: true });
    }
  }, [pathname]);
  return null;
}

function RouteFallback() {
  return (
    <div className="min-h-screen bg-light-surface flex items-center justify-center font-mono text-mono-sm text-light-on-surface-variant" role="status">
      Loading…
    </div>
  );
}

export default function App() {
  return (
    <WorkspaceProvider>
      <BrowserRouter>
        <RouteEffects />
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/welcome" element={<WelcomePage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/people/:id" element={<PersonDossierPage />} />
            <Route path="/drafts" element={<DraftsIndexPage />} />
            <Route path="/drafts/:id" element={<DraftStudioPage />} />
            <Route path="/drafts/:id/review" element={<DraftReviewPage />} />
            <Route path="/outreach" element={<OutreachPage />} />
            <Route path="/data" element={<DataTransparencyPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </WorkspaceProvider>
  );
}
