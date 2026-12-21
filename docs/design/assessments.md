# Assessments: what they are and what passing means

**Contract** (D-020, written in M11.1; **amended by D-040**: self-service results are practice, and only a person makes a skill `assessed`). **Owner: Rasen.** Changing a rule here needs a new D-entry approved by the owner.
Used by: the code-running decision (M11.2), the question bank (M11.3), the assessment tables and API (M11.4), the quiz and task screens (M11.5, M11.7), practical tasks (M11.6), assessment evidence (M11.8), the Assessment Agent (M11.9), and matching and recommendations (M11.10).

An **assessment** is a test of one skill. A student can take it **alone, as practice** (a *self-test*), and a person from an organization (an employer or a university) can use it to **check** the student, however they choose. Only that person's confirmation makes a skill **assessed**, the top of the ladder in `docs/design/evidence-model.md` §4 (D-040, section 8). This page says which tests exist, what passing means, how often a student can try, what an assessment can and can't prove, and how a result becomes evidence.

---

## 1. The two formats

| | **Quiz** | **Practical task** |
|---|---|---|
| What the student does | Answers multiple-choice questions against a timer | Writes a small program that must pass automated tests |
| Tests for | Knowing the skill: concepts, reading code, choosing the right tool | Using the skill: producing working code |
| Content | Drawn from the question bank (M11.3), written by people or drafted by the Assessment Agent and approved by a person (M11.9) | A task statement, starting files and hidden-from-editing tests (M11.6); where the code runs is D-021 (M11.2) |
| Graded by | The server, against the answer key the browser never sees (M11.4) | The automated tests, read back by the server (M11.6) |
| Taken alone (self-test) gives | Claim-level evidence: can make a skill **claimed** and add confidence (D-040) | Same |
| Shown as | "Self-tested · quiz" | "Self-tested · practical task" |
| **Can make a skill `assessed`** | **Only through a person's confirmation** (section 8) | Same |

**Neither format, taken alone, produces `assessed`** (D-040, amending D-020's option A): a chatbot can answer an unsupervised test. The screens always say **which format** and the date. Passing both formats for the same skill gives two independent supporting links (section 5).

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
- **Next to a self-tested skill:** "Self-tested · quiz · March 2027", and in the details: "Passed an unsupervised SkillGraph quiz (5 of 6 correct)." Never "Assessed" (D-040).

---

## 5. How a result becomes evidence

Every **finished** self-test attempt (passed, not passed or incomplete) becomes one **evidence record** of type `self_test` (D-040; D-020 said `assessment`), linked to the assessment's skill:

| Field (evidence-model §6) | Value |
|---|---|
| `type` | `self_test` |
| `source_id` | A source of kind `self_test` for the **assessment** taken by this user: one source per user per assessment, not per attempt. All attempts at the same quiz share one source. |
| `quote` | No text from the student. A short fixed summary, like `repo_language`'s: `Quiz 5/6`, `Practical task: 12/12 tests`. Never translated. |
| `location` | `{"assessment_id", "attempt_id", "format": "quiz" \| "practical_task", "score", "max_score", "passed": true \| false, "incomplete": true \| false, "finished_at", "content_language": "en" \| "fr"}` |
| `language` | The content language the student chose (`en` or `fr`). |

The **link** is judged by the result alone, by the rules (`app/skills/judge.py`), never by an agent:

| Result | Judgement | Reason code |
|---|---|---|
| Passed | `supports` | `self_test_passed` |
| Not passed | `weak` | `self_test_not_passed` |
| Incomplete (time ran out, not submitted) | `weak` | `self_test_incomplete` |

Then the existing rules do the rest, unchanged:
- **Status** (evidence-model §4): `self_test` is a **claim** type, so a supporting link gives at least `claimed`, like a CV skills list. It never gives `demonstrated` or `assessed`.
- **Confidence** (§5): a supporting self-test link counts once per (source, type). Because the source is the assessment, passing the **same** quiz twice counts once. Passing a quiz **and** a practical task for the same skill counts twice. A self-tested skill also listed on the CV is high.
- **A result that isn't a pass never lowers anything.** Its link is `weak`, and weak links never lower a status or a confidence. A demonstrated skill stays demonstrated after a quiz that isn't passed, and a passed quiz doesn't change it either (claim level is below it). The result page says this: "Your skill keeps its status."
- **Agents never judge self-test or assessment links** and can't create them: their judgement comes from the result alone, in every system (M11.8). Agents never decide `assessed`; the validator (evidence-model §7) allows it only with a supporting `assessment` link, which only a person's confirmation creates (section 8).
- **Deleting:** the student can delete an attempt's evidence like any other source. Deleting the account deletes the attempts and their evidence.
- **Hidden or disputed skills** keep their assessment evidence. A student can take a self-test for a skill that isn't on their profile yet; passing creates the skill record, **claimed**, with the self-test as its evidence ("no skill without a source" still holds).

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
- **How matching and recommendations use self-tests and `assessed`:** M11.10.
- **The details of a person's confirmation** (screens, what's recorded, consent): M11.12.

---

## 8. A person's confirmation: the only way to `assessed` (D-040)

- **Who:** a member of a verified organization, an employer or a university (organizations: M13, D-023).
- **What SkillGraph gives them:** access to the assessments (questions, practical tasks and their answer keys), and, **only when the student agrees**, the student's self-test attempts: their answers and submitted code (what recruiters may see: D-025).
- **How they check is up to them:** a live session with our quiz or task, questions about the student's answers, their own tools. SkillGraph doesn't prescribe a method.
- **What it creates:** one `assessment` evidence record (supporting, reason `assessment_confirmed`), recording who confirmed it, for which organization, on which assessment, and when. That link makes the skill `assessed`. Shown as "Assessed · confirmed by <organization> · March 2027".
- **Built (M11.12):** `GET /organizations/{id}/assessments`, `…/candidates/{code}/attempts` (only with the student's consent, `PUT /profile/attempts-sharing`) and `…/candidates/{code}/confirm` (`backend/app/services/confirmations.py`). A confirmation is a source of kind `confirmation` whose one evidence record the rules judge `assessment_confirmed`; the student deletes it like any source. The validator now allows `assessed` only with a supporting `assessment` link; agents never judge those (`RULES_ONLY_TYPES`). **Profile update (#146):** a finished self-test or a confirmation goes through `add_rules_only_source` (`backend/app/services/skill_profile.py`): a rules-built profile is rebuilt by the rules; an agent-built one is not, only the tested or confirmed skill is recomputed from its links, so the other skills keep the agents' judgements (as D-044 does for the weekly re-sync). Screens for organizations come with the recruiter screens (M14.6).
