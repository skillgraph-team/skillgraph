/** Skill names with a sign at an end keep it in place inside Arabic text. */
import { renderHook } from "@testing-library/react";
import { expect, test } from "vitest";

import { i18n } from ".";
import { useSkillNames } from "./skillNames";

const named = (en: string, ar = en) => ({ names: { en, fr: en, ar } });
const LRM = "\u200e";

test("Arabic marks the direction of Latin names that start or end with a sign", async () => {
  await i18n.changeLanguage("ar");
  const { name, list, plain } = renderHook(() => useSkillNames()).result.current;
  expect(name(named("C#"))).toBe(`${LRM}C#${LRM}`);
  expect(name(named(".NET"))).toBe(`${LRM}.NET${LRM}`);
  expect(name(named("Docker"))).toBe("Docker");
  expect(name(named("LLM", "النماذج (LLM)"))).toBe("النماذج (LLM)");
  expect(list([named("Bash"), named("C#")])).toContain(`C#${LRM}`);
  expect(plain(named("C#"))).toBe("C#");
});

test("the other languages show the name as it is", () => {
  const { name } = renderHook(() => useSkillNames()).result.current;
  expect(name(named("C#"))).toBe("C#");
});
