import type {
  CatalogCompaniesResponse,
  CatalogStatsResponse,
  CompanyListItem,
  MatchesRequest,
  MatchesResponse,
  MatchResultItem,
  PersonDossierResponse,
} from '../types/api';

interface StaticBundle {
  static_replay: boolean;
  catalogRelease: string;
  stats: CatalogStatsResponse;
  companies?: CompanyListItem[];
  dossiers: PersonDossierResponse[];
}

let cachedBundle: StaticBundle | null = null;

async function loadBundle(): Promise<StaticBundle> {
  if (cachedBundle) return cachedBundle;
  const resp = await fetch('/static-catalog.json');
  if (!resp.ok) {
    throw new Error('Static catalog fallback file unavailable.');
  }
  cachedBundle = (await resp.json()) as StaticBundle;
  return cachedBundle;
}

export async function getStaticStats(): Promise<CatalogStatsResponse> {
  const b = await loadBundle();
  return b.stats;
}

export async function getStaticCompanies(): Promise<CatalogCompaniesResponse> {
  const b = await loadBundle();
  return { catalogRelease: b.catalogRelease, companies: b.companies ?? [] };
}

export async function getStaticDossier(affiliationId: string): Promise<PersonDossierResponse> {
  const b = await loadBundle();
  const hit = b.dossiers.find((d) => d.affiliationId === affiliationId);
  if (!hit) throw new Error(`Affiliation ${affiliationId} not found in static snapshot.`);
  return hit;
}

export async function computeStaticMatches(req: MatchesRequest): Promise<MatchesResponse> {
  const b = await loadBundle();
  const candSkills = new Set(req.confirmedFacts.skills.map((s) => s.trim().toLowerCase()).filter(Boolean));
  const results: MatchResultItem[] = [];

  for (const d of b.dossiers) {
    if (req.filters.city && d.company.city.toLowerCase() !== req.filters.city.toLowerCase()) continue;
    if (req.filters.nonBengaluruOnly && d.company.city.toLowerCase() === 'bengaluru') continue;

    const compTags = new Set(d.company.skillTags.map((t) => t.toLowerCase()));
    const skillKnown = candSkills.size > 0 && compTags.size > 0;
    const matched = [...candSkills].filter((s) => compTags.has(s));
    const skillScore = skillKnown ? matched.length / compTags.size : null;

    const timingKnown = d.signals.some((s) => !s.isStale);
    const timingScore = timingKnown ? (d.signals.some((s) => s.kind === 'open_role') ? 1.0 : 0.5) : null;

    let floor = 0;
    let cov = 0;
    if (skillScore !== null) {
      floor += 35 * skillScore;
      cov += 35;
    }
    if (timingScore !== null) {
      floor += 15 * timingScore;
      cov += 15;
    }
    const upper = Math.min(100, floor + (100 - cov));

    results.push({
      affiliationId: d.affiliationId,
      founderName: d.displayName,
      founderRole: d.role,
      companyId: d.company.id,
      companyName: d.company.name,
      city: d.company.city,
      sector: d.company.sector,
      stage: d.company.stage,
      indiaPresenceType: d.company.indiaPresenceType,
      floor: Number(floor.toFixed(2)),
      upper: Number(upper.toFixed(2)),
      coverage: cov,
      displayFloor: Math.round(floor),
      displayUpper: Math.round(upper),
      features: {
        skillsAndRole: { weight: 35, score: skillScore, known: skillKnown },
        projectRelevance: { weight: 30, score: null, known: false },
        timing: { weight: 15, score: timingScore, known: timingKnown },
        preferences: { weight: 15, score: null, known: false, knownWeight: 0 },
        commonGround: { weight: 5, score: null, known: false },
      },
      reasons: [
        matched.length > 0
          ? `Static replay: matched tags (${matched.join(', ')}).`
          : 'Static replay mode (start local backend for full semantic ranking).',
      ],
      whyNow: d.signals[0]?.title ?? null,
      commonGround: [],
      evidenceIds: d.evidence.map((e) => e.id),
      hardUnknownFlags: [],
      contactCategory: d.contact.category,
      contactTier: d.contact.tier ?? null,
    });
  }

  results.sort((a, b2) => b2.floor - a.floor || b2.coverage - a.coverage || a.affiliationId.localeCompare(b2.affiliationId));
  return {
    rankVersion: 'static-replay-lexical',
    mode: 'lexical',
    catalogRelease: b.catalogRelease,
    totalEligible: results.length,
    results: results.slice(0, req.filters.limit ?? 15),
  };
}
