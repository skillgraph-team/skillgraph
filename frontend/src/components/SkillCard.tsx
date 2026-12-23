/**
 * One skill on the skills screen: its name, confidence and "disputed" flag; opened, the
 * reason for its status, every piece of evidence (quote, type, judgement, reason), and
 * the user's corrections: say it's wrong, hide it, or keep a note. A link opens the
 * skill's self-test (M11.5); the self-test page says when the skill has none yet.
 *
 * When an agent judged a piece (System C, M6.5), its explanation is shown under it (the
 * pieces the rules decide, M18.8, have only their reason), in its
 * own direction (`dir="auto"`) and marked with the run's language (`lang`, #142): it's
 * written in the language of the run.
 *
 * A confirmation by an organization (M11.12) reads "Assessed · confirmed by <organization> ·
 * <month year>" instead of a quote.
 *
 * Code from a repository (M18.5) links to its lines on GitHub (components/CodeEvidence.tsx).
 *
 * Quotes are shown exactly as stored, with `lang` set to their language and `dir="auto"`,
 * so a French quote stays French (and left to right) inside the Arabic interface.
 */
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { correctSkill, type Evidence, type Skill, type SkillCorrection } from "../api/skills";
import { formatDate } from "../i18n/format";
import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "../i18n/languages";
import { useSkillNames } from "../i18n/skillNames";
import en from "../locales/en.json";
import { CodeEvidence } from "./CodeEvidence";

type ReasonCode = keyof typeof en.evidence.reason;

function reasonKey(code: string): `evidence.reason.${ReasonCode}` {
  const known = Object.hasOwn(en.evidence.reason, code)
    ? (code as ReasonCode)
    : "no_evidence";
  return `evidence.reason.${known}`;
}

/** A person from a verified organization confirmed the skill (M11.12, D-040). */
function isConfirmation(item: Evidence): boolean {
  return item.type === "assessment" && item.location.confirmed === true;
}

interface Props {
  skill: Skill;
  onChanged(skill: Skill): void;
}

export function SkillCard({ skill, onChanged }: Props) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState(skill.note ?? "");
  const [noteSaved, setNoteSaved] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const detailsId = useId();
  const language =
    LANGUAGE_CODES.find((code) => code === i18n.resolvedLanguage) ??
    DEFAULT_LANGUAGE;
  const name = useSkillNames().name(skill);

  async function change(correction: SkillCorrection) {
    setFailure(null);
    try {
      onChanged(await correctSkill(skill.id, correction));
      return true;
    } catch (error) {
      setFailure(errorKey(error));
      return false;
    }
  }

  async function saveNote() {
    setNoteSaved(false);
    if (await change({ note })) setNoteSaved(true);
  }

  return (
    <li className="entry skill">
      <button
        type="button"
        className="skill-toggle"
        aria-expanded={open}
        aria-controls={detailsId}
        onClick={() => setOpen(!open)}
      >
        <strong>{name}</strong>
        <span className="dates">
          {t("skills.confidence_label", {
            level: t(`skills.confidence.${skill.confidence}`),
          })}
        </span>
        {skill.disputed && (
          <span className="skill-flag">{t("skills.disputed")}</span>
        )}
      </button>
      {open && (
        <section id={detailsId} aria-label={name} className="skill-details">
          <h3>{t("skills.why")}</h3>
          <p className="skill-reason">{t(reasonKey(skill.reason.code))}</p>

          <h3>{t("skills.evidence")}</h3>
          <ul className="evidence-list">
            {skill.evidence.map((item) => (
              <li
                key={item.id}
                className={item.judgement === "supports" ? "supports" : "weak"}
              >
                {isConfirmation(item) ? (
                  <strong>
                    {t("evidence.confirmed", {
                      organization: String(item.location.organization ?? item.quote),
                      date: formatDate(
                        new Date(String(item.location.confirmed_at)),
                        language,
                        { month: "long", year: "numeric" },
                      ),
                    })}
                  </strong>
                ) : item.type === "repo_code" ? (
                  <CodeEvidence item={item} />
                ) : (
                  <q
                    lang={item.language === "other" ? undefined : item.language}
                    dir="auto"
                  >
                    {item.quote}
                  </q>
                )}
                <div className="dates">
                  {t(evidenceTypeKey(item))} ·{" "}
                  {t(`evidence.judgement.${item.judgement}`)}
                </div>
                <div>{t(reasonKey(item.reason_code))}</div>
                {item.explanation && (
                  <div className="agent-explanation">
                    <span>{t("skills.agent_says")}</span>{" "}
                    <span dir="auto" lang={skill.agent_language ?? undefined}>
                      {item.explanation}
                    </span>
                  </div>
                )}
              </li>
            ))}
          </ul>

          <p>
            <Link
              to={`/skills/${encodeURIComponent(skill.skill_id)}/self-test`}
              state={{ name }}
            >
              {t("self_test.take")}
            </Link>
          </p>
          <div className="buttons">
            <button
              type="button"
              onClick={() => void change({ disputed: !skill.disputed })}
            >
              {skill.disputed ? t("skills.undispute") : t("skills.dispute")}
            </button>
            <button
              type="button"
              onClick={() => void change({ hidden: !skill.hidden })}
            >
              {skill.hidden ? t("skills.unhide") : t("skills.hide")}
            </button>
          </div>
          <div className="field">
            <label htmlFor={`${detailsId}-note`}>{t("skills.note")}</label>
            <textarea
              id={`${detailsId}-note`}
              dir="auto"
              maxLength={500}
              value={note}
              onChange={(event) => {
                setNote(event.target.value);
                setNoteSaved(false);
              }}
            />
          </div>
          <div className="buttons">
            <button className="primary" type="button" onClick={() => void saveNote()}>
              {t("skills.save_note")}
            </button>
            {noteSaved && <span className="alert alert-success" role="status">{t("skills.note_saved")}</span>}
          </div>
          {failure && (
            <p className="form-error" role="alert">
              {t(failure)}
            </p>
          )}
        </section>
      )}
    </li>
  );
}

/** The label of a piece of evidence's type. Typed experience (M4.11) has the CV
 * experience type, but its location says it was typed in the app: "Your experience". */
function evidenceTypeKey(item: Evidence) {
  if (item.type === "cv_experience" && item.location["typed"] === true) {
    return "evidence.type.typed_experience" as const;
  }
  return `evidence.type.${item.type}` as const;
}
