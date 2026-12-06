// @vitest-environment jsdom
// Spec 013 AC-7: help from anywhere. The crisis services show on /help, and on the screens shown
// before or instead of a signed-in page, whatever the API does. `fetch` is the only fake.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { expectCrisisServices } from "../safety/expectCrisisServices";

const PLAN = {
  sections: {
    warning_signs: [],
    coping_strategies: [],
    distractions: [],
    people_to_ask: ["My sister Rita, marker_plan_3x"],
    professionals: [],
    safe_environment: [],
  },
  updated_at: "2026-12-06T10:00:00Z",
};

type Reply = () => Promise<Response>;

const ME: Reply = () => Promise.resolve(json(200, { user_id: "u", email: "joao@example.com" }));
const PENDING: Reply = () => new Promise<Response>(() => undefined);
const NETWORK_ERROR: Reply = () => Promise.reject(new TypeError("Failed to fetch"));

let replies: Record<string, Reply>;
const fakeFetch = vi.fn<typeof fetch>((input) => {
  const reply = replies[input as string] ?? PENDING; // other screens' data never arrives
  return reply();
});

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

function renderAt(path: string) {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function requested(): string[] {
  return fakeFetch.mock.calls.map(([input]) => input as string);
}

beforeEach(() => {
  fakeFetch.mockClear();
  replies = {
    "/api/auth/me": ME,
    "/api/safety-plan": () => Promise.resolve(json(200, PLAN)),
  };
  vi.stubGlobal("fetch", fakeFetch);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("the help page", () => {
  it("shows the four services, then the person's plan", async () => {
    renderAt("/help");

    const plan = await screen.findByText("My sister Rita, marker_plan_3x");
    expectCrisisServices();
    const services = screen.getByRole("list", { name: "Crisis services" });
    expect(services.compareDocumentPosition(plan) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("still shows the services when the plan can't be loaded", async () => {
    replies["/api/safety-plan"] = () =>
      Promise.resolve(new Response("Internal Server Error", { status: 500 }));
    renderAt("/help");

    expect(await screen.findByText("Your plan couldn't be loaded.")).toBeTruthy();
    expectCrisisServices();
  });

  it("shows the services above a loading line while the plan loads", async () => {
    replies["/api/safety-plan"] = PENDING;
    renderAt("/help");

    const loading = await screen.findByText("Loading your plan…");
    expectCrisisServices();
    const services = screen.getByRole("list", { name: "Crisis services" });
    expect(
      services.compareDocumentPosition(loading) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });
});

describe("before or instead of a signed-in page", () => {
  it("shows the services, and nothing of the plan, when Lumen can't be reached (Q14)", async () => {
    replies["/api/auth/me"] = NETWORK_ERROR;
    renderAt("/help");

    expect((await screen.findByRole("alert")).textContent).toContain("couldn't be reached");
    expectCrisisServices();
    expect(requested()).toEqual(["/api/auth/me"]);
    expect(document.body.textContent).not.toContain("marker_plan_3x");
  });

  it("shows the services while the session check is pending", async () => {
    replies["/api/auth/me"] = PENDING;
    renderAt("/help");

    expect(await screen.findByText("Loading…")).toBeTruthy();
    expectCrisisServices();
  });
});

describe("Need help now?", () => {
  it.each(["/", "/overview", "/context", "/privacy", "/safety-plan", "/help"])(
    "is on the signed-in page %s and opens /help",
    async (path) => {
      renderAt(path);

      const link = await screen.findByRole("link", { name: "Need help now?" });
      expect(link.getAttribute("href")).toBe("/help");
    },
  );

  it.each(["/login", "/register"])("is not on the signed-out page %s", async (path) => {
    renderAt(path);

    expect(await screen.findByRole("button", { name: /Log in|Create an account/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Need help now?" })).toBeNull();
  });
});
