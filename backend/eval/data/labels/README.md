# Skill labels (the answer key)

The correct skills, statuses and confidences for every test profile in `../profiles/` (M1.6). Read by `eval/labels.py` (`load_labels()`).

**Who labeled them and how:** Claude Code, following `docs/design/labeling-guide.md` and `docs/design/evidence-model.md`, from the evidence model alone and **before any system was run on the profiles** (D-036). Other AI models labelled the profiles again later (`docs/evaluation.md` section 7); no person has. Every label carries its judged links and a one-line reason, so anyone can spot-check it. The same author wrote the rule-based baseline and the agent prompts, and the M9 write-up must say so (D-036).

**Totals:** 17 profiles, 244 labels: 70 demonstrated · high, 48 demonstrated · medium, 76 claimed · medium, 5 claimed · low, 45 unverified · low.

**One correction round (T-243):** after the first baseline run (M4.7), each skill System A found that the labels didn't have was checked against the guide. 10 labels that the guide's rules already called for had been missed, and were added or completed. The other disputed skills were left as System A's errors. No rule was changed to agree with System A, and the 10 changes are listed in T-243.

**Three corrections after a blind second labelling (M18.10, 2026-12-23):** p05 software engineering (was claimed), p16 game development (was unverified) and p17 debugging (was missing) are now *demonstrated*. Three other models agreed on each without seeing the key, the CV describes the work, and the project's owner approved them.

## Format

One file per profile, `<profile id>.json`:

```json
{
  "profile_id": "p05",
  "labeled_by": "claude-code",
  "skills": [
    {
      "skill_id": "kafka",
      "status": "claimed",
      "confidence": "low",
      "links": [
        {"source": "cv", "type": "cv_experience", "judgement": "weak",
         "reason_code": "vague_mention", "where": "Exposure to Kafka and Kubernetes"}
      ],
      "reason": "Only a vague mention (CV experience \"Exposure to Kafka and Kubernetes\"), still the person's claim."
    }
  ]
}
```

| Field | What it is |
|---|---|
| `skill_id` | An id from `backend/app/skills/data/skills.csv`. |
| `status`, `confidence` | The correct result. Always what evidence-model sections 4 and 5 give for `links`. |
| `links` | One per (source, type), with the strongest judgement: `source` is `cv` or `repo:<repo name>`; `type`, `judgement` and `reason_code` use the evidence model's codes; `where` is the CV section and words, or `<GitHub language> <share>%` for a repo language. |
| `reason` | One line: what decided the status, and how many independent supporting links there are. |

## Checks

`cd backend && uv run pytest tests/eval/test_labels.py` checks that every profile is labeled, skill ids exist and appear once, every status and confidence equals what the app's rules (`app/skills/status_rules.compute`) give for the links, context types are never `supports`, and every repo-language link matches the profile's share and the 10 % / owned / not-a-fork rule.

## Changing a label

Only to fix a mistake against the evidence model, with the reason in the commit message, and **never to make a system's score look better**. If a profile changes, update its labels in the same commit. Real profiles' labels go in `../private/labels/` (git-ignored, D-013).
