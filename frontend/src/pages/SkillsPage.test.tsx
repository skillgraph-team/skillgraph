/**
 * Tests for the skills screen (M4.6): skills grouped by status, each opening its reason
 * and evidence; disputing, hiding and noting a skill; building the profile when there
 * are no skills yet; quotes kept in their own language and direction, also in Arabic.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Evidence, Skill } from "../api/skills";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.skills;

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

function evidence(id: string, fields: Partial<Evidence>): Evidence {
  return {
    id,
    source_id: "cv-1",
    type: "cv_skills_list",
    quote: "Python, SQL",
    location: { section: "Skills", line: 2 },
    language: "en",
    judgement: "supports",
    reason_code: "named_in_list",
    explanation: null,
    ...fields,
  };
}

function skill(id: string, fields: Partial<Skill>): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names: { en: id, fr: id, ar: id },
    category: "tool",
    status: "claimed",
    confidence: "medium",
    reason: { code: "named_in_list", evidence_id: "e1" },
    hidden: false,
    disputed: false,
    note: null,
    produced_by: "rules",
    agent_run_id: null,
    agent_language: null,
    code_check: null,
    supported_by_cv_only: false,
    repos: "none",
    evidence: [evidence("e1", {})],
    ...fields,
  };
}

const SKILLS: Skill[] = [
  skill("fastapi", {
    names: { en: "FastAPI", fr: "FastAPI", ar: "FastAPI" },
    status: "demonstrated",
    supported_by_cv_only: true, // its one piece of evidence is a CV project
    reason: { code: "concrete_work", evidence_id: "e2" },
    evidence: [
      evidence("e2", {
        type: "cv_project",
        quote: "Library app: built a REST API with FastAPI.",
        reason_code: "concrete_work",
      }),
    ],
  }),
  skill("docker", {
    names: { en: "Docker", fr: "Docker", ar: "Docker" },
    reason: { code: "named_in_list", evidence_id: "e3" },
    evidence: [
      evidence("e3", { quote: "Python, notions de Docker", language: "fr" }),
    ],
  }),
  skill("databases", {
    names: { en: "Databases", fr: "Bases de données", ar: "قواعد البيانات" },
    status: "unverified",
    confidence: "low",
    reason: { code: "education_only", evidence_id: "e4" },
    evidence: [
      evidence("e4", {
        type: "cv_education",
        quote: "BSc Computer Science, module: Databases",
        judgement: "weak",
        reason_code: "education_only",
      }),
    ],
  }),
  skill("git", { names: { en: "Git", fr: "Git", ar: "Git" }, hidden: true }),
];

function open(
  skills: Skill[],
  language: "en" | "fr" | "ar" = "en",
  buildsTo: Skill[] = skills,
) {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setSkills(EMAIL, skills, buildsTo);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/skills"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

const group = (name: string) => within(screen.getByRole("region", { name }));

async function openSkill(name: string) {
  fireEvent.click(
    await screen.findByRole("button", { name: new RegExp(`^${name}`) }),
  );
  return within(screen.getByRole("region", { name }));
}

describe("the skills screen", () => {
  it("groups the skills by status, strongest first, with hidden ones apart", async () => {
    open(SKILLS);
    await screen.findByRole("heading", { name: `${T.group.hidden} (1)` }); // loaded

    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((h) => h.textContent);
    expect(headings).toEqual([
      T.code_check.title, // M18.5
      `${T.group.described_on_cv} (1)`, // D-050
      `${T.group.claimed} (1)`,
      `${T.group.unverified} (1)`,
      `${T.group.hidden} (1)`,
    ]);
    expect(
      group(`${T.group.described_on_cv} (1)`).getByText("FastAPI"),
    ).toBeTruthy();
    expect(group(`${T.group.claimed} (1)`).getByText("Docker")).toBeTruthy();
    expect(group(`${T.group.hidden} (1)`).getByText("Git")).toBeTruthy();
    expect(
      screen.getAllByText(
        T.confidence_label.replace("{{level}}", T.confidence.medium),
      ).length,
    ).toBe(3);
  });

  it("opens a skill's reason and evidence, quotes in their own language and direction", async () => {
    open(SKILLS);
    const docker = await openSkill("Docker");

    expect(
      docker.getByText(en.evidence.reason.named_in_list, {
        selector: ".skill-reason",
      }),
    ).toBeTruthy();
    const quote = docker.getByText("Python, notions de Docker");
    expect(quote.getAttribute("lang")).toBe("fr");
    expect(quote.getAttribute("dir")).toBe("auto");
    expect(
      docker.getByText(new RegExp(en.evidence.type.cv_skills_list)),
    ).toBeTruthy();
    expect(
      docker.getByText(new RegExp(en.evidence.judgement.supports)),
    ).toBeTruthy();

    const databases = await openSkill("Databases");
    expect(
      databases.getByText(en.evidence.reason.education_only, {
        selector: ".skill-reason",
      }),
    ).toBeTruthy();
    expect(
      databases.getByText(new RegExp(en.evidence.judgement.weak)),
    ).toBeTruthy();
  });

  it("lets the user say a skill is wrong, and take it back", async () => {
    const backend = open(SKILLS);
    const docker = await openSkill("Docker");

    fireEvent.click(docker.getByRole("button", { name: T.dispute }));
    expect(await screen.findByText(T.disputed)).toBeTruthy();
    expect(
      backend.skillsOf(EMAIL).find((s) => s.skill_id === "docker")?.disputed,
    ).toBe(true);

    fireEvent.click(await docker.findByRole("button", { name: T.undispute }));
    await docker.findByRole("button", { name: T.dispute });
    expect(
      backend.skillsOf(EMAIL).find((s) => s.skill_id === "docker")?.disputed,
    ).toBe(false);
  });

  it("hides a skill and shows it again", async () => {
    const backend = open(SKILLS);
    const docker = await openSkill("Docker");
    fireEvent.click(docker.getByRole("button", { name: T.hide }));

    expect(
      await screen.findByRole("heading", { name: `${T.group.hidden} (2)` }),
    ).toBeTruthy();
    expect(
      screen.queryByRole("heading", { name: `${T.group.claimed} (1)` }),
    ).toBeNull();
    expect(
      backend.skillsOf(EMAIL).find((s) => s.skill_id === "docker")?.hidden,
    ).toBe(true);

    const git = await openSkill("Git");
    fireEvent.click(git.getByRole("button", { name: T.unhide }));
    expect(
      await screen.findByRole("heading", { name: `${T.group.claimed} (1)` }),
    ).toBeTruthy();
  });

  it("saves a note", async () => {
    const backend = open(SKILLS);
    const fastapi = await openSkill("FastAPI");
    fireEvent.change(fastapi.getByLabelText(T.note), {
      target: { value: "From my internship" },
    });
    fireEvent.click(fastapi.getByRole("button", { name: T.save_note }));

    expect(await fastapi.findByText(T.note_saved)).toBeTruthy();
    expect(
      backend.skillsOf(EMAIL).find((s) => s.skill_id === "fastapi")?.note,
    ).toBe("From my internship");
  });

  it("builds the profile when there are no skills yet", async () => {
    open([], "en", SKILLS);
    expect(await screen.findByText(T.empty)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: T.build }));
    expect(
      await screen.findByRole("heading", {
        name: `${T.group.described_on_cv} (1)`,
      }),
    ).toBeTruthy();
  });

  it("is in Arabic, right to left, and a French quote stays French", async () => {
    await i18n.changeLanguage("ar");
    open(SKILLS, "ar");
    await screen.findByRole("heading", { name: ar.skills.title });

    expect(document.documentElement.dir).toBe("rtl");
    expect(
      await screen.findByRole("heading", {
        name: `${ar.skills.group.unverified} (1)`,
      }),
    ).toBeTruthy();
    expect(screen.getByText("قواعد البيانات")).toBeTruthy();
    const docker = await openSkill("Docker");
    expect(
      docker.getByText(ar.evidence.reason.named_in_list, {
        selector: ".skill-reason",
      }),
    ).toBeTruthy();
    expect(
      docker.getByText("Python, notions de Docker").getAttribute("lang"),
    ).toBe("fr");
  });
});

describe("skills only the CV describes (D-050)", () => {
  const only = { supported_by_cv_only: true };
  const MIXED: Skill[] = [
    skill("go", { status: "assessed" }),
    skill("rust", { status: "demonstrated" }),
    skill("kotlin", { status: "demonstrated", ...only }),
    skill("ruby", { status: "claimed", ...only }),
  ];

  it.each([
    ["en", en],
    ["fr", fr],
    ["ar", ar],
  ] as const)("are a group of their own, explained, after Demonstrated (%s)", async (language, text) => {
    await i18n.changeLanguage(language);
    open(MIXED, language);
    const G = text.skills.group;
    await screen.findByRole("heading", { name: `${G.described_on_cv} (1)` });
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      text.skills.code_check.title,
      `${G.assessed} (1)`,
      `${G.demonstrated} (1)`,
      `${G.described_on_cv} (1)`,
      `${G.claimed} (1)`, // the CV alone supports it too, but it was never Demonstrated
    ]);
    const described = group(`${G.described_on_cv} (1)`);
    expect(described.getByText("kotlin")).toBeTruthy();
    // The page's text is compared with plain spaces: French has narrow ones before ";".
    const why = text.skills.described_on_cv_why.replace(/\s+/g, " ");
    expect(described.getByText(why)).toBeTruthy();
    expect(screen.getAllByText(why)).toHaveLength(1);
  });
});

describe("typed experience (M4.11)", () => {
  it("labels evidence typed into the profile as your experience, not the CV's", async () => {
    open([
      skill("redis", {
        names: { en: "Redis", fr: "Redis", ar: "Redis" },
        evidence: [
          evidence("e1", {
            type: "cv_experience",
            quote: "Built a cache with Redis.",
            location: { typed: true, experience_id: "x-1", field: "description", line: 1 },
            reason_code: "concrete_work",
          }),
          evidence("e2", { type: "cv_experience", quote: "Used Redis at Acme." }),
        ],
      }),
    ]);
    const redis = await openSkill("Redis");
    expect(redis.getByText(new RegExp(en.evidence.type.typed_experience))).toBeTruthy();
    expect(redis.getByText(new RegExp(en.evidence.type.cv_experience))).toBeTruthy();
  });
});

describe("the agents on the skills screen (M6.5)", () => {
  const AGENT_SKILL = skill("ci-cd", {
    names: { en: "CI/CD", fr: "CI/CD", ar: "CI/CD" },
    status: "demonstrated",
    supported_by_cv_only: true,
    produced_by: "multi_agent",
    agent_run_id: "run-7",
    agent_language: "en",
    reason: { code: "concrete_work", evidence_id: "e9" },
    evidence: [
      evidence("e9", {
        type: "cv_experience",
        quote:
          "Set up the pipeline that builds and deploys the app on every push.",
        reason_code: "concrete_work",
        explanation: "The internship describes building a deployment pipeline.",
      }),
    ],
  });

  it("shows who built a skill, the agent's explanation, and a link to the run", async () => {
    open([AGENT_SKILL]);
    expect(await screen.findByText(T.built_by.multi_agent)).toBeTruthy();
    const link = screen.getByRole("link", { name: T.see_run });
    expect(link.getAttribute("href")).toBe("/runs/run-7");

    const ci = await openSkill("CI/CD");
    const explanation = ci.getByText(
      "The internship describes building a deployment pipeline.",
    );
    expect(explanation.getAttribute("dir")).toBe("auto");
    // Marked with the run's language, whatever the interface language (#142).
    expect(explanation.getAttribute("lang")).toBe("en");
    expect(ci.getByText(T.agent_says)).toBeTruthy();
  });

  it("explains only the pieces the agent judged, with a reason for all (M18.8)", async () => {
    open([
      {
        ...AGENT_SKILL,
        evidence: [
          ...AGENT_SKILL.evidence,
          evidence("e10", { type: "repo_readme", judgement: "weak", reason_code: "readme_only" }),
        ],
      },
    ]);
    const ci = await openSkill("CI/CD");
    expect(ci.getAllByText(T.agent_says)).toHaveLength(1);
    expect(ci.getByText(en.evidence.reason.readme_only)).toBeTruthy();
  });

  it("shows no agent text for skills the rules built", async () => {
    open(SKILLS);
    await screen.findByRole("heading", { name: T.title });
    expect(await screen.findByText(T.built_by.rules)).toBeTruthy();
    expect(screen.queryByRole("link", { name: T.see_run })).toBeNull();
    const docker = await openSkill("Docker");
    expect(docker.queryByText(T.agent_says)).toBeNull();
  });

  it("rebuilds with the agents and opens the run's timeline", async () => {
    const backend = open(SKILLS);
    backend.queueRun(EMAIL, {
      id: "run-9",
      workflow: "build_profile",
      system: "multi_agent",
      status: "running",
      stop_reason: null,
      error: null,
      language: "en",
      llm_calls: 0,
      tokens_in: 0,
      tokens_out: 0,
      started_at: "2026-11-29T10:00:00Z",
      finished_at: null,
      result: null,
      timeline: [],
    });
    fireEvent.click(
      await screen.findByRole("button", { name: T.rebuild_agents }),
    );

    expect(
      await screen.findByRole("heading", { name: en.runs.title }),
    ).toBeTruthy();
    expect(backend.calls).toContain("POST /runs");
    expect(backend.bodies[backend.calls.indexOf("POST /runs")]).toEqual({
      workflow: "build_profile",
    });
  });

  it("says so when a run is already going", async () => {
    const backend = open(SKILLS);
    await screen.findByRole("heading", { name: T.title });
    backend.answerNextWith(409, { detail: { code: "run_already_active" } });
    fireEvent.click(screen.getByRole("button", { name: T.rebuild_agents }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      en.errors.run_already_active,
    );
  });
});

describe("the CV compared with the code (M18.5)", () => {
  const named = (id: string, name: string, fields: Partial<Skill>) =>
    skill(id, { names: { en: name, fr: name, ar: name }, repos: "read", ...fields });
  const COMPARED: Skill[] = [
    named("fastapi", "FastAPI", { code_check: "backed_by_code" }),
    named("react", "React", { code_check: "cv_only" }),
    named("redis", "Redis", { code_check: "trace_only" }),
    named("docker", "Docker", { code_check: "code_only" }),
    named("teamwork", "Teamwork", { code_check: "not_checkable" }),
    named("php", "PHP", { code_check: "cv_only", hidden: true }),
    named("perl", "Perl", { code_check: "code_only", disputed: true }),
  ];

  it.each([
    ["en", en],
    ["fr", fr],
    ["ar", ar],
  ] as const)("shows the three groups, their counts and what to do (%s)", async (code, texts) => {
    await i18n.changeLanguage(code);
    open(COMPARED, code);
    const C = texts.skills.code_check;
    const plain = (text: string) => text.replace(/\s+/g, " "); // as the queries read U+202F
    const section = within(await screen.findByRole("region", { name: C.title }));

    const headings = section.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(headings).toEqual([
      `${C.backed.title} (1)`,
      `${C.cv.title} (2)`,
      `${C.code.title} (1)`,
    ]);
    for (const name of ["FastAPI", "React", "Docker"]) {
      expect(section.getByText(name)).toBeTruthy();
    }
    expect(section.getByText(plain(C.cv.trace.replace("{{skills}}", "Redis")))).toBeTruthy();
    for (const advice of [C.backed.advice, C.cv.advice, C.code.advice, C.limit]) {
      expect(section.getByText(plain(advice))).toBeTruthy();
    }
    for (const left of [/Teamwork/, /PHP/, /Perl/]) {
      expect(section.queryByText(left)).toBeNull();
    }
    expect(section.queryByRole("link")).toBeNull();
  });

  it("invites to connect GitHub when no repository is imported", async () => {
    open(SKILLS);
    const section = within(await screen.findByRole("region", { name: T.code_check.title }));
    const link = section.getByRole("link", { name: T.code_check.connect_link });
    expect(link.getAttribute("href")).toBe("/sources");
    expect(section.getByText(T.code_check.limit)).toBeTruthy();
    expect(section.queryByRole("heading", { level: 3 })).toBeNull();
  });

  it("doesn't invite someone whose repositories were read and gave nothing", async () => {
    open([named("react", "React", { evidence: [evidence("e1", { type: "manual_project" })] })]);
    const section = within(await screen.findByRole("region", { name: T.code_check.title }));
    expect(section.queryByRole("link")).toBeNull();
    expect(section.getByText(`${T.code_check.cv.title} (0)`)).toBeTruthy();
  });

  it("says the repositories haven't been read yet, and builds the profile", async () => {
    const unread = named("react", "React", { repos: "not_read" });
    const backend = open([unread], "en", [{ ...unread, repos: "read", code_check: "cv_only" }]);
    const section = within(await screen.findByRole("region", { name: T.code_check.title }));
    expect(section.getByText(T.code_check.not_read)).toBeTruthy();
    expect(section.queryByText(new RegExp(T.code_check.cv.title))).toBeNull();
    expect(section.queryByRole("link")).toBeNull();

    fireEvent.click(section.getByRole("button", { name: T.build }));
    expect(await section.findByText(`${T.code_check.cv.title} (1)`)).toBeTruthy();
    expect(backend.calls).toContain("POST /skills/build");
  });

  it("offers the agents' build for a profile the agents built", async () => {
    open([named("react", "React", { repos: "not_read", produced_by: "multi_agent" })]);
    const section = within(await screen.findByRole("region", { name: T.code_check.title }));
    expect(section.getByRole("button", { name: T.rebuild_agents })).toBeTruthy();
    expect(section.queryByRole("button", { name: T.build })).toBeNull();
  });

  it("shows nothing to compare when there are no skills", async () => {
    open([]);
    await screen.findByText(T.empty);
    expect(screen.queryByRole("region", { name: T.code_check.title })).toBeNull();
  });
});

describe("code as evidence (M18.5)", () => {
  const URL = "https://github.com/sam/shop/blob/main/api/routes.py#L12";
  const code = (location: Record<string, unknown>, fields: Partial<Evidence> = {}) =>
    skill("fastapi", {
      names: { en: "FastAPI", fr: "FastAPI", ar: "FastAPI" },
      reason: { code: "code_uses_skill", evidence_id: "e1" },
      evidence: [
        evidence("e1", {
          type: "repo_code",
          quote: '@app.get("/items")',
          language: "other",
          location,
          reason_code: "code_uses_skill",
          ...fields,
        }),
      ],
    });

  it("links the path and line to GitHub and quotes the line as code", async () => {
    open([code({ path: "api/routes.py", lines: [12, 12], url: URL })]);
    const card = await openSkill("FastAPI");
    const link = card.getByRole("link", { name: "api/routes.py · line 12" });
    expect(link.getAttribute("href")).toBe(URL);
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noreferrer");
    const quote = card.getByText('@app.get("/items")');
    expect(quote.tagName).toBe("CODE");
    expect(quote.getAttribute("dir")).toBe("ltr");
    expect(card.getAllByText(en.evidence.reason.code_uses_skill).length).toBe(2);
  });

  it("shows a range of lines", async () => {
    open([code({ path: "api/routes.py", lines: [3, 9], url: URL })]);
    const card = await openSkill("FastAPI");
    expect(card.getByRole("link", { name: "api/routes.py · lines 3 to 9" })).toBeTruthy();
  });

  it("shows just the path without lines", async () => {
    open([code({ path: "Dockerfile", url: URL })]);
    const card = await openSkill("FastAPI");
    expect(card.getByRole("link", { name: "Dockerfile" })).toBeTruthy();
  });

  it.each(["javascript:alert(1)", "https://github.com.evil.example/x", undefined])(
    "never links to %s",
    async (url) => {
      open([code({ path: "api/routes.py", lines: [12, 12], url })]);
      const card = await openSkill("FastAPI");
      expect(card.getByText("api/routes.py")).toBeTruthy();
      expect(card.queryByRole("link", { name: /routes/ })).toBeNull();
    },
  );

  it("says when other people wrote the file", async () => {
    open([
      code(
        { path: "web/App.tsx", lines: [1, 1], url: URL },
        { judgement: "weak", reason_code: "not_author" },
      ),
    ]);
    const card = await openSkill("FastAPI");
    expect(card.getByText(en.evidence.reason.not_author)).toBeTruthy();
  });
});
