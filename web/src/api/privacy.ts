import type { components } from "./schema";
import { client } from "./session";

export type PrivacySettings = components["schemas"]["PrivacyOut"];
export type HostedCall = components["schemas"]["HostedCallOut"];
export type HostedCallsPage = components["schemas"]["HostedCallsPage"];

export const fetchPrivacy = () => client.get("/settings/privacy") as Promise<PrivacySettings>;
export const savePrivacy = (localOnly: boolean) =>
  client.send("PUT", "/settings/privacy", { local_only: localOnly }) as Promise<PrivacySettings>;
export const fetchHostedCalls = (cursor: string | null) =>
  client.get(
    cursor === null ? "/hosted-calls" : `/hosted-calls?cursor=${encodeURIComponent(cursor)}`,
  ) as Promise<HostedCallsPage>;
