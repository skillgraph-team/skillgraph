# Assessments: what they are and what passing means

**Contract** (D-020, written in M11.1). **Owner: Rasen.** Changing a rule here needs a new D-entry approved by the owner.
Used by: the code-running decision (M11.2), the question bank (M11.3), the assessment tables and API (M11.4), the quiz and task screens (M11.5, M11.7), practical tasks (M11.6), assessment evidence (M11.8), the Assessment Agent (M11.9), and matching and recommendations (M11.10).

An **assessment** is a test a student takes inside SkillGraph to prove one skill. Passing it is the **only** way a skill reaches the **assessed** status, the top of the ladder in `docs/design/evidence-model.md` §4. This page says which tests exist, what passing means, how often a student can try, what an assessment can and can't prove, and how a result becomes evidence.

---

## 1. The two formats

| | **Quiz** | **Practical task** |
|---|---|---|
| What the student does | Answers multiple-choice questions against a timer | Writes a small program that must pass automated tests |
| Tests for | Knowing the skill: concepts, reading code, choosing the right tool | Using the skill: producing working code |
| Content | Drawn from the question bank (M11.3), written by people or drafted by the Assessment Agent and approved by a person (M11.9) | A task statement, starting files and hidden-from-editing tests (M11.6); where the code runs is D-021 (M11.2) |
| Graded by | The server, against the answer key the browser never sees (M11.4) | The automated tests, read back by the server (M11.6) |
| **Can make a skill `assessed`** | **Yes** | **Yes** |
| Shown as | "Assessed · quiz" | "Assessed · practical task" |

**Both formats can produce `assessed`** (D-020, option A). The screens always say **which format** did it, and the date (section 6). Passing both formats for the same skill gives two independent supporting links, so **high** confidence (section 5).

One assessment tests **one skill**. A practical task may *use* other skills (a REST API task uses Python), but it only creates evidence for the skill it's listed under.

---

## 2. What passing means

### Quiz
- **Questions:** 6, drawn at random from the skill's approved questions: 2 easy, 2 medium and 2 hard. With a larger bank, two attempts get different questions. The start time and the drawn questions are stored on the server when the attempt starts.
- **Time:** 90 seconds per question, so **9 minutes** for the whole quiz, counted by the server. The timer shown in the browser is only a display.
- **Pass:** **at least 5 of the 6** answers correct (≥ 80 %), submitted within the time.
- **Late or unfinished:** an attempt not submitted in time is **incomplete**. It is graded as not passed, whatever answers were saved.

### Practical task
- **Time:** **7 days** from starting the task to the last allowed submission. Each task also states how long it should take (usually 1–3 hours).
- **Pass:** **every test passes**, on the submitting student's own code, **and** the test files are unchanged from the task's originals. The exact check is M11.6's, depending on D-021.
- **Resubmitting:** allowed any number of times within the 7 days. The best result counts (one pass is a pass).
- **Not submitted within 7 days:** incomplete.

### Not passed
"Not passed", never "failed", on screen (term list, localization.md §5). The result page shows the score and, for a quiz, each question's explanation, so a student learns from it.

---

## 3. Attempts, waiting and expiry

| Rule | Quiz | Practical task |
|---|---|---|
| Wait after a result that isn't a pass | **24 hours** before the next attempt at the same assessment | **24 hours** after the 7-day window ends |
| Attempts in a rolling 30 days, per assessment | **3** | **2** (each with its 7-day window) |
| After a pass | No more attempts needed; retaking is allowed (it changes nothing unless the student wants a newer date) | Same |
| Errors as codes (M11.4) | `attempt_limit_reached`, `attempt_too_soon`, `assessment_expired` (submitted after the time) | Same |

**Results don't expire.** A pass stays evidence until the student deletes it or their account. The date is always shown next to it ("Assessed · quiz · March 2027"), so an employer can judge how recent it is. *Why:* a time limit would add a status that changes by itself overnight, which is hard to explain, for little gain while the product is young. This can be revisited with a new D-entry once real students use assessments.

---

## 4. What an assessment can and can't prove

Assessments are **not supervised**. Nobody watches the student, and SkillGraph doesn't use webcams, screen recording or browser locking. That would be invasive, costly and still easy to get around.

