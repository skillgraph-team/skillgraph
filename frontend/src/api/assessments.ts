/**
 * Self-tests (backend/app/api/assessments.py, M11.4, M11.6): list a skill's quiz and
 * practical task, start an attempt, read it back, submit a quiz's answers, check a
 * practical task's GitHub repo. Grading and the clock are on the server;
 * the answer key never comes to the browser (a finished attempt only says whether each
 * chosen option was right). Taken alone, a quiz is practice: a pass counts as a claim
 * ("Self-tested"), never "assessed" (D-040).
 */
import { request } from "./client";

/** Questions come in English or French only (D-020). */
export type ContentLanguage = "en" | "fr";

export interface AssessmentSummary {
  id: string;
  skill_id: string;
  format: "quiz" | "practical_task";
  /** False when the question bank is too small to start. */
  available: boolean;
  question_count: number;
  time_limit_seconds: number;
  pass_mark: number;
  attempts_allowed: number;
  /** Attempts started in the last 30 days. */
  attempts_used: number;
  /** When the next attempt may start; null = now. */
  next_attempt_at: string | null;
  open_attempt_id: string | null;
  last_passed_at: string | null;
}

export interface AttemptQuestion {
  id: string;
  position: number;
  difficulty: "easy" | "medium" | "hard";
  /** In the attempt's content language; code is between backticks. */
  prompt: string;
  options: string[];
  /** The three fields below stay null until the attempt is finished. */
  chosen_option: number | null;
  correct: boolean | null;
  explanation: string | null;
}

/** One reading of the student's repo (backend/app/assessments/submission_check.py). */
export interface CheckResult {
  state: "waiting" | "checking" | "passed" | "failed";
  /** Why it isn't a pass (`files_changed`, `tests_failed`, ...), or GitHub's run status. */
  reason: string | null;
  commit: string | null;
  run_url: string | null;
  /** For `files_changed` / `forbidden_code`: which files. */
  files: string[];
}

/** A practical task, in the attempt's content language (M11.6). */
export interface TaskView {
  title: string;
  statement: string;
  template_repo: string;
  template_url: string;
  student_files: string[];
  hours: number;
  test_count: number;
  /** The repo last checked, `owner/name`. */
  repo: string | null;
  last_check: CheckResult | null;
  checked_at: string | null;
}

export interface AttemptResult {
  score: number;
  max_score: number;
  passed: boolean;
  /** Not submitted in time: never a pass. */
  incomplete: boolean;
  finished_at: string;
  next_attempt_at: string | null;
}

export interface Attempt {
  id: string;
  assessment_id: string;
  skill_id: string;
  format: "quiz" | "practical_task";
  content_language: ContentLanguage;
  state: "in_progress" | "finished";
  started_at: string;
  /** The deadline that counts, on the server's clock. */
  deadline_at: string;
  /** The server's clock when it answered, to correct the screen's timer. */
  server_now: string;
  time_limit_seconds: number;
  pass_mark: number;
  /** Quizzes only; empty for a practical task. */
  questions: AttemptQuestion[];
  /** Practical tasks only. */
  task: TaskView | null;
  result: AttemptResult | null;
}

export function listAssessments(skillId: string): Promise<AssessmentSummary[]> {
  return request("GET", `/assessments?skill_id=${encodeURIComponent(skillId)}`);
}

/** Starts an attempt, or gives back the one already open (same questions, same language). */
export function startAttempt(id: string, language: ContentLanguage): Promise<Attempt> {
  return request("POST", `/assessments/${encodeURIComponent(id)}/attempts`, {
    content_language: language,
  });
}

export function getAttempt(id: string): Promise<Attempt> {
  return request("GET", `/assessments/attempts/${encodeURIComponent(id)}`);
}

/** `answers`: question id → chosen option (0-based). Unanswered questions count as wrong. */
export function submitAttempt(id: string, answers: Record<string, number>): Promise<Attempt> {
  return request("POST", `/assessments/attempts/${encodeURIComponent(id)}/submit`, {
    answers: Object.entries(answers).map(([question_id, option]) => ({ question_id, option })),
  });
}

/** Reads the student's GitHub repo for a practical task attempt; a pass finishes it. */
export function checkAttempt(id: string, repo: string): Promise<Attempt> {
  return request("POST", `/assessments/attempts/${encodeURIComponent(id)}/check`, { repo });
}
