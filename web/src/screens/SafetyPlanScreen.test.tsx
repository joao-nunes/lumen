// @vitest-environment jsdom
// Spec 013 AC-1, AC-3 and AC-8 in the web app: the safety plan page, inside the signed-in layout,
// against a fake API. `fetch` and the CSRF cookie are the only things replaced.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { expectCrisisServices } from "../safety/expectCrisisServices";

type Sections = Record<string, string[]>;

const EMPTY: Sections = {
  warning_signs: [],
  coping_strategies: [],
  distractions: [],
  people_to_ask: [],
  professionals: [],
  safe_environment: [],
};
const NOT_SAVED = "The plan wasn't saved. Your changes are still here; try again.";
// 300 code points, ending in one that JavaScript counts as two UTF-16 units.
const LONGEST = "x".repeat(299) + "😀";

let stored: Sections;
let puts: { token: string | null; sections: Sections }[];
// Replaces the next PUT's response, once.
let failNextPut: (() => Promise<Response>) | null;
let meCalls: number;
let failMe: boolean;
let queryClient: QueryClient;

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

function storedValues(storage: Storage): (string | null)[] {
  return Array.from({ length: storage.length }, (_, n) => storage.getItem(storage.key(n) ?? ""));
}

function setCsrfCookie(value: string) {
  document.cookie = `lumen_csrf=${value}; path=/`;
}

function currentPlan() {
  const empty = Object.values(stored).every((items) => items.length === 0);
  return { sections: stored, updated_at: empty ? null : "2026-12-06T10:00:00Z" };
}

const fakeFetch = vi.fn<typeof fetch>((input, init) => {
  const url = input as string;
  if (url === "/api/auth/me") {
    meCalls += 1;
    if (failMe && meCalls > 1) {
      return Promise.reject(new TypeError("Failed to fetch"));
    }
    setCsrfCookie("fresh"); // as the API does when the cookie doesn't match the session
    return Promise.resolve(json(200, { user_id: "u", email: "joao@example.com" }));
  }
  if (url === "/api/safety-plan" && init?.method === "PUT") {
    const token = new Headers(init.headers).get("X-CSRF-Token");
    const { sections } = JSON.parse(init.body as string) as { sections: Sections };
    puts.push({ token, sections });
    const failure = failNextPut;
    failNextPut = null;
    if (failure !== null) {
      return failure();
    }
    if (token !== "fresh") {
      return Promise.resolve(
        json(403, { error: { code: "csrf_failed", message: "Reload the page and try again" } }),
      );
    }
    stored = Object.fromEntries(
      Object.entries(sections).map(([key, items]) => [key, items.map((item) => item.trim())]),
    );
    return Promise.resolve(json(200, currentPlan()));
  }
  if (url === "/api/safety-plan") {
    return Promise.resolve(json(200, currentPlan()));
  }
  return Promise.resolve(json(404, { error: { code: "not_found", message: "Not Found" } }));
});

function renderPage() {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/safety-plan"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function edit() {
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
}

function section(title: string): HTMLElement {
  return screen.getByRole("group", { name: title });
}

function itemBoxes(title: string): HTMLTextAreaElement[] {
  return within(section(title)).getAllByRole<HTMLTextAreaElement>("textbox");
}

