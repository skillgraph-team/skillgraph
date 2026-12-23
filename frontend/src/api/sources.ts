/**
 * Sources: the CV upload, the GitHub import and its consent, and the list of sources
 * (backend/app/api/sources.py, github.py, github_consent.py).
 *
 * The CV upload uses XMLHttpRequest instead of fetch: fetch can't report how much of
 * the file has been sent, and the screen shows a progress bar. Its errors are the same
 * ApiError / BackendUnreachableError as every other call.
 */
import { apiError, apiUrl, BackendUnreachableError, request } from "./client";

/** The backend's SourceSummary: no text, which can be large. */
export interface SourceSummary {
  id: string;
  /** `confirmation`: an organization confirmed a skill (M11.12); deleting it removes `assessed`. */
  kind:
    | "cv"
    | "github_repo"
    | "certificate"
    | "manual_project"
    | "confirmation"
    | "portfolio"
    | "linkedin_pdf";
  title: string;
  language: "en" | "fr" | "ar" | "other" | null;
  /** A repo's GitHub page or a portfolio's address; null for other kinds. */
  url: string | null;
  /** A certificate's credential link check (M12.3); null for other kinds. */
  link_status?: LinkStatus | null;
  /** What the list says about a repo (M18.4); null for other kinds. */
  repo?: RepoFacts | null;
  created_at: string;
}

export interface RepoFacts {
  /** Added by name, not (only) through the import of the user's own repos. */
  added_by_user: boolean;
  owned: boolean;
  /** A fork's code isn't read and never counts. */
  is_fork: boolean;
  /** Null: a fork, or GitHub can't say. */
  commits: { by_user: number; total: number } | null;
  /** Code files read; null when the repo was imported before SkillGraph read code. */
  code_files: number | null;
  code_files_by_user: number | null;
  /** AI tools credited in the user's last commits. Information only (D-048). */
  ai_credit: { commits_checked: number; commits_credited: number; tools: string[] } | null;
}

export type LinkStatus = "none" | "unchecked" | "checked" | "mismatch";

/** A certificate as the upload and the link check answer (backend SourceOut). */
export interface CertificateSource {
  id: string;
  title: string;
  details: { link_status?: LinkStatus; issuer?: string | null };
}

export interface GitHubConsent {
  consented_at: string | null;
  github_username: string | null;
}

export function listSources(): Promise<SourceSummary[]> {
  return request<SourceSummary[]>("GET", "/sources");
}

export function deleteSource(id: string): Promise<void> {
  return request<void>("DELETE", `/sources/${encodeURIComponent(id)}`);
}

export function getGitHubConsent(): Promise<GitHubConsent> {
  return request<GitHubConsent>("GET", "/profile/github-consent");
}

export function giveGitHubConsent(): Promise<GitHubConsent> {
  return request<GitHubConsent>("PUT", "/profile/github-consent");
}

/** Also deletes everything imported from GitHub. */
export function withdrawGitHubConsent(): Promise<void> {
  return request<void>("DELETE", "/profile/github-consent");
}

/** Imports the username's public repos; answers with one source per repo. */
export function importGitHub(username: string): Promise<unknown[]> {
  return request<unknown[]>("POST", "/sources/github", { username });
}

/** Adds one repo by `owner/name` or its github.com address; again refreshes it (M18.4). */
export function addGitHubRepo(repo: string): Promise<SourceSummary> {
  return request<SourceSummary>("POST", "/sources/github/repo", { repo });
}

/**
 * Uploads a CV (PDF or .docx). `onProgress` gets the share sent so far, 0 to 1.
 * Resolves when the backend has read the file and stored it as a source.
 */
export function uploadCv(
  file: File,
  onProgress?: (sent: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/sources/cv"));
    // Same origin (the Vite proxy in dev), so the login cookie goes along by itself.
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0)
        onProgress?.(event.loaded / event.total);
    };
    xhr.onerror = () => reject(new BackendUnreachableError());
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) return resolve();
      let json: unknown = null;
      try {
        json = JSON.parse(xhr.responseText);
      } catch {
        // Not JSON: handled below.
      }
      if (json === null && xhr.status >= 500)
        return reject(new BackendUnreachableError(xhr));
      reject(apiError(xhr.status, json));
    };
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

/** Uploads a certificate (PDF, PNG or JPEG), optionally backing a typed entry (M12.2). */
export async function uploadCertificate(
  file: File,
  entry?: { education_id?: string; experience_id?: string },
): Promise<CertificateSource> {
  const form = new FormData();
  form.append("file", file);
  if (entry?.education_id) form.append("education_id", entry.education_id);
  if (entry?.experience_id) form.append("experience_id", entry.experience_id);
  let response: Response;
  try {
    response = await fetch(apiUrl("/sources/certificate"), {
      method: "POST",
      credentials: "same-origin",
      body: form,
    });
  } catch (error) {
    throw new BackendUnreachableError(error);
  }
  const json: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (json === null && response.status >= 500) throw new BackendUnreachableError(response);
    throw apiError(response.status, json);
  }
  return json as CertificateSource;
}

/** Opens the certificate's credential link on the issuer's site (M12.3). */
export function checkCertificateLink(id: string): Promise<CertificateSource> {
  return request<CertificateSource>("POST", `/sources/${encodeURIComponent(id)}/certificate-check`);
}

export interface PortfolioConsent {
  consented_at: string | null;
}

export function getPortfolioConsent(): Promise<PortfolioConsent> {
  return request<PortfolioConsent>("GET", "/profile/portfolio-consent");
}

export function givePortfolioConsent(): Promise<PortfolioConsent> {
  return request<PortfolioConsent>("PUT", "/profile/portfolio-consent");
}

/** Also deletes the imported portfolio. */
export function withdrawPortfolioConsent(): Promise<void> {
  return request<void>("DELETE", "/profile/portfolio-consent");
}

export function importPortfolio(url: string): Promise<unknown> {
  return request<unknown>("POST", "/sources/portfolio", { url });
}

export interface ResyncSetting {
  enabled: boolean;
}

export function getResync(): Promise<ResyncSetting> {
  return request<ResyncSetting>("GET", "/profile/resync");
}

export function setResync(enabled: boolean): Promise<ResyncSetting> {
  return request<ResyncSetting>("PUT", "/profile/resync", { enabled });
}
