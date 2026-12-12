/**
 * Your organizations (/organizations, logged-in users; M13.8): the ones you belong to,
 * whether each is verified, your role, and a link to its postings; and a form to create
 * one (`POST /organizations`), which is the organization's sign-up request: it starts
 * unverified until a platform admin verifies it on /moderation. A verified university or
 * training center links to its dashboard (M15.5); a verified employer to its candidate
 * search and sent contact requests (M14.6).
 */
import { type FormEvent, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  createOrganization,
  listMyOrganizations,
  type Organization,
  type OrganizationKind,
} from "../api/organizations";

const KINDS: OrganizationKind[] = ["employer", "university", "training_center"];

export function OrganizationsPage() {
  const { t } = useTranslation();
  const id = useId();
  const [organizations, setOrganizations] = useState<Organization[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<OrganizationKind>("employer");

  useEffect(() => {
    listMyOrganizations()
      .then(setOrganizations)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  async function create(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    try {
      const created = await createOrganization(name.trim(), kind);
      setOrganizations((current) => [...(current ?? []), created]);
      setName("");
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <main className="profile-page">
      <h1>{t("employer.title")}</h1>
      <p>{t("employer.intro")}</p>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {organizations?.length === 0 && <p className="empty-state">{t("employer.none")}</p>}
      <ul className="entries">
        {organizations?.map((o) => (
          <li key={o.id} className="card">
            <h2 dir="auto">{o.name}</h2>
            <p>
              {t(`employer.kind.${o.kind}`)} ·{" "}
              {t(o.verified ? "employer.verified" : "employer.unverified")}
              {o.my_role && ` · ${t(`employer.role.${o.my_role}`)}`}
            </p>
            {o.kind === "employer" ? (
              <div className="buttons">
                <Link to={`/organizations/${encodeURIComponent(o.id)}/postings`}>
                  {t("employer.manage_postings")}
                </Link>
                {o.verified && (
                  <>
                    <Link to={`/organizations/${encodeURIComponent(o.id)}/candidates`}>
                      {t("recruiting.find")}
                    </Link>
                    <Link to={`/organizations/${encodeURIComponent(o.id)}/contacts`}>
                      {t("recruiting.sent_link")}
                    </Link>
                  </>
                )}
              </div>
            ) : (
              o.verified && (
                <Link to={`/organizations/${encodeURIComponent(o.id)}/dashboard`}>
                  {t("institution_dashboard.open")}
                </Link>
              )
            )}
          </li>
        ))}
      </ul>
      <form className="card stack" onSubmit={(event) => void create(event)}>
        <h2>{t("employer.create")}</h2>
        <div className="field">
          <label className="required" htmlFor={`${id}-name`}>{t("employer.name")}</label>
          <input id={`${id}-name`} dir="auto" required maxLength={200} value={name}
            onChange={(event) => setName(event.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-kind`}>{t("employer.kind_label")}</label>
          <select id={`${id}-kind`} value={kind}
            onChange={(event) => setKind(event.target.value as OrganizationKind)}>
            {KINDS.map((k) => (
              <option key={k} value={k}>{t(`employer.kind.${k}`)}</option>
            ))}
          </select>
        </div>
        <div className="buttons">
          <button className="primary" type="submit">{t("employer.create")}</button>
        </div>
      </form>
    </main>
  );
}
