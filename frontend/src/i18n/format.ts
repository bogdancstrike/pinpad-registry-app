import dayjs from 'dayjs'
import utc from 'dayjs/plugin/utc'
dayjs.extend(utc)
import i18n from './index'
import { findLocale, DEFAULT_LOCALE } from './config'

// Active language code (falls back to English if unset).
function activeCode(): string {
  return i18n.language || DEFAULT_LOCALE
}

// Date-time in the active language's explicit pattern (e.g. ro: 04.03.2025 09:05:07).
export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const cfg = findLocale(activeCode()) ?? findLocale(DEFAULT_LOCALE)!
  return dayjs(value).format(cfg.dateTimeFormat)
}

// Number in the active language's grouping convention (ro: 1.234).
export function formatNumber(value: number | string): string {
  if (typeof value === 'string') return value
  const cfg = findLocale(activeCode()) ?? findLocale(DEFAULT_LOCALE)!
  return new Intl.NumberFormat(cfg.numberLocale).format(value)
}

export function formatDateTimeUtc(value?: string | null): string {
  if (!value) return '—'
  const cfg = findLocale(activeCode()) ?? findLocale(DEFAULT_LOCALE)!
  return dayjs.utc(value).format(cfg.dateTimeFormat)
}

// Durations below one minute retain their own label; otherwise round before splitting.
export function formatDuration(seconds: number): string {
  if (seconds < 60) return i18n.t('duration.lessThanMinute')
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  const remainder = minutes % 60
  return [
    hours ? i18n.t('duration.hours', { value: formatNumber(hours) }) : '',
    remainder ? i18n.t('duration.minutes', { value: formatNumber(remainder) }) : '',
  ].filter(Boolean).join(' ')
}
