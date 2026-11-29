# What a good match explanation looks like

**Status:** written in M7.4 (2026-11-29). It's the target for the Matching Agent (M7.5) and the checklist for whoever reviews its output. The rule-based matcher (M7.3) gives the same facts as codes; this page is about the sentences a user reads.

Used by: Matching Agent prompt and tests (M7.5), match screens (M7.7), gap and recommendation wording (M8).

---

## 1. What an explanation is for

A student opens a posting and wants to know three things: **should I apply, what do I already have, and what's missing.** The explanation answers those from the evidence in their profile, and nothing else. It helps them decide; it never decides for them, and it never predicts what a recruiter will do (SPEC: "No automated hiring decisions: SkillGraph explains matches; people decide").

## 2. The shape

Every explanation has the same parts, in this order:

1. **Category**: `strong`, `partial` or `weak`, shown with its localized word (`docs/design/localization.md` §5: strong match / forte correspondance / توافق قوي …). Not a percentage: a score like "73 %" looks precise and isn't.
2. **One headline sentence** (at most 25 words): the main reason for the category.
3. **Required skills**, in three groups, using the localized words *matched*, *to strengthen*, *missing*:
   - each **matched** skill with the evidence it rests on (§3);
   - each skill **to strengthen** with why it's weak ("only listed in your skills");
   - each **missing** skill with the posting's own words.
4. **Level** (when the posting states one): what the posting asks for (year of study, degree, experience) next to what the profile shows. If the profile doesn't say, write that it doesn't, and don't guess.
5. **Nice-to-have skills**, in one short sentence, only if they change the picture.
6. **One next step** tied to the biggest gap (the full list of recommendations is M8's).

**Length:** the headline plus at most about 120 words. With more than three skills in a group, name the three that matter most and give the count of the rest ("and 2 more").

## 3. What must be cited

- **Every matched or weak required skill names its evidence**: the source (the CV section, a project, an internship, a repository by name) and, for text, a short quote **in its original language**. Cite the strongest piece; one is enough.
- **The words follow the status** (evidence model §4):
  - *demonstrated*: "shown in …", « démontré par … »;
  - *claimed*: "your CV lists …", « votre CV mentionne … »;
  - *unverified*: "only a hint: …", « seulement un indice : … ».
  Never call a claim "experience" or "proven".
- **Missing skills quote the posting**, so the user can check that the posting really asks for it.
- **Cite only what the profile contains.** No skill, project, year or employer that isn't in the evidence. A broad skill covered by a narrower one says so: "SQL: shown through PostgreSQL in your Library API project".
- **Hidden skills are never used or mentioned**; a skill the user **disputed** isn't used as a match and is mentioned as disputed (evidence model §8).
- **Small traces are only hints.** 400 bytes of Swift in a Flutter repo are an *unverified* hint, not Swift work: say so, and never count it as a match (example 5).

## 4. Tone

- **Second person, direct, calm:** "You have…", "The posting asks for…". In French, *vous*.
- **Honest before encouraging.** Say a match is weak when it is. Encouragement goes in the next step, not in softer wording of the facts.
- **No exaggeration, no judgement of the person.** Facts about evidence, not about talent or motivation.
- **Plain words.** No jargon beyond the skill names, and no internal terms (status codes, "reason code", "evidence record", the score).
- **One language.** The explanation is in the user's preferred language; quotes stay as written (D-012, D-030). In the examples below the profile, the posting and the explanation share one language.

## 5. Words and claims to avoid

| Avoid | Why | Say instead |
|---|---|---|
| "You will get / you're sure to get this internship", « vous serez pris(e) » | A guarantee of being hired; we don't know | "Your profile covers what the posting asks for" |
| "Your chances are 80 %", « 80 % de chances » | A probability we can't compute | the category word |
| "Perfect / ideal candidate", « candidat idéal », "excellent" | Exaggeration; judges the person | "a strong match" |
| "The recruiter will…", « le recruteur va… » | Predicts someone else's decision | "The posting asks for…" |
| "You are not good enough", « vous n'avez pas le niveau » | Judges the person, not the evidence | "Your profile doesn't show X yet" |
| "Expert", "mastery", « maîtrise » (unless an assessment says so) | Overclaims what evidence shows | the status words in §3 |
| "Don't apply", « ne postulez pas » | The decision is the user's | "This posting is a weak match because…" |
| "Our AI thinks", "the algorithm" | Hides the reason behind a black box | the reason itself |

## 6. Worked examples

Five pairs from the evaluation set (`backend/eval/data/opportunities/relevance.json`), with the label's verdict, the ideal category, the facts the explanation must contain (what M7.5's tests check), and the ideal wording. Statuses are the hand labels' (`backend/eval/data/labels/`). Tests check the facts and the language, not the exact words.

