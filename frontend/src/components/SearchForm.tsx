/**
 * The search form (M13.7). It starts from `initial` (the filters in the page address);
 * the page remounts it (`key`) whenever the address changes, so it never needs syncing.
 * **Search** sends the filled filters (`onSearch`); **Clear the filters** sends empty ones.
 * The skill filter offers `skills`, the user's own shown skills.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { NO_FILTERS, type SearchFilters } from "../api/opportunities";
import type { Skill } from "../api/skills";
import { useSkillNames } from "../i18n/skillNames";

interface Props {
  initial: SearchFilters;
  skills: Skill[];
  onSearch(filters: SearchFilters): void;
}

export function SearchForm({ initial, skills, onSearch }: Props) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const id = useId();
  const [form, setForm] = useState<SearchFilters>(initial);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSearch(form);
  }

  const set = (field: keyof SearchFilters) => (value: string) =>
    setForm((current) => ({ ...current, [field]: value }));
  const field = (n: string) => `${id}-${n}`;

  function choice(n: keyof SearchFilters, label: string, options: [string, string][]) {
    return (
      <div className="field">
        <label htmlFor={field(n)}>{label}</label>
        <select id={field(n)} value={form[n]} onChange={(event) => set(n)(event.target.value)}>
          <option value="">{t("search.any")}</option>
          {options.map(([value, text]) => (
            <option key={value} value={value}>{text}</option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <form className="card stack" role="search" onSubmit={submit}>
      <div className="field">
        <label htmlFor={field("q")}>{t("search.q")}</label>
        <input id={field("q")} type="search" dir="auto" maxLength={200} value={form.q}
          aria-describedby={field("q-hint")} onChange={(event) => set("q")(event.target.value)} />
        <p className="hint" id={field("q-hint")}>{t("search.q_hint")}</p>
      </div>
      {choice("skill", t("search.skill"), skills.map((s) => [s.skill_id, name(s)]))}
      <div className="field">
        <label htmlFor={field("location")}>{t("search.location")}</label>
        <input id={field("location")} dir="auto" maxLength={100} value={form.location}
          onChange={(event) => set("location")(event.target.value)} />
      </div>
      {choice("work_mode", t("search.work_mode"), [
        ["remote", t("search.work_modes.remote")],
        ["hybrid", t("search.work_modes.hybrid")],
        ["on_site", t("search.work_modes.on_site")],
      ])}
      {choice("kind", t("search.kind"), [
        ["internship", t("search.kinds.internship")],
        ["job", t("search.kinds.job")],
      ])}
      {choice("language", t("search.language"), [
        ["en", t("search.languages.en")],
        ["fr", t("search.languages.fr")],
      ])}
      {choice("category", t("search.category"), [
        ["strong", t("matches.category.strong")],
        ["partial", t("matches.category.partial")],
        ["weak", t("matches.category.weak")],
      ])}
      <div className="buttons">
        <button className="primary" type="submit">{t("search.submit")}</button>
        <button type="button" onClick={() => onSearch(NO_FILTERS)}>
          {t("search.clear")}
        </button>
      </div>
    </form>
  );
}
