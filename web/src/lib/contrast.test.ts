// Spec 016 AC-1: the palette's pairs meet WCAG contrast in both themes, read from global.css itself,
// so a token changed there is measured here.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(new URL("../global.css", import.meta.url), "utf8");
type Theme = "light" | "dark";

/** A token's colour in a theme: a `light-dark(#hex, #hex)` pair, or `var(--other)`. */
function token(name: string, theme: Theme): string {
  const found = new RegExp(`(?<![\\w-])--${name}:\\s*([^;]+);`).exec(CSS);
  if (found?.[1] === undefined) {
    throw new Error(`--${name} isn't defined in global.css`);
  }
  const value = found[1].trim();
  const reference = /^var\(--([\w-]+)\)$/.exec(value);
  if (reference?.[1] !== undefined) {
    return token(reference[1], theme);
  }
  const pair = /^light-dark\((#[0-9a-f]{6}),\s*(#[0-9a-f]{6})\)$/i.exec(value);
  if (pair?.[1] === undefined || pair[2] === undefined) {
    throw new Error(`--${name} isn't a light-dark() pair of hex colours: ${value}`);
  }
  return theme === "light" ? pair[1] : pair[2];
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((at) => {
    const channel = parseInt(hex.slice(at, at + 2), 16) / 255;
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The WCAG 2.2 contrast ratio. */
function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (light + 0.05) / (dark + 0.05);
}

// Spec 016 §2.3: text against every surface it sits on (1.4.3); control outlines and the focus
// ring against the surfaces controls sit on (1.4.11).
const PAIRS: [string, string, number][] = [
  ...["text", "muted"].flatMap((fg) =>
    ["background", "surface", "surface-selected"].map((bg): [string, string, number] => [
      fg,
      bg,
      4.5,
    ]),
  ),
  ...["control-border", "focus"].flatMap((fg) =>
    ["background", "surface"].map((bg): [string, string, number] => [fg, bg, 3]),
  ),
];

describe.each<Theme>(["light", "dark"])("the %s theme", (theme) => {
  it.each(PAIRS)("--%s on --%s is at least %s:1", (fg, bg, minimum) => {
    const ratio = contrast(token(fg, theme), token(bg, theme));
    expect(ratio, `${ratio.toFixed(2)}:1`).toBeGreaterThanOrEqual(minimum);
  });
});
