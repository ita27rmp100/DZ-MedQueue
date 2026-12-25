const LOCALE_MAP = { fr: 'fr-DZ', ar: 'ar-DZ' };

function localeOf(language = 'fr') {
  return LOCALE_MAP[language] ?? 'fr-DZ';
}

export function formatTime(value, language = 'fr') {
  if (!value) return '—';
  return new Intl.DateTimeFormat(localeOf(language), {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

export function formatDate(value, language = 'fr') {
  if (!value) return '—';
  return new Intl.DateTimeFormat(localeOf(language), {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(new Date(value));
}

export function formatShortDate(value, language = 'fr') {
  if (!value) return '—';
  return new Intl.DateTimeFormat(localeOf(language), {
    day: '2-digit',
    month: 'short',
  }).format(new Date(value));
}

export function formatDuration(minutes) {
  if (minutes === null || minutes === undefined) return '—';
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours} h ${String(rest).padStart(2, '0')}` : `${hours} h`;
}

export function getInitials(fullName = '') {
  return fullName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

/**
 * QR content intentionally contains ONLY the opaque ticket identifier.
 * No patient name, phone number or medical information is ever encoded.
 */
export function buildQrPayload(ticketId) {
  return `DZ-MEDQUEUE:TICKET:${ticketId}`;
}
