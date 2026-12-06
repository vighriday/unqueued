import type { OutreachEvent, OutreachStatus } from '../types/api';

export interface OutreachStatusMeta {
  label: string;
  description: string;
  /** Pipeline column the status belongs to. */
  stage: 'test' | 'self_test' | 'outreach' | 'outcome';
  tone: 'success' | 'info' | 'neutral' | 'warning';
}

/**
 * Tracker states keep test evidence and real outcomes apart: nothing here can mark a founder as
 * contacted except the user's own "sent from my email" entry.
 */
export const OUTREACH_STATUS: Record<OutreachStatus, OutreachStatusMeta> = {
  captured: {
    label: 'Test captured',
    description: 'MIME built and captured to the .invalid sink. No founder was contacted.',
    stage: 'test',
    tone: 'neutral',
  },
  self_test_sent: {
    label: 'Self-test sent',
    description: 'You sent yourself a test copy from your own email. Mark it received once it arrives.',
    stage: 'self_test',
    tone: 'info',
  },
  self_test_received: {
    label: 'Self-test received',
    description: 'You confirmed the self-test arrived in your own inbox.',
    stage: 'self_test',
    tone: 'success',
  },
  self_test_failed: {
    label: 'Self-test failed',
    description: 'The self-test failed or its outcome is unknown. It is never retried automatically.',
    stage: 'self_test',
    tone: 'warning',
  },
  sent_manually: {
    label: 'Sent by me',
    description: 'You sent this note yourself, from your own email. Unqueued never sends it.',
    stage: 'outreach',
    tone: 'info',
  },
  replied: { label: 'Founder replied', description: 'The founder replied to you.', stage: 'outcome', tone: 'success' },
  conversation: {
    label: 'Conversation booked',
    description: 'A call or meeting is scheduled.',
    stage: 'outcome',
    tone: 'success',
  },
  closed: { label: 'Closed', description: 'No reply, or you decided not to pursue it.', stage: 'outcome', tone: 'neutral' },
};

export const OUTREACH_STATUS_ORDER: OutreachStatus[] = [
  'captured',
  'self_test_sent',
  'self_test_received',
  'self_test_failed',
  'sent_manually',
  'replied',
  'conversation',
  'closed',
];

const LEGACY_OUTCOME: Record<string, OutreachStatus> = {
  'Not contacted (capture only)': 'captured',
  'Self-test confirmed': 'self_test_received',
  'Follow-up note only': 'captured',
};

/** Upgrade events persisted by earlier builds (single `manualOutcome`, no history). */
export function migrateOutreachEvent(raw: Record<string, unknown>): OutreachEvent {
  const event = raw as unknown as OutreachEvent & { manualOutcome?: string };
  const status: OutreachStatus =
    event.status && event.status in OUTREACH_STATUS
      ? event.status
      : LEGACY_OUTCOME[event.manualOutcome ?? ''] ?? 'captured';
  const history =
    Array.isArray(event.history) && event.history.length > 0
      ? event.history
      : [{ at: event.capturedAt ?? new Date().toISOString(), status }];
  const { manualOutcome: _legacy, ...rest } = event;
  return { ...rest, state: 'TEST_CAPTURED', status, history, note: event.note ?? '' };
}
