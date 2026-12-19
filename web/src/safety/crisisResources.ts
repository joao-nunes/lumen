/**
 * Portuguese crisis lines (spec 013 §2.2), most urgent first, as checked on CHECKED_ON against
 * the official pages cited in the spec. The list is fixed: it never depends on what a person
 * typed. The tests write every number out literally, so changing one fails a test until someone
 * checks it and changes the test too. The wording is a draft for the professional review (§2.6).
 */
export const CHECKED_ON = "2026-12-05";

export interface PhoneNumber {
  /** As shown: a desktop may not dial a tel: link, so the number is always visible. */
  text: string;
  tel: string;
}

export interface CrisisResource {
  name: string;
  description: string;
  numbers: PhoneNumber[];
  /** Menu step after dialling, if any. */
  step?: string;
  /** The service's own hours, translated into English and never converted (Q13). */
  hours: string;
}

export const CRISIS_RESOURCES: readonly CrisisResource[] = [
  {
    name: "112",
    description: "Emergency. If you are in immediate danger.",
    numbers: [{ text: "112", tel: "tel:112" }],
    hours: "Always",
  },
  {
    name: "Linha Nacional de Prevenção do Suicídio",
    description: "Suicide prevention line, for suicidal thoughts and self-harm. Free.",
    numbers: [{ text: "1411", tel: "tel:1411" }],
    hours: "24 hours a day, every day of the year",
  },
  {
    name: "SNS 24",
    description: "Psychological counselling.",
    numbers: [{ text: "808 24 24 24", tel: "tel:+351808242424" }],
    step: "then press 4",
    hours: "24 hours a day, 7 days a week",
  },
  {
    name: "SOS Voz Amiga",
    description: "Emotional support, anonymous. Charged as a normal national call.",
    numbers: [
      { text: "213 544 545", tel: "tel:+351213544545" },
      { text: "912 802 669", tel: "tel:+351912802669" },
      { text: "963 524 660", tel: "tel:+351963524660" },
      { text: "930 712 500", tel: "tel:+351930712500" },
    ],
    hours: "Daily, 15:30 to 00:30",
  },
];
