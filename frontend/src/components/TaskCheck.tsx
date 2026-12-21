/**
 * The "check my repository" step of a practical task (M11.7): the repo field, the Check
 * button, and the status of the last check (waiting / checking / passed / failed, with the
 * reason, the files concerned and a link to GitHub's run).
 *
 * While GitHub hasn't finished (waiting or checking), it checks again by itself every
 * `polling.ms` (15 s, ./taskPolling.ts), so the student doesn't face a frozen page; "Check again" does it at
 * once. Each check is one request to our backend, which reads GitHub (never runs code).
 */
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Attempt, CheckResult } from "../api/assessments";
import en from "../locales/en.json";
import { polling } from "./taskPolling";
import { safeHttpUrl } from "../links/safeUrl";

type ReasonCode = keyof typeof en.practical_task.reason;

function reasonKey(code: string | null): `practical_task.reason.${ReasonCode}` | null {
  return code && Object.hasOwn(en.practical_task.reason, code)
    ? `practical_task.reason.${code as ReasonCode}`
    : null;
}

interface Props {
  attempt: Attempt;
  busy: boolean;
  onCheck(repo: string): void;
  formatDate(iso: string): string;
}

export function TaskCheck({ attempt, busy, onCheck, formatDate }: Props) {
  const { t } = useTranslation();
  const task = attempt.task;
  const [repo, setRepo] = useState(task?.repo ?? "");
  const last: CheckResult | null = task?.last_check ?? null;
  const working = last?.state === "waiting" || last?.state === "checking";

  useEffect(() => {
    if (!working || busy || !task?.repo) return;
    const timer = setTimeout(() => onCheck(task.repo ?? ""), polling.ms);
    return () => clearTimeout(timer);
  }, [working, busy, task?.repo, task?.checked_at, onCheck]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (repo.trim()) onCheck(repo.trim());
  }

  const reason = reasonKey(last?.reason ?? null);
  return (
    <section className="card stack" aria-labelledby="task-check">
      <h2 id="task-check">{t("practical_task.check")}</h2>
      <form className="stack" onSubmit={submit}>
        <div className="field">
          <label htmlFor="task-repo">{t("practical_task.repo_label")}</label>
          <input
            id="task-repo"
            dir="ltr"
            value={repo}
            onChange={(event) => setRepo(event.target.value)}
            placeholder={t("practical_task.repo_hint")}
            aria-describedby="task-repo-hint"
          />
          <p id="task-repo-hint" className="hint">
            {t("practical_task.repo_hint")}
          </p>
        </div>
        <div className="buttons">
          <button className="primary" type="submit" disabled={busy || !repo.trim()}>
            {last ? t("practical_task.check_again") : t("practical_task.check")}
          </button>
          {busy && (
            <span className="loading" role="status">
              {t("practical_task.checking_now")}
            </span>
          )}
        </div>
      </form>
      {last && (
        <div
          className={`alert ${last.state === "failed" ? "alert-error" : last.state === "passed" ? "alert-success" : "alert-info"}`}
          role="status"
        >
          <p>
            <strong>{t(`practical_task.status.${last.state}`)}</strong>
          </p>
          {reason && <p>{t(reason)}</p>}
          {last.files.length > 0 && (
            <p>
              {t("practical_task.files")}{" "}
              <span dir="ltr">{last.files.join(", ")}</span>
            </p>
          )}
          {working && <p className="hint">{t("practical_task.auto")}</p>}
          {last.run_url && (
            <p>
              <a href={safeHttpUrl(last.run_url)} target="_blank" rel="noreferrer">
                {t("practical_task.see_run")}
              </a>
            </p>
          )}
          {task?.checked_at && (
            <p className="hint">
              {t("practical_task.last_checked", { date: formatDate(task.checked_at) })}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
