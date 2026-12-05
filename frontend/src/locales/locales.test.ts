/**
 * Checks on the three translation files (M9.6, docs/design/localization.md):
 * the same keys in all three, the same {{placeholders}} in each translation, no empty or
 * broken text, French spacing before ? ! ; : and Arabic punctuation in Arabic text.
 */
import { describe, expect, it } from "vitest";

import ar from "./ar.json";
import en from "./en.json";
import fr from "./fr.json";

type Tree = { [key: string]: string | Tree };

/** {"a": {"b": "x"}} -> {"a.b": "x"} */
function flatten(tree: Tree, prefix = "", into: Record<string, string> = {}) {
  for (const [key, value] of Object.entries(tree)) {
    if (typeof value === "string") into[prefix + key] = value;
    else flatten(value, `${prefix}${key}.`, into);
  }
  return into;
}

const EN = flatten(en);
const FR = flatten(fr);
const AR = flatten(ar);

/** The placeholders of one text, sorted: "{{count}} of {{total}}" -> "{{count}},{{total}}". */
function placeholders(text: string) {
  return (text.match(/\{\{\s*\w+\s*\}\}/g) ?? []).sort().join(",");
}

/** The text without its placeholders and links, which are never translated. */
function words(text: string) {
  return text.replace(/\{\{[^}]*\}\}/g, "").replace(/https?:\/\/\S+/g, "");
}

describe.each([
  ["fr", FR],
  ["ar", AR],
])("%s.json", (_language, other) => {
  it("has exactly the keys of en.json", () => {
    expect(Object.keys(other).sort()).toEqual(Object.keys(EN).sort());
  });

  it("keeps every placeholder of the English text", () => {
    const different = Object.keys(EN).filter(
      (key) => key in other && placeholders(other[key]!) !== placeholders(EN[key]!),
    );
    expect(different).toEqual([]);
  });

  it("has no empty text", () => {
    expect(Object.keys(other).filter((key) => !other[key]!.trim())).toEqual([]);
  });
});

describe.each([
  ["en", EN],
  ["fr", FR],
  ["ar", AR],
])("%s.json characters", (_language, texts) => {
  it("has no invisible control characters (a broken edit leaves them behind)", () => {
    // eslint-disable-next-line no-control-regex
    const broken = Object.keys(texts).filter((key) => /[\u0000-\u001f]/.test(texts[key]!));
    expect(broken).toEqual([]);
  });
});

describe("French typography", () => {
  it("puts a narrow no-break space (U+202F) before ? ! ; and :", () => {
    // A plain space, or no space at all after a letter, is wrong.
    const wrong = Object.entries(FR)
      .filter(([, text]) => /( |[\p{L}\p{N})])[?!;:](\s|$)/u.test(words(text)))
      .map(([key]) => key);
    expect(wrong).toEqual([]);
  });
});

describe("Arabic punctuation", () => {
  it("uses «،» «؛» «؟», not the Latin , ; ?", () => {
    const wrong = Object.entries(AR)
      .filter(([, text]) => /[,;?]/.test(words(text)))
      .map(([key]) => key);
    expect(wrong).toEqual([]);
  });
});
