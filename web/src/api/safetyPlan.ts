import type { components } from "./schema";
import { client } from "./session";

export type SafetyPlan = components["schemas"]["SafetyPlanOut"];
export type Sections = components["schemas"]["Sections"];
export type SectionKey = keyof Sections;

export const fetchSafetyPlan = () => client.get("/safety-plan") as Promise<SafetyPlan>;
export const saveSafetyPlan = (sections: Sections) =>
  client.send("PUT", "/safety-plan", { sections }) as Promise<SafetyPlan>;
