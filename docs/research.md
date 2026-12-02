# Research notes (Phase 1)

Scope: public information only. No LinkedIn automation. Queries are generated for a human to run; nothing is scraped.

## 1. How professionals identify a hiring manager

- **Read the JD first.** Extract team/function, seniority, location, and any "reports to" / "partner with" clue. Team name + city is the search key; the manager is usually one to two levels above the posted seniority. [Zippia](https://www.zippia.com/advice/how-to-find-the-hiring-manager/), [Huntr](https://huntr.co/blog/how-to-find-a-hiring-manager)
- **Posting metadata can name people.** "Meet the hiring team" blocks and recruiter tags in posting text (e.g. `#LI-XX` initials) are leads, not proof. The poster is usually a recruiter, not the manager. [Careery guide](https://careery.pro/blog/how-to-find-hiring-manager-for-job-posting)
- **Company pages.** Team/leadership/about pages, engineering blogs, conference speaker bios, press releases and open-source commit/maintainer pages are public and citable. Recent hires' public bios can hint at reporting lines.
- **Boolean / X-ray queries.** Pattern: `site:<domain> "<team>" ("manager" OR "director" OR "head of") "<company>"`. Run manually by a human; vary title and city. Operator syntax (quotes, `OR`, `site:`; no space after the colon): [Google Search Help](https://support.google.com/websearch/answer/2466433).
- **Cross-verification and logging.** Log profile/page URL, source, date and confidence per candidate; require agreement across independent sources. [Apollo](https://www.apollo.io/insights/how-can-i-identify-the-hiring-manager-for-a-specific-job-and-find-their-professional-details-on-linkedin)

## 2. Confidence scoring (design proposal, not sourced)

- High: 2+ independent sources agree on name AND role/team, one is first-party (company site, official post).
- Medium: 1 first-party source, or 2 weak sources.
- Low: single weak source, or role inferred only from the JD.
- Rejected: contradicted by a newer source or wrong team/location. Counted, not deleted.

## 3. Tools evaluated

| Tool | Verdict at 20-50 rows |
|---|---|
| [RapidFuzz](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html) (`token_set_ratio`, `WRatio`) | **Use.** Name and company dedupe. `token_set_ratio` scores subsets high, so guard with a threshold plus same-company check. |
| [Splink](https://pypi.org/project/splink/) | **Skip.** Built for very large datasets; needs several uncorrelated columns. Overkill here. |
| dedupe (library) | **Skip.** Needs active-learning labelling; not justified at this size. (Not researched in depth.) |
| [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html) | **Optional.** Public GET endpoints, no auth: `boards-api.greenhouse.io/v1/boards/{token}/jobs`. |
| [Lever Postings API](https://github.com/lever/postings-api) | **Use (optional).** Public GET `api.lever.co/v0/postings/{site}/{id}?mode=json` (EU: `api.eu.lever.co`); README states published postings are publicly viewable. No read key needed per its examples (inferred). No license/terms file seen; one posting per call, no bulk crawl. |
| Generic JD parsers / scrapers | **Skip.** Rule-based regex/keyword parser is more explainable and testable for a portfolio. |

## 4. Open items

- Check each target site's terms before any fetch; default is manual paste.
