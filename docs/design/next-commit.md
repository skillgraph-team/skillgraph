# Your next commit

Instead of "learn Docker", the student reads: *"Add a Dockerfile to `booking-api`. Docker is a gap in 4 of your 9 good matches."* One change, in a repository they already have, with the number that makes it worth doing.

Status: D-052. Built so far: slice M19.1.

## 1. What the student gets

One suggestion at a time, on the dashboard:

- **the change**, in one sentence, naming the repository and the tool;
- **why**: how many of their good matches (strong or partial) ask for it and don't find it in their profile, how many of those require it, and up to three of them by name;
- **what makes it count**: what SkillGraph has to see in the code. An empty file added to tick a box doesn't count, and the text says so.

When there is nothing to suggest, the card says why and links to the next thing to do.

## 2. How the suggestion is chosen (fixed rules, no AI)

1. **The changes SkillGraph knows** are a short list, `backend/app/skills/data/repo_changes.csv`: tests, a Dockerfile, a GitHub Actions workflow, a file moved to TypeScript, an SQL query, a REST route. Each line says which skill the change shows, which repositories it fits, and which skills mean the repository already has it.
2. **Leave out** a change whose skill the student's code already shows, and a skill they hid or disputed.
3. **Count the internships helped.** Only open postings that are a strong or partial match, with their gaps (M8.1). Weak matches are left out: tried on the 18 simulated students, counting them told a machine-learning student that a CI workflow helps with DevOps internships they don't fit. The change helps if it closes at least one: the skill itself, or a broader one it covers in the skill list (pytest covers "unit testing"), as in matching. Each posting counts once.
4. **Find the repository.** Never a fork, an archived repository, or one where the student has no commits. The main languages and the frameworks must fit, and it must not already have the change.
5. **Pick one:** the most postings that *require* it, then the most postings in all, then the order of the list (smallest change first). Among repositories: their own before a team's, then the heaviest (`repo_weight`: their share of the commits, how recent, how large).

It is worked out when read and stored nowhere. Statuses, scores, categories and the agents don't change.

## 3. Checking the result

After the student commits, refreshes GitHub and rebuilds the profile, the finder that reads every repository sees the change, the skill becomes `demonstrated`, and the suggestion moves on by itself. A test does each change on a made-up repository and checks that the rules then count it, so SkillGraph never suggests something it wouldn't recognise.

## 4. Limits to state openly

- "Helps with" means one gap fewer, not a better category or an interview.
- With few good matches there is often nothing to suggest: 8 of the 18 simulated students get a suggestion with the 33 made-up postings.
- The count is only as current as the student's last matching.
- The import reads at most 12 code files a repository, so a change can exist without SkillGraph having seen it.
- Code shows that a project uses a skill, not that the student understands it (D-048).

## 5. Later slices

- **M19.2 · Remember it and say "done":** store what was suggested, let the student dismiss it, and announce it at the next sync. Needs a table, so a decision first.
- **M19.3 · Written for this repository:** an agent names the file and the first step, with the fixed text as the fallback.
