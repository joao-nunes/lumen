// @vitest-environment jsdom
// Spec 012 AC-13: the Privacy page, against a fake API.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PrivacyScreen } from "./PrivacyScreen";

let settings: { local_only: boolean; server_local_only: boolean };
let puts: unknown[];
let pages: Record<string, { calls: unknown[]; next: string | null }>;

function json(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

function call(id: string, outcome: string, sentText: string | null) {
  return {
    id,
    started_at: "2026-12-05T10:00:00Z",
    feature: "rehydration_measurement",
    outcome,
    model: sentText === null ? null : "gpt-6-luna",
    sent_text: sentText,
  };
}

const fakeFetch = vi.fn<typeof fetch>((input, init) => {
  const url = new URL(input as string, "https://lumen.test"); // the client always passes a path
  if (url.pathname === "/api/settings/privacy") {
    if (init?.method === "PUT") {
      const body = JSON.parse(init.body as string) as { local_only: boolean };
      puts.push(body);
      settings = { ...settings, local_only: body.local_only };
    }
    return Promise.resolve(json(settings));
  }
  return Promise.resolve(json(pages[url.searchParams.get("cursor") ?? "first"]));
});

function renderScreen() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <PrivacyScreen />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function toggle(): Promise<HTMLInputElement> {
  return screen.findByRole<HTMLInputElement>("checkbox", {
    name: "Local-only mode: keep everything on this computer",
  });
}

beforeEach(() => {
  settings = { local_only: true, server_local_only: false };
  puts = [];
  pages = { first: { calls: [], next: null } };
  vi.stubGlobal("fetch", fakeFetch);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("the Privacy page", () => {
  it("asks before turning local-only off, and turns it back on at once", async () => {
    renderScreen();
    const box = await toggle();
    expect(box.checked).toBe(true);

    await userEvent.click(box);
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(puts).toEqual([]);
    expect(box.checked).toBe(true);

    await userEvent.click(box);
    // The provider's terms are shown before the person can allow anything (spec 012 §2.2).
    expect(screen.getByRole("group", { name: "Allow hosted calls?" }).textContent).toContain(
      "OpenAI may keep what is sent for up to 30 days to check for abuse, and its staff may " +
        "review it if it is flagged. OpenAI doesn't use it to train its models.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Allow hosted calls" }));
    expect(await screen.findByText("Saved")).toBeTruthy();
    expect(box.checked).toBe(false);

    await userEvent.click(box);
    expect(await screen.findByText("Saved")).toBeTruthy();
    expect(puts).toEqual([{ local_only: false }, { local_only: true }]);
    expect(box.checked).toBe(true);
  });

  it("says when the server keeps everyone local", async () => {
    settings = { local_only: false, server_local_only: true };
    renderScreen();
    expect(
      await screen.findByText(
        "This server keeps everyone in local-only mode, so nothing is sent whatever you choose here.",
      ),
    ).toBeTruthy();
  });

  it("lists what left the computer, newest first, and loads older pages", async () => {
    pages = {
      first: { calls: [call("a", "sent", "[PERSON_1] called.")], next: "older" },
      older: { calls: [call("b", "local_only", null)], next: null },
    };
    renderScreen();

    expect(await screen.findByText("[PERSON_1] called.")).toBeTruthy();
    expect(screen.getByText("Sent")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Show older" }));

    expect(await screen.findByText("Blocked: local-only mode")).toBeTruthy();
    expect(screen.getByText("Nothing was sent.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Show older" })).toBeNull();
  });
});
