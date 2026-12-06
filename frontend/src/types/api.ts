export type RankMode = 'hybrid_semantic' | 'lexical';
export type ContactCategory = 'published_named' | 'published_shared' | 'unresolved' | 'invalid';
export type ContactTier =
  | 'verified'
  | 'published'
  | 'likely'
  | 'guess'
  | 'shared'
  | 'none'
  | 'stale';
export type MailboxStatus = 'accepted' | 'rejected' | 'catch_all' | 'blocked' | 'not_tested';
export type ContactReceiptKind =
  | 'site_page'
  | 'grievance_officer'
  | 'dmarc'
  | 'soa'
  | 'researcher_note'
  | 'format_evidence'
  | 'format_prior'
  | 'mailbox_accepted'
  | 'mailbox_rejected'
  | 'catch_all'
  | 'blocked'
  | 'avatar'
  | 'mail_domain';
export type DnsStatus =
  | 'valid_mx'
  | 'a_fallback'
  | 'null_mx'
  | 'invalid_syntax'
  | 'timeout_unknown'
  | 'not_checked';
export type OutreachAngle = 'builder_proof_of_work' | 'product_insight' | 'direct_role_ask';
export type ClaimStatus = 'source_supported' | 'user_confirmed' | 'unresolved';

export interface FieldErrorModel {
  field: string;
  message: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  requestId: string;
  fieldErrors?: FieldErrorModel[];
  details?: {
    claimSummary?: ClaimSummaryCounts;
    evaluatedClaims?: ClaimClause[];
    unresolvedClauses?: string[];
  };
}

export interface HealthResponse {
  ready: boolean;
  catalogRelease: string;
  semanticReady: boolean;
  rankMode: RankMode;
  modelVersion: string;
  affiliationCount: number;
  companyCount: number;
}

export interface ContactReceipt {
  kind: ContactReceiptKind;
  label: string;
  observedAt: string;
}

export interface EmailAccuracy {
  n: number;
  top1: number;
  top3: number;
  founderN: number;
  founderTop1: number;
}

export interface EmailBaseline {
  found: number;
  attempted: number;
  method: string;
  date: string;
}

export interface EmailEngineSummary {
  isMeasured: boolean;
  attempted: number;
  tiers: Record<ContactTier, number>;
  found: number;
  waterfall: { stage: string; label: string; resolved: number }[];
  mailbox: {
    accepted: number;
    rejected: number;
    catchAll: number;
    blocked: number;
    notTested: number;
  };
  providers: Record<string, number>;
  catchAllDomains: number;
  blockedDomains: number;
  accuracy: EmailAccuracy;
  accuracyWithColleagues: EmailAccuracy;
  calibration: { positive: string; negative: string; ambiguous: string } | null;
  medianAutomatedSeconds: number;
  manualMinutesTotal: number;
  smtpSessions: number;
  cashInr: number;
  baseline?: EmailBaseline | null;
}

export interface CatalogStatsResponse {
  catalogRelease: string;
  generatedAt: string;
  counts: {
    companies: number;
    founders: number;
    affiliations: number;
    reviewedEvidence: number;
    signals: number;
  };
  sourceFamilies: Record<string, number>;
  cities: Record<string, number>;
  sectors: Record<string, number>;
  diversityMetrics: {
    nonBengaluruCompanyShare: number;
    nonYcCompanyShare: number;
    distinctCities: number;
    distinctSourceFamilies: number;
  };
  contactAuditSummary: {
    isMeasured: boolean;
    attempted: number;
    publishedNamed: number;
    publishedShared: number;
    unresolved: number;
    invalid: number;
    dnsValidAmongNamed: number;
    medianMinutesPerAttempt: number | null;
  };
  emailEngine?: EmailEngineSummary | null;
  costEstimates: {
    isAssumption: boolean;
    currency: string;
    assumedHourlyRateInr: number;
    keylessHybridPer1kAttemptsInr: number;
    notes: string;
  };
}

