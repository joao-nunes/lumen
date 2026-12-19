// Spec 013 AC-8: phone numbers in plan items become tap-to-call links, and nothing else does.
import { describe, expect, it } from "vitest";
import { phoneLinks } from "./phoneNumbers";

const linked = (text: string) =>
  phoneLinks(text).flatMap((part) => (typeof part === "string" ? [] : [[part.text, part.tel]]));

describe("phone numbers in items", () => {
  it.each([
    ["912 345 678", "tel:+351912345678"],
    ["912-345-678", "tel:+351912345678"],
    ["+351 213 544 545", "tel:+351213544545"],
    ["00351 912 345 678", "tel:+351912345678"],
    ["912.345.678", "tel:+351912345678"],
    ["912345678", "tel:+351912345678"],
    ["808 24 24 24", "tel:+351808242424"],
    ["22 203 07 07", "tel:+351222030707"],
    ["112", "tel:112"],
    ["1411", "tel:1411"],
  ])("links %s to %s", (number, tel) => {
    expect(linked(`My sister Rita, ${number}, evenings`)).toEqual([[number, tel]]);
  });

  it.each([
    "Room 1412",
    "2025",
    "9123456789",
    "1121",
    "912 345 678 9",
    "Call 112 345 678 now",
    "Next session 2026-12-05 9:00",
    "+34 912 345 678",
    "912 345 678 2 more tries",
  ])("leaves %s as plain text", (text) => {
    expect(phoneLinks(text)).toEqual([text]);
  });

  it("keeps the text around a number, in order", () => {
    expect(phoneLinks("Rita 912 345 678 or 112.")).toEqual([
      "Rita ",
      { text: "912 345 678", tel: "tel:+351912345678" },
      " or ",
      { text: "112", tel: "tel:112" },
      ".",
    ]);
  });
});
