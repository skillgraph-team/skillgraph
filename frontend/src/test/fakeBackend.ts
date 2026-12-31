/**
 * A pretend backend for page tests: replaces `fetch` and answers the auth and profile
 * endpoints the way backend/app/api/ does, keeping accounts, profiles and "the login
 * cookie" in memory. It doesn't re-check every validation rule: to test how a page shows
 * a backend refusal, queue the answer with `answerNextWith(status, body)`.
 *
 *   const backend = fakeBackend();             // nobody logged in, no accounts
 *   backend.addUser("a@b.co", "password1", "fr");
 *   backend.calls                              // ["GET /auth/me", "POST /auth/login", ...]
 *
 * Call `vi.unstubAllGlobals()` after the test (the page tests do it in afterEach).
 */
import { vi } from "vitest";

import type {
  AssessmentSummary,
  Attempt,
  CheckResult,
  ContentLanguage,
  TaskView,
} from "../api/assessments";
import type { User } from "../api/auth";
import type { MatchDetail, MatchSummary } from "../api/matches";
import type { RoleFit } from "../api/roles";
import type { Entry, EntryKind } from "../api/profile";
import type { NextCommit } from "../api/nextCommit";
import type { ReportView } from "../api/report";
import type { Run } from "../api/runs";
import type { Skill, SkillRelations } from "../api/skills";
import type { SourceSummary } from "../api/sources";
import type { NotificationItem } from "../api/notifications";
import type { SearchItem } from "../api/opportunities";
import type { Language } from "../i18n/languages";
import { fakeNewSources } from "./fakeNewSources";
import { fakeOrganizations } from "./fakeOrganizations";
import { fakePlans } from "./fakePlans";
import { fakePrivacy } from "./fakePrivacy";
import { fakeRecruiting } from "./fakeRecruiting";

interface Account {
  user: User;
  password: string;
  display_name: string | null;
  headline: string | null;
  lists: Record<EntryKind, Entry[]>;
  sources: SourceSummary[];
  consentedAt: string | null;
  githubUsername: string | null;
  runs: Run[];
  /** The run POST /runs starts next (see `queueRun`). */
  nextRun: Run | null;
  skills: Skill[];
  /** What POST /skills/build gives this account. */
  buildsTo: Skill[];
  /** What GET /skills/relations gives (see `setRelations`). */
  relations: SkillRelations;
  /** When the account agreed to show its self-test attempts (M11.12); null: never. */
  attemptsConsentAt: string | null;
  /** Notifications and their preferences (M13.10–M13.11; see `setNotifications`). */
  notifications: NotificationItem[];
  notificationPreferences: { match_alerts: boolean; weekly_digest: boolean };
  matches: MatchDetail[];
  roles: RoleFit[];
  /** What POST /matches (the rules) gives this account. */
  matchesTo: MatchDetail[];
  /** What GET /report gives (null: 404, never run). Starting "find_internships" sets it. */
  report: ReportView | null;
  /** What GET /next-commit gives (see `setNextCommit`). */
  nextCommit: NextCommit;
}

/** The fields the endpoints read (each call sends only some of them). */
interface Body {
  email: string;
  password: string;
  preferred_language: Language;
  display_name: string | null;
  headline: string | null;
  current_password: string;
  new_password: string;
  username: string;
  [field: string]: string | null;
}

/** A quiz question with its key, for `setQuiz` (the browser never sees `answer`). */
export interface FakeQuizQuestion {
  id: string;
  difficulty: "easy" | "medium" | "hard";
  answer: number;
  en: { prompt: string; options: string[]; explanation: string };
  fr: { prompt: string; options: string[]; explanation: string };
}

export interface FakeQuiz {
  summary: AssessmentSummary;
  questions: FakeQuizQuestion[];
}

/** A practical task for `setTask`: its summary, and its text in each language. */
export interface FakeTask {
  summary: AssessmentSummary;
  en: { title: string; statement: string };
  fr: { title: string; statement: string };
  template_repo: string;
  student_files: string[];
}

