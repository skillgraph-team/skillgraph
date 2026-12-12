/**
 * No cookies or scripts from other companies (M16.8): the page loads nothing from
 * another domain. Checks the HTML shell, every stylesheet and every module for an
 * absolute URL that would be loaded (script, stylesheet, font, image, `fetch`), and for
 * the usual trackers by name. Links a person clicks (an `href` in a page, a resource's
 * url from the API) aren't loads, so they're allowed.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "..", "..");

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(tsx?|css)$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

const TRACKERS =
  /googletagmanager|google-analytics|gtag\(|hotjar|segment\.(com|io)|mixpanel|facebook\.net|doubleclick|plausible|matomo/i;
const LOADED_URL =
  /(src|href)=["']https?:\/\/|@import\s+(url\()?["']?https?:\/\/|url\(["']?https?:\/\/|fetch\(["'`]https?:\/\//i;

describe("no third-party loads", () => {
  it("the HTML shell loads only our own files", () => {
    const html = readFileSync(join(ROOT, "index.html"), "utf-8");
    expect(html).not.toMatch(/<(script|link|img|iframe)[^>]+(src|href)=["']https?:\/\//i);
    expect(html).not.toMatch(TRACKERS);
  });

  it("no stylesheet or module loads from another domain or names a tracker", () => {
    const offenders = files(join(ROOT, "src")).filter((path) => {
      const text = readFileSync(path, "utf-8");
      return LOADED_URL.test(text) || TRACKERS.test(text);
    });
    expect(offenders).toEqual([]);
  });
});
