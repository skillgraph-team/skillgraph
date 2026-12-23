/**
 * Picks up to `max` skills from the whole skill list by name (M14.6): a text field that
 * suggests names in the interface language (a datalist), an Add button, and the chosen
 * skills, each with a Remove button. Calls `onChange` with the chosen skill ids.
 */
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";

import type { SkillName } from "../api/matches";
import { useSkillNames } from "../i18n/skillNames";

interface Props {
  catalog: SkillName[];
  chosen: string[];
  max: number;
  onChange(chosen: string[]): void;
}

export function SkillPicker({ catalog, chosen, max, onChange }: Props) {
  const { t } = useTranslation();
  const { plain: name } = useSkillNames();
  const id = useId();
  const [text, setText] = useState("");
  const [unknown, setUnknown] = useState(false);

  function add() {
    const wanted = text.trim().toLowerCase();
    const found = catalog.find(
      (s) => name(s).toLowerCase() === wanted || s.skill_id === wanted,
    );
    if (!found) {
      setUnknown(true);
      return;
    }
    setUnknown(false);
    setText("");
    if (!chosen.includes(found.skill_id)) onChange([...chosen, found.skill_id]);
  }

  const named = (skillId: string) => {
    const skill = catalog.find((s) => s.skill_id === skillId);
    return skill ? name(skill) : skillId;
  };

  return (
    <div className="stack">
      <div className="field">
        <label htmlFor={`${id}-skill`}>{t("recruiting.skill_label")}</label>
        <input
          id={`${id}-skill`}
          list={`${id}-catalog`}
          value={text}
          disabled={chosen.length >= max}
          aria-invalid={unknown}
          aria-describedby={unknown ? `${id}-error` : undefined}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              add();
            }
          }}
        />
        <datalist id={`${id}-catalog`}>
          {catalog.map((s) => (
            <option key={s.skill_id} value={name(s)} />
          ))}
        </datalist>
        {unknown && (
          <p className="form-error" id={`${id}-error`}>{t("recruiting.unknown_skill")}</p>
        )}
      </div>
      <div className="buttons">
        <button type="button" disabled={chosen.length >= max || !text.trim()} onClick={add}>
          {t("recruiting.add")}
        </button>
      </div>
      {chosen.length > 0 && (
        <div className="buttons">
          {chosen.map((skillId) => (
            <button
              key={skillId}
              type="button"
              onClick={() => onChange(chosen.filter((c) => c !== skillId))}
            >
              {t("recruiting.remove", { skill: named(skillId) })}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