interface FakeAttempt {
  attempt: Attempt;
  quiz: FakeQuiz | null;
}

const ENTRY_PATH = /^\/profile\/(education|experience|projects)(?:\/([^/]+))?$/;

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const error = (status: number, code: string) =>
  json({ detail: { code } }, status);

/** GET /matches gives the summary fields only. */
function summary(match: MatchDetail): MatchSummary {
  const {
    level_fits,
    explanation,
    next_step,
    rules_explanation,
    skills,
    gaps,
    ...rest
  } = match;
  void [level_fits, explanation, next_step, rules_explanation, skills, gaps];
  return rest;
}

export function fakeBackend() {
  const accounts = new Map<string, Account>();
  const calls: string[] = [];
  const bodies: unknown[] = [];
  let loggedIn: Account | null = null;
  const orgs = fakeOrganizations();
  const privacy = fakePrivacy();
  const plans = fakePlans();
  const newSources = fakeNewSources();
  const recruiting = fakeRecruiting();
  /** One-time email links already used (M13.9), by path. */
  const usedTokens = new Set<string>();
  /** What GET /opportunities/search searches (see `setSearchPostings`). */
  let searchable: (SearchItem & { skills: string[] })[] = [];
  let down = false;
  let queued: Response | null = null;
  let nextId = 1;
  const quizzes = new Map<string, FakeQuiz>();
  const attempts = new Map<string, FakeAttempt>();
  let expireNextSubmit = false;
  const tasks = new Map<string, FakeTask>();
  /** What the next checks answer, in order (a CheckResult, or an error code). */
  const checks: (CheckResult | { error: string; status: number })[] = [];

  function startTask(task: FakeTask, language: ContentLanguage): Attempt {
    const now = new Date();
    const view: TaskView = {
      ...task[language],
      template_repo: task.template_repo,
      template_url: `https://github.com/${task.template_repo}`,
      student_files: task.student_files,
      hours: 1,
      test_count: task.summary.question_count,
      repo: null,
      last_check: null,
      checked_at: null,
    };
    return {
      id: `attempt-${nextId++}`,
      assessment_id: task.summary.id,
      skill_id: task.summary.skill_id,
      format: "practical_task",
      content_language: language,
      state: "in_progress",
      started_at: now.toISOString(),
      deadline_at: new Date(now.getTime() + 7 * 86_400_000).toISOString(),
      server_now: now.toISOString(),
      time_limit_seconds: 7 * 86_400,
      pass_mark: task.summary.question_count,
      questions: [],
      task: view,
      result: null,
    };
  }

  /** The assessment endpoints (backend/app/api/assessments.py), graded like the server. */
  function handleAssessments(method: string, path: string, body: unknown): Response {
    if (!loggedIn) return error(401, "not_authenticated");
    const list = /^\/assessments\?skill_id=([^&]+)$/.exec(path);
    if (list && method === "GET") {
      const skill = decodeURIComponent(list[1] ?? "");
      const quiz = quizzes.get(skill);
      const task = tasks.get(skill);
      return json([task?.summary, quiz?.summary].filter(Boolean));
    }
    const start = /^\/assessments\/([^/]+)\/attempts$/.exec(path);
    if (start && method === "POST") {
      const task = [...tasks.values()].find((t) => t.summary.id === start[1]);
      if (task) {
        const open = [...attempts.values()].find(
          (a) => a.attempt.assessment_id === task.summary.id && a.attempt.state === "in_progress",
        );
        if (open) return json(open.attempt);
        const language = (body as { content_language: ContentLanguage }).content_language;
        const attempt = startTask(task, language);
        attempts.set(attempt.id, { attempt, quiz: null });
        return json(attempt, 201);
      }
      const quiz = [...quizzes.values()].find((q) => q.summary.id === start[1]);
      if (!quiz) return error(404, "not_found");
      const open = [...attempts.values()].find(
          (a) => a.quiz === quiz && a.attempt.state === "in_progress",
      );
      if (open) return json(open.attempt);
      const language = (body as { content_language: ContentLanguage }).content_language;
      const now = new Date();
      const limit = quiz.summary.time_limit_seconds;
      const attempt: Attempt = {
        id: `attempt-${nextId++}`,
        assessment_id: quiz.summary.id,
        skill_id: quiz.summary.skill_id,
        format: "quiz",
        content_language: language,
        state: "in_progress",
        started_at: now.toISOString(),
        deadline_at: new Date(now.getTime() + limit * 1000).toISOString(),
        server_now: now.toISOString(),
        time_limit_seconds: limit,
        pass_mark: quiz.summary.pass_mark,
        task: null,
        questions: quiz.questions.map((q, i) => ({
          id: q.id,
          position: i + 1,
          difficulty: q.difficulty,
          prompt: q[language].prompt,
          options: q[language].options,
          chosen_option: null,
          correct: null,
          explanation: null,
        })),
        result: null,
      };
      attempts.set(attempt.id, { attempt, quiz });
      return json(attempt, 201);
    }
    const one = /^\/assessments\/attempts\/([^/]+)$/.exec(path);
    if (one && method === "GET") {
      const found = attempts.get(one[1] ?? "");
      return found ? json(found.attempt) : error(404, "not_found");
    }
    const checkPath = /^\/assessments\/attempts\/([^/]+)\/check$/.exec(path);
    if (checkPath && method === "POST") {
      const found = attempts.get(checkPath[1] ?? "");
      if (!found?.attempt.task) return error(404, "not_found");
      const next = checks.shift();
      if (!next) throw new Error("no check result queued (use queueChecks)");
      if ("error" in next) return error(next.status, next.error);
      const { attempt } = found;
      if (!attempt.task) return error(404, "not_found");
      attempt.task = {
        ...attempt.task,
        repo: (body as { repo: string }).repo,
        last_check: next,
        checked_at: new Date().toISOString(),
      };
      if (next.state === "passed") {
        attempt.state = "finished";
        attempt.result = {
          score: attempt.pass_mark,
          max_score: attempt.pass_mark,
          passed: true,
          incomplete: false,
          finished_at: new Date().toISOString(),
          next_attempt_at: null,
        };
      }
      return json(attempt);
    }
    const submit = /^\/assessments\/attempts\/([^/]+)\/submit$/.exec(path);
    if (submit && method === "POST") {
      const found = attempts.get(submit[1] ?? "");
      if (!found) return error(404, "not_found");
      if (found.attempt.state === "finished") return error(409, "attempt_finished");
      const answers = (body as { answers: { question_id: string; option: number }[] }).answers;
      const late = expireNextSubmit;
      expireNextSubmit = false;
      grade(found as FakeAttempt & { quiz: FakeQuiz }, new Map(answers.map((a) => [a.question_id, a.option])), late);
      return late ? error(409, "assessment_expired") : json(found.attempt);
    }
    return error(404, "not_found");
  }

  function grade({ attempt, quiz }: FakeAttempt & { quiz: FakeQuiz }, chosen: Map<string, number>, late: boolean) {
    const language = attempt.content_language;
    attempt.questions = attempt.questions.map((q) => {
      const key = quiz.questions.find((k) => k.id === q.id);
      const option = chosen.get(q.id) ?? null;
      return {
        ...q,
        chosen_option: option,
        correct: option === key?.answer,
        explanation: key?.[language].explanation ?? null,
      };
    });
    const score = attempt.questions.filter((q) => q.correct).length;
    const passed = !late && score >= attempt.pass_mark;
    attempt.state = "finished";
    attempt.result = {
      score,
      max_score: attempt.questions.length,
      passed,
      incomplete: late,
      finished_at: new Date().toISOString(),
      next_attempt_at: passed ? null : new Date(Date.now() + 86_400_000).toISOString(),
    };
  }

  function addUser(
    email: string,
    password: string,
    language: Language = "en",
  ): User {
    const user = {
      id: `id-${accounts.size + 1}`,
      email,
      preferred_language: language,
      is_platform_admin: false,
      email_verified: false,
    };
    accounts.set(email, {
      user,
      password,
      display_name: null,
      headline: null,
      lists: { education: [], experience: [], projects: [] },
      sources: [],
      consentedAt: null,
      githubUsername: null,
      runs: [],
      nextRun: null,
      skills: [],
      matches: [],
      roles: [],
      matchesTo: [],
      buildsTo: [],
      relations: { groups: [], relations: [] },
      attemptsConsentAt: null,
      notifications: [],
      notificationPreferences: { match_alerts: true, weekly_digest: false },
      report: null,
      nextCommit: { suggestion: null, reason: "no_repos" },
    });
    return user;
  }

  async function handle(
    url: string,
    init: RequestInit = {},
  ): Promise<Response> {
    const method = init.method ?? "GET";
    const path = url.replace(/^\/api/, "");
    // A FormData body (file uploads) has no JSON: the fake endpoints don't read it.
    const body = (
      init.body && !(init.body instanceof FormData) ? JSON.parse(String(init.body)) : {}
    ) as Body;
    calls.push(`${method} ${path}`);
    bodies.push(body);
    if (down) throw new TypeError("Failed to fetch");
    if (queued) {
      const answer = queued;
      queued = null;
      return answer;
    }

    if (recruiting.owns(path)) return recruiting.handle(method, path, body, loggedIn?.user ?? null);
    if (path.startsWith("/assessments")) return handleAssessments(method, path, body);
    if (path.startsWith("/notifications")) {
      if (path === "/notifications/unsubscribe" && method === "POST") {
        return body.token === "good"
          ? new Response(null, { status: 204 })
          : error(400, "invalid_or_expired_link");
      }
      if (!loggedIn) return error(401, "not_authenticated");
      const account = loggedIn;
      if (path === "/notifications" && method === "GET") {
        return json({
          items: account.notifications,
          unread: account.notifications.filter((n) => !n.read).length,
        });
      }
      if (path === "/notifications/read" && method === "POST") {
        account.notifications = account.notifications.map((n) => ({ ...n, read: true }));
        return new Response(null, { status: 204 });
      }
      if (path === "/notifications/preferences") {
        if (method === "PUT") account.notificationPreferences = body as unknown as typeof account.notificationPreferences;
        return json(account.notificationPreferences);
      }
      return error(404, "not_found");
    }
    if (path === "/profile/attempts-sharing") {
      if (!loggedIn) return error(401, "not_authenticated");
      if (method === "PUT") {
        loggedIn.attemptsConsentAt = body.consent ? new Date().toISOString() : null;
      }
      return json({ consented_at: loggedIn.attemptsConsentAt });
    }
    if (path.startsWith("/opportunities/search")) {
      if (!loggedIn) return error(401, "not_authenticated");
      const query = new URL(path, "http://fake").searchParams;
      const has = (text: string | null, words: string) =>
        words.toLowerCase().split(/\s+/).every((w) => (text ?? "").toLowerCase().includes(w));
      const found = searchable.filter(
        (p) =>
          (!query.get("q") || has(`${p.title} ${p.organization}`, query.get("q") ?? "")) &&
          (!query.get("skill") || p.skills.includes(query.get("skill") ?? "")) &&
          (!query.get("location") || has(p.location, query.get("location") ?? "")) &&
          (!query.get("work_mode") || p.work_mode === query.get("work_mode")) &&
          (!query.get("kind") || p.kind === query.get("kind")) &&
          (!query.get("language") || p.language === query.get("language")) &&
          (!query.get("category") || p.category === query.get("category")),
      );
      const page = Number(query.get("page") ?? 1);
      const size = Number(query.get("page_size") ?? 20);
      const items = found.slice((page - 1) * size, page * size).map(({ skills, ...item }) => {
        void skills;
        return item;
      });
      return json({ items, total: found.length, page, page_size: size });
    }
    if (path.startsWith("/organizations") || path.startsWith("/admin"))
      return orgs.handle(method, path, body, loggedIn?.user ?? null);
    if (privacy.owns(path)) return privacy.handle(method, path, body, loggedIn?.user ?? null);
    if (plans.owns(path)) return plans.handle(method, path, body, loggedIn?.user ?? null);
    if (newSources.owns(path)) return newSources.handle(method, path, body, loggedIn ?? null);

    const sourcePath = /^\/sources\/([^/]+)$/.exec(path);
    if (sourcePath && method === "DELETE") {
      if (!loggedIn) return error(401, "not_authenticated");
      const before = loggedIn.sources.length;
      loggedIn.sources = loggedIn.sources.filter(
        (source) => source.id !== sourcePath[1],
      );
      if (loggedIn.sources.length === before) return error(404, "not_found");
      return new Response(null, { status: 204 });
    }

    if (
      path === "/skills" ||
      path === "/skills/build" ||
      path.startsWith("/skills/")
    ) {
      if (!loggedIn) return error(401, "not_authenticated");
      if (path === "/skills" && method === "GET") return json(loggedIn.skills);
      if (path === "/skills/relations" && method === "GET")
        return json(loggedIn.relations);
      if (path === "/skills/build" && method === "POST") {
        loggedIn.skills = structuredClone(loggedIn.buildsTo);
        return json(loggedIn.skills);
      }
      const id = decodeURIComponent(path.slice("/skills/".length));
      const skill = loggedIn.skills.find((s) => s.id === id);
      if (method === "PATCH" && skill) {
        const change = JSON.parse(String(init.body)) as Partial<Skill>;
        Object.assign(skill, change);
        if (skill.note === "") skill.note = null;
        return json(skill);
      }
      return error(404, "not_found");
    }

    if (path === "/roles") {
      return loggedIn ? json(loggedIn.roles) : error(401, "not_authenticated");
    }
    if (path === "/matches" || path.startsWith("/matches/")) {
      if (!loggedIn) return error(401, "not_authenticated");
      if (path === "/matches" && method === "GET")
        return json(loggedIn.matches.map(summary));
      if (path === "/matches" && method === "POST") {
        loggedIn.matches = structuredClone(loggedIn.matchesTo);
        return json(loggedIn.matches.map(summary));
      }
      const agentRun = /^\/matches\/([^/]+)\/agent-run$/.exec(path);
      if (agentRun && method === "POST") {
        if (loggedIn.runs.some((r) => r.status === "running"))
          return error(409, "run_already_active");
        if (!loggedIn.nextRun) return error(404, "not_found");
        const started = structuredClone(loggedIn.nextRun);
        loggedIn.runs.push(started);
        loggedIn.nextRun = null;
        return json({ id: started.id }, 202);
      }
      const id = decodeURIComponent(path.slice("/matches/".length));
      const match = loggedIn.matches.find((m) => m.opportunity.id === id);
      return match && method === "GET" ? json(match) : error(404, "not_found");
    }

    if (path === "/runs" && method === "POST") {
      if (!loggedIn) return error(401, "not_authenticated");
      if (loggedIn.runs.some((r) => r.status === "running"))
        return error(409, "run_already_active");
      if (!loggedIn.nextRun) return error(404, "unknown_workflow");
      const started = structuredClone(loggedIn.nextRun);
      loggedIn.runs.push(started);
      loggedIn.nextRun = null;
      if (started.workflow === "find_internships") {
        const {
          id,
          status,
          stop_reason,
          error,
          language,
          started_at,
          finished_at,
        } = started;
        loggedIn.report = {
          run: {
            id,
            status,
            stop_reason,
            error,
            language,
            started_at,
            finished_at,
            agents_reached: [],
          },
          report: null,
        };
      }
      return json({ id: started.id }, 202);
    }

    if (path === "/next-commit" && method === "GET") {
      if (!loggedIn) return error(401, "not_authenticated");
      return json(loggedIn.nextCommit);
    }

    if (path === "/report" && method === "GET") {
      if (!loggedIn) return error(401, "not_authenticated");
      return loggedIn.report ? json(loggedIn.report) : error(404, "not_found");
    }

    const runPath = /^\/runs\/([^/]+)$/.exec(path);
    if (runPath && method === "GET") {
      if (!loggedIn) return error(401, "not_authenticated");
      const run = loggedIn.runs.find(
        (r) => r.id === decodeURIComponent(runPath[1] ?? ""),
      );
      return run ? json(run) : error(404, "not_found");
    }

    const entryPath = ENTRY_PATH.exec(path);
    if (entryPath) {
      if (!loggedIn) return error(401, "not_authenticated");
      return entries(
        loggedIn,
        method,
        entryPath[1] as EntryKind,
        entryPath[2],
        body,
      );
    }

    switch (`${method} ${path}`) {
      case "GET /auth/me":
        return loggedIn ? json(loggedIn.user) : error(401, "not_authenticated");
      case "POST /auth/signup": {
        if (accounts.has(body.email)) return error(409, "email_taken");
        addUser(body.email, body.password, body.preferred_language);
        loggedIn = accounts.get(body.email) ?? null;
        return json(loggedIn?.user, 201);
      }
      case "POST /auth/login": {
        const account = accounts.get(body.email);
        if (!account || account.password !== body.password) {
          return error(401, "invalid_credentials");
        }
        loggedIn = account;
        return json(account.user);
      }
      case "POST /auth/logout":
        loggedIn = null;
        return new Response(null, { status: 204 });
      // M13.9: the token "good" works once; anything else is a used or expired link.
      case "POST /auth/forgot-password":
        return json({ status: "sent_if_account_exists" }, 202);
      case "POST /auth/reset-password":
      case "POST /auth/verify-email": {
        if (body.token !== "good" || usedTokens.has(path)) {
          return error(400, "invalid_or_expired_link");
        }
        usedTokens.add(path);
        if (path === "/auth/verify-email" && loggedIn) loggedIn.user.email_verified = true;
        return new Response(null, { status: 204 });
      }
      case "POST /auth/verify-email/send":
        if (!loggedIn) return error(401, "not_authenticated");
        if (loggedIn.user.email_verified) return error(409, "already_verified");
        return json({ status: "sent" }, 202);
      case "GET /profile":
        return loggedIn
          ? json(profileOf(loggedIn))
          : error(401, "not_authenticated");
      case "PATCH /profile": {
        if (!loggedIn) return error(401, "not_authenticated");
        if ("preferred_language" in body) {
          loggedIn.user = {
            ...loggedIn.user,
            preferred_language: body.preferred_language,
          };
        }
        if ("display_name" in body) loggedIn.display_name = body.display_name;
        if ("headline" in body) loggedIn.headline = body.headline;
        return json(profileOf(loggedIn));
      }
      case "GET /sources":
        return loggedIn
          ? json(loggedIn.sources)
          : error(401, "not_authenticated");
      case "GET /profile/github-consent":
      case "PUT /profile/github-consent": {
        if (!loggedIn) return error(401, "not_authenticated");
        if (method === "PUT") loggedIn.consentedAt ??= "2026-11-26T10:00:00Z";
        return json({
          consented_at: loggedIn.consentedAt,
          github_username: loggedIn.githubUsername,
        });
      }
      case "DELETE /profile/github-consent":
        if (!loggedIn) return error(401, "not_authenticated");
        loggedIn.consentedAt = null;
        loggedIn.githubUsername = null;
        loggedIn.sources = loggedIn.sources.filter(
          (source) => source.kind !== "github_repo",
        );
        return new Response(null, { status: 204 });
      case "POST /sources/github": {
        if (!loggedIn) return error(401, "not_authenticated");
        if (!loggedIn.consentedAt) return error(403, "github_consent_required");
        if (body.username === "nobody-here")
          return error(404, "github_user_not_found");
        const repos = ["shop-api", "notes"].map((name) => ({
          id: `repo-${name}`,
          kind: "github_repo" as const,
          title: `${body.username}/${name}`,
          language: "en" as const,
          url: `https://github.com/${body.username}/${name}`,
          created_at: "2026-11-26T10:00:00Z",
        }));
        loggedIn.githubUsername = body.username;
        loggedIn.sources = [
          ...repos,
          ...loggedIn.sources.filter((source) => source.kind !== "github_repo"),
        ];
        return json(repos);
      }
      case "POST /sources/github/repo": {
        if (!loggedIn) return error(401, "not_authenticated");
        if (!loggedIn.githubUsername) return error(409, "github_username_required");
        const added = {
          id: `repo-${body.repo}`,
          kind: "github_repo" as const,
          title: body.repo as string,
          language: "en" as const,
          url: `https://github.com/${body.repo}`,
          repo: {
            added_by_user: true,
            owned: false,
            is_fork: false,
            commits: { by_user: 12, total: 40 },
            code_files: 9,
            code_files_by_user: 4,
            ai_credit: null,
          },
          created_at: "2026-12-23T10:00:00Z",
        };
        loggedIn.sources = [...loggedIn.sources, added];
        return json(added);
      }
      case "POST /auth/password":
        if (!loggedIn) return error(401, "not_authenticated");
        if (body.current_password !== loggedIn.password)
          return error(403, "wrong_password");
        loggedIn.password = body.new_password;
        return new Response(null, { status: 204 });
      default:
        return error(404, "not_found");
    }
  }

  function profileOf(account: Account) {
    return {
      display_name: account.display_name,
      headline: account.headline,
      preferred_language: account.user.preferred_language,
      ...account.lists,
    };
  }

  function entries(
    account: Account,
    method: string,
    kind: EntryKind,
    id: string | undefined,
    body: Body,
  ): Response {
    const list = account.lists[kind];
    if (!id && method === "GET") return json(list);
    if (!id && method === "POST") {
      const entry: Entry = {
        ...body,
        id: `entry-${nextId++}`,
        position: list.length,
      };
      list.push(entry);
      return json(entry, 201);
    }
    const index = list.findIndex((entry) => entry.id === id);
    if (index < 0) return error(404, "not_found");
    if (method === "PUT") {
      const entry: Entry = {
        ...body,
        id: id ?? "",
        position: list[index]?.position ?? 0,
      };
      list[index] = entry;
      return json(entry);
    }
    if (method === "DELETE") {
      list.splice(index, 1);
      return new Response(null, { status: 204 });
    }
    return error(404, "not_found");
  }

  vi.stubGlobal("fetch", vi.fn(handle));

  return {
    addUser,
    calls,
    /** The JSON body of each call, in the same order as `calls`. */
    bodies,
    logIn(email: string) {
      loggedIn = accounts.get(email) ?? null;
    },
    get loggedIn() {
      return loggedIn?.user ?? null;
    },
    /** The account's saved profile lists, to check what the backend holds. */
    lists(email: string) {
      return accounts.get(email)?.lists;
    },
    /** Adds a source to the account, as an upload would. */
    addSource(email: string, source: SourceSummary) {
      accounts.get(email)?.sources.unshift(source);
    },
    /** Adds an agent run to the account (only its owner can open it). */
    /** Gives the account these skills now (`skills`) or after a build (`buildsTo`). */
    setSkills(email: string, skills: Skill[], buildsTo: Skill[] = skills) {
      const account = accounts.get(email);
      if (account) {
        account.skills = structuredClone(skills);
        account.buildsTo = structuredClone(buildsTo);
      }
    },
    /** The postings GET /opportunities/search searches, with the skills each asks for. */
    setSearchPostings(postings: (SearchItem & { skills: string[] })[]) {
      searchable = structuredClone(postings);
    },
    /** The account's notifications (M13.11). */
    setNotifications(email: string, items: NotificationItem[]) {
      const account = accounts.get(email);
      if (account) account.notifications = structuredClone(items);
    },
    /** Makes the account a platform admin (M13.8 moderation). */
    makePlatformAdmin(email: string) {
      const account = accounts.get(email);
      if (account) account.user.is_platform_admin = true;
    },
    /** Organizations and postings held by the pretend backend (M13.8). */
    organizations: orgs,
    /** Sharing setting, profile views and contact requests (M14.7), by user. */
    privacy,
    /** Plans and activation codes (M16.3). */
    plans,
    /** Certificates, portfolio, weekly update and profile history (M12.8). */
    newSources,
    /** Skill list, candidates, comparison and sent contact requests (M14.6). */
    recruiting,
    /** What GET /skills/relations gives this account. */
    setRelations(email: string, relations: SkillRelations) {
      const account = accounts.get(email);
      if (account) account.relations = structuredClone(relations);
    },
    /** Gives the account these roles (GET /roles, M21.1). */
    setRoles(email: string, roles: RoleFit[]) {
      const account = accounts.get(email);
      if (account) account.roles = structuredClone(roles);
    },
    /** Gives the account these matches now (`matches`) or after POST /matches (`matchesTo`). */
    setMatches(
      email: string,
      matches: MatchDetail[],
      matchesTo: MatchDetail[] = matches,
    ) {
      const account = accounts.get(email);
      if (account) {
        account.matches = structuredClone(matches);
        account.matchesTo = structuredClone(matchesTo);
      }
    },
    /** The account imported `username` after agreeing to an older consent text (M18.4). */
    setOldGitHubConsent(email: string, username: string) {
      const account = accounts.get(email);
      if (account) Object.assign(account, { consentedAt: null, githubUsername: username });
    },
    /** What GET /next-commit gives this account from now on. */
    setNextCommit(email: string, nextCommit: NextCommit) {
      const account = accounts.get(email);
      if (account) account.nextCommit = structuredClone(nextCommit);
    },
    /** What GET /report gives this account from now on (null: never run). */
    setReport(email: string, report: ReportView | null) {
      const account = accounts.get(email);
      if (account) account.report = structuredClone(report);
    },
    skillsOf(email: string) {
      return accounts.get(email)?.skills ?? [];
    },
    /** POST /runs will start this run (as given, usually `running`). */
    queueRun(email: string, run: Run) {
      const account = accounts.get(email);
      if (account) account.nextRun = structuredClone(run);
    },
    /** Changes a run, e.g. to make it finish while a page follows it. */
    updateRun(email: string, id: string, changes: Partial<Run>) {
      const run = accounts.get(email)?.runs.find((r) => r.id === id);
      if (run) Object.assign(run, changes);
    },
    addRun(email: string, run: Run) {
      accounts.get(email)?.runs.push(run);
    },
    sources(email: string) {
      return accounts.get(email)?.sources ?? [];
    },
    passwordOf(email: string) {
      return accounts.get(email)?.password;
    },
    /** This skill has this quiz (GET /assessments?skill_id=... lists it). */
    setQuiz(skillId: string, quiz: FakeQuiz) {
      quizzes.set(skillId, structuredClone(quiz));
    },
    /** This skill has this practical task (listed next to its quiz, if any). */
    setTask(skillId: string, task: FakeTask) {
      tasks.set(skillId, structuredClone(task));
    },
    /** What the next repo checks answer, in order: a check result, or `{error, status}`. */
    queueChecks(...results: (CheckResult | { error: string; status: number })[]) {
      checks.push(...structuredClone(results));
    },
    /** The next submission arrives "too late": stored as incomplete, refused with 409. */
    expireNextSubmit() {
      expireNextSubmit = true;
    },
    /** The next call (whatever it is) gets this answer instead. */
    answerNextWith(status: number, body: unknown) {
      queued = json(body, status);
    },
    /** From now on, every call fails as if the backend weren't running. */
    goDown() {
      down = true;
    },
  };
}