**What a pass shows:** that someone with access to this account answered the questions correctly within the time limit, or wrote code that passes the tests without changing them.

**What a pass doesn't show:** that the student did it alone, without notes, search engines or an AI assistant.

How the design limits cheating, without pretending to prevent it:
- **Random questions from a bank** that grows over time (M11.9), so answers can't simply be shared as a fixed list.
- **A tight time limit** (90 s a question), so looking up every answer is hard.
- **Grading on the server**: the answer key and the real clock never reach the browser (M11.4).
- **Unchanged tests and the student's own GitHub account** for practical tasks (M11.2, M11.6).
- **Limited attempts**, so guessing until passing isn't possible.

**What the interface says, in plain words** (translation keys added by M11.5):
- **Before starting:** "This assessment isn't supervised. It shows that the account holder completed it, not who did the work. Use only your own knowledge, so the result means something to you and to employers."
- **Next to an assessed skill:** "Assessed · quiz · March 2027", and on hover or in the details: "Passed an unsupervised SkillGraph quiz (5 of 6 correct)."

---

## 5. How a result becomes evidence

Every **finished** attempt (passed, not passed or incomplete) becomes one **evidence record** of type `assessment`, linked to the assessment's skill:

| Field (evidence-model §6) | Value |
|---|---|
| `type` | `assessment` |
| `source_id` | The **assessment** taken by this user: one source per user per assessment, not per attempt. All attempts at the same quiz share one source. |
| `quote` | No text from the student. A short fixed summary, like `repo_language`'s: `Quiz 5/6`, `Practical task: 12/12 tests`. Never translated. |
| `location` | `{"assessment_id", "attempt_id", "format": "quiz" \| "practical_task", "score", "max_score", "passed": true \| false, "incomplete": true \| false, "finished_at", "content_language": "en" \| "fr"}` |
| `language` | The content language the student chose (`en` or `fr`). |

The **link** is judged by the result alone, by the rules (`app/skills/judge.py`), never by an agent:

| Result | Judgement | Reason code |
|---|---|---|
| Passed | `supports` | `assessment_passed` |
| Not passed | `weak` | `assessment_failed` |
| Incomplete (time ran out, not submitted) | `weak` | `assessment_incomplete` (new) |

Then the existing rules do the rest, unchanged:
- **Status** (evidence-model §4): a supporting `assessment` link gives `assessed`.
- **Confidence** (§5): a supporting assessment link counts once per (source, type). Because the source is the assessment, passing the **same** quiz twice counts once. Passing a quiz **and** a practical task for the same skill counts twice, so **high**. An assessed skill also listed on the CV is high too.
- **A result that isn't a pass never lowers anything.** Its link is `weak`, and weak links never lower a status or a confidence. A demonstrated skill stays demonstrated after a quiz that isn't passed. The result page says this: "Your skill keeps its status."
- **Agents never decide `assessed`.** They don't judge assessment links and can't create them. The validator (evidence-model §7) allows `assessed` only when the skill has a supporting `assessment` link (M11.8).
- **Deleting:** the student can delete an attempt's evidence like any other source. Deleting the account deletes the attempts and their evidence.
- **Hidden or disputed skills** keep their assessment evidence. A student can take an assessment for a skill that isn't on their profile yet; passing creates the skill record with the assessment as its evidence ("no skill without a source" still holds).

---

## 6. Languages

- **Assessment content** (questions, options, explanations, task statements) exists in **English and French only** (D-020, localization.md §1 rule 6). Every question and task has both versions (M11.3's check).
- **The student picks the content language** before starting: English or French. The default is the interface language when it's English or French. With the interface in Arabic, the choice is shown with no default.
- **Everything around the content** (the list of assessments, rules, buttons, timer, result page) is in the interface language, right-to-left in Arabic.
- **The content language doesn't change the result.** "Assessed" means the same thing whichever language the quiz was taken in. The language is stored on the evidence, and the content inside it is shown with `lang` and `dir="auto"`.

---

## 7. Not decided here

- **Where practical-task code runs** and how test changes are detected: D-021 (M11.2).
- **Which skills get assessments first:** the 20 most requested in the curated postings (M11.3).
- **Table and column names, endpoints:** M11.4, following D-019.
- **How matching and recommendations use `assessed`:** M11.10.
