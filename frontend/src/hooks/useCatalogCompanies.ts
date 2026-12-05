import { useEffect, useState } from 'react';
import { api } from '../services/api';
import type { CompanyListItem } from '../types/api';

export type CatalogSource = 'live' | 'snapshot' | 'unavailable';

interface CatalogState {
  companies: CompanyListItem[];
  release: string | null;
  source: CatalogSource | null;
}

let cache: CatalogState | null = null;
let inflight: Promise<CatalogState> | null = null;

async function loadCatalog(): Promise<CatalogState> {
  try {
    const live = await api.getCatalogCompanies();
    return { companies: live.companies, release: live.catalogRelease, source: 'live' };
  } catch {
    try {
      const snap = await api.staticFallback.getCompanies();
      return { companies: snap.companies, release: snap.catalogRelease, source: 'snapshot' };
    } catch {
      return { companies: [], release: null, source: 'unavailable' };
    }
  }
}

/** Company-level catalog (live API, falling back to the bundled snapshot), fetched once per tab. */
export function useCatalogCompanies(): CatalogState & { loading: boolean } {
  const [state, setState] = useState<CatalogState | null>(cache);

  useEffect(() => {
    if (cache) return;
    let alive = true;
    inflight ??= loadCatalog().then((result) => {
      cache = result.source === 'unavailable' ? null : result;
      inflight = null;
      return result;
    });
    void inflight.then((result) => {
      if (alive) setState(result);
    });
    return () => {
      alive = false;
    };
  }, []);

  return {
    companies: state?.companies ?? [],
    release: state?.release ?? null,
    source: state?.source ?? null,
    loading: state === null,
  };
}
