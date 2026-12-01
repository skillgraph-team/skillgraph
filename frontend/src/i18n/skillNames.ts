/**
 * Skill names in the interface language. The backend sends each skill's names in en / fr
 * / ar (`names`); these hooks pick the one for the current language and join several
 * the way that language lists things ("A, B and C", « A, B et C », «A وB وC»).
 */
import { useTranslation } from "react-i18next";

import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "./languages";

interface Named {
  names: { en: string; fr: string; ar: string };
}

export function useInterfaceLanguage() {
  const { i18n } = useTranslation();
  return (
    LANGUAGE_CODES.find((code) => code === i18n.resolvedLanguage) ??
    DEFAULT_LANGUAGE
  );
}

/** `name(skill)`: one name; `list(skills)`: several, joined. */
export function useSkillNames() {
  const language = useInterfaceLanguage();
  const name = (skill: Named) => skill.names[language] || skill.names.en;
  const list = (skills: Named[]) =>
    new Intl.ListFormat(language, { type: "conjunction" }).format(
      skills.map(name),
    );
  return { name, list };
}

export function useSkillList() {
  return useSkillNames().list;
}
