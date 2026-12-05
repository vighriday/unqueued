import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { IndiaHubMap } from '../components/IndiaHubMap';
import { createIndiaProjection, HUBS, hubForCity } from '../lib/geo';

afterEach(cleanup);

describe('India geography', () => {
  it('projects hubs inside the map frame in their real relative positions', () => {
    const proj = createIndiaProjection(400, 18);
    const at = (name: string) => {
      const hub = HUBS.find((h) => h.name === name)!;
      return proj.project(hub.lon, hub.lat);
    };
    for (const hub of HUBS) {
      const [x, y] = proj.project(hub.lon, hub.lat);
      expect(x).toBeGreaterThan(0);
      expect(x).toBeLessThan(proj.width);
      expect(y).toBeGreaterThan(0);
      expect(y).toBeLessThan(proj.height);
    }
    expect(at('Delhi NCR')[1]).toBeLessThan(at('Hyderabad')[1]); // north is up
    expect(at('Mumbai')[0]).toBeLessThan(at('Hyderabad')[0]); // west is left
    expect(at('Chennai')[0]).toBeGreaterThan(at('Bengaluru')[0]);
    expect(proj.path.startsWith('M')).toBe(true);
    expect(proj.path.split('Z').length).toBeGreaterThan(3); // mainland plus island groups
  });

  it('maps catalog cities to hubs', () => {
    expect(hubForCity('Gurugram')).toBe('Delhi NCR');
    expect(hubForCity('Noida')).toBe('Delhi NCR');
    expect(hubForCity('Pune')).toBe('Pune');
  });

  it('exposes hubs as keyboard-operable buttons with counts', () => {
    const onSelect = vi.fn();
    render(
      <IndiaHubMap
        stats={{ Hyderabad: { companies: 2, hiring: 1 }, Bengaluru: { companies: 10, hiring: 6 } }}
        selected="Hyderabad"
        onSelect={onSelect}
      />,
    );
    const hyd = screen.getByRole('button', { name: /Hyderabad: 2 curated startups, 1 with fresh hiring/ });
    expect(hyd).toHaveAttribute('aria-pressed', 'true');
    const blr = screen.getByRole('button', { name: /Bengaluru: 10 curated startups/ });
    fireEvent.keyDown(blr, { key: 'Enter' });
    expect(onSelect).toHaveBeenCalledWith('Bengaluru');
    expect(screen.getByText('Bengaluru · 10')).toBeInTheDocument();
  });
});
