/**
 * Phone numbers in safety-plan items become tap-to-call links (spec 013 §2.5, Q8): a Portuguese
 * number of 9 digits starting with 2, 8 or 9, with or without +351 or 00351, at most one space,
 * dot or hyphen between digits, in groups of at least 2 digits; and 112 and 1411 written
 * without separators. A number is matched only when no digit sits next to it, nor one separator
 * away, on either side, so part of a longer number is never dialled: a missed link, never a
 * wrong one.
 */

export type Part = string | { text: string; tel: string };

const SEP = "[ .\\-]";
const PREFIX = `(?:\\+|00)351${SEP}?`;
const NATIONAL = `[289]\\d(?:${SEP}?\\d){7}`;
// Not after "+" either: "+912 345 678" is a foreign number written without its country code.
const BEFORE = `(?<!\\d)(?<!\\d${SEP})(?<!\\+)`;
const AFTER = `(?!\\d)(?!${SEP}\\d)`;
const NUMBER = new RegExp(`${BEFORE}((?:${PREFIX})?${NATIONAL}|112|1411)${AFTER}`, "g");
const PREFIX_AT_START = new RegExp(`^${PREFIX}`);
const SEPARATORS = new RegExp(SEP, "g");

export function phoneLinks(text: string): Part[] {
  const parts: Part[] = [];
  let plainFrom = 0;
  for (const match of text.matchAll(NUMBER)) {
    const tel = toTel(match[0]);
    if (tel === null) {
      continue;
    }
    if (match.index > plainFrom) {
      parts.push(text.slice(plainFrom, match.index));
    }
    parts.push({ text: match[0], tel });
    plainFrom = match.index + match[0].length;
  }
  if (plainFrom < text.length || parts.length === 0) {
    parts.push(text.slice(plainFrom));
  }
  return parts;
}

function toTel(found: string): string | null {
  if (found === "112" || found === "1411") {
    return `tel:${found}`;
  }
  const national = found.replace(PREFIX_AT_START, "");
  if (national.split(SEPARATORS).some((group) => group.length < 2)) {
    return null; // "2026-12-05 9" is a date and a time, not a number
  }
  return `tel:+351${national.replace(SEPARATORS, "")}`;
}
