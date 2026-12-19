# Spec 016: Visual refresh

**Status:** Approved, 2026-12-06 (PR #98; decisions in §6, implementation additions in §7).
**Builds on:** spec 002 (the web app and its palette), spec 003 (the Content-Security-Policy), spec 013 (the safety plan and help pages, PR #97). Numbered 016 because 014 and 015 are reserved for Milestone 4 (spec 013 Q1).

## 1. Goal

Lumen's pages work, but they look unfinished: the browser's own small selects and thin text boxes, every button the same solid dark block, a header that runs together with no wordmark or marked current page, and the 1–5 score options as bare radio lists. This spec gives the web app a calmer, more modern look while keeping its warm palette, and fixes one accessibility gap found while looking: text boxes and selects are outlined in `--border`, which has a contrast of 1.46:1 against the light background and 1.53:1 against the dark one, below the 3:1 that WCAG 2.2's 1.4.11 asks of a control's boundary.

### Non-goals

- **The palette.** The off-white, greige, stone and charcoal colours, the heatmap's and outlook's colours, and the light and dark themes stay as they are (Q3). New tokens are only lighter or darker shades of the same colours, and each is named in §2.1.
- **Behaviour and wording.** No screen gains or loses a control, and no text changes, so every role and accessible name the tests use stays the same. The one exception is the header's "Lumen" wordmark (Q5). The score options stay a vertical list of radios (Q3).
- **Fonts, icons and libraries.** No web font, icon set or CSS framework: the system font stays, and nothing new is downloaded or added to `package.json`.
- **The safety wording** under professional review (spec 013 §2.6).

## 2. Decisions

### 2.1 Tokens

All in `global.css`. The colours are `light-dark()` pairs like the existing ones; `--radius-s` and `--radius-m` are plain lengths, and `--shadow` isn't a colour, so it takes its dark value from the `:root[data-theme="dark"]` block:

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--surface` | `#ffffff` (Q4) | `#2e2c2a` | cards, inputs |
| `--surface-selected` | `#efe9e3` | `#3a3734` | a checked score row, the current page in the header |
| `--control-border` | `#8f877f` | `#857d76` | the outline of text boxes, selects and secondary buttons |
| `--focus` | `var(--text)` | `var(--text)` | the keyboard focus ring |
| `--radius-s`, `--radius-m` | `0.5rem`, `0.75rem` | same | inputs and buttons; cards |
| `--shadow` | `0 1px 2px rgb(56 56 56 / 0.06), 0 2px 8px rgb(56 56 56 / 0.06)` | `none` | cards in the light theme; the dark theme uses the border alone |

`--border` keeps its colour for dividers and card edges, which aren't controls. **Radios and checkboxes stay the browser's own** (Q7), coloured by today's `accent-color: var(--text)`: drawing them in CSS would change how they show in forced-colours mode and put their ring on `--surface-selected` at 2.94:1.

### 2.2 Components

- **Cards (Q3, "soft cards").** Each fieldset and grouped section (a check-in dimension, Tags, each safety-plan section, each crisis service, the free-text box) becomes a card: `--surface`, `--border`, `--radius-m`, `--shadow`, more padding. A fieldset's legend reads as the card's title.
- **Score options as selectable rows.** Each radio's label fills its row, with padding, so the whole row is the click target; a checked row has `--surface-selected` (`:has(:checked)`). The radio stays visible, so the choice doesn't rest on colour alone.
- **Buttons in three kinds,** so each screen has one obvious action:
  - **Primary,** as today (`--button` on `--button-text`): the action that saves or confirms, which is Save check-in, Save, Log in, Create an account and Allow hosted calls.
  - **Quiet,** text only with an underline on hover: Add item and Remove in the safety plan's Edit mode.
  - **Secondary,** outlined in `--control-border` on `--surface`: every other button, such as Edit, Cancel, Print, Log out, Show older, Dark mode and Suggest scores (Q6).
  Disabled buttons keep their shape and lose contrast, with `cursor: not-allowed`.
- **Inputs and selects:** `--surface`, a 1px `--control-border`, `--radius-s`, comfortable padding, the app's font size, and the full width of their column where they hold free text.
- **Header in two rows at Lumen's column width (owner, 2026-12-06):** "Lumen" as a text wordmark (Q5), a plain `Link` to `/` that is never marked as the current page (a `NavLink` would give the check-in page two), then the navigation on the first row; "Need help now?" on the left and the account (email and Log out) on the right of the second, wrapping further on a narrow screen. The current page's link has `--surface-selected` and `aria-current="page"` (which `NavLink` already sets). "Need help now?" stays visually distinct (spec 013 §2.5).
- **Type and spacing:** one type scale (page title, card title, body, small) and a spacing scale in `rem`, used by every screen's module instead of one-off values.

### 2.3 Accessibility

- **Contrast, both themes:** text and muted text at least 4.5:1 on `--background`, `--surface` and `--surface-selected`; `--control-border` and `--focus` at least 3:1 on `--background` and `--surface` (WCAG 1.4.3, 1.4.11). The values in §2.1 meet these: `--control-border` is 3.39:1 and 3.54:1 light, 3.78:1 and 3.44:1 dark; muted text on `--surface-selected` is 5.15:1 light and 5.27:1 dark.
- **Keyboard focus is always visible:** a 2px `--focus` outline with an offset on `:focus-visible`, for links, buttons, inputs, selects, radios and checkboxes. Nothing sets `outline: none` without a replacement.
- **Target size:** buttons, links in the header and score rows are at least 24 by 24 CSS pixels (WCAG 2.5.8).
- **Motion:** any transition (hover colours) is off under `prefers-reduced-motion: reduce`. Untested by justification: it's one media query, checked in review.

### 2.4 Constraints

- **CSP unchanged** (spec 003): styles stay in `global.css` and CSS modules, with no inline `style` attributes, no React `style` prop and no new origins. The CSP doesn't block a `style` prop, because React sets it through the DOM, so ESLint forbids it (AC-7).
- **Print unchanged** (spec 013 Q9 and §7): the header and buttons stay hidden; cards print without shadows.
- **Charts:** the Overview's chart and heatmap keep their colours and labels; only their surrounding cards change.

### 2.5 Delivery (Q1)

One implementation PR on a branch from `feat/013-safety-plan`, so the safety and help pages are restyled with the rest; it merges after PR #97. The PR shows before-and-after screenshots of the login, check-in, overview, safety plan and help pages in both themes.

## 3. Acceptance criteria

- **AC-1 (contrast, measured):** a web test reads the tokens from `global.css` and computes, for each theme, every pair in §2.3; each meets its minimum. With today's `--border` as the control outline, the test fails at 1.46:1.
- **AC-2 (behaviour unchanged):** every existing web test and `make e2e` pass without changing a role, name or step.
- **AC-3 (focus visible):** in e2e, under the real CSP and in both themes, tabbing to a header link, a text box, a select, a radio, a checkbox and each kind of button gives each a computed `outline-style` other than `none`, an `outline-width` of at least 2px, and an `outline-color` equal to `--focus` as the browser resolves it in that theme.
- **AC-4 (target size):** in e2e, every button, every header link and every score row on the check-in page, and every button in the safety plan's Edit mode (where the quiet Add item and Remove have no box of their own), is at least 24 by 24 pixels.
- **AC-5 (selected row):** in e2e, in both themes, checking "Low" under Mood makes its row's computed background equal `--surface-selected` as the browser resolves it in that theme, and no other row's. A token is resolved by reading the computed `background-color` of a probe element styled with it, since `getPropertyValue` returns the unresolved `light-dark(...)` text.
- **AC-6 (the current page):** in e2e, on `/overview` the Overview link has `aria-current="page"` and the resolved `--surface-selected` background; Check-in doesn't. On `/`, exactly one link has `aria-current="page"`, Check-in, and the wordmark has neither.
- **AC-7 (no new dependencies, no inline style):** `web/package.json`'s dependencies are unchanged; the e2e run records no CSP violation (as spec 002's AC-9 already checks); and ESLint, through core `no-restricted-syntax` on `JSXAttribute[name.name='style']`, fails `make check` on any `style` prop in `web/src`.
- **AC-8 (print):** `/safety-plan` and `/help` printed once in Chromium as in spec 013 §7, with the result recorded in §7 here.

Untested by justification: the look itself (spacing, radii, shadow, type scale) is judged by the owner from the PR's screenshots; a pixel-snapshot test would fail on every font-rendering difference and catch nothing a person wouldn't.

## 4. Mutation check

A `style` group in `make mutate`, whose web mutants run with `pnpm test`:
- `--control-border` set back to `--border`'s colours, so AC-1 fails
- muted text lightened below 4.5:1 on `--surface-selected`

`make mutate` doesn't run the e2e tests, so the faults only they catch are injected by hand once, each run against `make e2e` and reverted, with the result recorded in §7: the `:focus-visible` outline removed (AC-3), the quiet buttons' padding removed (AC-4), the checked row's background removed (AC-5), and the current page's background removed (AC-6). A `style` prop added to one card fails `make check` (AC-7).

## 5. Plan

1. This spec, with the owner's answers in §6.
2. The implementation PR of §2.5.

## 6. Decisions

| # | Question | Decision |
|---|---|---|
| Q1 | Where does the restyle go, with PR #97 open? | **Its own PR, on a branch from `feat/013-safety-plan`,** so the safety pages are included; it merges after #97. (owner, 2026-12-06) |
| Q2 | Does it need a spec? | **Yes, a short one first,** as CLAUDE.md asks of every feature. (owner, 2026-12-06) |
| Q3 | Which direction? | **"Soft cards"** with the same palette: cards, styled inputs, three kinds of button, score options as selectable rows. Not a horizontal pill scale, and not the box-free editorial style. (owner, 2026-12-06) |
| Q4 | Cards on pure white in the light theme, or on a stone tint? | **White (`#ffffff`):** the most contrast for text (11.7:1) and the clearest card edge; a tint close to `#fcfaf6` would barely show. (owner, 2026-12-06) |
| Q5 | A "Lumen" text wordmark at the start of the header? | **Yes,** as plain text in the app's font, linking to Check-in. (owner, 2026-12-06) |
| Q6 | Is "Suggest scores" primary or secondary? | **Secondary,** so Save check-in is the check-in page's one dark button. (owner, 2026-12-06) |
| Q7 | Do radios and checkboxes get `--control-border`, drawn in CSS? | **No, they stay the browser's own** with `accent-color`; `--control-border` covers text boxes, selects and secondary buttons. (owner, 2026-12-06, from the review of 92087a3) |

## 7. Added during implementation (for review)

### Checks

- **Fault injection (§4), 2026-12-06.** `make mutate GROUPS="style"`: 2/2 caught (control outlines back to the divider colour; muted text too light on a selected row). By hand, each run against the e2e style tests and reverted, each caught by its own test only: the focus ring removed (AC-3), the quiet buttons' padding removed (AC-4), the checked row's background removed (AC-5), the current page's background removed (AC-6). A `style` prop added to a card fails ESLint (AC-7).
- **Print (AC-8), 2026-12-06,** in Chromium (print media, A4): `/safety-plan` and `/help` print the plan and the four services with the check date; no header, buttons or shadows, and the cards print as outlined boxes.
- **After the review of 7827a7a** (owner asked to fix): the Overview's dimension cards, missed at first, now have the card look, and the quiet buttons are underlined only on hover, with no hover background.
- **After the review of dcd0a93** (owner asked to fix): the Overview chart's hollow points and active-point halos are filled with `--surface`, the card's colour, not `--background`. One existing e2e test (`checkin.spec.ts`, spec 009 AC-8) found the hollow point by its `fill` value, so its selector changed from `var(--background)` to `var(--surface)`; it asserts the same thing. This is the only exception to AC-2's "existing tests unchanged".
- **Before the restyle,** AC-1 failed on the missing tokens, and AC-3, AC-5 and AC-6 failed in e2e (the browser's 1px focus ring, no checked-row background, no wordmark). AC-4 passed already: it guards the restyle, and its fault above shows it bites.

### Choices made while implementing

1. **The header wraps into two rows at Lumen's 48rem column,** not one: the wordmark and navigation on the first, then "Need help now?" on the left and the account on the right. All of them on one row needs about 72rem; widening the column for the header alone, or hiding the email, would change more than the look. The owner accepted two rows after the review of dcd0a93, and §2.2 now says so.
2. **Primary buttons are a form's submit, plus a global `primary` class** for "Allow hosted calls", which is a plain button. Secondary is every other button's default; `.quiet` lives in the safety plan's module, its only user.
3. **Tags became pills** (a rounded outline, tinted when checked), the same idea as the score rows; §2.2 names only the cards for Tags.
4. **The spacing and type scales** are `--space-1` to `--space-7` (0.25rem to 2rem) and `--text-sm`, `--text-md`, `--text-lg`, `--text-xl`. Every module uses them where a value matches a step; spacing sits on a 4px grid (see choice 6); what stays literal is the 2px (0.125rem) nudges inside the Dark mode switch and the Numbers table, the sizes of dots and heatmap cells, the tooltip's 0.375rem radius, the login card's 1.75rem and 3rem margins, and the 1.125rem numbers.
5. **Score rows and nav links tint lightly on hover,** half of `--surface-selected`, so a row reads as clickable before it's checked.
6. **A polish pass after the review of d11d4fa** (owner, 2026-12-19, from an audit with the unslop design skill), CSS only, no wording or behaviour:
   - Headings (`h1` to `h3`) and the wordmark at weight 600, not the browser's 700, so size and colour carry the hierarchy.
   - In a score row the name stays `<strong>`, now at weight 500, and its description is `--muted`, so the name leads without heavy bold. Muted text on `--surface-selected` is already one of AC-1's pairs.
   - "Using your personal context", "Suggested, please check" and a tag's "(suggested)" are small muted text, not italic; the tag's stays an `<em>` with `font-style: normal`.
   - Spacing on a 4px grid: buttons are `--space-1` `--space-4` and text boxes and selects `--space-1` `--space-3`, all with a 2.5rem minimum height, so a button and a one-line input beside it are both 40px tall (buttons were 2.25rem with 7px padding, text boxes 42px; a textarea keeps `--space-2` above and below for writing; the quiet buttons and the Dark mode switch keep their own smaller heights); header links and "Need help now?" pad `--space-1` instead of 5px; the tag, legend, dot and tooltip gaps that were 6px or 10px take `--space-2` or `--space-3`.

### Suggestions, not made (they change wording or behaviour, so they need a spec)

- **The Overview before any check-in** shows seven empty heatmaps, "Not enough data yet (0 days)" fourteen times, and the chart's legend with no chart under it. One short empty state until the first check-in would say the same thing once.
- **Tags show their stored names,** such as `caffeine_late` and `poor_sleep`. A display name ("Late caffeine", "Poor sleep") would read as words, the way dimensions already have `display_name`.

## 8. Open questions

None. Q4–Q6 were decided after the first draft and Q7 after its review (§6).
