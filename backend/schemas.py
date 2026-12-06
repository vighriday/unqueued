"""Strict Pydantic v2 request and response contracts for /api/v1."""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SAFE_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
CR_LF_RE = re.compile(r"[\r\n\x00]")
MISLEADING_PREFIX_RE = re.compile(r"^(re|fwd)\s*:", re.IGNORECASE)


class StrictRequestModel(BaseModel):
    """Base model forbidding unexpected fields on all API inputs."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StrictResponseModel(BaseModel):
    """Base model for typed API outputs."""

    model_config = ConfigDict(extra="forbid")


class FieldErrorModel(StrictResponseModel):
    field: str
    message: str


class ErrorResponse(StrictResponseModel):
    code: str
    message: str
    requestId: str
    fieldErrors: list[FieldErrorModel] | None = None


class HealthResponse(StrictResponseModel):
    ready: bool
    catalogRelease: str
    semanticReady: bool
    rankMode: Literal["hybrid_semantic", "lexical"]
    modelVersion: str
    affiliationCount: int
    companyCount: int


class CatalogCounts(StrictResponseModel):
    companies: int
    founders: int
    affiliations: int
    reviewedEvidence: int
    signals: int


class DiversityMetrics(StrictResponseModel):
    nonBengaluruCompanyShare: float
    nonYcCompanyShare: float
    distinctCities: int
    distinctSourceFamilies: int


class ContactAuditSummary(StrictResponseModel):
    isMeasured: bool
    attempted: int
    publishedNamed: int
    publishedShared: int
    unresolved: int
    invalid: int
    dnsValidAmongNamed: int
    medianMinutesPerAttempt: float | None = None


ContactTier = Literal["verified", "published", "likely", "guess", "shared", "none", "stale"]
MailboxStatus = Literal["accepted", "rejected", "catch_all", "blocked", "not_tested"]
ReceiptKind = Literal[
    "site_page",
    "grievance_officer",
    "dmarc",
    "soa",
    "researcher_note",
    "format_evidence",
    "format_prior",
    "mailbox_accepted",
    "mailbox_rejected",
    "catch_all",
    "blocked",
    "avatar",
    "mail_domain",
]


class ContactReceipt(StrictResponseModel):
    """One fixed-copy proof point behind a contact tier; never an address."""

    kind: ReceiptKind
    label: str
    observedAt: str


class EmailTierCounts(StrictResponseModel):
    verified: int
    published: int
    likely: int
    guess: int
    shared: int
    none: int
    stale: int


class EmailMailboxCounts(StrictResponseModel):
    accepted: int
    rejected: int
    catchAll: int
    blocked: int
    notTested: int


class EmailWaterfallStage(StrictResponseModel):
    stage: str
    label: str
    resolved: int


class EmailAccuracy(StrictResponseModel):
    n: int
    top1: int
    top3: int
    founderN: int
    founderTop1: int


class EmailCalibration(StrictResponseModel):
    positive: str
    negative: str
    ambiguous: str


class EmailBaseline(StrictResponseModel):
    """The manual audit that preceded the engine, for comparison."""

    found: int
    attempted: int
    method: str
    date: str


class EmailEngineSummary(StrictResponseModel):
    """Measured results of the founder email waterfall (aggregates only, no addresses)."""

    isMeasured: bool
    attempted: int
    tiers: EmailTierCounts
    found: int
    waterfall: list[EmailWaterfallStage]
    mailbox: EmailMailboxCounts
    providers: dict[str, int]
    catchAllDomains: int
    blockedDomains: int
    accuracy: EmailAccuracy
    accuracyWithColleagues: EmailAccuracy
    calibration: EmailCalibration | None = None
    medianAutomatedSeconds: float
    manualMinutesTotal: float
    smtpSessions: int
    cashInr: int
    baseline: EmailBaseline | None = None


class CostEstimateSummary(StrictResponseModel):
    isAssumption: bool = True
    currency: str = "INR"
    assumedHourlyRateInr: int = 300
    keylessHybridPer1kAttemptsInr: int = 6000
    notes: str


class CatalogStatsResponse(StrictResponseModel):
    catalogRelease: str
    generatedAt: str
    counts: CatalogCounts
    sourceFamilies: dict[str, int]
    cities: dict[str, int]
    sectors: dict[str, int]
    diversityMetrics: DiversityMetrics
    contactAuditSummary: ContactAuditSummary
    emailEngine: EmailEngineSummary | None = None
    costEstimates: CostEstimateSummary


class EvidenceSummary(StrictResponseModel):
    id: str
    predicate: str
    summary: str
    sourceUrl: str
    sourceFamily: str
    observedAt: str
    publishedAt: str | None = None
    expiresAt: str | None = None
    isStale: bool
    reviewStatus: str
    reuseStatus: str


class SignalSummary(StrictResponseModel):
    id: str
    kind: str
    title: str
    summary: str
    roleTags: list[str]
    postedAt: str | None = None
    observedAt: str | None = None
    expiresAt: str
    isStale: bool
    evidenceId: str


class FounderBackground(StrictResponseModel):
    summary: str
    pastEmployers: list[str]
    institutions: list[str]
    interests: list[str]


class CompanySummary(StrictResponseModel):
    id: str
    name: str
    canonicalDomain: str
    city: str
    indiaPresenceType: str
    sector: str
    stage: str | None = None
    activeStatus: str
    summary: str
    selectionReason: str
    skillTags: list[str]


class SanitizedContactInfo(StrictResponseModel):
    category: Literal["published_named", "published_shared", "unresolved", "invalid"]
    dnsStatus: Literal[
        "valid_mx",
        "a_fallback",
        "null_mx",
        "invalid_syntax",
        "timeout_unknown",
        "not_checked",
    ]
    checkedAt: str | None = None
    isStale: bool
    guidance: str
    tier: ContactTier | None = None
    mailbox: MailboxStatus | None = None
    receipts: list[ContactReceipt] = Field(default_factory=list)


class PersonDossierResponse(StrictResponseModel):
    affiliationId: str
    founderId: str
    displayName: str
    role: str
    status: str
    background: FounderBackground
    company: CompanySummary
    contact: SanitizedContactInfo
    evidence: list[EvidenceSummary]
    signals: list[SignalSummary]


ContactCategory = Literal["published_named", "published_shared", "unresolved", "invalid"]


class CompanyFounderRef(StrictResponseModel):
    affiliationId: str
    displayName: str
    role: str
    contactCategory: ContactCategory
    contactTier: ContactTier | None = None


class DiscoveryListing(StrictResponseModel):
    """Where the company was discovered (portfolio or directory), separate from its evidence."""

    sourceFamily: str
    investor: str | None = None
    sourceUrl: str
    observedAt: str


class CompanyListItem(StrictResponseModel):
    id: str
    name: str
    canonicalDomain: str
    city: str
    hub: str
    sector: str
    stage: str | None = None
    indiaPresenceType: str
    summary: str
    skillTags: list[str]
    founders: list[CompanyFounderRef]
    primarySignal: SignalSummary | None = None
    discovery: list[DiscoveryListing]
    sourceFamilies: list[str]


class CatalogCompaniesResponse(StrictResponseModel):
    catalogRelease: str
    companies: list[CompanyListItem]


class CandidateProject(StrictRequestModel):
    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=600)


class ConfirmedFacts(StrictRequestModel):
    skills: list[str] = Field(default_factory=list, max_length=40)
    projects: list[CandidateProject] = Field(default_factory=list, max_length=12)
    institutions: list[str] = Field(default_factory=list, max_length=12)
    pastEmployers: list[str] = Field(default_factory=list, max_length=12)
    interests: list[str] = Field(default_factory=list, max_length=20)
    targetRoles: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("skills", "institutions", "pastEmployers", "interests", "targetRoles")
    @classmethod
    def _validate_short_strings(cls, items: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in items:
            s = item.strip()
            if s:
                if len(s) > 100:
                    raise ValueError("Confirmed tag exceeds 100 characters.")
                cleaned.append(s)
        return cleaned


class PreferenceClause(StrictRequestModel):
    value: str = Field(min_length=1, max_length=80)
    hard: bool = False


class CandidatePreferences(StrictRequestModel):
    sector: PreferenceClause | None = None
    role: PreferenceClause | None = None
    locationOrRemote: PreferenceClause | None = None
    stage: PreferenceClause | None = None


class MatchFilters(StrictRequestModel):
    city: str | None = Field(default=None, max_length=64)
    hub: str | None = Field(
        default=None,
        max_length=64,
        description="Metro hub; 'Delhi NCR' covers New Delhi, Gurugram and Noida.",
    )
    sector: str | None = Field(default=None, max_length=64)
    nonBengaluruOnly: bool = False
    nonYcOnly: bool = False
    limit: int = Field(default=10, ge=1, le=100)


class MatchesRequest(StrictRequestModel):
    profileVersion: int = Field(ge=1, le=1_000_000)
    confirmedFacts: ConfirmedFacts
    preferences: CandidatePreferences = Field(default_factory=CandidatePreferences)
    filters: MatchFilters = Field(default_factory=MatchFilters)


class FeatureScoreDetail(StrictResponseModel):
    weight: float
    score: float | None = None
    known: bool
    knownWeight: float | None = None

    @field_validator("weight", "score", "knownWeight")
    @classmethod
    def _must_be_finite(cls, v: float | None) -> float | None:
        if v is not None and not math.isfinite(v):
            raise ValueError("Score values must be finite.")
        return v


class MatchFeatures(StrictResponseModel):
    skillsAndRole: FeatureScoreDetail
    projectRelevance: FeatureScoreDetail
    timing: FeatureScoreDetail
    preferences: FeatureScoreDetail
    commonGround: FeatureScoreDetail


class MatchResultItem(StrictResponseModel):
    affiliationId: str
    founderName: str
    founderRole: str
    companyId: str
    companyName: str
    city: str
    sector: str
    stage: str | None = None
    indiaPresenceType: str
    floor: float
    upper: float
    coverage: float
    displayFloor: int
    displayUpper: int
    features: MatchFeatures
    reasons: list[str]
    whyNow: str | None = None
    commonGround: list[str]
    evidenceIds: list[str]
    hardUnknownFlags: list[str]
    contactCategory: Literal["published_named", "published_shared", "unresolved", "invalid"]
    contactTier: ContactTier | None = None


class MatchesResponse(StrictResponseModel):
    rankVersion: str
    mode: Literal["hybrid_semantic", "lexical"]
    modeReason: str | None = None
    catalogRelease: str
    totalEligible: int
    results: list[MatchResultItem]


OutreachAngle = Literal["builder_proof_of_work", "product_insight", "direct_role_ask"]


class DraftRequest(StrictRequestModel):
    affiliationId: str = Field(min_length=1, max_length=80)
    profileVersion: int = Field(ge=1, le=1_000_000)
    catalogRelease: str = Field(min_length=1, max_length=64)
    angle: OutreachAngle = "builder_proof_of_work"
    candidateName: str = Field(default="Candidate", min_length=1, max_length=80)
    confirmedFacts: ConfirmedFacts


class ClaimClause(StrictRequestModel):
    clauseId: str = Field(min_length=1, max_length=40)
    citation: str = Field(default="", max_length=16)
    text: str = Field(min_length=1, max_length=1000)
    status: Literal["source_supported", "user_confirmed", "unresolved"]
    evidenceIds: list[str] = Field(default_factory=list, max_length=20)
    candidateFactIds: list[str] = Field(default_factory=list, max_length=20)


class DraftResponse(StrictResponseModel):
    draftId: str
    revision: int
    affiliationId: str
    profileVersion: int
    catalogRelease: str
    angle: OutreachAngle
    mode: Literal["grounded_template"]
    subject: str
    body: str
    wordCount: int
    claimMap: list[ClaimClause]
    warnings: list[str]


def validate_safe_subject(subject: str) -> str:
    if CR_LF_RE.search(subject):
        raise ValueError("Subject must not contain CR, LF, or null bytes.")
    cleaned = subject.strip()
    if not cleaned:
        raise ValueError("Subject cannot be empty.")
    if len(cleaned) > 70:
        raise ValueError("Subject must be 70 characters or fewer.")
    if MISLEADING_PREFIX_RE.match(cleaned):
        raise ValueError("Subject must not start with misleading RE: or FWD: prefixes.")
    return cleaned


class DraftReviewRequest(StrictRequestModel):
    """Exact draft revision submitted for claim review.

    ``generatedClaimMap`` is advisory: the server regenerates the grounded clause bank from
    ``confirmedFacts`` and the live catalog, and only re-checks the cited evidence IDs.
    """

    draftId: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=1, le=1_000_000)
    affiliationId: str = Field(min_length=1, max_length=80)
    profileVersion: int = Field(ge=1, le=1_000_000)
    catalogRelease: str = Field(min_length=1, max_length=64)
    subject: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1, max_length=4000)
    generatedClaimMap: list[ClaimClause] = Field(default_factory=list, max_length=40)
    confirmedUserClauses: list[str] = Field(default_factory=list, max_length=30)
    confirmedFacts: ConfirmedFacts

    @field_validator("subject")
    @classmethod
    def _subject_guard(cls, v: str) -> str:
        return validate_safe_subject(v)


class ClaimSummaryCounts(StrictResponseModel):
    sourceSupported: int
    userConfirmed: int
    unresolved: int


class DraftReviewResponse(StrictResponseModel):
    draftId: str
    revision: int
    canonicalDigest: str
    approvalToken: str
    issuedAt: str
    expiresAt: str
    fixedCaptureSink: str
    claimSummary: ClaimSummaryCounts
    evaluatedClaims: list[ClaimClause]


class CaptureRequest(StrictRequestModel):
    """Capture endpoint strictly forbids recipient, cc, bcc, or attachment fields."""

    draftId: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=1, le=1_000_000)
    affiliationId: str = Field(min_length=1, max_length=80)
    profileVersion: int = Field(ge=1, le=1_000_000)
    catalogRelease: str = Field(min_length=1, max_length=64)
    subject: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1, max_length=4000)
    canonicalDigest: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    approvalToken: str = Field(min_length=16, max_length=4096)

    @field_validator("subject")
    @classmethod
    def _subject_guard(cls, v: str) -> str:
        return validate_safe_subject(v)


class CaptureResponse(StrictResponseModel):
    captureId: str
    state: Literal["TEST_CAPTURED"]
    capturedAt: str
    intendedAffiliationId: str
    revision: int
    fixedCaptureSink: str
    messageId: str
    emlFilename: str
    mime: str
