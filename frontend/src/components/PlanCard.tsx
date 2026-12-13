/**
 * One account's plan (M16.3): free or premium (with its end date), each limit with how
 * much is used and when it resets, and a field to redeem an activation code. Used on the
 * Plan page for the student and for each organization they administer.
 */
import { type FormEvent, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import type { PlanUsage } from "../api/plans";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";
import { TableScroll } from "./TableScroll";

interface Props {
  title: string;
  load: () => Promise<PlanUsage>;
  redeem: (code: string) => Promise<PlanUsage>;
}

export function PlanCard({ title, load, redeem }: Props) {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const [usage, setUsage] = useState<PlanUsage | null>(null);
  const [code, setCode] = useState("");
  const [done, setDone] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    load()
      .then(setUsage)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [load]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setDone(false);
    setFailure(null);
    try {
      setUsage(await redeem(code.trim()));
      setCode("");
      setDone(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  const date = (iso: string) => formatDate(new Date(iso), language);

  return (
    <section className="card stack" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}><bdi>{title}</bdi></h2>
      {usage && (
        <p>
          <span className="badge">{t(`plan.name.${usage.plan}`)}</span>{" "}
          {usage.plan_expires_at && t("plan.until", { date: date(usage.plan_expires_at) })}
        </p>
      )}
      {usage && usage.limits.length === 0 && <p>{t("plan.no_limits")}</p>}
      {usage && usage.limits.length > 0 && (
        <TableScroll label={title}>
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">{t("plan.limit_column")}</th>
                <th scope="col">{t("plan.used_column")}</th>
                <th scope="col">{t("plan.resets_column")}</th>
              </tr>
            </thead>
            <tbody>
              {usage.limits.map((l) => (
                <tr key={l.limit}>
                  <th scope="row">{t(`plan.limit.${l.limit}`)}</th>
                  <td>
                    {t("plan.used", { used: l.used, max: l.max })}
                    {l.used >= l.max && <> · <strong>{t("plan.reached")}</strong></>}
                  </td>
                  <td>{l.resets_at ? date(l.resets_at) : t("plan.never_resets")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
      <form className="stack" onSubmit={(e) => void submit(e)}>
        <label htmlFor={`${id}-code`}>{t("plan.code_label")}</label>
        <input id={`${id}-code`} value={code} onChange={(e) => setCode(e.target.value)}
          autoComplete="off" spellCheck={false} dir="ltr" required aria-describedby={`${id}-hint`} />
        <p className="hint" id={`${id}-hint`}>{t("plan.code_hint")}</p>
        <div className="buttons">
          <button type="submit">{t("plan.redeem")}</button>
        </div>
      </form>
      {done && <p role="status">{t("plan.redeemed")}</p>}
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
    </section>
  );
}
