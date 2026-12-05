import type {
  ApiErrorPayload,
  CaptureRequest,
  CaptureResponse,
  CatalogCompaniesResponse,
  CatalogStatsResponse,
  DraftRequest,
  DraftResponse,
  DraftReviewRequest,
  DraftReviewResponse,
  HealthResponse,
  MatchesRequest,
  MatchesResponse,
  PersonDossierResponse,
} from '../types/api';
import {
  computeStaticMatches,
  getStaticCompanies,
  getStaticDossier,
  getStaticStats,
} from './staticFallback';

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;
  readonly details?: ApiErrorPayload['details'];

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = payload.code;
    this.requestId = payload.requestId;
    this.details = payload.details;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(url, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    throw new ApiClientError(0, {
      code: 'BACKEND_UNREACHABLE',
      message: err instanceof Error ? err.message : 'Unable to reach /api/v1 service.',
      requestId: 'client_offline',
    });
  }

  const text = await resp.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = null;
  }

  if (!resp.ok) {
    const errPayload: ApiErrorPayload =
      parsed && typeof parsed === 'object' && 'code' in parsed
        ? (parsed as ApiErrorPayload)
        : {
            code: `HTTP_${resp.status}`,
            message: resp.statusText || 'Request failed.',
            requestId: resp.headers.get('X-Request-ID') || 'unknown',
          };
    throw new ApiClientError(resp.status, errPayload);
  }

  return parsed as T;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>('/api/v1/health'),
  getCatalogStats: () => requestJson<CatalogStatsResponse>('/api/v1/catalog/stats'),
  getCatalogCompanies: () => requestJson<CatalogCompaniesResponse>('/api/v1/catalog/companies'),
  getPersonDossier: (affiliationId: string) =>
    requestJson<PersonDossierResponse>(`/api/v1/people/${encodeURIComponent(affiliationId)}`),
  postMatches: (payload: MatchesRequest) =>
    requestJson<MatchesResponse>('/api/v1/matches', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  postDrafts: (payload: DraftRequest) =>
    requestJson<DraftResponse>('/api/v1/drafts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  postDraftReview: (payload: DraftReviewRequest) =>
    requestJson<DraftReviewResponse>('/api/v1/drafts/review', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  postCapture: (payload: CaptureRequest) =>
    requestJson<CaptureResponse>('/api/v1/capture', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  staticFallback: {
    getStats: getStaticStats,
    getCompanies: getStaticCompanies,
    getDossier: getStaticDossier,
    postMatches: computeStaticMatches,
  },
};
