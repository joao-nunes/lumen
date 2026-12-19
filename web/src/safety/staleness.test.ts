// Spec 013 AC-9: the crisis list goes stale on purpose, 6 calendar months after its check date.
import { describe, expect, it } from "vitest";
import { CHECKED_ON } from "./crisisResources";
import { isStale, lisbonToday } from "./staleness";

describe("when the crisis list goes stale", () => {
  it.each([
    ["2026-12-05", "2027-06-05", false],
    ["2026-12-05", "2027-06-06", true],
    // No 31 February: fresh until the month's last day, a leap day in 2028.
    ["2027-08-31", "2028-02-29", false],
    ["2027-08-31", "2028-03-01", true],
    // 183 days apart, so a fixed 182 days would call it stale a day early.
    ["2027-03-31", "2027-09-30", false],
    ["2027-03-31", "2027-10-01", true],
  ])("checked on %s is stale on %s: %s", (checkedOn, today, stale) => {
    expect(isStale(checkedOn, today)).toBe(stale);
  });

  it("takes today's date in Lisbon, not the browser's or UTC's", () => {
    // 23:30 UTC on 31 May is already 1 June in Lisbon (summer time, UTC+1).
    expect(lisbonToday(new Date("2027-05-31T23:30:00Z"))).toBe("2027-06-01");
  });
});

// The live check: it fails once the list is 6 months old, so every number gets checked again.
// It also runs in the daily scheduled CI job.
it("the crisis list was checked within the last 6 months", () => {
  expect(isStale(CHECKED_ON, lisbonToday())).toBe(false);
});
