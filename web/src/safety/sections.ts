import type { SectionKey } from "../api/safetyPlan";

/** Spec 013 §2.1: the six sections, in order. Titles and help are drafts for the review (§2.6). */
export const SECTIONS: readonly { key: SectionKey; title: string; help: string }[] = [
  {
    key: "warning_signs",
    title: "Warning signs",
    help: "Thoughts, moods, situations or behaviours that tell me a crisis may be coming.",
  },
  {
    key: "coping_strategies",
    title: "Things I can do on my own",
    help: "Things I can do by myself to take my mind off my problems.",
  },
  {
    key: "distractions",
    title: "People and places that help",
    help: "People and places that help me feel better or take my mind off things.",
  },
  {
    key: "people_to_ask",
    title: "People I can ask for help",
    help: "People I can contact when I need help, and how to reach them.",
  },
  {
    key: "professionals",
    title: "Professionals and services",
    help: "My therapist, my doctor, or services I can contact.",
  },
  {
    key: "safe_environment",
    title: "Making my surroundings safer",
    help: "Ways to make my surroundings safer.",
  },
];

export const MAX_ITEMS = 20;
export const MAX_ITEM_LENGTH = 300;

/** Length in Unicode code points, as the API counts it; `.length` counts UTF-16 units. */
// Array.from splits by code point on purpose: the API counts code points, not graphemes.
export function codePoints(text: string): number {
  return Array.from(text).length;
}

/** Cuts text to the item limit, never splitting a code point. */
export function limitItem(text: string): string {
  const points = Array.from(text);
  return points.length > MAX_ITEM_LENGTH ? points.slice(0, MAX_ITEM_LENGTH).join("") : text;
}

// The API trims by the Unicode White_Space property (pydantic's strip_whitespace). JavaScript's
// trim() differs: it keeps U+0085 and removes U+FEFF. So blank means this, on both sides.
const BLANK = /^\p{White_Space}*$/u;

export function isBlank(item: string): boolean {
  return BLANK.test(item);
}
