/**
 * Sources page (/sources, logged-in users only): upload a CV or a LinkedIn export, connect
 * GitHub, add certificates and a portfolio website (M12.8), turn the weekly update on or
 * off, and see the list of sources. The list reloads after every upload or import.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { listSources, type SourceSummary } from "../api/sources";
import { CertificateUpload } from "../components/CertificateUpload";
import { CvUpload } from "../components/CvUpload";
import { GitHubConnect } from "../components/GitHubConnect";
import { PortfolioConnect } from "../components/PortfolioConnect";
import { ResyncSwitch } from "../components/ResyncSwitch";
import { SourceList } from "../components/SourceList";

export function SourcesPage() {
  const { t } = useTranslation();
  const [sources, setSources] = useState<SourceSummary[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  const reload = useCallback(() => {
    listSources()
      .then((loaded) => {
        setSources(loaded);
        setFailure(null);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  useEffect(reload, [reload]);

  return (
    <main className="profile-page">
      <h1>{t("sources.title")}</h1>
      <section className="card entry-section" aria-labelledby="section-cv">
        <h2 id="section-cv">{t("sources.cv.title")}</h2>
        <CvUpload onUploaded={reload} />
        <p className="hint">{t("sources.cv.linkedin_hint")}</p>
      </section>
      <section className="card entry-section" aria-labelledby="section-github">
        <h2 id="section-github">{t("sources.github.title")}</h2>
        <GitHubConnect onChanged={reload} />
      </section>
      <section className="card entry-section" aria-labelledby="section-certificate">
        <h2 id="section-certificate">{t("sources.certificate.title")}</h2>
        <CertificateUpload onUploaded={reload} />
      </section>
      <section className="card entry-section" aria-labelledby="section-portfolio">
        <h2 id="section-portfolio">{t("sources.portfolio.title")}</h2>
        <PortfolioConnect onChanged={reload} />
      </section>
      <section className="card entry-section" aria-labelledby="section-resync">
        <h2 id="section-resync">{t("sources.resync.title")}</h2>
        <ResyncSwitch />
      </section>
      <section className="card entry-section" aria-labelledby="section-list">
        <h2 id="section-list">{t("sources.list.title")}</h2>
        {failure && (
          <p className="alert alert-error" role="alert">
            {t(failure)}
          </p>
        )}
        {!sources && !failure && <p className="loading" role="status">{t("sources.list.loading")}</p>}
        {sources && (
          <SourceList
            sources={sources}
            onDeleted={(id) =>
              setSources((current) => current?.filter((source) => source.id !== id) ?? null)
            }
          />
        )}
      </section>
    </main>
  );
}
