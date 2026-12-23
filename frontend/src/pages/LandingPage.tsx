/**
 * The public landing page (/, for visitors who aren't logged in; M16.7): what SkillGraph
 * does in one sentence, the problem, how evidence works (claimed / described on
 * your CV / demonstrated / assessed, with the badge colours), the privacy promise, and sign-up / log-in. Logged-in
 * users get their dashboard on the same path (`LoggedInOr` in auth/guards.tsx).
 */
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

const LEVELS = ["claimed", "described_on_cv", "demonstrated", "assessed"] as const;

export function LandingPage() {
  const { t } = useTranslation();
  return (
    <main className="landing-page">
      <section className="landing-hero">
        <h1>{t("landing.title")}</h1>
        <p className="landing-lead">{t("landing.lead")}</p>
        <div className="buttons">
          <Link className="button primary" to="/signup">{t("landing.start")}</Link>
          <Link className="button" to="/login">{t("landing.log_in")}</Link>
        </div>
      </section>
      <section className="card" aria-labelledby="landing-problem">
        <h2 id="landing-problem">{t("landing.problem_title")}</h2>
        <p>{t("landing.problem")}</p>
      </section>
      <section className="card" aria-labelledby="landing-evidence">
        <h2 id="landing-evidence">{t("landing.evidence_title")}</h2>
        <ul className="landing-levels">
          {LEVELS.map((level) => (
            <li key={level}>
              <span className={`badge badge-${level}`}>{t(`skills.group.${level}`)}</span>{" "}
              {t(`landing.${level}`)}
            </li>
          ))}
        </ul>
        <p>{t("landing.evidence_note")}</p>
      </section>
      <section className="card" aria-labelledby="landing-privacy">
        <h2 id="landing-privacy">{t("landing.privacy_title")}</h2>
        <p>{t("landing.privacy")}</p>
      </section>
      <p className="buttons">
        <Link className="button primary" to="/signup">{t("landing.start")}</Link>
      </p>
    </main>
  );
}
