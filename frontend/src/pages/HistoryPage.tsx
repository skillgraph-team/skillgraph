/**
 * Profile history (/history, logged-in; M12.8, M12.7): every change to the skills, newest
 * first, 20 per page, with Previous / Next.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { getHistory, type HistoryPage as Page } from "../api/history";
import { ProfileChanges } from "../components/ProfileChanges";

const PAGE_SIZE = 20;

export function HistoryPage() {
  const { t } = useTranslation();
  const [page, setPage] = useState(1);
  const [history, setHistory] = useState<Page | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    let active = true;
    getHistory(page, PAGE_SIZE)
      .then((loaded) => active && setHistory(loaded))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, [page]);

  const pages = history ? Math.max(1, Math.ceil(history.total / PAGE_SIZE)) : 1;

  return (
    <main className="profile-page">
      <h1>{t("history.title")}</h1>
      <p>{t("history.intro")}</p>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!history && !failure && (
        <p className="loading" role="status">
          {t("history.loading")}
        </p>
      )}
      {history?.total === 0 && (
        <p className="empty-state">{t("history.empty")}</p>
      )}
      {history && history.items.length > 0 && (
        <ProfileChanges changes={history.items} />
      )}
      {pages > 1 && (
        <nav className="buttons" aria-label={t("history.pages")}>
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            {t("history.previous")}
          </button>
          <span>{t("history.page", { page, pages })}</span>
          <button
            type="button"
            disabled={page >= pages}
            onClick={() => setPage(page + 1)}
          >
            {t("history.next")}
          </button>
        </nav>
      )}
    </main>
  );
}
