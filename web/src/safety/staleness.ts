/** When the crisis list goes stale (spec 013 §2.2, Q11): 6 calendar months after its check. */

const MONTHS = 6;

/**
 * Fresh up to the same calendar day 6 months after `checkedOn`, or that month's last day when
 * it has no such day; stale from the next day. Both dates are calendar days, `YYYY-MM-DD`.
 */
export function isStale(checkedOn: string, today: string): boolean {
  const [year, month, day] = checkedOn.split("-").map(Number) as [number, number, number];
  const monthIndex = month - 1 + MONTHS;
  const lastYear = year + Math.floor(monthIndex / 12);
  const lastMonth = (monthIndex % 12) + 1;
  // Day 0 of the next month is this month's last day.
  const daysInMonth = new Date(Date.UTC(lastYear, lastMonth, 0)).getUTCDate();
  const lastDay = Math.min(day, daysInMonth);
  const freshUntil = `${String(lastYear)}-${pad(lastMonth)}-${pad(lastDay)}`;
  return today > freshUntil;
}

/** Today's calendar date in Lisbon, where the services are. */
export function lisbonToday(now: Date = new Date()): string {
  // en-CA formats a date as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Lisbon" }).format(now);
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}
