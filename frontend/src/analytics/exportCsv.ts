/**
 * The dashboard's figures as CSV (M15.5), built in the browser from what the screen
 * already shows: no new data leaves the backend. Hidden counts are written as the
 * interface's "too few students" text, never a number. Skill names in the interface
 * language. Two sections, skills then gaps per posting, separated by an empty line.
 */
import type { Analytics } from "../api/institutions";

export interface CsvLabels {
  tooFew: string;
  headers: {
    skills: string[]; // skill, total, claimed, demonstrated, assessed
    gaps: string[]; // posting, skill, has it, to strengthen, missing
  };
}

type Language = "en" | "fr" | "ar";

function cell(value: string | number | null, tooFew: string): string {
  let text = value === null ? tooFew : String(value);
  // A text starting with = + - @ (or a tab / return) is run as a formula by spreadsheet
  // programs: a posting title like "=HYPERLINK(...)" could. A leading ' keeps it text.
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function analyticsCsv(data: Analytics, language: Language, labels: CsvLabels): string {
  const line = (values: (string | number | null)[]) =>
    values.map((v) => cell(v, labels.tooFew)).join(",");
  const rows = [line(labels.headers.skills)];
  for (const s of data.skills) {
    rows.push(line([s.names[language] || s.names.en, s.total, s.claimed, s.demonstrated, s.assessed]));
  }
  if (data.gaps.length > 0) {
    rows.push("", line(labels.headers.gaps));
    for (const posting of data.gaps) {
      for (const g of posting.skills) {
        rows.push(
          line([posting.title, g.names[language] || g.names.en, g.matched, g.to_strengthen, g.missing]),
        );
      }
    }
  }
  return rows.join("\n") + "\n";
}

/** Starts a download of `text` as `filename` (UTF-8 with a BOM, so Excel reads Arabic). */
export function download(filename: string, text: string): void {
  const blob = new Blob(["﻿", text], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 0); // after the click has started the download
}
