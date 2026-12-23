# Internship Scraping Tool

A small, self-hosted tool that watches company career pages for **summer-term
internship / co-op postings** (roughly May to September) located in **Ottawa,
Kanata, Canada-remote, the UK or Ireland**, stores them in a local database, and
**emails me only the new ones**. It runs twice a day on **GitHub Actions**.
Workday refuses GitHub's servers, so the Workday companies are only checked by
local runs for now; a home-server Docker container is the planned fix.

> This repo doubles as a learning log. I'm building it to get hands-on
> experience with web scraping, hidden JSON APIs, databases, diffing, email
> automation, and CI.

## Companies tracked

**78 companies across 11 hiring platforms**, 35 of them also searched in the UK
and Ireland (set per company with `"regions"` in `companies.py`). Each company is one row of config in
[`companies.py`](companies.py); a shared scraper handles every company on the
same platform.

| Platform | Scraper | Companies |
|---|---|---|
| Workday | [`workday.py`](workday.py) | Ciena, BlackBerry, TD, CIBC, Mitel, Accenture, BDO, PwC, Thales, Lumentum, Cisco, CAE, Trend Micro, Adobe, BMO, Manulife, Sun Life, Marvell, Entrust, Salesforce, RingCentral, NAV CANADA, Curtiss-Wright, Giant Tiger, Rolls-Royce, AstraZeneca, GSK, Shell, Diageo, LSEG, Mastercard, BlackRock, State Street, Airbus, RELX, Lloyds Banking Group, Fidelity Investments |
| Oracle Recruiting Cloud | [`oracle.py`](oracle.py) | Nokia, Oracle, Fortinet, Ford, JPMorgan Chase |
| Eightfold | [`eightfold.py`](eightfold.py) | Ericsson, Lockheed Martin |
| SmartRecruiters | [`smartrecruiters.py`](smartrecruiters.py) | ServiceNow, Assent, ADGA Group |
| Ashby | [`ashby.py`](ashby.py) | Solace, Rewind, Cohere, Dominion Dynamics |
| Lever | [`lever.py`](lever.py) | Fullscript, FreeBalance, Magnet Forensics |
| Workable | [`workable.py`](workable.py) | Nuvei, Fidus Systems, Zone & Company, Export Development Canada, March Networks |
| BambooHR | [`bamboohr.py`](bamboohr.py) | Giatec Scientific, CIRA, Enghouse |
| Dayforce | [`dayforce.py`](dayforce.py) | Ross Video, Payments Canada, MindBridge, Field Effect |
| SAP SuccessFactors | [`successfactors.py`](successfactors.py) | Scotiabank, EY, Leonardo DRS, CMHC, Bank of Canada, Canadian Blood Services, Canada Post, National Research Council, Skyworks, Telus, Hydro One |
| Jibe (iCIMS) | [`jibe.py`](jibe.py) | KPMG |

**Adding a company on an existing platform = one line in `companies.py`.** A new
platform = one new scraper file plus a branch in `main.py`'s dispatcher.

## How it works

```
scrapers  ->  filter (location + summer term)  ->  SQLite (diff vs. seen)  ->  email only new postings
```

1. **Scrape** each company from its underlying JSON API (found via the browser
   Network tab), or its plain search results page where there is no usable API
   (SuccessFactors). Both are faster and more reliable than a headless browser. Every
   scraper filters at the source (location keyword / geo search) and caps its
   pagination so a run stays fast and bounded. Companies are scraped
   **concurrently** through a bounded thread pool, so a full pass costs about
   as long as the single slowest company rather than the sum of all of them.
   The work is network-bound, so threads (not processes) are the right fit; the
   pool is deliberately small to stay well clear of per-site rate limits.
2. **Filter** for internships in the target locations and the summer term (see
   below).
3. **Diff** against the SQLite database and keep only postings never seen before.
4. **Email** the new ones as a styled HTML digest (grouped by company, with an
   apply link and where the source provides it an application deadline).

### Location filter

A posting is in scope if its location mentions **Ottawa** or **Kanata**, is a
**Canada-remote** role, or is in the **UK or Ireland**. A UK or Irish country word
("United Kingdom", "Scotland", "GBR", "Ireland") always counts. A city name on its
own ("London", "Dublin", "Cambridge") only counts when nothing Canadian or American
is in the same location, because "London, Ontario", "Dublin, OH" and "Cambridge,
Massachusetts" are common in job listings.

### Year-of-study filter

