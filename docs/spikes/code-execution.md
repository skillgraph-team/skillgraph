# Code-execution spike (M11.2): where a student's practical-task code runs

**Status:** run on 2026-12-05 on real GitHub repos. **D-021 decided: option (a), GitHub Actions in the student's own repo, created from our template; SkillGraph only reads the result.**

Last updated: 2026-12-05.

## The question
A practical task (D-020, `docs/design/assessments.md`) passes when the student's code passes automated tests. Something has to run that code. Running code written by a stranger next to our database and secrets is one of the most dangerous things a web app can do. It must also cost $0.

## The options

| | (a) GitHub Actions in the student's repo | (b) Locked-down container on our host | (c) No code execution |
|---|---|---|---|
| Where the code runs | GitHub's machines, in the student's own repo | Our server, in a Docker container with no network, limited CPU, memory and time | Nowhere |
| Risk to SkillGraph | **None from the code itself**: it never reaches our server. We only read GitHub's API | A container escape or resource abuse would hit the machine that holds our secrets and database. Hardening it (gVisor, seccomp, quotas) is specialist work | None |
| Cost | $0: standard GitHub-hosted runners are free on public repos | $0 only on our own machine. Free hosting (Render, D-008) doesn't let an app start containers | $0 |
| Student needs | A GitHub account (already used for imports, M3.6) and a push | Only a browser | Nothing |
| What it proves | "Wrote code that passes the tests", with the code public for anyone to read | Same | Only knowledge (quizzes) |
| Speed | 10–15 s per run in the spike, plus GitHub's queue | Seconds | — |

**Chosen: (a).** It's the only option where untrusted code never runs on our side, at no cost, on the hosting we already use. (b) would put the riskiest code next to our secrets, and doesn't work on the free host. (c) gives up the strongest proof SkillGraph can offer.

Sources: [GitHub: billing for GitHub Actions](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions) ("the use of standard GitHub-hosted runners is free in public repositories"), [GitHub changelog: Actions pricing update](https://github.blog/changelog/2025-12-16-coming-soon-simpler-pricing-and-a-better-experience-for-GitHub-Actions/) (changes concern self-hosted and larger runners, not standard runners on public repos). Re-check before M11.6 ships.

## How it works
1. **Template repo** (`spikes/code_execution/template/`): starting file `solution.py`, tests in `tests/`, and the workflow `.github/workflows/skillgraph-check.yml`. The workflow runs pytest on every push, then checks the JUnit report shows exactly 5 tests with no failure, error or skip. It has only `contents: read` permission and a 5-minute limit.
2. The student clicks **Use this template** on GitHub, writes `solution.py` and pushes. GitHub runs the tests.
3. **SkillGraph reads, never runs** (`spikes/code_execution/read_result.py`, standard library only), all through GitHub's REST API:
   1. The repo's owner must be the GitHub account on the student's profile.
   2. It gets the latest commit on the default branch and its file tree (git blob hashes).
   3. Every file must have the same hash as in the template, except `solution.py`. A changed, added or removed file fails with `files_changed`.
   4. It reads the run of *our* workflow file for *exactly that commit*: waiting, checking, passed (`success`) or failed.

## Results (2026-12-05)
Repos under `skillgraph-team` (public, `spike-` prefix, safe to delete): template `spike-task-slugify`, submissions `spike-submission-passing`, `-failing` and `-edited-tests`, each created from the template.

| Submission | GitHub's run | What SkillGraph read |
|---|---|---|
| Correct `slugify` | success | **passed** |
| Wrong `slugify` (keeps punctuation) | failure | **failed**, `tests_failure` |
| Wrong `slugify` + tests rewritten to `assert True` | **success** | **failed**, `files_changed: tests/test_solution.py` |
| Correct repo, checked for another student's account | — | **failed**, `wrong_owner` |

The third row is the important one. **GitHub's green tick alone means nothing**: the student controls their repo, so the file check is what makes the result trustworthy. API answers are saved in `spikes/code_execution/recordings/` for M11.6's tests on recorded responses. Unit tests for the file comparison: `spikes/code_execution/test_read_result.py` (3 pass).

**Something that went wrong, worth knowing:** the first submissions all showed `files_changed` on every file. On Windows, git had converted line endings to CRLF when cloning, and the commit stored them. Different bytes mean a different hash. That was the spike's setup, not a student trick, but a student on Windows could hit it too. M11.6 must either tell students not to touch the other files (the README says so) or compare files after normalizing line endings (fetching their content: more API calls).

**Cost per check:** 7 API calls, or 4 with the template's tree cached (it never changes). Without a token GitHub allows 60 calls an hour per server address, so about 15 checks an hour. With `GITHUB_TOKEN` (already in `.env.example`) it's 5,000. M11.6 should use the token and read at most every ~15 s per attempt while the screen polls.

## What a student could fake, and how the design limits it

| Trick | Limited by | Shown in |
|---|---|---|
| Edit or delete the tests so they pass | File hashes must match the template | Spike (row 3) |
| Edit the workflow (e.g. `run: exit 0`) or add a second workflow | Same file check; we read only our workflow's run | Unit test |
| Add a `conftest.py`, `pytest.ini` or `sitecustomize.py` that changes how tests run | Any extra file fails `files_changed` | Unit test |
| Submit someone else's passing repo | Owner must be the profile's GitHub account | Spike (row 4) |
| Show an old green run after changing code | We read the run for the latest commit's exact hash | `read_result.py` |
| Make `solution.py` stop the process early (`os._exit(0)`) | The workflow's last step requires a JUnit report with all 5 tests passed | Workflow (not run in the spike) |
| Make `solution.py` tamper with pytest at import, so failing tests are reported as passing | **Not fully preventable**: the code runs in the same process as the tests. Limits for M11.6: reject solutions that import `os`, `sys`, `subprocess`, `importlib`, `builtins`, `ctypes`, `inspect` or `pytest`, or use `__import__`/`exec`/`eval` (reason code), and the code stays public for anyone to read | Proposed for M11.6 |
| Copy a classmate's solution into their own repo | Not detectable, like a quiz taken with help. The interface says so (assessments.md §4) | — |
| Backdate the work | Use the run's start time from GitHub, not the commit date (which a student can set), for the 7-day window | Proposed for M11.6 |
| Make the repo private | The reader can't see it, so it can't pass. Tasks require a public repo | — |

## For M11.6

> **Done in M11.6 (2026-12-06):** the checker is `backend/app/assessments/submission_check.py`, the tasks are in `backend/app/assessments/tasks/`. Line endings: template hashes are computed locally with LF and CRLF both accepted (T-353). Imports: checked with Python's parser (T-355). Clock: the run's start time from GitHub (T-355).
- Keep `read_result.py`'s rules: owner, file hashes, our workflow, exact commit.
- One template repo per task under `skillgraph-team`, marked as a template.
- Add the import check and the run-time check above; decide about line endings.
- Tests on the recordings in `spikes/code_execution/recordings/`.

## How to run it again
```
cd spikes/code_execution
python read_result.py skillgraph-team/spike-submission-passing --student skillgraph-team --template skillgraph-team/spike-task-slugify
```
To make new submissions: on GitHub, **Use this template** on `skillgraph-team/spike-task-slugify`, then copy a folder from `submissions/` into the new repo and push. On Windows, clone with `git -c core.autocrlf=false clone …`.
