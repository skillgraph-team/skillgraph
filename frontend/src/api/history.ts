/** Profile history (backend/app/api/profile_history.py; M12.7, M12.8, D-046). */
import { request } from "./client";

export type ChangeCause =
  | "rebuild"
  | "new_source"
  | "resync"
  | "assessment"
  | "correction";

export interface ProfileChange {
  id: string;
  build_id: string;
  skill_id: string;
  names: { en: string; fr: string; ar: string };
  change: "added" | "removed" | "changed";
  cause: ChangeCause;
  status_before: string | null;
  confidence_before: string | null;
  status_after: string | null;
  confidence_after: string | null;
  status_move: "up" | "down" | null;
  confidence_move: "up" | "down" | null;
  evidence: {
    type: string;
    source_id: string | null;
    judgement: string;
    reason_code: string;
  }[];
  created_at: string;
}

export interface HistoryPage {
  items: ProfileChange[];
  total: number;
  page: number;
  page_size: number;
}

export function getHistory(page = 1, pageSize = 20): Promise<HistoryPage> {
  return request<HistoryPage>(
    "GET",
    `/profile/history?page=${page}&page_size=${pageSize}`,
  );
}
