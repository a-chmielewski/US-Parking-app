import type { ParkingStatus, PaymentStatus } from '@/api/types';
import type { Palette } from '@/theme';

/** The phone's IANA zone. Used as the parking location's zone for now (see README: server-side lookup is TODO). */
export function deviceTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

/** Format an instant in the parking location's time zone, e.g. "Mon 6:00 PM". */
export function formatTime(iso: string, timeZone: string, withDay = true): string {
  return new Intl.DateTimeFormat('en-US', {
    timeZone,
    weekday: withDay ? 'short' : undefined,
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function formatDuration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (!h) return `${m} min`;
  return m ? `${h} h ${m} min` : `${h} h`;
}

export function formatMoney(m: { amount_cents: number; currency?: string } | null | undefined): string | null {
  if (!m) return null;
  return (m.currency ?? 'USD') === 'USD' ? `$${(m.amount_cents / 100).toFixed(2)}` : `${m.amount_cents / 100}`;
}

type Look = { title: string; fg: keyof Palette; bg: keyof Palette };

export const parkingLook: Record<ParkingStatus, Look> = {
  allowed: { title: 'You can park', fg: 'good', bg: 'goodBg' },
  prohibited: { title: 'No parking', fg: 'bad', bg: 'badBg' },
  conditional: { title: 'Only with conditions', fg: 'warn', bg: 'warnBg' },
  unknown: { title: "Can't confirm", fg: 'unknown', bg: 'unknownBg' },
};

export const paymentLook: Record<PaymentStatus, Look> = {
  required: { title: 'Payment required', fg: 'warn', bg: 'warnBg' },
  not_required: { title: 'No payment needed', fg: 'good', bg: 'goodBg' },
  conditional: { title: 'Depends', fg: 'warn', bg: 'warnBg' },
  unknown: { title: "Can't confirm", fg: 'unknown', bg: 'unknownBg' },
  not_applicable: { title: 'Not applicable', fg: 'unknown', bg: 'unknownBg' },
};
