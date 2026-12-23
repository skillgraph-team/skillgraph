/**
 * A piece of `repo_code` evidence (M18.5): where the code is, then the quoted line as code,
 * always left to right. The place links to the lines on GitHub, only for an address on
 * github.com; evidence without a line range shows the path alone.
 */
import { useTranslation } from "react-i18next";

import type { Evidence } from "../api/skills";

/** `[first, last]` from the location, or null when it's missing or malformed. */
function lineRange(value: unknown): [number, number] | null {
  if (!Array.isArray(value)) return null;
  const [first, last] = value as unknown[];
  return typeof first === "number" && typeof last === "number" ? [first, last] : null;
}

export function CodeEvidence({ item }: { item: Evidence }) {
  const { t } = useTranslation();
  const { path, url } = item.location;
  const lines = lineRange(item.location.lines);
  const place = typeof path === "string" && (
    <>
      <bdi dir="ltr">{path}</bdi>
      {lines &&
        ` · ${
          lines[0] === lines[1]
            ? t("evidence.code_line", { line: lines[0] })
            : t("evidence.code_lines", { from: lines[0], to: lines[1] })
        }`}
    </>
  );
  const link = typeof url === "string" && url.startsWith("https://github.com/") ? url : null;
  return (
    <div className="code-evidence">
      {place && (
        <div>
          {link ? (
            <a href={link} target="_blank" rel="noreferrer">
              {place}
            </a>
          ) : (
            place
          )}
        </div>
      )}
      <code dir="ltr">{item.quote}</code>
    </div>
  );
}
