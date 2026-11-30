# Apply Pie

**Fresh jobs. Before the crowd.** Live at [applypie.in](https://applypie.in).

📘 **Product overview** (vision, users, metrics, features, user journeys, system design, roadmap):
[docs/product-overview.md](docs/product-overview.md)

Apply Pie is a job-discovery service for **any role**: engineering, product, data, design, marketing, sales,
operations and more. Every day it checks the **official careers sites** of 221 companies in India and abroad. It
keeps only **new** jobs that match the user's roles and experience (nothing already sent is ever repeated) and
sends them at their chosen time (default **7 PM IST**). They arrive as an email with an Excel sheet and as a
shortlist on the website:

| Priority | Job Role | Company | Job Link | Posted Date | Experience Required | Location | Relocation | LinkedIn Referral Message |
|---|---|---|---|---|---|---|---|---|

**User flow:** landing page → sign-up (email + password) → two-step onboarding (roles and experience, then delivery
preferences) → the first search starts immediately → daily shortlist. Every step is measured with cookie-free
analytics on the admin dashboard (`/admin`).

- **Priority**: P1 = posted < 24h, P2 = 24–48h, P3 = older, P4 = date not shown. The sheet is sorted with the freshest jobs on top.
- **Experience filter**: your experience must be within **±6 months** of what the job asks for.
  For "2–4 yrs" a 3-year candidate matches. For "3+ yrs" or "minimum 3 yrs" you match only between 2.5 and 3.5 years.
- **International jobs (relocation only)**: 68 companies abroad that hire from India (Agoda, Delivery Hero, Monzo,
  N26, Trivago, PayPay…) are marked `region: international`. Their jobs outside India are included only when the
  posting offers relocation support or visa sponsorship. "Must be willing to relocate" at your own cost doesn't
  count, nor does "must already have the right to work". These jobs get a ✈ Relocation tag; turn them off in Settings.
- **LinkedIn message**: a short referral request with a one-line overview of your experience. The template is editable.
- A **Source Status** sheet, and the email, list any company site that couldn't be checked that day.

## Website

| Tab | What it does |
|---|---|
| **Jobs** | Jobs sent to you that you haven't applied to. "Mark applied" moves a job to Applied. Run a search now, or preview without emailing. |
| **Applied** | Your applications, each with a date, status (Applied, Referral requested, Interviewing, Offer, Rejected, Withdrawn) and notes. You can also add applications you found elsewhere. |
| **Companies** | Every company in the search, its last result, and pause/remove controls. **Add a company** here (see below). |
| **Settings** | Roles, years of experience, tolerance, email address, daily hour, profile and referral template, plus search history with Excel downloads. |
| **Account** | Name, login email, password. |
| **Admin** (admins only) | Analytics: visitors, sign-ups and funnel, engagement and retention, traffic sources, jobs delivered and applied, search time, response times, memory and disk, "what to watch" signals, and user/admin management. Visitors are counted without cookies. |

**Accounts.** The first account becomes the admin. Set `ALLOW_SIGNUP=0` to close sign-up.

**Private beta.** With `PRIVATE_MODE=1` (on for both hosted sites) visitors need an access code (`ACCESS_CODE` in
`.env.prod` / `.env.dev`) or an account to see anything beyond the gate. Security and privacy measures are listed in
[docs/product-overview.md §11](docs/product-overview.md#11-security-and-privacy).
Each user has their own settings, emailed-job history, applied list and reports. The company list is shared.
One search per hour serves every user due at that hour.

### Adding a company

1. On the Companies tab, enter the company name and, ideally, its careers page or any job link.
2. The company is **not** searched yet. A background check works out how to read its jobs, in this order:
   - the link itself is a hiring-platform board (Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle);
   - the careers page links to one of those platforms (most custom careers pages do);
   - the company name matches a board on Greenhouse, Lever, Ashby or SmartRecruiters;
   - the careers page can be read directly with headless Chrome.
3. It then **pulls real jobs** from that source. Results:
   - **Verified**: added to the search from the next run. You get a notification (on the site and by email) with sample job titles and how many current India jobs match your roles.
   - **Confirm**: the match came only from the company's name, which could belong to a different company. Pick the right board from the sample jobs shown and it's added.
   - **Not added**: you're told what was tried. Re-check with a better URL (the page that lists the jobs, or a single job link).

## Run it locally

```bash
make install                         # venv, dependencies, Chromium, git hooks
cp .env.example .env                 # Gmail address + App Password
make run                             # http://localhost:8000 with auto-reload; no daily emails
make check                           # lint + tests (same as CI)
```

CLI:

```bash
python -m jobagent check                     # test all active sources, show matches per company
python -m jobagent run --no-email            # build reports only (nothing is marked as sent)
python -m jobagent run                       # full run + email for every user
python -m jobagent run --user me@x.com --only Meesho Adobe
python -m jobagent testmail --to me@x.com    # check SMTP settings
python -m jobagent cleanup                   # delete old reports/history, compact the database
```

**Storage:** Excel reports are deleted as soon as they're emailed, and previews after 7 days. Search history is
kept 90 days, and the database is compacted daily at 03:30 IST. The emailed-job history that prevents repeats is
never trimmed.

## How it gets past blocked sites

1. **Use the official careers APIs.** Most careers pages are front-ends for a hiring platform (Workday, Greenhouse,
   Lever, Ashby, SmartRecruiters, Oracle). The agent calls the same public JSON endpoints those pages use. They're
   built for public listings and rarely sit behind bot protection.
2. **Behave like a polite browser.** Real browser headers, a delay between requests to the same site, retries with exponential backoff, and `Retry-After` is honoured.
3. **Fall back to a real headless browser.** If a site answers 401/403/429, the request is replayed from inside a real
   Chromium page on that careers site. Fully JavaScript-rendered sites (Microsoft, Google, Goldman Sachs, Uber) are read with Chromium directly.

It does not solve CAPTCHAs or log in anywhere. If a site still blocks it, the failure appears in the email and on the Companies tab.

## Environments and releases

| Environment | Where | Data | Daily emails | Deployed from |
|---|---|---|---|---|
| **local** | `make run` on your machine | `data/` | off | your working tree |
| **dev** | https://dev.applypie.in | server `~/jobagent/data-dev` | off (manual runs only; emails tagged `[DEV]`) | any commit |
| **prod** | https://applypie.in | server `~/jobagent/data` | on | `main` only |

Both hosted sites run on one Oracle Cloud Always Free VM as separate containers (`deploy/stack/docker-compose.yml`)
behind Caddy, which gets free HTTPS certificates. Secrets live in `.env.dev` and `.env.prod`, which are never committed.

**Workflow**

```bash
git switch -c feature/xyz dev       # 1. branch off dev
# ... code, `make run`, `make check` ...
git commit -am "Add xyz"
make deploy-dev                     # 2. try it on the dev site (real server, separate data)
git switch dev && git merge --no-ff feature/xyz && git push
git switch main && git merge --no-ff dev && git push    # 3. release
make deploy-prod                    # 4. ship; tagged vYYYY.MM.DD.HHMM
make rollback TAG=v2026.11.03.1530  # if needed
```

`deploy.sh` refuses uncommitted code and only ships `main` to prod. It runs lint and tests on the exact commit
being shipped and backs up the prod database first. It then waits for `/healthz` to report the new version,
and rolls back automatically if that fails. Accounts and history on the server are never overwritten.

Other commands: `make status`, `make logs-prod`, `make logs-dev`, `make backup` (DB backups are gzip-compressed, newest 10 kept in
`~/jobagent/data/backups`).

New server? Edit `deploy/hosts.env`; `deploy/setup-server.sh` installs Docker, firewall rules and swap on the first deploy.

## Project layout

```
jobagent/
  sources.py    one adapter per careers platform
  detect.py     new-company detection + verification
  http.py       polite HTTP client: headers, throttling, retries, browser fallback
  browser.py    headless Chromium helpers
  matching.py   role-title, India-location, experience (±6 months) and date parsing
  pipeline.py   run: fetch once → per-user filter → dedupe → prioritise → Excel → email
  report.py     Excel sheet + LinkedIn referral message
  mailer.py     SMTP / Brevo email
  store.py      SQLite: users, jobs/applications, companies, runs, notifications
  auth.py       password hashing, session secret
  web.py        FastAPI website + hourly scheduler
  templates/    pages (Jobs, Applied, Companies, Settings, Account, login/sign-up)
config/companies.yaml   built-in list, loaded into the database on first start
tests/                  pytest suite (offline; never sends email)
deploy/                 deploy.sh, server stack (compose + Caddy), hosts, DB backup
.github/workflows/      CI: lint, tests, Docker build
```
