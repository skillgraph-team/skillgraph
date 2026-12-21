/**
 * Web addresses from the backend (postings, sources, resources, GitHub runs) become links
 * only if they are http or https. Anything else (`javascript:`, `data:`) would run when
 * clicked; the backend already checks most of them, this is the second check.
 */

/** `text` if it is an http(s) address, else undefined (the link then goes nowhere). */
export function safeHttpUrl(text: string | null | undefined): string | undefined {
  if (!text) return undefined;
  try {
    const url = new URL(text);
    return url.protocol === "https:" || url.protocol === "http:" ? text : undefined;
  } catch {
    return undefined;
  }
}

export function isWebAddress(text: string): boolean {
  return safeHttpUrl(text) !== undefined;
}
