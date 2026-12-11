# Technical choices log

Moved here from `docs/DECISIONS.md` (one file per milestone; `other.md` for work not tied to one slice). Entry numbers never change.

The smaller choices made while building, so nobody has to guess why the code looks the way it does. If you're wondering "why is it done like this?", look here first.

**How to read it.** Entries are grouped by the slice that made them, oldest first. Each one has:
- a title that states the choice in one line,
- **What**: what was done, in plain words,
- **Why**: the reason,
- **Where**: the file or setting to look at,
- sometimes **Watch out**: a limitation or a step you may need to take.

Code comments cite entries by number (e.g. "T-033"), so numbers never change. To change a choice, add a new entry and mark the old one "Replaced by T-0xx".

**Adding an entry** (every slice does this when it finishes): copy the format below, use the next free number, and put it under a heading for your slice.

```
#### T-0xx · <the choice, in one line>
- **What:** ...
- **Why:** ...
- **Where:** `path/to/file`
```

---

