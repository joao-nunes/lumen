/**
 * Every date and time the app shows goes through here (spec 002 §2.4, Q7).
 *
 * Instants, such as recorded_at, are converted to the browser's timezone.
 * Calendar days, such as local_date, name a day rather than a moment, so they
 * are never converted.
 *
 * The app is in English, so dates are always British English, never the
 * browser's locale: a Portuguese browser would mix "14 de novembro" into
 * English text (spec 002 Q8).
 */
const LOCALE = "en-GB";

/** The browser's local date. `toISOString()` would give the UTC date. */
export function today(now: Date = new Date()): string {
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${String(now.getFullYear())}-${month}-${day}`;
}

export function formatInstant(iso: string): { day: string; time: string } {
  const instant = new Date(iso);
  return {
    day: new Intl.DateTimeFormat(LOCALE, { day: "numeric", month: "long" }).format(instant),
    time: new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit" }).format(instant),
  };
}

export function formatDay(day: string): string {
  // new Date("2026-10-31") is midnight UTC, so it must also be formatted in UTC:
  // in the browser's timezone it would be 30 October anywhere west of UTC.
  return new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  }).format(new Date(day));
}

/** With the year, for a date that may be read long after it, such as a check date. */
export function formatFullDay(day: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC", // as in formatDay
  }).format(new Date(day));
}

export function formatShortDay(day: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "short",
    timeZone: "UTC", // as in formatDay
  }).format(new Date(day));
}

/** `day` and the `count` calendar days before it, newest first. */
export function daysBack(day: string, count: number): string[] {
  const start = new Date(day); // midnight UTC, so the arithmetic below can't cross a DST change
  return Array.from({ length: count + 1 }, (_, offset) => {
    const date = new Date(start);
    date.setUTCDate(start.getUTCDate() - offset);
    return date.toISOString().slice(0, 10);
  });
}

/** The calendar day's weekday, Monday 0 to Sunday 6, without converting it to any timezone. */
export function weekday(day: string): number {
  return (new Date(day).getUTCDay() + 6) % 7; // midnight UTC, as in formatDay
}
