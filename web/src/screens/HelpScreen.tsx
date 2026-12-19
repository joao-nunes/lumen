import { useQuery } from "@tanstack/react-query";
import { fetchSafetyPlan } from "../api/safetyPlan";
import { CrisisServices } from "../safety/CrisisServices";
import { PlanView } from "../safety/PlanView";

/** Spec 013 §2.5: "Need help now?" The services first, so they show whatever the API does. */
export function HelpScreen() {
  const plan = useQuery({ queryKey: ["safety-plan"], queryFn: fetchSafetyPlan });

  return (
    <section>
      <h1>Need help now?</h1>
      <p>If you are in immediate danger, call 112.</p>
      <CrisisServices />
      <h2>Your safety plan</h2>
      {plan.isPending && <p>Loading your plan…</p>}
      {plan.isError && <p role="alert">Your plan couldn't be loaded.</p>}
      {plan.isSuccess && <PlanView plan={plan.data} editLink />}
    </section>
  );
}
