/**
 * The first run after sign-up (/welcome; M16.7): three steps with a progress bar, each
 * skippable, to reach a first profile using only what's on screen.
 * 1. Upload a CV (components/CvUpload.tsx): moves on by itself once uploaded.
 * 2. Connect GitHub (components/GitHubConnect.tsx), optional.
 * 3. Build the profile with the rules (POST /skills/build), then open /skills.
 * The step is in the address (`?step=2`), so a reload keeps the place; "Skip the setup"
 * goes to the dashboard. Every step is also on its own page later (Sources, Skills).
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useSearchParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { buildSkills } from "../api/skills";
import { useAuth } from "../auth/context";
import { CvUpload } from "../components/CvUpload";
import { GitHubConnect } from "../components/GitHubConnect";

const STEPS = ["cv", "github", "build"] as const;

export function WelcomePage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const index = Math.min(Math.max(Number(params.get("step")) || 1, 1), STEPS.length) - 1;
  const step = STEPS[index] ?? "cv";
  const [building, setBuilding] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const email = auth.state.status === "logged-in" ? auth.state.user.email : "";

  function next() {
    setFailure(null);
    setParams({ step: String(index + 2) });
  }

  async function build() {
    setBuilding(true);
    setFailure(null);
    try {
      await buildSkills();
      void navigate("/skills");
    } catch (error) {
      setFailure(errorKey(error));
      setBuilding(false);
    }
  }

  return (
    <main className="profile-page">
      <h1>{t("welcome.title")}</h1>
      <p className="hint">
        {t("welcome.signed_in")} <strong dir="ltr">{email}</strong>
      </p>
      <nav aria-label={t("welcome.steps")}>
        <p id="welcome-progress">{t("welcome.progress", { step: index + 1, total: STEPS.length })}</p>
        <progress max={STEPS.length} value={index + 1} aria-labelledby="welcome-progress" />
        <ol className="welcome-steps">
          {STEPS.map((s, n) => (
            <li key={s} aria-current={n === index ? "step" : undefined}>
              {t(`welcome.${s}_title`)}
            </li>
          ))}
        </ol>
      </nav>
      <section className="card stack" aria-labelledby="welcome-step">
        <h2 id="welcome-step">{t(`welcome.${step}_title`)}</h2>
        <p>{t(`welcome.${step}_intro`)}</p>
        {step === "cv" && <CvUpload onUploaded={next} />}
        {step === "github" && <GitHubConnect onChanged={() => undefined} />}
        {step === "build" && (
          <div className="buttons">
            <button className="primary" type="button" disabled={building} onClick={() => void build()}>
              {t("welcome.build")}
            </button>
            {building && <span className="loading" role="status">{t("welcome.building")}</span>}
          </div>
        )}
        {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
        {step !== "build" && (
          <div className="buttons">
            <button type="button" onClick={next}>
              {t(step === "github" ? "welcome.next" : "welcome.skip")}
            </button>
          </div>
        )}
      </section>
      <p>
        <Link to="/">{t("welcome.skip_all")}</Link>
      </p>
    </main>
  );
}