export interface EvidenceSummary {
  id: string;
  predicate: string;
  summary: string;
  sourceUrl: string;
  sourceFamily: string;
  observedAt: string;
  publishedAt: string | null;
  expiresAt: string | null;
  isStale: boolean;
  reviewStatus: string;
  reuseStatus: string;
}

export interface SignalSummary {
  id: string;
  kind: string;
  title: string;
  summary: string;
  roleTags: string[];
  postedAt: string | null;
  observedAt?: string | null;
  expiresAt: string;
  isStale: boolean;
  evidenceId: string;
}

export interface PersonDossierResponse {
  affiliationId: string;
  founderId: string;
  displayName: string;
  role: string;
  status: string;
  background: {
    summary: string;
    pastEmployers: string[];
    institutions: string[];
    interests: string[];
  };
  company: {
    id: string;
    name: string;
    canonicalDomain: string;
    city: string;
    indiaPresenceType: string;
    sector: string;
    stage: string | null;
    activeStatus: string;
    summary: string;
    selectionReason: string;
    skillTags: string[];
  };
  contact: {
    category: ContactCategory;
    dnsStatus: DnsStatus;
    checkedAt: string | null;
    isStale: boolean;
    guidance: string;
    tier?: ContactTier | null;
    mailbox?: MailboxStatus | null;
    receipts?: ContactReceipt[];
  };
  evidence: EvidenceSummary[];
  signals: SignalSummary[];
}

export interface CompanyFounderRef {
  affiliationId: string;
  displayName: string;
  role: string;
  contactCategory: ContactCategory;
  contactTier?: ContactTier | null;
}

export interface DiscoveryListing {
  sourceFamily: string;
  investor: string | null;
  sourceUrl: string;
  observedAt: string;
}

export interface CompanyListItem {
  id: string;
  name: string;
  canonicalDomain: string;
  city: string;
  hub: string;
  sector: string;
  stage: string | null;
  indiaPresenceType: string;
  summary: string;
  skillTags: string[];
  founders: CompanyFounderRef[];
  primarySignal: SignalSummary | null;
  discovery: DiscoveryListing[];
  sourceFamilies: string[];
}

export interface CatalogCompaniesResponse {
  catalogRelease: string;
  companies: CompanyListItem[];
}

export interface CandidateProject {
  id: string;
  title: string;
  summary: string;
}

export interface ConfirmedFacts {
  skills: string[];
  projects: CandidateProject[];
  institutions: string[];
  pastEmployers: string[];
  interests: string[];
  targetRoles: string[];
}

export interface PreferenceClause {
  value: string;
  hard: boolean;
}

export interface CandidatePreferences {
  sector?: PreferenceClause | null;
  role?: PreferenceClause | null;
  locationOrRemote?: PreferenceClause | null;
  stage?: PreferenceClause | null;
}

export interface MatchFilters {
  city?: string | null;
  hub?: string | null;
  sector?: string | null;
  nonBengaluruOnly?: boolean;
  nonYcOnly?: boolean;
  limit?: number;
}

export interface MatchesRequest {
  profileVersion: number;
  confirmedFacts: ConfirmedFacts;
  preferences: CandidatePreferences;
  filters: MatchFilters;
}

export interface FeatureScoreDetail {
  weight: number;
  score: number | null;
  known: boolean;
  knownWeight?: number | null;
}

export interface MatchResultItem {
  affiliationId: string;
  founderName: string;
  founderRole: string;
  companyId: string;
  companyName: string;
  city: string;
  sector: string;
  stage: string | null;
  indiaPresenceType: string;
  floor: number;
  upper: number;
  coverage: number;
  displayFloor: number;
  displayUpper: number;
  features: {
    skillsAndRole: FeatureScoreDetail;
    projectRelevance: FeatureScoreDetail;
    timing: FeatureScoreDetail;
    preferences: FeatureScoreDetail;
    commonGround: FeatureScoreDetail;
  };
  reasons: string[];
  whyNow: string | null;
  commonGround: string[];
  evidenceIds: string[];
  hardUnknownFlags: string[];
  contactCategory: ContactCategory;
  contactTier?: ContactTier | null;
}

