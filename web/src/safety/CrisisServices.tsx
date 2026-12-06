import { Fragment, useId } from "react";
import { formatFullDay } from "../lib/dates";
import { CHECKED_ON, CRISIS_RESOURCES } from "./crisisResources";
import styles from "./safety.module.css";

/** Spec 013 §2.2: the fixed list of crisis services. Public numbers, nothing of the person's. */
export function CrisisServices() {
  const heading = useId();
  return (
    <section aria-labelledby={heading} className={styles.resources}>
      <h2 id={heading}>Crisis services in Portugal</h2>
      <ul aria-label="Crisis services" className={styles.services}>
        {CRISIS_RESOURCES.map((service) => (
          <li key={service.name} className={styles.service}>
            <h3>{service.name}</h3>
            <p>{service.description}</p>
            <p className={styles.numbers}>
              {service.numbers.map((number, index) => (
                <Fragment key={number.tel}>
                  {index > 0 && ", "}
                  <a href={number.tel}>{number.text}</a>
                </Fragment>
              ))}
              {service.step !== undefined && `, ${service.step}`}
            </p>
            <p className={styles.hours}>{service.hours}</p>
          </li>
        ))}
      </ul>
      <p className={styles.note}>Numbers and hours checked on {formatFullDay(CHECKED_ON)}.</p>
    </section>
  );
}