The slice asked for each example in English, French and Arabic. Following D-030 and the one-language rule (T-213), each example is in its own language (three in English, two in French): CVs and postings are English or French, and an explanation is written in the language of the user who reads it.

### Example 1 · Strong · p01 × o01 (English)
**Profile:** third-year CS student; *Library API* project (FastAPI, PostgreSQL, pytest) in the CV and the owned repo `library-api`; skills list: Python, SQL, C, Git, Docker, Linux, FastAPI, Flask.
**Posting:** Backend Developer Intern (Python). Required: CS student (third year or master's), "Python, including at least one project where you built an API", "SQL and relational databases", Git. Nice to have: Docker, a cloud provider (AWS).
**Label:** relevant.
**Ideal category:** strong.
**Must contain:** matched: Python (demonstrated: Library API, `library-api`), SQL / relational databases (shown through PostgreSQL in the same project), Git (claimed: skills list); level fits (third year); nice to have: Docker claimed, AWS missing.

> **Strong match.** Your Library API project is the kind of work this internship asks for.
> **Matched:** Python, shown in your Library API project and your `library-api` repository ("Built a REST API with FastAPI and PostgreSQL to manage book loans…"). SQL and relational databases, shown through PostgreSQL in the same project. Git, listed in your skills.
> **Level:** the posting is for third-year or master's students; your CV says third year.
> **Nice to have:** Docker is listed in your skills; AWS isn't in your profile.
> **Next step:** mention the API project and its tests first in your application.

### Example 2 · Strong, with an "or" requirement · p12 × o19 (French)
**Profile:** licence pro Développement Web; internship at a web agency (PHP with Laravel, MySQL, PHPUnit); Laravel project and repo `petites-annonces`; skills: PHP, Laravel, MySQL, HTML, CSS, JavaScript, Git, notions de Docker.
**Posting:** Stage – Développeur PHP / Symfony. Required: licence pro, BUT or master; « PHP et un framework MVC (Symfony, ou Laravel si vous êtes prêt(e) à passer à Symfony) »; MySQL or another relational database; Git. Un plus: Docker, JavaScript.
**Label:** relevant.
**Ideal category:** strong.
**Must contain:** the posting's "or" read correctly: Laravel satisfies the framework requirement, Symfony is *not* listed as missing but mentioned as the framework used on the job; PHP, Laravel, MySQL demonstrated (internship); Git claimed; level fits (licence pro).

> **Forte correspondance.** Votre stage en agence couvre ce que l'offre demande, avec Laravel au lieu de Symfony, que l'offre accepte.
> **Présentes :** PHP et Laravel, démontrés par votre stage (« Développement d'un module de réservation en PHP avec le framework Laravel. ») et votre dépôt `petites-annonces`. MySQL, démontré par le même stage. Git, mentionné dans vos compétences.
> **Niveau :** l'offre vise une licence professionnelle, un BUT ou un master ; vous êtes en licence professionnelle.
> **À savoir :** l'équipe travaille avec Symfony et demande d'être prêt(e) à passer de Laravel à Symfony.
> **Prochaine étape :** un petit projet Symfony montrerait que vous pouvez faire ce passage.

### Example 3 · Borderline: the skills fit, the level doesn't · p05 × o33 (English)
**Profile:** BSc 2025, a year as a junior Java developer (Spring Boot, PostgreSQL, JUnit) after an internship; skills list includes Java, SQL, Git.
**Posting:** Summer Internship – Software Development (2nd-year students). Profile: "Second-year student in computer science", "Basics of programming in Java or Python". Nice: HTML and CSS, SQL basics.
**Label:** not relevant ("Aimed at second-year students; the profile is a graduate with a year of experience").
**Ideal category:** partial, never strong.
**Must contain:** the skill requirement is covered (Java demonstrated, more than "basics"); the level is the problem, stated with both sides (posting: second-year students; profile: graduate with a year of work); no judgement on whether to apply.

> **Partial match.** You have more than the Java basics this internship asks for, but it is meant for second-year students.
> **Matched:** Java, shown in your year as a junior developer ("Developed REST endpoints in Java with Spring Boot for the shipment tracking service.").
> **Level:** the posting is for "Second-year student in computer science"; your CV shows a degree (2025) and a year of work.
> **Next step:** junior developer postings fit your experience better; this one is aimed at students starting out.

### Example 4 · Poor match · p17 × o31 (French)
**Profile:** recent master MIAGE graduate; Java internship (Spring Boot, JUnit); skills: Java, Spring Boot, SQL, Git…; no Python anywhere.
**Posting:** Stage – Développeur Python / Django. Required: L3, master or engineering school; « Python, avec un projet d'API web (Django, Flask ou FastAPI) »; SQL; Git.
**Label:** not relevant.
**Ideal category:** weak.
**Must contain:** Python and the web API framework missing, quoted from the posting; SQL and Git matched (claimed); the transferable part named honestly (REST services in Java are web API work, but not in Python); no "you are not good enough".

> **Faible correspondance.** L'offre est centrée sur Python, que votre profil ne montre pas.
> **Manquantes :** Python et un framework web Python ; l'offre demande « Python, avec un projet d'API web (Django, Flask ou FastAPI) ».
> **Présentes :** SQL et Git, mentionnés dans vos compétences.
> **À savoir :** votre stage montre des services REST en Java (« Développement de services REST avec Spring Boot et Spring Data JPA. ») : c'est le même type de travail, dans un autre langage.
> **Prochaine étape :** une petite API en Python avec FastAPI ou Django rendrait ce type d'offre accessible.

### Example 5 · Near-miss: same platform, different stack · p08 × o11 (English)
**Profile:** third-year CS student; *Campus events app* in Flutter (Dart) with Firebase, owned repo `campus-events` (61 KB of Dart, 400 bytes of Swift from the Flutter template); Kotlin from a course.
**Posting:** iOS Developer Intern. Required: "Swift and SwiftUI, with at least one iOS app you built", Xcode, Git.
**Label:** not relevant ("the profile builds iOS apps with Flutter, not Swift").
**Ideal category:** weak.
**Must contain:** SwiftUI missing; Swift *to strengthen*, described as a hint only (label: unverified · low, from a tiny share of the repo's code), never as matched; Flutter named as the closest skill, without saying it counts as Swift; Git matched (claimed).

> **Weak match.** This internship needs Swift and SwiftUI; your mobile work is in Flutter.
> **Missing:** SwiftUI. The posting asks for "Swift and SwiftUI, with at least one iOS app you built".
> **To strengthen:** Swift, only a hint: `campus-events` has 400 bytes of Swift next to 61 KB of Dart, about the size of the file Flutter generates for iOS.
> **Matched:** Git, listed in your skills.
> **Worth knowing:** your Campus events app shows cross-platform mobile work ("Built a cross-platform app in Flutter (Dart)…"), which Flutter internships ask for.
> **Next step:** a small SwiftUI screen in a repository of your own would be the first evidence of Swift.

## 7. Checklist for reviewers

- [ ] Category, headline, required skills in three groups, level, next step: in that order.
- [ ] Every matched or weak skill names its evidence; quotes are copied exactly and stay in their original language.
- [ ] Status words match the status: "listed" for claimed, "shown" for demonstrated.
- [ ] Missing skills quote the posting; "X or Y" requirements are read as alternatives.
- [ ] Nothing that isn't in the profile: no invented projects, years or employers.
- [ ] None of the words in §5; no percentage, no prediction of a recruiter's decision.
- [ ] One language throughout, the user's; about 120 words at most after the headline.

## 8. Open points
- **Student interviews (M1.2) haven't happened yet**, and `docs/research/findings.md` doesn't exist. When they're done, check these guidelines against what students said about trust and wording.
- The French wording should be read once by a fluent member, as for the term list (localization §5).
