/**
 * Plan and usage (/plan, logged-in; M16.3, D-027, D-028): the student's plan and limits,
 * then one card per employer organization they administer. Upgrading is by activation code
 * (payment happens outside the app during pilots).
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { listMyOrganizations, type Organization } from "../api/organizations";
import {
  getMyPlan,
  getOrganizationPlan,
  redeemMyCode,
  redeemOrganizationCode,
} from "../api/plans";
import { PlanCard } from "../components/PlanCard";

function OrganizationPlan({ org }: { org: Organization }) {
  const { t } = useTranslation();
  const load = useCallback(() => getOrganizationPlan(org.id), [org.id]);
  const redeem = useCallback((code: string) => redeemOrganizationCode(org.id, code), [org.id]);
  return <PlanCard title={t("plan.organization", { name: org.name })} load={load} redeem={redeem} />;
}

export function PlanPage() {
  const { t } = useTranslation();
  const [orgs, setOrgs] = useState<Organization[]>([]);

  useEffect(() => {
    listMyOrganizations()
      .then((all) => setOrgs(all.filter((o) => o.my_role === "admin" && o.kind === "employer")))
      .catch(() => setOrgs([])); // the student's own plan still shows
  }, []);

  return (
    <main className="profile-page">
      <h1>{t("plan.title")}</h1>
      <p>{t("plan.intro")}</p>
      <PlanCard title={t("plan.mine")} load={getMyPlan} redeem={redeemMyCode} />
      {orgs.map((org) => (
        <OrganizationPlan key={org.id} org={org} />
      ))}
    </main>
  );
}
