import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { DataTransparencyPage } from './pages/DataTransparencyPage';
import { DiscoverPage } from './pages/DiscoverPage';
import { DraftReviewPage } from './pages/DraftReviewPage';
import { DraftStudioPage } from './pages/DraftStudioPage';
import { LandingPage } from './pages/LandingPage';
import { OutreachPage } from './pages/OutreachPage';
import { PersonDossierPage } from './pages/PersonDossierPage';
import { ProfilePage } from './pages/ProfilePage';
import { SettingsPage } from './pages/SettingsPage';
import { WelcomePage } from './pages/WelcomePage';
import { WorkspaceProvider } from './state/workspaceContext';

export default function App() {
  return (
    <WorkspaceProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/welcome" element={<WelcomePage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/discover" element={<DiscoverPage />} />
          <Route path="/people/:id" element={<PersonDossierPage />} />
          <Route path="/drafts/:id" element={<DraftStudioPage />} />
          <Route path="/drafts/:id/review" element={<DraftReviewPage />} />
          <Route path="/outreach" element={<OutreachPage />} />
          <Route path="/data" element={<DataTransparencyPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </WorkspaceProvider>
  );
}
