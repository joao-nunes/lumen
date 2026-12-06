import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "../api/client";
import { fetchSafetyPlan, type SafetyPlan, saveSafetyPlan, type Sections } from "../api/safetyPlan";
import { fetchMe } from "../api/session";
import { CrisisServices } from "../safety/CrisisServices";
import { PlanView } from "../safety/PlanView";
import {
  codePoints,
  isBlank,
  limitItem,
  MAX_ITEM_LENGTH,
  MAX_ITEMS,
  SECTIONS,
} from "../safety/sections";
import styles from "./SafetyPlanScreen.module.css";

/** Spec 013 §2.5: the person's plan, an Edit mode, and the crisis services. */
export function SafetyPlanScreen() {
  const plan = useQuery({ queryKey: ["safety-plan"], queryFn: fetchSafetyPlan });
  const [editing, setEditing] = useState(false);

  return (
    <section>
      <h1>Safety plan</h1>
      <p>
        Your own plan for hard moments, in your words. It stays on this computer, only you can see
        it, and no model ever reads it.
      </p>
      {plan.isPending && <p>Loading your plan…</p>}
      {plan.isError && <p role="alert">Your plan couldn't be loaded.</p>}
      {plan.isSuccess &&
        (editing ? (
          <PlanEditor
            saved={plan.data}
            onDone={() => {
              setEditing(false);
            }}
          />
        ) : (
          <>
            <PlanView plan={plan.data} />
            <p className={styles.actions}>
              <button
                type="button"
                onClick={() => {
                  setEditing(true);
                }}
              >
                Edit
              </button>
              <button
                type="button"
                onClick={() => {
                  window.print();
                }}
              >
                Print
              </button>
            </p>
          </>
        ))}
      <CrisisServices />
    </section>
  );
}

interface Item {
  id: number;
  text: string;
}

type Draft = Record<keyof Sections, Item[]>;

// Keys for React only; unique across editors is more than enough.
let lastItemId = 0;
const toItem = (text: string): Item => ({ id: (lastItemId += 1), text });

function PlanEditor({ saved, onDone }: { saved: SafetyPlan; onDone: () => void }) {
  const [draft, setDraft] = useState<Draft>(() => {
    const entries = SECTIONS.map(({ key }) => [key, saved.sections[key].map(toItem)]);
    return Object.fromEntries(entries) as Draft;
  });
  const queryClient = useQueryClient();
  const save = useMutation({
    // The draft isn't passed as the mutation's variables, so the cache never holds a copy of it.
    mutationFn: () => saveSafetyPlan(withoutBlanks(draft)),
    onSuccess: (stored) => {
      queryClient.setQueryData(["safety-plan"], stored);
      onDone();
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 401) {
        // The session ended: the client loads the sign-in page; nothing typed outlives it (Q6).
        onDone();
        return;
      }
      if (error instanceof ApiError && error.status === 403) {
        // Reissues the CSRF cookie, so trying again works without a reload. Called directly,
        // not through the layout's ["me"] query: if it fails, the page and its edits must stay.
        fetchMe().catch(() => undefined);
      }
    },
  });

  function update(key: keyof Sections, change: (items: Item[]) => Item[]) {
    setDraft((current) => ({ ...current, [key]: change(current[key]) }));
  }

  return (
    <form
      className={styles.editor}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      {SECTIONS.map(({ key, title, help }) => (
        <fieldset key={key} className={styles.section}>
          <legend>{title}</legend>
          <p className={styles.note}>{help}</p>
          {draft[key].map((item, index) => (
            <div key={item.id} className={styles.item}>
              <textarea
                aria-label={`${title}, item ${String(index + 1)}`}
                rows={2}
                autoComplete="off"
                spellCheck={false}
                value={item.text}
                onChange={(event) => {
                  const text = limitItem(event.target.value);
                  update(key, (items) => items.map((i) => (i.id === item.id ? { ...i, text } : i)));
                }}
              />
              <span className={styles.note}>
                {codePoints(item.text)} / {MAX_ITEM_LENGTH}
              </span>
              <button
                type="button"
                className={styles.quiet}
                aria-label={`Remove ${title}, item ${String(index + 1)}`}
                onClick={() => {
                  update(key, (items) => items.filter((i) => i.id !== item.id));
                }}
              >
                Remove
              </button>
            </div>
          ))}
          <button
            type="button"
            className={styles.quiet}
            disabled={draft[key].length >= MAX_ITEMS}
            onClick={() => {
              update(key, (items) => [...items, toItem("")]);
            }}
          >
            Add item
          </button>
        </fieldset>
      ))}
      <div className={styles.actions}>
        <button type="submit" disabled={save.isPending}>
          Save
        </button>
        <button type="button" onClick={onDone} disabled={save.isPending}>
          Cancel
        </button>
        {save.isError && (
          <span role="alert">The plan wasn't saved. Your changes are still here; try again.</span>
        )}
      </div>
    </form>
  );
}

/** What the API accepts: every section, with items left blank dropped (spec 013 §2.5). */
function withoutBlanks(draft: Draft): Sections {
  const entries = SECTIONS.map(({ key }) => [
    key,
    draft[key].map((item) => item.text).filter((text) => !isBlank(text)),
  ]);
  return Object.fromEntries(entries) as Sections;
}
