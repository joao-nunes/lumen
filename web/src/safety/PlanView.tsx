import { Link } from "react-router";
import type { SafetyPlan } from "../api/safetyPlan";
import { phoneLinks } from "./phoneNumbers";
import { SECTIONS } from "./sections";
import styles from "./safety.module.css";

/** The plan as the person reads it in a crisis. Items are text; only phone numbers are links. */
export function PlanView({ plan, editLink = false }: { plan: SafetyPlan; editLink?: boolean }) {
  const filled = SECTIONS.filter(({ key }) => plan.sections[key].length > 0);
  if (filled.length === 0) {
    return (
      <div className={styles.invitation}>
        <p>
          You haven't written a safety plan yet. It lists, in your own words, what helps you through
          a hard moment: warning signs, things that help, and people to call. It works best written
          at a calm time, ideally with your therapist.
        </p>
        {editLink && (
          <p>
            <Link to="/safety-plan">Write your safety plan</Link>
          </p>
        )}
      </div>
    );
  }
  return (
    <div className={styles.plan}>
      {filled.map(({ key, title }) => (
        <section key={key}>
          <h3>{title}</h3>
          <ul aria-label={title}>
            {plan.sections[key].map((item, index) => (
              <li key={index}>
                {phoneLinks(item).map((part, partIndex) =>
                  typeof part === "string" ? (
                    part
                  ) : (
                    <a key={partIndex} href={part.tel}>
                      {part.text}
                    </a>
                  ),
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
