import { describe, expect, it } from "vitest";

import type { Analytics } from "../api/institutions";
import { analyticsCsv } from "./exportCsv";

const names = (en: string, ar: string) => ({ en, fr: en, ar });
const DATA: Analytics = {
  cohort_id: "c1",
  students: 21,
  withheld: false,
  skills: [
    { skill_id: "git", names: names("Git", "جيت"), total: 21, claimed: null, demonstrated: 11, assessed: null },
  ],
  gaps: [
    {
      posting_id: "p1",
      title: 'Data intern, "Algiers"',
      skills: [
        { skill_id: "docker", names: names("Docker", "دوكر"), importance: "required", matched: null, to_strengthen: null, missing: 21 },
      ],
    },
  ],
};
const LABELS = {
  tooFew: "too few students",
  headers: {
    skills: ["Skill", "Total", "Claimed", "Demonstrated", "Assessed"],
    gaps: ["Posting", "Skill", "Has it", "To strengthen", "Missing"],
  },
};

describe("analyticsCsv", () => {
  it("writes hidden counts as words, never numbers, and quotes what needs it", () => {
    expect(analyticsCsv(DATA, "en", LABELS)).toBe(
      [
        "Skill,Total,Claimed,Demonstrated,Assessed",
        "Git,21,too few students,11,too few students",
        "",
        "Posting,Skill,Has it,To strengthen,Missing",
        '"Data intern, ""Algiers""",Docker,too few students,too few students,21',
        "",
      ].join("\n"),
    );
  });

  it("names skills in the interface language", () => {
    expect(analyticsCsv(DATA, "ar", LABELS)).toContain("جيت,21");
  });

  it("keeps a text that looks like a formula as text", () => {
    // Audit fix (CWE-1236): a posting titled "=HYPERLINK(...)" ran as a formula in Excel.
    const titled = (title: string): Analytics => ({
      ...DATA,
      gaps: DATA.gaps.map((g) => ({ ...g, title })),
    });
    const risky = titled("=HYPERLINK(\"http://x\")");
    expect(analyticsCsv(risky, "en", LABELS)).toContain(`"'=HYPERLINK(""http://x"")",Docker`);
    const at = titled("@SUM(A1)");
    expect(analyticsCsv(at, "en", LABELS)).toContain("'@SUM(A1),Docker");
  });
});
