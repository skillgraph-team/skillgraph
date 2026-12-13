/**
 * An institution's groups and invite codes (M15.5, from M15.2): the list, with how many
 * students linked (only from 10), and a form to create a new code. Codes are shown
 * left to right in every language (`dir="ltr"`), as they are typed.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { type Cohort, createCohort } from "../api/institutions";

interface Props {
  orgId: string;
  cohorts: Cohort[];
  onCreated(cohort: Cohort): void;
}

export function CohortCodes({ orgId, cohorts, onCreated }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [name, setName] = useState("");
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  async function create(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    try {
      onCreated(await createCohort(orgId, name.trim()));
      setName("");
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <section className="card stack no-print" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("institution_dashboard.cohorts_title")}</h2>
      <p>{t("institution_dashboard.cohorts_intro")}</p>
      <ul className="entries">
        {cohorts.map((c) => (
          <li key={c.id} className="entry">
            <strong dir="auto">{c.name}</strong>
            <code dir="ltr">{c.code}</code>
            <span>
              {t("institution_dashboard.linked", { count: c.linked ?? t("institution_dashboard.too_few") })}
              {c.closed && ` · ${t("institution_dashboard.closed")}`}
            </span>
          </li>
        ))}
      </ul>
      <form className="stack" onSubmit={(event) => void create(event)}>
        <div className="field">
          <label className="required" htmlFor={`${id}-name`}>{t("institution_dashboard.cohort_name")}</label>
          <input id={`${id}-name`} dir="auto" required maxLength={200} value={name}
            onChange={(event) => setName(event.target.value)} />
        </div>
        {failure && <p className="form-error" role="alert">{t(failure)}</p>}
        <div className="buttons">
          <button className="primary" type="submit">{t("institution_dashboard.create_cohort")}</button>
        </div>
      </form>
    </section>
  );
}
