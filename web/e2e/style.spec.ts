// Spec 016 AC-3 to AC-6: the restyle keeps keyboard focus visible, targets big enough, and marks
// the checked score and the current page, in both themes, under the real Content-Security-Policy.
import { expect, type Locator, type Page, test } from "@playwright/test";

type Theme = "light" | "dark";

async function register(page: Page): Promise<void> {
  await page.goto("/register");
  await page.getByLabel("Email").fill(`style-${String(Date.now())}@example.com`);
  await page.getByLabel("Password").fill("correct horse battery staple");
  await page.getByRole("button", { name: "Create an account" }).click();
  await expect(page.getByRole("heading", { name: "Check-in" })).toBeVisible();
}

async function switchTheme(page: Page, theme: Theme): Promise<void> {
  const toggle = page.getByRole("button", { name: "Dark mode" });
  if ((await toggle.getAttribute("aria-pressed")) !== String(theme === "dark")) {
    await toggle.click();
  }
}

/** A token as the browser resolves it in the current theme, read from a probe element. */
async function resolved(page: Page, name: string, property: "backgroundColor" | "color") {
  return page.evaluate(
    ([token, cssProperty]) => {
      const probe = document.createElement("div");
      probe.style.setProperty(
        cssProperty === "color" ? "color" : "background-color",
        `var(--${token})`,
      );
      document.body.append(probe);
      const value = getComputedStyle(probe)[cssProperty];
      probe.remove();
      return value;
    },
    [name, property] as const,
  );
}

const background = (target: Locator) =>
  target.evaluate((element) => getComputedStyle(element).backgroundColor);

/** Presses Tab until `target` has focus, so focus comes from the keyboard (:focus-visible). */
async function tabTo(page: Page, target: Locator): Promise<void> {
  for (let presses = 0; presses < 150; presses++) {
    await page.keyboard.press("Tab");
    if (await target.evaluate((element) => element === document.activeElement)) return;
  }
  throw new Error("Tab never reached the target");
}

async function expectFocusRing(page: Page, targets: Locator[]): Promise<void> {
  const focus = await resolved(page, "focus", "color");
  for (const target of targets) {
    await tabTo(page, target);
    const ring = await target.evaluate((element) => {
      const style = getComputedStyle(element);
      return [style.outlineStyle, parseFloat(style.outlineWidth), style.outlineColor] as const;
    });
    expect(ring[0], String(target)).not.toBe("none");
    expect(ring[1], String(target)).toBeGreaterThanOrEqual(2);
    expect(ring[2], String(target)).toBe(focus);
  }
}

async function expectAtLeast24(targets: Locator[]): Promise<void> {
  expect(targets.length).toBeGreaterThan(0);
  for (const target of targets) {
    const box = await target.boundingBox();
    expect(box?.width, String(target)).toBeGreaterThanOrEqual(24);
    expect(box?.height, String(target)).toBeGreaterThanOrEqual(24);
  }
}

test("keyboard focus shows a 2px ring in the focus colour, in both themes (AC-3)", async ({
  page,
}) => {
  await register(page);
  const header = page.locator("header");
  const checkinTargets = () => [
    header.getByRole("link", { name: "Overview" }),
    header.getByRole("button", { name: "Log out" }),
    page.getByRole("combobox", { name: "Day" }),
    page.getByRole("textbox", { name: "Write about your day" }),
    page.getByRole("group", { name: "Mood" }).getByRole("radio").first(),
    page.getByRole("group", { name: "Tags" }).getByRole("checkbox").first(),
    page.getByRole("button", { name: "Save check-in" }),
    page.getByRole("button", { name: "Dark mode" }),
  ];
  for (const theme of ["light", "dark"] as const) {
    await switchTheme(page, theme);
    await page.goto("/"); // Tab starts again from the top
    await expectFocusRing(page, checkinTargets());
    await page.goto("/safety-plan");
    await page.getByRole("button", { name: "Edit" }).click();
    const warningSigns = page.getByRole("group", { name: "Warning signs" });
    await expectFocusRing(page, [warningSigns.getByRole("button", { name: "Add item" })]);
  }
});

test("buttons, header links and score rows are at least 24 by 24 pixels (AC-4)", async ({
  page,
}) => {
  await register(page);
  const scoreRows = page
    .getByRole("group")
    .filter({ has: page.getByRole("radio") })
    .locator("label");
  await expectAtLeast24([
    ...(await page.getByRole("button").all()),
    ...(await page.locator("header").getByRole("link").all()),
    ...(await scoreRows.all()),
  ]);

  await page.goto("/safety-plan");
  await page.getByRole("button", { name: "Edit" }).click();
  await page
    .getByRole("group", { name: "Warning signs" })
    .getByRole("button", { name: "Add item" })
    .click();
  await expectAtLeast24(await page.getByRole("button").all()); // Add item and Remove included
});

test("only the checked score's row has the selected background, in both themes (AC-5)", async ({
  page,
}) => {
  await register(page);
  const mood = page.getByRole("group", { name: "Mood" });
  await mood.getByText("Low", { exact: true }).click();
  for (const theme of ["light", "dark"] as const) {
    await switchTheme(page, theme);
    const selected = await resolved(page, "surface-selected", "backgroundColor");
    const rows = await mood.locator("label").all();
    const marked = await Promise.all(rows.map(async (row) => (await background(row)) === selected));
    expect(marked, theme).toEqual([false, true, false, false, false]);
  }
});

test("the header marks the current page, and only it (AC-6)", async ({ page }) => {
  await register(page);
  const header = page.locator("header");
  const wordmark = header.getByRole("link", { name: "Lumen", exact: true });
  const checkin = header.getByRole("link", { name: "Check-in" });
  const overview = header.getByRole("link", { name: "Overview" });
  const selected = await resolved(page, "surface-selected", "backgroundColor");

  await expect(header.locator('[aria-current="page"]')).toHaveText(["Check-in"]);
  await expect(wordmark).not.toHaveAttribute("aria-current", "page");
  expect(await background(wordmark)).not.toBe(selected);

  await overview.click();
  await expect(header.locator('[aria-current="page"]')).toHaveText(["Overview"]);
  expect(await background(overview)).toBe(selected);
  expect(await background(checkin)).not.toBe(selected);
});
