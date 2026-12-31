/**
 * Tests for the opportunity and match screens (M7.7): the list of matches with their
 * category, coverage, headline and top skills; matching with the rules; one match with
 * its skills in four groups, the evidence (or the posting's words) for each, the rules'
 * explanation translated, the agents' sentences in their own language; asking the AI
 * agents; and the Arabic, right-to-left interface with quotes kept as written.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { MatchDetail, MatchedSkill } from "../api/matches";
import type { Run } from "../api/runs";
import type { SourceSummary } from "../api/sources";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.matches;

// Set once for the file: jsdom has none, and React Flow (the map) needs one.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

function names(en: string, ar = en) {
  return { en, fr: en, ar };
}

function skill(id: string, fields: Partial<MatchedSkill>): MatchedSkill {
  return {
    skill_id: id,
    names: names(id),
    importance: "required",
    group: "matched",
    raw_text: "Python and SQL.",
    via: null,
    via_names: null,
    alternative_id: null,
    evidence: null,
    ...fields,
  };
}

const BACKEND: MatchDetail = {
  posting_closed: false,
  opportunity: {
    id: "o1",
    title: "Backend Developer Intern",
    organization: "Learnly",
    kind: "internship",
    location: "Lyon",
    language: "en",
    url: "https://example.com/o1",
    posted_on: "2026-11-01",
  },
  category: "strong",
  score: 0.8,
  produced_by: "rules",
  explained_by: "rules",
  headline: null,
  required_matched: 2,
  required_total: 3,
  top_matched: [{ skill_id: "python", names: names("Python") }],
  top_gaps: [{ skill_id: "git", names: names("Git") }],
  self_described_only: false,
  agent_run_id: null,
  language: "en",
  updated_at: "2026-12-01T10:00:00Z",
  level_fits: "unknown",
  explanation: null,
  next_step: null,
  rules_explanation: [
    {
      code: "summary_strong",
      data: { required_matched: 2, required_total: 3, nice_matched: 0, nice_total: 1 },
    },
    { code: "required_missing", data: { skill_ids: ["git"] } },
    { code: "qualification_asked", data: { raw_text: "Third-year student." } },
  ],
  gaps: [],
  recommendations: [],
  skills: [
    skill("python", {
      names: names("Python"),
      evidence: {
        id: "e1",
        source_id: "s1",
        type: "cv_project",
        quote: "Built a REST API in Python.",
        language: "en",
      },
    }),
    skill("sql", {
      names: names("SQL"),
      via: "postgresql",
      via_names: names("PostgreSQL"),
      evidence: {
        id: "e2",
        source_id: "s1",
        type: "cv_skills_list",
        quote: "Compétences : PostgreSQL",
        language: "fr",
      },
    }),
    skill("git", { names: names("Git"), group: "missing", raw_text: "Git." }),
    skill("docker", {
      names: names("Docker"),
      importance: "nice_to_have",
      group: "missing",
      raw_text: "Docker is a plus.",
    }),
  ],
};

const WEB: MatchDetail = {
  ...BACKEND,
  opportunity: {
    ...BACKEND.opportunity,
    id: "o2",
    title: "Stage – Développeur PHP / Symfony",
    organization: "Agence Web",
    language: "fr",
    url: null,
  },
  category: "partial",
  produced_by: "multi_agent",
  explained_by: "agent",
  headline: "Votre stage couvre ce que l'offre demande.",
  explanation: "Présentes : PHP et Laravel.",
  next_step: "Un petit projet Symfony.",
  agent_run_id: "run-9",
  language: "fr",
  level_fits: "no",
  rules_explanation: null,
  skills: [
    skill("laravel", { names: names("Laravel"), raw_text: "Symfony, ou Laravel" }),
    skill("symfony", {
      names: names("Symfony"),
      group: "covered_by_alternative",
      alternative_id: "laravel",
      raw_text: "Symfony, ou Laravel",
    }),
    skill("php", { names: names("PHP"), group: "to_strengthen" }),
  ],
};

function open(path: string, matches: MatchDetail[], language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setMatches(EMAIL, matches);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

const section = (name: string) => within(screen.getByRole("region", { name }));

describe("the opportunities list", () => {
  it("says when a posting lists no required skill, instead of 0 of 0", async () => {
    const data = { required_matched: 0, required_total: 0, nice_matched: 1, nice_total: 2 };
    const noneRequired: MatchDetail = {
      ...BACKEND,
      category: "partial",
      required_matched: 0,
      required_total: 0,
      rules_explanation: [{ code: "summary_no_required", data }],
    };
    open("/matches", [noneRequired]);
    expect(await screen.findByText(T.no_required)).toBeTruthy();
    expect(screen.queryByText(/0 of 0/)).toBeNull();
    fireEvent.click(screen.getByRole("link", { name: "Backend Developer Intern" }));
    expect(await screen.findByText(T.explanation.summary_no_required
      .replace("{{nice_matched}}", "1").replace("{{nice_total}}", "2"))).toBeTruthy();
    expect(screen.queryByText(/0 of 0/)).toBeNull();
  });

  it("shows each match's category, coverage, headline and top skills", async () => {
    open("/matches", [BACKEND, WEB]);
    const list = within(await screen.findByRole("list", { name: T.title }));
    const items = list.getAllByRole("listitem");
    expect(items).toHaveLength(2);

    const first = within(items[0] as HTMLElement);
    expect(first.getByRole("link", { name: "Backend Developer Intern" })).toBeTruthy();
    expect(first.getByText(T.category.strong)).toBeTruthy();
    expect(
      first.getByText(
        T.required_covered.replace("{{matched}}", "2").replace("{{total}}", "3"),
      ),
    ).toBeTruthy();
    expect(first.getByText(T.top_matched.replace("{{skills}}", "Python"))).toBeTruthy();
    expect(first.getByText(T.top_gaps.replace("{{skills}}", "Git"))).toBeTruthy();

    const second = within(items[1] as HTMLElement);
    expect(second.getByText(T.category.partial)).toBeTruthy();
    const headline = second.getByText("Votre stage couvre ce que l'offre demande.");
    expect(headline.getAttribute("lang")).toBe("fr");
    expect(headline.getAttribute("dir")).toBe("auto");
    expect(screen.queryByText(/%/)).toBeNull(); // a category, never a percentage
  });

  it("matches with the rules when there are no matches yet", async () => {
    const backend = open("/matches", []);
    backend.setMatches(EMAIL, [], [BACKEND]);
    expect(await screen.findByText(T.empty)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: T.match }));

    expect(await screen.findByRole("link", { name: "Backend Developer Intern" })).toBeTruthy();
    expect(backend.calls).toContain("POST /matches");
  });

  it("labels a match whose posting has closed (M13.5)", async () => {
    open("/matches", [{ ...BACKEND, posting_closed: true }]);
    expect(await screen.findByText(en.matches.closed)).toBeTruthy();
  });

  it("labels only the matches that rest on what the student describes (M18.5)", async () => {
    open("/matches", [{ ...BACKEND, self_described_only: true }, WEB]);
    const list = within(await screen.findByRole("list", { name: T.title }));
    const [first, second] = list.getAllByRole("listitem") as [HTMLElement, HTMLElement];
    expect(within(first).getByText(T.self_described_only)).toBeTruthy();
    expect(within(second).queryByText(T.self_described_only)).toBeNull();
  });

  it("is linked from the menu", async () => {
    open("/", [BACKEND]);
    fireEvent.click(await screen.findByRole("link", { name: en.nav.matches }));
    expect(await screen.findByRole("heading", { name: T.title })).toBeTruthy();
  });
});

describe("one match", () => {
  it("groups the skills, with the evidence or the posting's words for each", async () => {
    open("/matches/o1", [BACKEND]);
    await screen.findByRole("heading", { name: "Backend Developer Intern" });
    expect(screen.getByText(T.category.strong)).toBeTruthy();
    expect(screen.getByText(T.made_by.rules)).toBeTruthy();

    const matched = section(`${T.group.matched} (2)`);
    const quote = matched.getByText("Built a REST API in Python.");
    expect(quote.getAttribute("lang")).toBe("en");
    expect(quote.getAttribute("dir")).toBe("auto");
    expect(matched.getByText(new RegExp(en.evidence.type.cv_project))).toBeTruthy();
    expect(matched.getByText(T.via.replace("{{skill}}", "PostgreSQL"))).toBeTruthy();
    expect(matched.getByText("Compétences : PostgreSQL").getAttribute("lang")).toBe("fr");

    const missing = section(`${T.group.missing} (2)`);
    const names = missing.getAllByRole("listitem").map((li) => li.querySelector("strong")?.textContent);
    expect(names).toEqual(["Git", "Docker"]); // required first
    expect(missing.getByText("Git.")).toBeTruthy();
    expect(missing.getByText(new RegExp(T.nice_to_have))).toBeTruthy();
  });

  it("translates the rules' explanation, with skill names and the posting's words", async () => {
    open("/matches/o1", [BACKEND]);
    const why = section(await screen.findByText(T.why).then((h) => h.textContent ?? ""));
    expect(
      why.getByText(
        T.explanation.summary_strong
          .replace("{{required_matched}}", "2")
          .replace("{{required_total}}", "3")
          .replace("{{nice_matched}}", "0")
          .replace("{{nice_total}}", "1"),
      ),
    ).toBeTruthy();
    expect(why.getByText(T.explanation.required_missing.replace("{{skills}}", "Git"))).toBeTruthy();
    expect(why.getByText(T.explanation.qualification_asked)).toBeTruthy();
    expect(why.getByText("Third-year student.").getAttribute("lang")).toBe("en");
  });

  it("shows the agents' sentences in their language, the level, and alternatives", async () => {
    open("/matches/o2", [WEB]);
    await screen.findByRole("heading", { name: "Stage – Développeur PHP / Symfony" });
    expect(screen.getByText(T.made_by.multi_agent)).toBeTruthy();
    expect(screen.getByRole("link", { name: T.see_run }).getAttribute("href")).toBe("/runs/run-9");
    const headline = screen.getByText("Votre stage couvre ce que l'offre demande.");
    expect(headline.closest("[lang]")?.getAttribute("lang")).toBe("fr");
    expect(screen.getByText("Un petit projet Symfony.")).toBeTruthy();
    expect(screen.getByText(T.level.no)).toBeTruthy();
    const alternative = section(`${T.group.covered_by_alternative} (1)`);
    expect(alternative.getByText(T.alternative.replace("{{skill}}", "Laravel"))).toBeTruthy();
    expect(section(`${T.group.to_strengthen} (1)`).getByText("PHP")).toBeTruthy();
  });

  it("explains when it rests only on what the student describes, and says nothing otherwise (M18.5)", async () => {
    open("/matches/o1", [{ ...BACKEND, self_described_only: true }]);
    expect(await screen.findByText(T.self_described_only)).toBeTruthy();
    expect(screen.getByText(T.self_described_only_why, { exact: false })).toBeTruthy();
    expect(screen.getByText(T.category.strong)).toBeTruthy(); // the category stays
  });

  describe("the map (M20.1)", () => {
    const CV: SourceSummary = {
      id: "s1",
      kind: "cv",
      title: "my-cv.pdf",
      language: "en",
      url: null,
      created_at: "2026-12-01T10:00:00Z",
    };

    async function box(name: RegExp, label = T.map.label) {
      const canvas = await screen.findByRole("group", { name: label });
      return within(canvas).findByRole("button", { name, hidden: true });
    }

    it("shows the posting, its skills with their group in words, and their sources", async () => {
      open("/matches/o1", [BACKEND]).addSource(EMAIL, CV);
      expect((await box(/^Python/)).textContent).toContain(T.group.matched);
      const docker = await box(/^Docker/);
      expect(docker.textContent).toContain(T.group.missing);
      expect(docker.textContent).toContain(T.nice_to_have);
      expect(docker.className).toContain("graph-node-missing");
      expect(await box(/^Backend Developer Intern/)).toBeTruthy();
      expect(await box(/^my-cv.pdf/)).toBeTruthy();
    });

    it("lights up what a selected box is connected to, and stops when pressed again", async () => {
      open("/matches/o1", [BACKEND]).addSource(EMAIL, CV);
      fireEvent.click(await box(/^Python/));
      expect((await box(/^Python/)).getAttribute("aria-pressed")).toBe("true");
      expect((await box(/^my-cv.pdf/)).className).not.toContain("graph-node-dim");
      expect((await box(/^Git/)).className).toContain("graph-node-dim");

      fireEvent.click(await box(/^Python/));
      expect((await box(/^Git/)).className).not.toContain("graph-node-dim");
    });

    it("is translated and right to left in Arabic", async () => {
      open("/matches/o1", [BACKEND], "ar").addSource(EMAIL, CV);
      const python = await box(/^Python/, ar.matches.map.label);
      expect(python.getAttribute("dir")).toBe("rtl");
      expect(python.textContent).toContain(ar.matches.group.matched);
    });
  });

  it("asks the AI agents and opens their run", async () => {
    const backend = open("/matches/o1", [BACKEND]);
    const run: Run = {
      id: "run-1",
      workflow: "match_opportunity",
      system: "multi_agent",
      status: "running",
      stop_reason: null,
      error: null,
      language: "en",
      llm_calls: 0,
      tokens_in: 0,
      tokens_out: 0,
      started_at: "2026-12-01T10:00:00Z",
      finished_at: null,
      result: null,
      timeline: [],
    };
    backend.queueRun(EMAIL, run);

    fireEvent.click(await screen.findByRole("button", { name: T.ask_agents }));

    expect(await screen.findByText(en.runs.workflow.match_opportunity)).toBeTruthy();
    expect(backend.calls).toContain("POST /matches/o1/agent-run");
  });

  it("says when the match doesn't exist", async () => {
    open("/matches/nope", [BACKEND]);
    expect(await screen.findByRole("alert")).toBeTruthy();
  });

  it("is in Arabic, right to left, and quotes stay as written", async () => {
    await i18n.changeLanguage("ar");
    const arabic: MatchDetail = {
      ...BACKEND,
      skills: BACKEND.skills.map((s) =>
        s.skill_id === "sql" ? { ...s, names: names("SQL", "إس كيو إل") } : s,
      ),
    };
    open("/matches/o1", [arabic], "ar");
    await screen.findByRole("heading", { name: "Backend Developer Intern" });

    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByText(ar.matches.category.strong)).toBeTruthy();
    expect(screen.getByRole("heading", { name: `${ar.matches.group.matched} (2)` })).toBeTruthy();
    // In the list: the map above it says the name too, once the sources have loaded.
    expect(section(`${ar.matches.group.matched} (2)`).getByText("إس كيو إل")).toBeTruthy();
    expect(screen.getByText("Compétences : PostgreSQL").getAttribute("lang")).toBe("fr");
    expect(screen.getByText("Built a REST API in Python.").getAttribute("dir")).toBe("auto");
  });
});

describe("the run of a match", () => {
  it("links back to the match when it succeeded", async () => {
    const backend = open("/runs/run-2", [BACKEND]);
    backend.addRun(EMAIL, {
      id: "run-2",
      workflow: "match_opportunity",
      system: "multi_agent",
      status: "succeeded",
      stop_reason: null,
      error: null,
      language: "en",
      llm_calls: 2,
      tokens_in: 100,
      tokens_out: 20,
      started_at: "2026-12-01T10:00:00Z",
      finished_at: "2026-12-01T10:00:30Z",
      result: { opportunity_id: "o1", category: "strong", explained_by: "agent" },
      timeline: [],
    });
    const link = await screen.findByRole("link", { name: en.runs.see_match });
    expect(link.getAttribute("href")).toBe("/matches/o1");
  });
});
