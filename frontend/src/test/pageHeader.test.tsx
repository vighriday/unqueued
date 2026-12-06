import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { PageHeader } from '../components/PageHeader';

afterEach(cleanup);

describe('PageHeader', () => {
  it('sets the eyebrow, a serif title with an italic accent and the description', () => {
    render(<PageHeader eyebrow="Ranked feed" title="Ranked for" accent="Aarav" description="One plain line." />);
    const h1 = screen.getByRole('heading', { level: 1, name: 'Ranked for Aarav' });
    expect(h1).toHaveClass('font-display');
    expect(h1.querySelector('em')).toHaveTextContent('Aarav');
    expect(screen.getByText('Ranked feed')).toHaveClass('font-mono');
    expect(screen.getByText('One plain line.')).toBeInTheDocument();
  });

  it('renders a plain title when there is no accent and keeps back link, actions and extras', () => {
    render(
      <PageHeader
        eyebrow="Founder dossier"
        title="Riya Rao"
        back={<a href="/discover">← Discover</a>}
        actions={<button type="button">Shortlist</button>}
      >
        <p>Release rel_1</p>
      </PageHeader>,
    );
    const h1 = screen.getByRole('heading', { level: 1, name: 'Riya Rao' });
    expect(h1.querySelector('em')).toBeNull();
    expect(screen.getByRole('link', { name: '← Discover' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Shortlist' })).toBeInTheDocument();
    expect(screen.getByText('Release rel_1')).toBeInTheDocument();
  });
});