Set once in `filters.py` with `INTERNSHIP_YEAR` and `GRADUATION_YEAR` (bump each
cycle). A posting is dropped if it is limited to students graduating earlier
("penultimate year" this cycle, "graduating in 2027 or 2028"), or if its title is
a placement longer than a summer ("12-month", "industrial placement", "year in
industry").

### Summer-term filter

The goal is to catch every genuine summer-term role without hand-filtering the
inbox, so the term match is deliberately careful:

- The **title is authoritative** if it names the term ("Summer Intern",
  "May 2027"), that decides it. A title that names a *different* term ("January
  … Co-op", "Fall 2027") is dropped even if its description mentions summer
  elsewhere.
- When the title is **silent**, the **description decides,** including the
  **start date**: a May/June start reads as summer, a January/September start as
  winter/fall.
- No term anywhere → dropped.

### Platform quirks

- **Eightfold**: the search API carries no description, so the scraper fetches
  the job page's schema.org **JSON-LD** to read the body and start date.
- **Dayforce**: the job search only answers with a **CSRF token**, so the scraper
  first gets one (plus its cookie) from `/api/auth/csrf`.
- **SuccessFactors**: the RSS feed stops at 20 jobs, so the scraper reads the
  search results page instead, and searches **Ottawa and Kanata separately**
  because some sites match the location exactly rather than by distance.
- **BambooHR, Dayforce, SuccessFactors**: turn away non-browser User-Agents, so
  those scrapers send a browser one.

## Project layout

```
.
├── companies.py       # the registry: one dict per company, keyed by `ats`
├── main.py            # dispatches each company to its scraper; runs the pass concurrently
├── models.py          # the Posting data structure
├── filters.py         # location + summer-term matching
├── fetch.py           # shared HTTP GET/POST with retry + backoff, used by every scraper
├── health.py          # breakage detection: flags scraper errors and unexpected zero-drops
├── database.py        # SQLite storage + diffing + per-run history (scrape_runs)
├── notifier.py        # styled HTML email digest (Gmail)
├── workday.py         # per-platform scrapers ...
├── oracle.py
├── eightfold.py
├── smartrecruiters.py
├── ashby.py
├── lever.py
├── workable.py
├── bamboohr.py
├── dayforce.py
├── successfactors.py
├── jibe.py
├── data/              # local SQLite database (committed so CI runs persist state)
├── requirements.txt
└── .github/workflows/ # scheduled daily automation
```

## Setup (local development)

```bash
python -m venv venv
venv\Scripts\activate                 # Windows PowerShell
pip install -r requirements.txt
cp .env.example .env                   # then fill in EMAIL_ADDRESS / EMAIL_APP_PASSWORD / EMAIL_TO
```

Run a full pass locally:

```bash
$env:PYTHONUTF8=1; .\venv\Scripts\python.exe main.py
```

The email requires a Gmail **app password** (not your account password) in
`.env`. On GitHub Actions the same values come from repository **secrets**.

## Running on a home server (Docker)

Workday refuses requests from cloud servers such as GitHub Actions, so the
scheduled run lives in a Docker container on a home server, managed with Dockge.

1. Every push of code to `main` builds a new image
   (`ghcr.io/naftali-s/internship-scraper:latest`) via
   [`.github/workflows/docker.yml`](.github/workflows/docker.yml).
2. In Dockge, create a stack from [`compose.yaml`](compose.yaml) and put the email
   settings in a `.env` file next to it (same names as `.env.example`).
3. The container runs [`scheduler.py`](scheduler.py), which scrapes at `RUN_TIMES`
   (default 09:00 and 17:00, `TZ` America/Toronto). The database lives in the
   stack's `./data` folder, so it survives updates.
4. To deploy a change: push from the laptop, wait for the image build, then click
   **Update** in Dockge.

## Automation

[`.github/workflows/scrape.yml`](.github/workflows/scrape.yml) runs a full pass
twice a day, at about 9am and 5pm Ottawa time (and on manual dispatch), then commits the updated database back
to the repo so the next run remembers what it has already emailed. Because the
cloud job writes `data/postings.db`, pull with rebase before pushing local work:

```bash
git pull --rebase && git push
```

## Development log

Built incrementally, see commit history for the full story. Highlights:

- Data model, SQLite storage, and set-based diffing
- Location + summer-term filtering, then a **high-precision** rewrite (title
  authoritative, description/start-date as the tiebreaker)
- Gmail notifications, upgraded to a **magazine-style HTML digest**
- Config-driven company registry + platform dispatcher
- Platform scrapers: Workday, Lever, Ashby, SmartRecruiters, Workable, Oracle,
  Eightfold, BambooHR, Dayforce, SuccessFactors, and Jibe, each with server-side
  prefiltering and bounded pagination
- Daily automation on GitHub Actions with database persistence
- Reliability: one shared retry/backoff HTTP helper across all scrapers, plus silent-breakage detection that emails an alert on a thrown error or a company dropping to zero against a positive baseline
- Bounded concurrent scraping across companies (thread pool): a full pass is about the slowest single company, not the sum of all of them