// Test helper (spec 013 AC-7): the four crisis services, written out literally rather than
// imported from crisisResources.ts, so changing a number fails a test until someone checks it.
import { screen, within } from "@testing-library/react";
import { expect } from "vitest";

const SERVICES = [
  { name: "112", numbers: [["112", "tel:112"]], hours: "Always" },
  {
    name: "Linha Nacional de Prevenção do Suicídio",
    numbers: [["1411", "tel:1411"]],
    hours: "24 hours a day, every day of the year",
  },
  {
    name: "SNS 24",
    numbers: [["808 24 24 24", "tel:+351808242424"]],
    step: "then press 4",
    hours: "24 hours a day, 7 days a week",
  },
  {
    name: "SOS Voz Amiga",
    numbers: [
      ["213 544 545", "tel:+351213544545"],
      ["912 802 669", "tel:+351912802669"],
      ["963 524 660", "tel:+351963524660"],
      ["930 712 500", "tel:+351930712500"],
    ],
    hours: "Daily, 15:30 to 00:30",
  },
];

/**
 * The four services, in order, each with its name, numbers as text and tel: links, and hours;
 * then the check date with its year, so someone on an older build can judge the numbers.
 */
export function expectCrisisServices(): void {
  expect(screen.getByText("Numbers and hours checked on 5 December 2026.")).toBeTruthy();
  const items = within(screen.getByRole("list", { name: "Crisis services" })).getAllByRole(
    "listitem",
  );
  expect(items).toHaveLength(SERVICES.length);
  SERVICES.forEach((service, index) => {
    const item = items[index] as HTMLElement;
    expect(within(item).getByRole("heading").textContent).toBe(service.name);
    const links = within(item)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]);
    expect(links).toEqual(service.numbers);
    expect(within(item).getByText(service.hours)).toBeTruthy();
    if (service.step !== undefined) {
      expect(item.textContent).toContain(service.step);
    }
  });
}
