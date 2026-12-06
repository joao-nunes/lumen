# Spec 016: Visual refresh

**Status:** Draft. The owner decided Q1–Q3 (§6) before it was written; §8 holds the open questions.
**Builds on:** spec 002 (the web app and its palette), spec 003 (the Content-Security-Policy), spec 013 (the safety plan and help pages, PR #97). Numbered 016 because 014 and 015 are reserved for Milestone 4 (spec 013 Q1).

## 1. Goal

Lumen's pages work, but they look unfinished: the browser's own small selects and thin text boxes, every button the same solid dark block, a header on two rows, and the 1–5 score options as bare radio lists. This spec gives the web app a calmer, more modern look while keeping its warm palette, and fixes one accessibility gap found while looking: text boxes and selects are outlined in `--border`, which has a contrast of 1.46:1 against the light background and 1.53:1 against the dark one, below the 3:1 that WCAG 2.2's 1.4.11 asks of a control's boundary.

### Non-goals

- **The palette.** The off-white, greige, stone and charcoal colours, the heatmap's and outlook's colours, and the light and dark themes stay as they are (Q3). New tokens are only lighter or darker shades of the same colours, and each is named in §2.1.
- **Behaviour and wording.** No screen gains or loses a control, and no text changes, so every role and accessible name the tests use stays the same. The one exception is the header's "Lumen" wordmark, if Q5 adds it. The score options stay a vertical list of radios (Q3).
- **Fonts, icons and libraries.** No web font, icon set or CSS framework: the system font stays, and nothing new is downloaded or added to `package.json`.
- **The safety wording** under professional review (spec 013 §2.6).

## 2. Decisions

### 2.1 Tokens

All in `global.css`, as `light-dark()` pairs like the existing ones:

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--surface` | `#ffffff` (Q4) | `#2e2c2a` | cards, inputs |
| `--surface-selected` | `#efe9e3` | `#3a3734` | a checked score row, the current page in the header |
| `--control-border` | `#8f877f` | `#857d76` | the outline of text boxes, selects, radios, checkboxes and secondary buttons |
| `--focus` | `var(--text)` | `var(--text)` | the keyboard focus ring |
| `--radius-s`, `--radius-m` | `0.5rem`, `0.75rem` | same | inputs and buttons; cards |
| `--shadow` | a soft shadow | `none` | cards in the light theme; the dark theme uses the border alone |

`--border` keeps its colour for dividers and card edges, which aren't controls.

### 2.2 Components

- **Cards (Q3, "soft cards").** Each fieldset and grouped section (a check-in dimension, Tags, each safety-plan section, each crisis service, the free-text box) becomes a card: `--surface`, `--border`, `--radius-m`, `--shadow`, more padding. A fieldset's legend reads as the card's title.
- **Score options as selectable rows.** Each radio's label fills its row, with padding, so the whole row is the click target; a checked row has `--surface-selected` (`:has(:checked)`). The radio stays visible, so the choice doesn't rest on colour alone.
- **Buttons in three kinds,** so each screen has one obvious action:
  - **Primary,** as today (`--button` on `--button-text`): the action that saves or confirms, which is Save check-in, Save, Log in, Create an account and Allow hosted calls.
  - **Quiet,** text only with an underline on hover: Add item and Remove in the safety plan's Edit mode.
  - **Secondary,** outlined in `--control-border` on `--surface`: every other button, such as Edit, Cancel, Print, Log out, Show older, Dark mode and Suggest scores (Q6).
  Disabled buttons keep their shape and lose contrast, with `cursor: not-allowed`.
- **Inputs and selects:** `--surface`, a 1px `--control-border`, `--radius-s`, comfortable padding, the app's font size, and the full width of their column where they hold free text.
- **Header on one row:** "Lumen" as a text wordmark (Q5), then the navigation, then "Need help now?" and the account (email and Log out), wrapping on a narrow screen. The current page's link has `--surface-selected` and `aria-current="page"` (which `NavLink` already sets). "Need help now?" stays visually distinct (spec 013 §2.5).
- **Type and spacing:** one type scale (page title, card title, body, small) and a spacing scale in `rem`, used by every screen's module instead of one-off values.

### 2.3 Accessibility

- **Contrast, both themes:** text and muted text at least 4.5:1 on `--background`, `--surface` and `--surface-selected`; `--control-border` and `--focus` at least 3:1 on `--background` and `--surface` (WCAG 1.4.3, 1.4.11). The values in §2.1 meet these: `--control-border` is 3.39:1 and 3.54:1 light, 3.78:1 and 3.44:1 dark; muted text on `--surface-selected` is 5.15:1 light and 5.27:1 dark.
- **Keyboard focus is always visible:** a 2px `--focus` outline with an offset on `:focus-visible`, for links, buttons, inputs, selects, radios and checkboxes. Nothing sets `outline: none` without a replacement.
- **Target size:** buttons, links in the header and score rows are at least 24 by 24 CSS pixels (WCAG 2.5.8).
- **Motion:** any transition (hover colours) is off under `prefers-reduced-motion: reduce`.

### 2.4 Constraints

- **CSP unchanged** (spec 003): styles stay in `global.css` and CSS modules, with no inline `style` attributes and no new origins.
- **Print unchanged** (spec 013 Q9 and §7): the header and buttons stay hidden; cards print without shadows.
- **Charts:** the Overview's chart and heatmap keep their colours and labels; only their surrounding cards change.

### 2.5 Delivery (Q1)

One implementation PR on a branch from `feat/013-safety-plan`, so the safety and help pages are restyled with the rest; it merges after PR #97. The PR shows before-and-after screenshots of the login, check-in, overview, safety plan and help pages in both themes.

## 3. Acceptance criteria

- **AC-1 (contrast, measured):** a web test reads the tokens from `global.css` and computes, for each theme, every pair in §2.3; each meets its minimum. With today's `--border` as the control outline, the test fails at 1.46:1.
- **AC-2 (behaviour unchanged):** every existing web test and `make e2e` pass without changing a role, name or step.
- **AC-3 (focus visible):** in e2e, under the real CSP, tabbing to a header link, a text box, a select, a radio, a checkbox and each kind of button gives each a computed `outline-style` other than `none` and an `outline-width` of at least 2px.
- **AC-4 (target size):** in e2e, every button, every header link and every score row on the check-in page, and every button in the safety plan's Edit mode (where the quiet Add item and Remove have no box of their own), is at least 24 by 24 pixels.
- **AC-5 (selected row):** in e2e, checking "Low" under Mood gives its row the `--surface-selected` background, and the other rows keep `--surface`.
- **AC-6 (the current page):** in e2e, on `/overview` the Overview link has `aria-current="page"` and the `--surface-selected` background; Check-in doesn't.
- **AC-7 (no new dependencies, no CSP violation):** `web/package.json`'s dependencies are unchanged, and the e2e run records no CSP violation (as spec 002's AC-9 already checks).
- **AC-8 (print):** `/safety-plan` and `/help` printed once in Chromium as in spec 013 §7, with the result recorded in §7 here.

