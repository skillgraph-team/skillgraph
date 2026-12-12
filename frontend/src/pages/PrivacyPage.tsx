/**
 * Privacy (/privacy, logged-in; M14.7, docs/design/sharing.md): the visibility setting,
 * who viewed the profile, and a link to the contact requests inbox.
 */
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { ProfileViewsTable } from "../components/ProfileViewsTable";
import { SharingSettings } from "../components/SharingSettings";

export function PrivacyPage() {
  const { t } = useTranslation();
  return (
    <main className="profile-page">
      <h1>{t("nav.privacy")}</h1>
      <SharingSettings />
      <ProfileViewsTable />
      <p>
        <Link to="/contact-requests">{t("sharing.see_requests")}</Link>
      </p>
    </main>
  );
}
