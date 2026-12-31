/**
 * One match (/matches/:opportunityId, logged-in users only): a posting compared with the
 * user's profile (docs/design/match-explanations.md).
 *
 * - The category word and which system made the match, with a link to the AI agents'
 *   run when they made it; a label when only the student describes the matched skills
 *   (`self_described_only`).
 * - The explanation: the agents' sentences (headline, explanation, next step), written
 *   in the language of their run; or, for the fixed rules, their explanation codes
 *   translated here (`matches.explanation.<code>`, T-263).
 * - The match as a map: sources → skills → the posting (components/MatchMap.tsx, M20.1).
 * - Every skill the posting asks for, in four groups (matched, covered by an
 *   alternative, to strengthen, missing), required before nice to have. Each matched or
 *   weak skill shows the evidence it rests on; each missing one, the posting's words.
 * - "Ask the AI agents" starts the agents' match of this posting (POST
 *   /matches/{id}/agent-run) and opens the run's timeline.
 *
 * Quotes (evidence and the posting's words) stay as written, with `lang` and `dir="auto"`,
 * so a French quote stays French and left to right inside the Arabic interface.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  getMatch,
  type MatchDetail,
  type MatchedSkill,
  matchWithAgents,
  type RulesExplanationItem,
} from "../api/matches";
import { MatchMap } from "../components/MatchMap";
import { RequiredSkills } from "../components/RequiredSkills";
import { GROUPS } from "../graph/matchMap";
import { useSkillNames } from "../i18n/skillNames";
import en from "../locales/en.json";
import { safeHttpUrl } from "../links/safeUrl";

type EvidenceTypeKey = keyof typeof en.evidence.type;
type ExplanationKey = keyof typeof en.matches.explanation;

function evidenceTypeKey(
  type: string,
): `evidence.type.${EvidenceTypeKey}` | null {
  return Object.hasOwn(en.evidence.type, type)
    ? `evidence.type.${type as EvidenceTypeKey}`
    : null;
}

function SkillItem({
  skill,
  all,
  postingLanguage,
}: {
  skill: MatchedSkill;
  all: MatchedSkill[];
  postingLanguage: string;
}) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const alternative = all.find((s) => s.skill_id === skill.alternative_id);
  const typeKey = skill.evidence ? evidenceTypeKey(skill.evidence.type) : null;
  return (
    <li className="entry">
      <span>
        <strong>{name(skill)}</strong>
        {skill.importance === "nice_to_have" && (
          <span className="dates">{` · ${t("matches.nice_to_have")}`}</span>
        )}
      </span>
      {skill.via_names && (
        <span className="dates">
          {t("matches.via", { skill: name({ names: skill.via_names }) })}
        </span>
      )}
      {alternative && (
        <span className="dates">
          {t("matches.alternative", { skill: name(alternative) })}
        </span>
      )}
      {skill.evidence && (
        <span>
          {typeKey && <span className="dates">{`${t(typeKey)} · `}</span>}
          <q
            lang={
              skill.evidence.language === "other"
                ? undefined
                : skill.evidence.language
            }
            dir="auto"
          >
            {skill.evidence.quote}
          </q>
        </span>
      )}
      {!skill.evidence && skill.raw_text && (
        <span>
          <span className="dates">{`${t("matches.posting_asks")} `}</span>
          <q lang={postingLanguage} dir="auto">
            {skill.raw_text}
          </q>
        </span>
      )}
    </li>
  );
}

function RulesExplanation({
  items,
  skills,
  postingLanguage,
}: {
  items: RulesExplanationItem[];
  skills: MatchedSkill[];
  postingLanguage: string;
}) {
  const { t } = useTranslation();
  const { list } = useSkillNames();
  return (
    <ul className="entries">
      {items.map((item, i) => {
        if (!Object.hasOwn(en.matches.explanation, item.code)) return null;
        const key =
          `matches.explanation.${item.code as ExplanationKey}` as const;
        const ids = (item.data.skill_ids as string[] | undefined) ?? [];
        const named = ids
          .map((id) => skills.find((s) => s.skill_id === id))
          .filter((s): s is MatchedSkill => s !== undefined);
        const rawText = item.data.raw_text as string | undefined;
        return (
          <li key={`${item.code}-${i}`} className="entry">
            <span>{t(key, { ...item.data, skills: list(named) })}</span>
            {rawText && (
              <q lang={postingLanguage} dir="auto">
                {rawText}
              </q>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function MatchPage() {
  const { t } = useTranslation();
  const { opportunityId = "" } = useParams();
  const navigate = useNavigate();
  const [match, setMatch] = useState<MatchDetail | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    let active = true;
    getMatch(opportunityId)
      .then((loaded) => active && setMatch(loaded))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, [opportunityId]);

  async function askAgents() {
    setFailure(null);
    try {
      const { id } = await matchWithAgents(opportunityId);
      void navigate(`/runs/${encodeURIComponent(id)}`);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  const o = match?.opportunity;
  const order = (s: MatchedSkill) => (s.importance === "required" ? 0 : 1);
  return (
    <main className="profile-page">
      <p>
        <Link to="/matches">{t("matches.back")}</Link>
      </p>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!match && !failure && <p className="loading" role="status">{t("matches.loading")}</p>}
      {match && o && (
        <>
          <h1>
            <bdi>{o.title}</bdi>
          </h1>
          <p className="dates">
            <bdi>{o.organization}</bdi>
            {o.location && (
              <>
                {" · "}
                <bdi>{o.location}</bdi>
              </>
            )}
            {o.url && (
              <>
                {" · "}
                <a href={safeHttpUrl(o.url)} target="_blank" rel="noreferrer">
                  {t("matches.see_posting")}
                </a>
              </>
            )}
          </p>
          <p>
            <span className={`match-category match-${match.category}`}>
              {t(`matches.category.${match.category}`)}
            </span>
            {" · "}
            <RequiredSkills match={match} />
          </p>
          {match.self_described_only && (
            <p>
              <span className="badge">{t("matches.self_described_only")}</span>{" "}
              {t("matches.self_described_only_why")}
            </p>
          )}
          {match.posting_closed && (
            <p className="alert alert-info">{t("matches.closed")}</p>
          )}
          <p>
            <span>{t(`matches.made_by.${match.produced_by}`)}</span>
            {match.agent_run_id && (
              <>
                {" · "}
                <Link to={`/runs/${encodeURIComponent(match.agent_run_id)}`}>
                  {t("matches.see_run")}
                </Link>
              </>
            )}
          </p>

          <section className="card entry-section" aria-labelledby="match-why">
            <h2 id="match-why">{t("matches.why")}</h2>
            {match.explained_by === "agent" ? (
              <div lang={match.language} dir="auto">
                {match.headline && (
                  <p>
                    <strong>{match.headline}</strong>
                  </p>
                )}
                {match.explanation && <p>{match.explanation}</p>}
                {match.next_step && <p>{match.next_step}</p>}
              </div>
            ) : (
              <RulesExplanation
                items={match.rules_explanation ?? []}
                skills={match.skills}
                postingLanguage={o.language}
              />
            )}
            {match.level_fits === "yes" || match.level_fits === "no" ? (
              <p>{t(`matches.level.${match.level_fits}`)}</p>
            ) : null}
          </section>

          <MatchMap match={match} />

          {GROUPS.map((group) => {
            const items = match.skills
              .filter((s) => s.group === group)
              .sort((a, b) => order(a) - order(b));
            if (items.length === 0) return null;
            const title = `${t(`matches.group.${group}`)} (${items.length})`;
            return (
              <section
                key={group}
                className="card entry-section"
                aria-labelledby={`group-${group}`}
              >
                <h2 id={`group-${group}`}>{title}</h2>
                <ul className="entries">
                  {items.map((s) => (
                    <SkillItem
                      key={s.skill_id}
                      skill={s}
                      all={match.skills}
                      postingLanguage={o.language}
                    />
                  ))}
                </ul>
              </section>
            );
          })}

          <div className="buttons">
            <button className="primary" type="button" onClick={() => void askAgents()}>
              {t("matches.ask_agents")}
            </button>
          </div>
          <p className="dates">{t("matches.agents_intro")}</p>
        </>
      )}
    </main>
  );
}