export interface MatchesResponse {
  rankVersion: string;
  mode: RankMode;
  modeReason?: string | null;
  catalogRelease: string;
  totalEligible: number;
  results: MatchResultItem[];
}

export interface ClaimClause {
  clauseId: string;
  citation: string;
  text: string;
  status: ClaimStatus;
  evidenceIds: string[];
  candidateFactIds: string[];
}

export interface ClaimSummaryCounts {
  sourceSupported: number;
  userConfirmed: number;
  unresolved: number;
}

export interface DraftRequest {
  affiliationId: string;
  profileVersion: number;
  catalogRelease: string;
  angle: OutreachAngle;
  candidateName: string;
  confirmedFacts: ConfirmedFacts;
}

export interface DraftResponse {
  draftId: string;
  revision: number;
  affiliationId: string;
  profileVersion: number;
  catalogRelease: string;
  angle: OutreachAngle;
  mode: 'grounded_template';
  subject: string;
  body: string;
  wordCount: number;
  claimMap: ClaimClause[];
  warnings: string[];
}

export interface DraftReviewRequest {
  draftId: string;
  revision: number;
  affiliationId: string;
  profileVersion: number;
  catalogRelease: string;
  subject: string;
  body: string;
  generatedClaimMap: ClaimClause[];
  confirmedUserClauses: string[];
  confirmedFacts: ConfirmedFacts;
}

export interface DraftReviewResponse {
  draftId: string;
  revision: number;
  canonicalDigest: string;
  approvalToken: string;
  issuedAt: string;
  expiresAt: string;
  fixedCaptureSink: string;
  claimSummary: ClaimSummaryCounts;
  evaluatedClaims: ClaimClause[];
}

export interface CaptureRequest {
  draftId: string;
  revision: number;
  affiliationId: string;
  profileVersion: number;
  catalogRelease: string;
  subject: string;
  body: string;
  canonicalDigest: string;
  approvalToken: string;
}

export interface CaptureResponse {
  captureId: string;
  state: 'TEST_CAPTURED';
  capturedAt: string;
  intendedAffiliationId: string;
  revision: number;
  fixedCaptureSink: string;
  messageId: string;
  emlFilename: string;
  mime: string;
}

export interface PendingExtractionItem {
  id: string;
  kind: 'skill' | 'project' | 'institution' | 'interest' | 'employer';
  label: string;
  detail?: string;
  excerpt: string;
  page: number;
}

export interface WorkspaceDraftState {
  draftId: string;
  revision: number;
  affiliationId: string;
  founderName: string;
  companyName: string;
  profileVersion: number;
  catalogRelease: string;
  angle: OutreachAngle;
  subject: string;
  body: string;
  generatedClaimMap: ClaimClause[];
  confirmedUserClauses: string[];
  warnings: string[];
  approval: DraftReviewResponse | null;
}

export type OutreachStatus =
  | 'captured'
  | 'self_test_sent'
  | 'self_test_received'
  | 'self_test_failed'
  | 'sent_manually'
  | 'replied'
  | 'conversation'
  | 'closed';

export interface OutreachHistoryEntry {
  at: string;
  status: OutreachStatus;
  note?: string;
}

export interface OutreachEvent {
  captureId: string;
  draftId: string;
  affiliationId: string;
  founderName: string;
  companyName: string;
  subject?: string;
  revision: number;
  state: 'TEST_CAPTURED';
  capturedAt: string;
  fixedCaptureSink: string;
  emlFilename: string;
  mime: string;
  /** Latest status; the full append-only trail lives in `history`. */
  status: OutreachStatus;
  history: OutreachHistoryEntry[];
  note: string;
}
