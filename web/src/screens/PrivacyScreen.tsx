import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { errorMessage } from "../api/client";
import {
  fetchHostedCalls,
  fetchPrivacy,
  type HostedCall,
  type PrivacySettings,
  savePrivacy,
} from "../api/privacy";
import { formatInstant } from "../lib/dates";
import styles from "./PrivacyScreen.module.css";

const FEATURES: Record<HostedCall["feature"], string> = {
  rehydration_measurement: "Re-hydration measurement",
};

const OUTCOMES: Record<HostedCall["outcome"], string> = {
  sending: "Sending, or interrupted",
  sent: "Sent",
  local_only: "Blocked: local-only mode",
  not_configured: "Blocked: no hosted model is set up",
  redaction_unavailable: "Blocked: names couldn't be replaced",
  // Never in the list: it's the outcome of an attempt whose record couldn't be saved.
  storage_failed: "Blocked: the record couldn't be saved",
  provider_failed: "Sent, but the hosted model failed",
  bad_reply: "Sent, but the reply was unusable",
};

/** Spec 012: local-only mode, and the record of everything that left this computer. */
export function PrivacyScreen() {
  const settings = useQuery({ queryKey: ["privacy"], queryFn: fetchPrivacy });

  return (
    <section>
      <h1>Privacy</h1>
      <p>
        Some features may ask a hosted AI model for help. No feature does yet. Before anything
        leaves this computer, Lumen replaces names, places, organizations, contact details and ID
        numbers with placeholders such as [PERSON_1], and records exactly what was sent, below.
      </p>
      <p className={styles.note}>
        Your original words, your personal context, and who each placeholder stands for never leave
        this computer. Replacing names is best-effort: the local model can miss one, and what you
        describe, such as how you feel, is still sent.
      </p>
      {settings.isPending && <p>Loading…</p>}
      {settings.isError && <p role="alert">{errorMessage(settings.error)}</p>}
      {settings.isSuccess && <LocalOnlySwitch saved={settings.data} />}
      <h2>What has left this computer</h2>
      <CallList />
    </section>
  );
}

function LocalOnlySwitch({ saved }: { saved: PrivacySettings }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const save = useMutation({
    mutationFn: savePrivacy,
    onSuccess: (stored) => {
      queryClient.setQueryData(["privacy"], stored);
      setConfirming(false);
    },
  });

  return (
    <>
      <label className={styles.switch}>
        <input
          type="checkbox"
          checked={saved.local_only && !confirming}
          disabled={save.isPending}
          onChange={(event) => {
            save.reset();
            if (event.target.checked) {
              setConfirming(false);
              if (!saved.local_only) save.mutate(true);
            } else {
              setConfirming(true); // turning it off is a choice made after reading what leaves
            }
          }}
        />
        Local-only mode: keep everything on this computer
      </label>
      {saved.server_local_only && (
        <p role="note">
          This server keeps everyone in local-only mode, so nothing is sent whatever you choose
          here.
        </p>
      )}
      {confirming && (
        <div className={styles.confirm} role="group" aria-label="Allow hosted calls?">
          <p>
            With local-only mode off, features may send text with names replaced to a hosted AI
            model, OpenAI&apos;s. Each time, what was sent is recorded below.
          </p>
          <p>
            OpenAI may keep what is sent for up to 30 days to check for abuse, and its staff may
            review it if it is flagged. OpenAI doesn&apos;t use it to train its models.
          </p>
          <div className={styles.actions}>
            <button
              type="button"
              className="primary"
              disabled={save.isPending}
              onClick={() => {
                save.mutate(false);
              }}
            >
              Allow hosted calls
            </button>
            <button
              type="button"
              onClick={() => {
                setConfirming(false);
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
      {save.isSuccess && <span role="status">Saved</span>}
      {save.isError && <span role="alert">{errorMessage(save.error)}</span>}
    </>
  );
}

function CallList() {
  const calls = useInfiniteQuery({
    queryKey: ["hosted-calls"],
    queryFn: ({ pageParam }) => fetchHostedCalls(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next,
  });

  if (calls.isPending) return <p>Loading…</p>;
  if (calls.isError) return <p role="alert">{errorMessage(calls.error)}</p>;
  const all = calls.data.pages.flatMap((page) => page.calls);
  if (all.length === 0) return <p className={styles.note}>Nothing has been sent or attempted.</p>;

  return (
    <>
      <ul className={styles.calls}>
        {all.map((call) => {
          const when = formatInstant(call.started_at);
          return (
            <li key={call.id}>
              <span className={styles.note}>
                {when.day}, {when.time} · {FEATURES[call.feature]}
              </span>{" "}
              <strong>{OUTCOMES[call.outcome]}</strong>
              {call.sent_text === null ? (
                <p className={styles.note}>Nothing was sent.</p>
              ) : (
                <p className={styles.sent}>{call.sent_text}</p>
              )}
            </li>
          );
        })}
      </ul>
      {calls.hasNextPage && (
        <button
          type="button"
          disabled={calls.isFetchingNextPage}
          onClick={() => void calls.fetchNextPage()}
        >
          Show older
        </button>
      )}
    </>
  );
}
