/**
 * The menu's small line icons (D-047): 16 px, drawn with the text colour, hidden from
 * screen readers (the link's text names it). One path set per menu entry.
 */

const PATHS: Record<string, string> = {
  home: "M2.5 7.5 8 3l5.5 4.5V13.5h-11z",
  profile: "M8 8a2.75 2.75 0 1 0 0-5.5A2.75 2.75 0 0 0 8 8zm-5 5.5c.4-2.6 2.5-4 5-4s4.6 1.4 5 4",
  sources: "M4 2h5.5L12.5 5v8.5h-8.5zM9.5 2v3h3",
  skills: "M4.5 12.5a1.75 1.75 0 1 0 0-.01zM11.5 5a1.75 1.75 0 1 0 0-.01zM11.5 13a1.75 1.75 0 1 0 0-.01zM6 11.2 10 6.3M6.2 12.2h3.6",
  matches: "M2.5 5.5h11v8h-11zM6 5.5v-2h4v2M2.5 9h11",
  report: "M3.5 13.5V8.5M8 13.5V3.5M12.5 13.5V10",
  privacy: "M8 2.5 3 4.5v3.5c0 3 2.2 5 5 5.5 2.8-.5 5-2.5 5-5.5V4.5z",
  plan: "M2.5 4.5h11v8h-11zM2.5 7.5h11",
  organizations: "M3 13.5V3.5h6v10M9 6.5h4v7M2 13.5h12M5 6h2M5 9h2",
  notifications: "M4 11V7.5a4 4 0 0 1 8 0V11l1 1.5H3zM6.5 13.5a1.5 1.5 0 0 0 3 0",
  moderation: "M8 2.5l5 2v3.5c0 3-2.2 5-5 5.5-2.8-.5-5-2.5-5-5.5V4.5zM6 8l1.5 1.5L10.5 6.5",
  logout: "M9.5 4V2.5h-6.5v11h6.5V12M7 8h7M11.5 5.5 14 8l-2.5 2.5",
};

export function NavIcon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg
      className="nav-icon"
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}

/** The SkillGraph mark: three linked nodes on an indigo tile. */
export function BrandMark() {
  return (
    <svg className="brand-mark" width="28" height="28" viewBox="0 0 28 28" aria-hidden="true" focusable="false">
      <rect width="28" height="28" rx="8" fill="var(--color-primary)" />
      <circle cx="9" cy="18.5" r="3" fill="var(--color-on-primary)" />
      <circle cx="19" cy="9" r="3" fill="var(--color-on-primary)" />
      <circle cx="19.5" cy="19.5" r="2.25" fill="var(--color-primary-soft)" />
      <path d="M11 16.5 17 11M11.5 19l5.8.4" stroke="var(--color-on-primary)" strokeWidth="1.5" />
    </svg>
  );
}
