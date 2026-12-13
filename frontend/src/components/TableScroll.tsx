/**
 * A table that may be wider than a phone screen (M16.6): it scrolls sideways inside this
 * box instead of widening the page. The box can be reached with Tab and scrolled with the
 * arrow keys, and is named after the table for screen readers.
 */
import type { ReactNode } from "react";

export function TableScroll({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="table-scroll" tabIndex={0} role="group" aria-label={label}>
      {children}
    </div>
  );
}
