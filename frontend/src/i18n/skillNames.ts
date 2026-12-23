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

/** Unicode's invisible left-to-right mark. */
const LRM = "\u200e";

/**
 * A Latin name that starts or ends with a sign (C#, C++, .NET) as Arabic text shows it
 * right: without the marks the sign jumps to the other side ("#C").
 */
function inArabicText(name: string) {
  if (/\p{Script=Arabic}/u.test(name)) return name;
  return /^[^\p{L}\p{N}]|[^\p{L}\p{N}]$/u.test(name) ? `${LRM}${name}${LRM}` : name;
}

/**
 * `name(skill)`: one name; `list(skills)`: several, joined; `join(texts)`: the
 * same for ready texts; `plain(skill)`: the name
 * without direction marks, to compare with what the user types.
 */
export function useSkillNames() {
  const language = useInterfaceLanguage();
  const plain = (skill: Named) => skill.names[language] || skill.names.en;
  const name = (skill: Named) =>
    language === "ar" ? inArabicText(plain(skill)) : plain(skill);
  const join = (texts: string[]) =>
    new Intl.ListFormat(language, { type: "conjunction" }).format(texts);
  const list = (skills: Named[]) => join(skills.map(name));
  return { name, list, join, plain };
}

export function useSkillList() {
  return useSkillNames().list;
}
