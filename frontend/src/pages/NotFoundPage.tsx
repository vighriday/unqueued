import { Link } from 'react-router-dom';
import { PageHeader } from '../components/PageHeader';
import { WorkspaceLayout } from '../components/WorkspaceLayout';

export function NotFoundPage() {
  return (
    <WorkspaceLayout breadcrumb="Workspace / Not found" stagePill="404">
      <div className="max-w-xl flex flex-col gap-unit-4">
        <PageHeader
          eyebrow="404"
          title="This page"
          accent="doesn't exist"
          description="The link may be outdated, or the founder may have left the catalog. Your workspace is untouched."
        />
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
