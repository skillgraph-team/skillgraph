/**
 * Colour contrast of the design tokens (M16.6, WCAG 2.2 AA): every pair of text and
 * background the shared classes use must reach 4.5:1 (normal text), and focus rings and
 * borders that carry meaning 3:1. Read from tokens.css, so a token change that breaks
 * contrast fails here. Charts are checked against white at 3:1 (graphics, WCAG 1.4.11).
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "tokens.css"), "utf-8");
const token = (name: string): string => {
  const match = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(css);
  if (!match?.[1]) throw new Error(`no token --${name}`);
  return match[1];
};

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const linear = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * linear(r!) + 0.7152 * linear(g!) + 0.0722 * linear(b!);
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

const TEXT: [string, string][] = [
  ["color-text", "color-bg"],
  ["color-text", "color-surface"],
  ["color-text", "color-surface-sunken"],
  ["color-text-muted", "color-bg"],
  ["color-text-muted", "color-surface"],
  ["color-text-muted", "color-surface-sunken"],
  ["color-link", "color-surface"],
  ["color-link", "color-bg"],
  ["color-on-primary", "color-primary"],
  ["color-on-primary", "color-primary-hover"],
  ["color-primary", "color-primary-soft"],
  ["color-on-danger", "color-danger"],
  ["color-on-danger", "color-danger-hover"],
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
const GRAPHICS: [string, string][] = [
  ["color-focus", "color-surface"],
  ["color-focus", "color-bg"],
  ["color-border-strong", "color-surface"], // form field edges
  ["color-border-strong", "color-bg"],
  ["chart-demonstrated", "color-surface"],
  ["chart-assessed", "color-surface"],
];

describe("token contrast", () => {
  it.each(TEXT)("text %s on %s reaches 4.5:1", (fg, bg) => {
    expect(contrast(token(fg), token(bg))).toBeGreaterThanOrEqual(4.5);
  });
  it.each(GRAPHICS)("%s on %s reaches 3:1", (fg, bg) => {
    expect(contrast(token(fg), token(bg))).toBeGreaterThanOrEqual(3);
  });
});
