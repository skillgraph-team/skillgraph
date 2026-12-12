/**
 * One candidate (/organizations/:orgId/candidates/:code, members of a verified employer;
 * M14.6, docs/design/sharing.md §2): the card at the level the student shares (skills,
 * and evidence summaries at `skills_with_evidence`), studies, and the contact request
 * form. A code that no longer resolves (sharing turned off) shows `candidate_not_found`.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { listPostings, type Posting } from "../api/organizations";
import { type CandidateCard, getCandidate, studiesText } from "../api/recruiting";
import { CandidateSkills } from "../components/CandidateSkills";
import { ContactForm } from "../components/ContactForm";
import { useInterfaceLanguage } from "../i18n/skillNames";

export function CandidatePage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const location = useLocation();
  /** The search this card was opened from (its query, from the link's state). */
  const search = (location.state as { search?: string } | null)?.search;
  const backQuery = search ? `?${search}` : "";
  const { orgId = "", code = "" } = useParams();
  const [card, setCard] = useState<CandidateCard | null>(null);
  const [postings, setPostings] = useState<Posting[]>([]);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getCandidate(orgId, code)
      .then(setCard)
      .catch((error: unknown) => setFailure(errorKey(error)));
    listPostings(orgId)
      .then((all) => setPostings(all.filter((p) => p.status === "approved")))
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId, code]);

  return (
    <main className="profile-page">
      <p>
        <Link to={`/organizations/${encodeURIComponent(orgId)}/candidates${backQuery}`}>
          {t("recruiting.back")}
        </Link>
      </p>
      <h1>{t("recruiting.code", { code })}</h1>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {!card && !failure && <p className="loading" role="status">{t("recruiting.loading")}</p>}
      {card && (
        <>
          <p>
            {t(`recruiting.level.${card.level === "hidden" ? "skills" : card.level}`)}
            {card.studies.length > 0 &&
              ` · ${t("recruiting.studies", { studies: studiesText(card, language) })}`}
          </p>
          {card.level !== "skills_with_evidence" && (
            <p className="hint">{t("recruiting.skills_only")}</p>
          )}
          <CandidateSkills skills={card.skills} withEvidence />
          <ContactForm orgId={orgId} code={card.code} postings={postings} />
        </>
      )}
    </main>
  );
}
