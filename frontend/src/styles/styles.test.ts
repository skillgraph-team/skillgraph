/**
 * Tests for the design system's CSS (M10.7, D-039):
 * - every text colour on the background it's used on passes WCAG AA contrast (4.5:1);
 * - no stylesheet uses left/right properties, so Arabic mirrors by itself.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");

function cssFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return cssFiles(path);
    return entry.name.endsWith(".css") ? [path] : [];
  });
}

/** `--name: #rrggbb;` pairs from tokens.css. */
function tokens(): Record<string, string> {
  const css = readFileSync(join(__dirname, "tokens.css"), "utf-8");
  const found: Record<string, string> = {};
  for (const [, name, hex] of css.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) {
    if (name && hex) found[name] = hex;
  }
  return found;
}

function luminance(hex: string): number {
  const channel = (i: number) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
}

function contrast(a: string, b: string): number {
  const light = Math.max(luminance(a), luminance(b));
  const dark = Math.min(luminance(a), luminance(b));
  return (light + 0.05) / (dark + 0.05);
}

/** [text, background]: every pair the stylesheets put together. */
const PAIRS: [string, string][] = [
  ["color-text", "color-bg"],
  ["color-text", "color-surface"],
  ["color-text-muted", "color-bg"],
  ["color-text-muted", "color-surface"],
  ["color-link", "color-bg"],
  ["color-link", "color-surface"],
  ["color-on-primary", "color-primary"],
  ["color-on-primary", "color-primary-hover"],
  ["color-primary", "color-surface"],
  ["color-on-danger", "color-danger"],
  ["color-danger", "color-surface"],
  ["color-danger", "color-danger-soft"],
  ["color-success", "color-success-soft"],
  ["color-info", "color-info-soft"],
  ["color-nav-text", "color-nav-bg"],
  ["color-nav-active", "color-nav-bg"],
  ["status-assessed", "status-assessed-soft"],
  ["status-demonstrated", "status-demonstrated-soft"],
  ["status-demonstrated", "color-surface"], // "described on your CV" (D-050)
  ["status-claimed", "status-claimed-soft"],
  ["status-unverified", "status-unverified-soft"],
  ["match-strong", "color-surface"],
  ["match-partial", "color-surface"],
  ["match-weak", "color-surface"],
];

describe("design tokens", () => {
  const colours = tokens();

  it.each(PAIRS)("%s on %s passes WCAG AA (4.5:1)", (text, background) => {
    const fore = colours[text];
    const back = colours[background];
    expect(fore, `--${text} is missing`).toBeDefined();
    expect(back, `--${background} is missing`).toBeDefined();
    expect(contrast(fore ?? "", back ?? "")).toBeGreaterThanOrEqual(4.5);
  });
});

describe("stylesheets", () => {
  const PHYSICAL =
    /(^|[\s;{])(margin|padding|border)-(left|right)\b|(^|[\s;{])(left|right)\s*:|text-align:\s*(left|right)|float:\s*(left|right)/m;

  it.each(cssFiles(SRC).map((path) => [path.slice(SRC.length + 1)]))(
    "%s uses logical properties only (no left/right)",
    (relative) => {
      const css = readFileSync(join(SRC, relative), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");
      expect(css).not.toMatch(PHYSICAL);
    },
  );
});