Untested by justification: the look itself (spacing, radii, shadow, type scale) is judged by the owner from the PR's screenshots; a pixel-snapshot test would fail on every font-rendering difference and catch nothing a person wouldn't.

## 4. Mutation check

A `style` group in `make mutate`, whose web mutants run with `pnpm test`:
- `--control-border` set back to `--border`'s colours, so AC-1 fails
- muted text lightened below 4.5:1 on `--surface-selected`

`make mutate` doesn't run the e2e tests, so the faults only they catch are injected by hand once, each run against `make e2e` and reverted, with the result recorded in §7: the `:focus-visible` outline removed (AC-3), the quiet buttons' padding removed (AC-4), and the checked row's background removed (AC-5).

## 5. Delivery

1. This spec, with the owner's answers to §8.
2. The implementation PR of §2.5.

## 6. Decisions

| # | Question | Decision |
|---|---|---|
| Q1 | Where does the restyle go, with PR #97 open? | **Its own PR, on a branch from `feat/013-safety-plan`,** so the safety pages are included; it merges after #97. (owner, 2026-12-06) |
| Q2 | Does it need a spec? | **Yes, a short one first,** as CLAUDE.md asks of every feature. (owner, 2026-12-06) |
| Q3 | Which direction? | **"Soft cards"** with the same palette: cards, styled inputs, three kinds of button, score options as selectable rows. Not a horizontal pill scale, and not the box-free editorial style. (owner, 2026-12-06) |

## 7. Added during implementation (for review)

Nothing yet.

## 8. Open questions

| # | Question | Recommendation |
|---|---|---|
| Q4 | Cards on pure white (`#ffffff`) in the light theme, or on a stone tint lighter than the background? | **White:** the most contrast for text (11.7:1) and the clearest card edge; a tint close to `#fcfaf6` would barely show. |
| Q5 | A "Lumen" text wordmark at the start of the header? | **Yes,** as plain text in the app's font, linking to Check-in: it anchors the one-row header, and needs no image or font. |
| Q6 | Which kind is "Suggest scores", primary or secondary? | **Secondary:** Save check-in is the form's one submit, and a page with two dark buttons repeats today's problem. |
