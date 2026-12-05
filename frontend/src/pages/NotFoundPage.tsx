import { Link } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';

export function NotFoundPage() {
  return (
    <WorkspaceLayout breadcrumb="Workspace / Not found" stagePill="404">
      <div className="max-w-xl flex flex-col gap-unit-4">
        <h1 className="font-headline text-headline-lg">This page doesn&apos;t exist</h1>
        <p className="font-body text-body-md text-light-on-surface-variant">
          The link may be outdated, or the founder may have left the catalog. Your workspace is untouched.
        </p>
        <div className="flex flex-wrap gap-unit-3">
          <Link to="/discover" className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md">
            Go to Discover
          </Link>
          <Link to="/" className="px-unit-5 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md">
            Back to home
          </Link>
        </div>
      </div>
    </WorkspaceLayout>
  );
}
