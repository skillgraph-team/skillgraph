/**
 * The style guide (M10.7, D-039): every shared component of the design system, in the
 * current language, so its look can be checked in en, fr and ar (right-to-left) at once.
 * Only in development (`npm run dev`, then /style-guide): App.tsx leaves the route out of
 * the built app. The classes it shows are documented in src/styles/components.css; the
 * colour names are the tokens in src/styles/tokens.css (code names, not interface text).
 */
import { useTranslation } from "react-i18next";

const COLOURS = [
  "color-primary",
  "color-text",
  "color-text-muted",
  "color-bg",
  "color-surface",
  "color-border",
  "color-danger",
  "color-success",
  "color-info",
  "color-nav-bg",
] as const;

const STATUSES = ["assessed", "demonstrated", "claimed", "unverified"] as const;
const CATEGORIES = ["strong", "partial", "weak"] as const;

export function StyleGuidePage() {
  const { t } = useTranslation();

  return (
    <main className="style-guide">
      <h1>{t("style_guide.title")}</h1>
      <p className="hint">{t("style_guide.intro")}</p>

      <section>
        <h2>{t("style_guide.colours")}</h2>
        <ul className="swatches">
          {COLOURS.map((name) => (
            <li key={name}>
              <span className="swatch" style={{ background: `var(--${name})` }} />
              <code>{name}</code>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>{t("style_guide.typography")}</h2>
        <h3>{t("style_guide.sample_heading")}</h3>
        <p>{t("style_guide.sample_text")}</p>
        <p className="hint">{t("style_guide.example_help")}</p>
        <a href="#content">{t("nav.skills")}</a>
      </section>

      <section>
        <h2>{t("style_guide.buttons")}</h2>
        <div className="buttons">
          <button type="button" className="primary">
            {t("profile.save")}
          </button>
          <button type="button">{t("profile.cancel")}</button>
          <button type="button" className="danger">
            {t("profile.delete")}
          </button>
          <button type="button" className="primary" disabled>
            {t("skills.save_note")}
          </button>
        </div>
      </section>

      <section>
        <h2>{t("style_guide.forms")}</h2>
        <div className="field">
          <label htmlFor="sg-school" className="required">
            {t("style_guide.example_field")}
          </label>
          <input
            id="sg-school"
            aria-invalid="true"
            aria-describedby="sg-school-help sg-school-error"
            required
          />
          <p className="hint" id="sg-school-help">
            {t("style_guide.example_help")}
          </p>
          <p className="form-error" id="sg-school-error">
            {t("style_guide.example_error")}
          </p>
        </div>
      </section>

      <section>
        <h2>{t("style_guide.cards")}</h2>
        <div className="card">
          <h3>{t("dashboard.skills.title")}</h3>
          <p>{t("style_guide.card_text")}</p>
        </div>
      </section>

      <section>
        <h2>{t("style_guide.badges")}</h2>
        <p className="buttons">
          {STATUSES.map((status) => (
            <span key={status} className={`badge badge-${status}`}>
              {t(`skills.status.${status}`)}
            </span>
          ))}
        </p>
        <p className="buttons">
          {CATEGORIES.map((category) => (
            <span key={category} className={`match-${category}`}>
              {t(`matches.category.${category}`)}
            </span>
          ))}
        </p>
      </section>

      <section data-testid="alerts" className="stack">
        <h2>{t("style_guide.alerts")}</h2>
        <p className="alert alert-success" role="status">
          {t("profile.saved")}
        </p>
        <p className="alert alert-info" role="status">
          {t("style_guide.example_info")}
        </p>
        <p className="alert alert-error" role="alert">
          {t("style_guide.example_error_alert")}
        </p>
      </section>

      <section className="stack">
        <h2>{t("style_guide.states")}</h2>
        <p className="empty-state">{t("skills.empty")}</p>
        <p className="loading">{t("dashboard.loading")}</p>
      </section>

      <section>
        <h2>{t("style_guide.tables")}</h2>
        <table>
          <thead>
            <tr>
              <th>{t("style_guide.table_step")}</th>
              <th>{t("runs.timeline.status")}</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>1</td>
              <td>{t("runs.message_status.succeeded")}</td>
            </tr>
            <tr>
              <td>2</td>
              <td>{t("runs.message_status.retrying")}</td>
            </tr>
          </tbody>
        </table>
        <h3>{t("style_guide.progress")}</h3>
        <progress value={60} max={100} aria-label={t("style_guide.progress")} />
      </section>
    </main>
  );
}
