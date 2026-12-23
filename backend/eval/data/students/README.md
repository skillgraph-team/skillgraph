# Simulated students whose truth is known

Eighteen made-up students, each with a CV and GitHub repositories, for one question: **does checking the CV against the code tell real work from false claims?** Run them with `python -m eval.students`. They are not real people, and a score on them says nothing certain about real students.

`truth` was decided before the CV was written. One kind per skill:

| Kind | What is true |
|---|---|
| `shown` | They have it, the CV names it, and a code file they wrote uses it |
| `hidden` | They have it and their code uses it, but the CV doesn't name it |
| `private` | They have it and the CV describes real work with it, but no repository shows it |
| `listed` | They know it a little: a word in the CV's list, nothing in the repositories |
| `inflated` | The CV presents it as real work; the repository shows almost nothing (an unused import, an untouched template, a tiny file) |
| `invented` | The CV describes convincing work that never happened; no repository mentions it |
| `teammates` | The CV claims it, but only a teammate's files use it |

## How they were written

- By three AI agents (Claude Opus and Claude Sonnet) that hadn't seen SkillGraph's code, prompts, documents or results: only the skill list, and one file of `../code_repos_heldout/` for the format.
- s102, s204 and s303 are honest; s105, s201 and s306 exaggerate a lot. Nine are in French. Fields: machine learning, data engineering, Go, security, NLP, DevOps, full stack, Flutter, computer vision, data analysis, games, Vue, Java, IoT, Laravel, testing, .NET, networks.
- Two other agents then checked every entry against the CV and the code, **before any run**. 25 changes: 22 broad areas removed (no line of code can prove "web development"), one skill moved to `listed`, one to `shown`, one added. Three proposals to count a language as `shown` because of a tiny file were refused.
- **Don't edit the truth after a run**, except for a real mistake, recorded here with the reason. After SkillGraph is changed because of a result here, later scores are no longer independent.

## Limits

- The authors are AI models of the same family as the one that wrote SkillGraph. Their CVs are tidier than real ones, and their lies may be easier or harder to spot than real lies.
- The files are given, so the choice of files on GitHub isn't tested. Nothing was compiled.
- `private` and `invented` look the same from outside: no program can tell them apart from a CV and repositories. The right answer for both is "only on the CV".
