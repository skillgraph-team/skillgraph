# Where opportunities come from (M13.1, D-022)

**Status:** researched on 2026-12-12 from public pages. **D-022 decided by recommendation: option A** (free remote / Europe APIs now, Algerian postings through employers and universities directly), **amended after reading the official terms: Arbeitnow only, not Remotive** (next section). Several terms below come from third-party summaries, not the source's own pages: each is marked **(unverified)** and must be read on the official page before a real launch.

Last updated: 2026-12-12.

## Official terms, read for M13.4 (2026-12-12)
- **Arbeitnow** ([API page](https://www.arbeitnow.com/blog/job-board-api)): "There is no API key, signup or authentication"; up to 300 jobs a page, `links.next` to follow; "jobs are updated every hour". **No rate limit, attribution or republishing rule is stated.** "For commercial use of the API, please get in touch and propose a monthly fee in €": fine for the pilot, **to arrange before a commercial launch**. Used: `app/opportunities/importers/arbeitnow.py`.
- **Remotive** ([API page](https://remotive.com/remote-jobs/api), [README](https://github.com/remotive-com/remote-jobs-api)): link back to the job and name Remotive as the source; "max. 4 times a day"; jobs delayed 24 hours; don't pass them to other job sites; and **"Displaying our jobs in order to collect signups/email addresses to show a listing constitutes a breach of our terms of services."** SkillGraph shows postings only to signed-in users, so **Remotive isn't used** (D-022, amended), unless postings become public or Remotive agrees in writing.

## The constraint
SPEC rules out scraping against a site's terms. A source is usable only if it offers an API or feed for this purpose, or the posting comes from the employer or institution itself. Cost must be $0. Every imported posting keeps its source and original link (M13.4), so attribution and "link back" requests are met by design.

## Candidate sources

| Source | What it covers | Format and access | Terms (as found) | Cost |
|---|---|---|---|---|
| **Direct employer submissions** (built: M13.3) | Any employer, including Algerian ones; internships and junior jobs | Our own form, moderated by platform admins | Ours | $0 |
| **University career offices** (with M15) | Internships their partner companies send them | Submitted through an institution account, like employers | Agreement with each office | $0 |
| **Arbeitnow** | Europe (mostly Germany) and remote; many listings from applicant tracking systems such as Greenhouse | Public JSON API, **no key**, paginated (`/api/job-board-api?page=`) ([Arbeitnow blog](https://www.arbeitnow.com/blog/job-board-api)) | Free; asks users not to abuse it and to **link back** (unverified: [API Bouncer](https://www.apibouncer.com/apis/681/arbeitnow), [Public APIs](https://publicapis.dev/resource/arbeitnow/i44hom4t)) | $0 |
| **Remotive** | Remote jobs worldwide, many tech roles | Public JSON API, `remotive.com/api/remote-jobs` ([API page](https://remotive.com/remote-jobs/api), [GitHub](https://github.com/remotive-com/remote-jobs-api)) | **Credit Remotive and link to each job's page**; no republishing to other job boards; listings delayed 24 h; **about 4 fetches a day** (all unverified: [Public APIs](https://publicapis.io/remotive-job-api), [Free API Hub](https://freeapihub.com/apis/remotive-jobs-api)). The site's own terms forbid scraping the website ([terms](https://remotive.com/terms-of-use)) | $0 |
| **Adzuna** | 16–19 countries incl. France, **not Algeria** | API with a free key, given on registration ([developer site](https://developer.adzuna.com/)) | Free key "for evaluating the API"; **commercial analysis or resale needs a written agreement**; attribution required ([terms](https://developer.adzuna.com/docs/terms_of_service)) | $0 to evaluate |
| **Jooble** | 60+ countries; **Algeria not confirmed** | REST API, key **on request** through a form, reviewed per project ([API page](https://in.jooble.org/api/about)) | Site terms only found per country; no Algeria page found | $0 (unverified) |
| **Emploitic** (Algeria's main job site) | Algerian jobs, the coverage we'd most want | **No public API** ([Parse listing](https://parse.bot/marketplace/9243451b-448c-4cb7-a592-428c6998ee01/emploitic-com-api)); only unofficial scrapers exist ([Apify](https://apify.com/dadhalfdev/emploitic-scraper)) | Scraping is out (SPEC). Only a partnership with them ([group site](https://group.emploitic.com/)) | Unknown |
| ANEM (national employment agency), LinkedIn, Indeed | Algerian / global | No public API for this use | Out | — |

## D-022: options
1. **(A, chosen) Arbeitnow and Remotive now, Algerian postings through employers and universities.** Two free APIs give a steady flow of remote and European postings for importers (M13.4) and notifications (M13.10); local Algerian internships come from employer submissions (M13.3, built) and university career offices. *For:* $0, no keys or approval to wait for, terms that ask only for credit and links (which we keep anyway), enough volume to show matching at scale. *Against:* few Algerian postings until employers and universities submit; some terms are unverified; Remotive allows few fetches a day (fine for a daily import).
2. *(B) Adzuna and Jooble.* *For:* larger, more general coverage (France via Adzuna; Jooble's countries possibly incl. Algeria). *Against:* keys to register or request (Jooble reviews each project); Adzuna's free key is for evaluation and commercial use needs a written agreement; Algeria coverage unconfirmed.
3. *(C) Only direct submissions and partners.* *For:* no third-party terms at all. *Against:* too few postings for a convincing demo or for notifications to matter.

**Next steps for A:**
- Read Arbeitnow's and Remotive's own terms pages and record the exact conditions (fetch limits, attribution wording) before M13.4 ships.
- Request a Jooble key and check whether it covers Algeria; if it does, propose adding it (a new decision).
- Contact Emploitic about a partnership feed; ask two university career offices to submit through institution accounts during the pilot (M15.6).
