import type { ContactCategory, ContactTier, DnsStatus, MailboxStatus, RankMode } from '../types/api';

/** Human labels for catalog enums, shared so every screen describes data the same way. */

export const SIGNAL_LABEL: Record<string, { label: string; tone: 'success' | 'info' | 'neutral' | 'warning' }> = {
  open_role: { label: 'Hiring now', tone: 'success' },
  hiring_signal: { label: 'Team growing', tone: 'info' },
  product_launch: { label: 'New launch', tone: 'neutral' },
  funding_context: { label: 'Funding news', tone: 'neutral' },
  no_open_roles: { label: 'No open roles', tone: 'warning' },
};

export function signalLabel(kind: string) {
  return SIGNAL_LABEL[kind] ?? { label: kind.replace(/_/g, ' '), tone: 'neutral' as const };
}

export const CONTACT_LABEL: Record<ContactCategory, { label: string; detail: string }> = {
  published_named: {
    label: 'Named work route',
    detail: 'An official page names a work route for this founder; the domain accepts mail.',
  },
  published_shared: {
    label: 'Shared team route',
    detail: 'Only a shared founders/careers route is published — not a personal inbox.',
  },
  unresolved: {
    label: 'No public route',
    detail: 'No published work email found in permitted sources; use the official careers or contact page.',
  },
  invalid: {
    label: 'Route invalid',
    detail: 'Mail configuration is invalid or the affiliation is retired; outreach is blocked.',
  },
};

/** Contact tiers, strongest first (the order is relied on by the data page). */
export const TIER_LABEL: Record<ContactTier, string> = {
  verified: 'Mailbox confirmed',
  published: 'Published by the founder or company',
  likely: 'Likely address',
  guess: 'Best guess',
  shared: 'Shared company inbox only',
  none: 'No route found',
  stale: 'Published address no longer accepted',
};

export const TIER_BADGE: Record<ContactTier, string> = {
  verified: 'bg-light-primary text-light-on-primary',
  published: 'bg-light-primary-container text-light-on-primary-container',
  likely: 'bg-light-secondary-container text-light-on-secondary-container',
  guess: 'bg-light-surface-container text-light-on-surface-variant border border-light-outline-variant',
  shared: 'bg-light-surface-container text-light-on-surface-variant border border-light-outline-variant',
  none: 'bg-unknown-container text-on-unknown-container',
  stale: 'bg-error-container text-on-error-container',
};

export const MAILBOX_LABEL: Record<MailboxStatus, string> = {
  accepted: "The company's mail server confirmed this mailbox exists",
  rejected: 'The mail server said it doesn’t exist',
  catch_all: 'The server accepts every address, so it can’t be confirmed',
  blocked: 'The mail server refused our check',
  not_tested: 'Not checked',
};

export const DNS_LABEL: Record<DnsStatus, string> = {
  valid_mx: 'Domain accepts mail (MX)',
  a_fallback: 'Domain mail via A-record fallback',
  null_mx: 'Domain refuses mail (null MX)',
  invalid_syntax: 'Invalid address syntax',
  timeout_unknown: 'DNS check timed out',
  not_checked: 'Not checked',
};

export const PRESENCE_LABEL: Record<string, string> = {
  india_hq: 'Headquartered in India',
  india_team_and_hiring: 'India team & hiring',
  india_r_and_d: 'India R&D centre',
};

export const PREDICATE_LABEL: Record<string, string> = {
  company_profile: 'Company profile',
  founder_role: 'Founder role',
  contact_category: 'Contact observation',
  discovery_listing: 'Discovery listing',
  open_role: 'Open roles',
  hiring_signal: 'Hiring signal',
  product_launch: 'Product launch',
  funding_context: 'Funding context',
  no_open_roles: 'No open roles',
};

export const SOURCE_FAMILY_LABEL: Record<string, string> = {
  company_official: 'Official company source',
  yc_directory: 'Y Combinator directory',
  vc_portfolio: 'Investor portfolio',
};

export function rankModeLabel(mode: RankMode): string {
  return mode === 'hybrid_semantic' ? 'Semantic + structured' : 'Lexical fallback';
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return 'Unknown';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'Unknown';
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

const TONE_CLASS = {
  success: 'bg-success-container text-on-success-container',
  info: 'bg-info-container text-on-info-container',
  neutral: 'bg-light-surface-container text-light-on-surface-variant',
  warning: 'bg-warning-container text-on-warning-container',
} as const;

export function toneClass(tone: keyof typeof TONE_CLASS): string {
  return TONE_CLASS[tone];
}