beforeEach(() => {
  stored = { ...EMPTY };
  puts = [];
  failNextPut = null;
  meCalls = 0;
  failMe = false;
  setCsrfCookie("fresh");
  vi.stubGlobal("fetch", fakeFetch);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

describe("the safety plan page", () => {
  it("invites a new person to write a plan and shows the four services (AC-1)", async () => {
    renderPage();

    expect(await screen.findByText(/You haven't written a safety plan yet/)).toBeTruthy();
    expectCrisisServices();
  });

  it("shows items as text, with only phone numbers as links (AC-8)", async () => {
    stored = { ...EMPTY, people_to_ask: ["<b>Rita</b> 912 345 678", "Room 1412"] };
    renderPage();

    const people = await screen.findByRole("list", { name: "People I can ask for help" });
    expect(
      within(people)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["<b>Rita</b> 912 345 678", "Room 1412"]);
    const links = within(people).getAllByRole("link");
    expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["912 345 678", "tel:+351912345678"],
    ]);
    expect(people.querySelector("b")).toBeNull();
  });

  it("holds an item to 300 code points and a section to 20 items (AC-3)", async () => {
    const full = [LONGEST, ...Array.from({ length: 19 }, (_, n) => `item ${String(n)}`)];
    stored = { ...EMPTY, distractions: full };
    renderPage();
    await edit();

    const [first] = itemBoxes("People and places that help");
    expect(first?.value).toBe(LONGEST);
    expect(within(section("People and places that help")).getByText("300 / 300")).toBeTruthy();
    await userEvent.type(first as HTMLTextAreaElement, "y");
    expect(first?.value).toBe(LONGEST);
    expect(
      within(section("People and places that help")).getByRole<HTMLButtonElement>("button", {
        name: "Add item",
      }).disabled,
    ).toBe(true);
    // Some browsers' enhanced spellcheck sends typed text to an online service.
    const boxes = screen.getAllByRole("textbox");
    expect(boxes.map((box) => box.getAttribute("spellcheck"))).toEqual(boxes.map(() => "false"));

    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("button", { name: "Edit" });
    expect(puts.map((put) => put.sections)).toEqual([{ ...EMPTY, distractions: full }]);
  });

  it("drops blank items when saving and saves the rest (AC-3)", async () => {
    renderPage();
    await edit();
    const addItem = within(section("Warning signs")).getByRole("button", { name: "Add item" });
    for (let n = 0; n < 4; n += 1) {
      await userEvent.click(addItem);
    }
    const [first, spaces, nextLine] = itemBoxes("Warning signs");
    await userEvent.type(first as HTMLTextAreaElement, "Not sleeping");
    await userEvent.type(spaces as HTMLTextAreaElement, "   ");
    // U+0085 is whitespace to the API (Unicode White_Space) but not to JavaScript's trim().
    await userEvent.click(nextLine as HTMLTextAreaElement);
    await userEvent.paste("\u0085");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Not sleeping")).toBeTruthy();
    expect(puts.map((put) => put.sections)).toEqual([
      { ...EMPTY, warning_signs: ["Not sleeping"] },
    ]);
  });

  it.each([
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
    ["a 500", () => Promise.resolve(new Response("Internal Server Error", { status: 500 }))],
    [
      "a 422",
      () =>
        Promise.resolve(
          json(422, { error: { code: "invalid_request", message: "The request is invalid" } }),
        ),
    ],
  ])("keeps every item and says the plan wasn't saved after %s (AC-3)", async (_, failure) => {
    stored = { ...EMPTY, coping_strategies: ["Walk the dog"] };
    renderPage();
    await edit();
    await userEvent.type(itemBoxes("Things I can do on my own")[0] as HTMLTextAreaElement, "!");
    failNextPut = failure;
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect((await screen.findByRole("alert")).textContent).toBe(NOT_SAVED);
    expect(itemBoxes("Things I can do on my own").map((box) => box.value)).toEqual([
      "Walk the dog!",
    ]);
    expect(document.body.textContent).not.toMatch(/reload/i);
  });

  it("after a 403 with a stale CSRF cookie, refreshes the cookie so Save works (AC-3)", async () => {
    renderPage();
    await edit();
    await userEvent.click(
      within(section("Warning signs")).getByRole("button", { name: "Add item" }),
    );
    await userEvent.type(itemBoxes("Warning signs")[0] as HTMLTextAreaElement, "Not sleeping");
    setCsrfCookie("stale");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect((await screen.findByRole("alert")).textContent).toBe(NOT_SAVED);
    expect(document.body.textContent).not.toMatch(/reload/i);
    await waitFor(() => {
      expect(meCalls).toBe(2);
    });
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Not sleeping")).toBeTruthy();
    expect(puts.map((put) => put.token)).toEqual(["stale", "fresh"]);
    expect(stored).toEqual({ ...EMPTY, warning_signs: ["Not sleeping"] });
  });

  it("keeps Edit mode when refreshing the cookie after a 403 fails too (AC-3)", async () => {
    failMe = true;
    stored = { ...EMPTY, coping_strategies: ["Walk the dog"] };
    renderPage();
    await edit();
    await userEvent.type(itemBoxes("Things I can do on my own")[0] as HTMLTextAreaElement, "!");
    setCsrfCookie("stale");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect((await screen.findByRole("alert")).textContent).toBe(NOT_SAVED);
    await waitFor(() => {
      expect(meCalls).toBe(2);
    });
    // The layout's session check must not have been refetched and failed, replacing the page.
    expect(itemBoxes("Things I can do on my own").map((box) => box.value)).toEqual([
      "Walk the dog!",
    ]);
    expect(screen.queryByText(/couldn't be reached/)).toBeNull();
  });

  it("after a 401, keeps none of the unsaved edits (AC-3)", async () => {
    stored = { ...EMPTY, coping_strategies: ["Walk the dog"] };
    renderPage();
    await edit();
    await userEvent.type(
      itemBoxes("Things I can do on my own")[0] as HTMLTextAreaElement,
      " marker_unsaved_9z",
    );
    failNextPut = () =>
      Promise.resolve(
        json(401, { error: { code: "not_authenticated", message: "Log in to continue" } }),
      );
    // The client then loads /login as a new page (api/session.ts), which jsdom doesn't do.
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Walk the dog")).toBeTruthy();
    expect(screen.queryAllByRole("textbox")).toEqual([]);
    expect(document.body.textContent).not.toContain("marker_unsaved_9z");
    const kept = JSON.stringify([
      storedValues(sessionStorage),
      storedValues(localStorage),
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.state.data),
      queryClient
        .getMutationCache()
        .getAll()
        .map((mutation) => mutation.state.variables),
    ]);
    expect(kept).not.toContain("marker_unsaved_9z");
  });
});
