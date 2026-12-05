/**
 * Self-tests (backend/app/api/assessments.py, M11.4): list a skill's quizzes, start an
 * attempt, read it back, submit the answers. Grading and the clock are on the server;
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
  questions: AttemptQuestion[];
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
