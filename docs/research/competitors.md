# Competitor review (M1.3)

_Checked 2026-12-13 by Claude Code (web search, mostly reviews and the vendors' own pages; prices change and several are reported differently by different sources). Not reviewed by a teammate yet._

**The question:** "Doesn't X already do this?" Six tools a student or an employer in Algeria might use instead of SkillGraph, and what SkillGraph does that they don't.

## The tools

| Tool | What it does | Evidence behind a skill | Explains its result | Price (as reported) | For whom |
|---|---|---|---|---|---|
| **LinkedIn** (job match, skills) | Compares the profile and CV with a job's qualifications and shows a match level and summary; recruiters search by skill | Skills the member types in; endorsements. Its skill quizzes were **withdrawn** (2023–24); "verified skills" in 2026 cover only a few AI tools | A short match summary; the match level only for Premium | Free; Premium for the match level | Everyone; global |
| **Jobscan** | Scans a CV against one job ad: match rate, missing keywords, ATS formatting | Words in the CV. Nothing checks the words are true | Lists missing keywords; reviewers note the rate "is not a hiring score" | ~5 free scans/month; paid ~$30–50/month | Job seekers (English, US-centred) |
| **Teal** | CV builder and job tracker with a match score against a job ad | Words in the CV | Top keywords (free), full keyword list (paid) | Free basic; Teal+ about $9–13/week or $29/month (sources differ) | Job seekers (English) |
| **HackerRank Skills Certification** | Free timed tests per skill (Python, SQL, JavaScript…) giving a certificate | A test result: real, but one test, one skill, taken alone | Pass or fail | Free for developers; paid for companies | Developers |
| **Eightfold AI** | Enterprise "talent intelligence": matches candidates to roles, infers adjacent skills | Inferred from career histories (vendor says 1 billion+); match shows validated, inferred and missing skills | A numeric score with skill lists; independent reviewers still ask for more transparency | Enterprise contracts only | Large employers |
| **Emploitic** (Algeria) | The main Algerian job board, with matching since its 2010 version; sister site Novojob for managers | CV and the fields the candidate fills in | Not described publicly | Free for candidates; paid for employers | Algerian job seekers and employers |

Sources: [LinkedIn: Skill Assessments no longer available](https://www.linkedin.com/help/learning/answer/a1690529) · [LinkedIn: job match](https://www.linkedin.com/help/linkedin/answer/a7120158) · [LinkedIn: verified skills 2026](https://news.linkedin.com/2026/Verified_Skills) · [Jobscan review 2026](https://jobright.ai/blog/jobscan-review-2026-walkthrough-features-and-alternatives/) · [Jobscan, G2](https://www.g2.com/products/jobscan) · [Teal review 2026](https://blog.loopcv.pro/teal-hq-review/) · [HackerRank skills verification](https://www.hackerrank.com/skills-verification) · [Eightfold features 2026](https://pipeline.zoominfo.com/sales/eightfold-ai-features) · [Eightfold deep dive](https://digidai.github.io/2025/07/05/eightfold-ai-deep-dive) · [Emploitic's ten years](https://maghrebemergent.news/fr/le-leader-de-l-emploi-sur-internet-emploitic-fete-ses-dix-ans-d-existence/) · [Emploitic group](https://group.emploitic.com/)

## What they do better than us

- **Reach and data.** LinkedIn, Emploitic and Eightfold have millions of profiles and postings; SkillGraph has 33 made-up postings and no real users yet.
- **CV polish.** Jobscan and Teal tell you how to rewrite a CV for an ATS; SkillGraph doesn't, and shouldn't (it would reward keywords over evidence).
- **Proctored or large-scale testing.** HackerRank's tests are taken by many developers and known to recruiters; SkillGraph's self-tests are practice (D-040).

## The three differences we can defend

1. **Every skill shows its evidence and how strong it is.** SkillGraph links each skill to where it comes from (the sentence of the CV, the lines of code in a repository, the certificate or the portfolio page), with a status (claimed, demonstrated, assessed, unverified) and a confidence. The others either take the skill as typed (LinkedIn, Emploitic), count keywords (Jobscan, Teal), test one skill in isolation (HackerRank) or infer skills without showing the source (Eightfold). *Show it in the demo:* open a skill, see the quote and the reason, and follow the link to the lines of code.
2. **It checks the CV against the code.** It reads up to 12 code files in each public GitHub repository, finds the skills used in them, and checks per file whether the person has commits in it (forks never count; in a team repository, only the files the person worked on do). The Skills page then says which CV skills the code backs up, which nothing in the code shows, and which skills the code shows but the CV forgot. It also opens a certificate's link on Credly, Coursera or Udemy to compare the name and title. A CV that only lists "Docker" stays *claimed*; code that uses it makes it *demonstrated*. The keyword tools above only see the CV's words.
   **Its limits:** code shows that a project uses a skill, not that the student understands it (much code is now written with AI). A CV sentence that describes concrete work also gives *demonstrated*, which is why a skill reads "Described by you", and a match "Based only on what you describe", when nothing else backs it. Only public repositories are read. A file counts as the student's when they have a commit in it: Git can't say who wrote which line.
3. **It explains matches and gaps to a student, in their language, for free.** Each match says which requirements are met, by what evidence, and what to learn next, in English, French or Arabic (right to left). **The 33 postings in SkillGraph today are made up**, so this shows how matching works, not that it covers the local market. Eightfold explains to employers and is enterprise-only; LinkedIn's match level needs Premium; Jobscan and Teal are English and paid.

**Careful with:** "nobody explains results" (Eightfold and LinkedIn do, a little), and "nobody verifies" (HackerRank does, for test results). Our claim is narrower and true: **evidence for every skill, checked where it can be, explained to the student.** This review covers six tools; it doesn't show that no other tool compares a CV with code.
