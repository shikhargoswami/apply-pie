# Apply Pie

**Fresh jobs. Before the crowd.** Live at [applypie.in](https://applypie.in).

📘 **Product overview** (vision, users, metrics, features, user journeys, system design, release history):
[docs/product-overview.md](docs/product-overview.md)

💰 **Revenue, growth and fundraising plan** (what users will pay for, referral marketplace, employer side, phases,
and the **Now / Next / Later roadmap**): [docs/monetization-and-growth.md](docs/monetization-and-growth.md#10-roadmap-now--next--later)

🚀 **Fundraising** (where early money comes from in India, step by step, and the pre-seed pitch deck):
[docs/fundraising-guide.md](docs/fundraising-guide.md) · [docs/pitch-deck.md](docs/pitch-deck.md) ·
going public on LinkedIn without being copied cheaply: [docs/launch-playbook.md](docs/launch-playbook.md)

🔎 **Diligence and premortem** (a skeptical review: pain, alternatives, riskiest assumptions, why it could fail, the
cheapest real test, verdict): [docs/diligence-premortem.md](docs/diligence-premortem.md)

🎤 **Interview preparation** (pitch, stories, experiments, PM/analyst questions with structured answers):
[docs/interview-prep.md](docs/interview-prep.md)

🎙️ **AI mock interviews (proposal)** (the spec, journey, design, cost, safety, evals, and the skills to learn):
[docs/ai-mock-interview.md](docs/ai-mock-interview.md)

✍️ **Prompt playbook** (every prompt used to build Apply Pie, rewritten to be clearer, plus a template and
standing rules for Claude): [docs/prompt-playbook.md](docs/prompt-playbook.md)

Apply Pie is a job-discovery service for **any role**: engineering, product, data, design, marketing, sales,
operations and more. Every day it checks the **official careers sites** of 216 companies in India and abroad. It
keeps only **new** jobs that match the user's roles and experience (nothing already sent is ever repeated) and
sends them at their chosen time (default **7 PM IST**). They arrive as an email with an Excel sheet and as a
shortlist on the website:

| Priority | Job Role | Company | Job Link | Posted Date | Experience Required | Location | Relocation | LinkedIn Referral Message |
|---|---|---|---|---|---|---|---|---|

**User flow:** landing page → sign-up (name, email, password, "18+ and I agree to the Terms") → two-step onboarding
(roles and experience, then delivery preferences) → the first search starts immediately → confirm the email address
(daily emails wait for it; jobs show on the site either way) → daily shortlist. Every step is measured with cookie-free
analytics on the admin dashboard (`/admin`).

- **Priority**: P1 = posted < 24h, P2 = 24–48h, P3 = older, P4 = date not shown. The sheet is sorted with the freshest jobs on top.
- **Experience filter**: your experience must be within **±6 months** of what the job asks for.
  For "2–4 yrs" a 3-year candidate matches. For "3+ yrs" or "minimum 3 yrs" you match only between 2.5 and 3.5 years.
- **International jobs (relocation only)**: 77 companies abroad that hire from India (Agoda, Delivery Hero, Monzo,
  N26, Trivago, PayPay…) are marked `region: international`. Their jobs outside India are included only when the
  posting offers relocation support or visa sponsorship. "Must be willing to relocate" at your own cost doesn't
  count, nor does "must already have the right to work". These jobs get a ✈ Relocation tag; turn them off in Settings.
- **LinkedIn message**: a short referral request with a one-line overview of your experience. The template is editable.
- A **Source Status** sheet, and the email, list any company site that couldn't be checked that day.

## Website

| Tab | What it does |
|---|---|
| **Jobs** | Jobs sent to you that you haven't applied to. "Mark applied" moves a job to Applied. Run a search now (needs a confirmed email), or preview without emailing. **Get Pro** and **Request referral** join waitlists for features that don't exist yet (each asks in a pop-up first). |
| **Applied** | Your applications, each with a date, status (Applied, Referral requested, Interviewing, Offer, Rejected, Withdrawn) and notes. You can also add applications you found elsewhere. |
| **Companies** | Every company in the search, its last result, a link to its careers page, and pause/remove controls. **Add a company** here (see below). |
| **Settings** | Roles (up to 8, picked from ~360 suggestions or typed), years of experience, tolerance, email address, daily hour, new-feature emails on/off, profile and referral template, plus search history with Excel downloads. |
| **Account** | Name, login email (changing it needs the current password), password. |
| **Admin** (admins only) | Analytics: visitors, sign-ups and funnel, engagement and retention, traffic sources, jobs delivered and applied, search time, response times, memory and disk, "what to watch" signals, feature announcements, **waitlist** counts and most-wanted referral companies, and users (with
each one's email time and search status) and admins. Visitors are counted without cookies; scanners and visits that stop at the access-code page aren't counted. Search time is shown against its 2-hour head start. |

Jobs, Settings and Companies open with a **What's new** sliding card about that tab's new features (30 days each).
Anything that asks the user to act (confirm the email, send a new link, join a waitlist) is a **pop-up**; plain
feedback ("Saved") is a short notification.

**Accounts.** The first account becomes the admin. Set `ALLOW_SIGNUP=0` to close sign-up. Sign-up needs a name and
the 18+ / Terms consent; new accounts confirm their email before daily emails start (older accounts count as
confirmed). `/terms` and `/privacy` name a grievance contact when `GRIEVANCE_EMAIL` is set; otherwise they say
"reply to any email".

**Private beta.** With `PRIVATE_MODE=1` (on for both hosted sites) visitors need an access code (`ACCESS_CODE` in
`.env.prod` / `.env.dev`) or an account to see anything beyond the gate. Security and privacy measures are listed in
[docs/product-overview.md §11](docs/product-overview.md#11-security-and-privacy).
Each user has their own settings, emailed-job history, applied list and reports. The company list is shared.

**Delivery timing.** The search for the users due at an hour starts 2 hours early (at :00; 45 minutes until 5 Dec 2026,
when everyone's email moved to 19:00) and their emails go out on the hour. A search usually takes 15 minutes to 2 hours, but since every matching Workday job is read (2 Dec), a day
when Workday rate-limits the server can stretch it past the hour; the email then goes out as soon as the search ends
(it waits up to an hour, then searches again). Since 5 Dec a **cut-off** stops the scheduled search 5 minutes before
the hour: companies it didn't reach are marked "out of time" and searched again for the next email (jobs stay eligible for
30 days, so they arrive a day late, not never). Later hours queue behind a slow search instead of being skipped,
and a search stuck past 3 hours is stopped. Accounts whose email isn't confirmed aren't searched for until it is.
On Workday, a company whose India list is short (at most 3 pages per role searched) is read once for all roles and
matched here; a long one is searched role by role. A search under 2 hours old that covers
the roles is reused instead of crawling again; a job posted in that window arrives the next day. "Search now" queues
behind a running search instead of being refused, and only the person who asked sees "search running".

### Adding a company

1. On the Companies tab, enter the company name and, ideally, its careers page or any job link.
2. The company is **not** searched yet. A background check works out how to read its jobs, in this order:
   - the link itself is a hiring-platform board (Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle);
   - the careers page links to one of those platforms (most custom careers pages do);
   - the company name matches a board on Greenhouse, Lever, Ashby or SmartRecruiters;
   - the careers page can be read directly with headless Chrome (**admins only**: the browser runs unsandboxed).

   The link must be a public website; internal and cloud-metadata addresses are refused.
3. It then **pulls real jobs** from that source. Results:
   - **Verified**: added to the search from the next run. You get a notification (on the site and by email) with sample job titles and how many current India jobs match your roles.
   - **Confirm**: the match came only from the company's name, which could belong to a different company. Pick the right board from the sample jobs shown and it's added.
   - **Not added**: you're told what was tried. Re-check with a better URL (the page that lists the jobs, or a single job link).

### Announcing a new feature

**Every customer-facing feature ships with one of these.**

1. Add an entry to [config/announcements.yaml](config/announcements.yaml): launch date, what's new, how to use it,
   why it helps, and the page the button opens (add `?ref=announcement` to see clicks under Acquisition on the admin
   page). That page's **What's new** card shows it for 30 days.
2. Deploy it with the feature.
3. On the admin page, under **Announcements**, click **Email me a preview**, check it, then **Send to N users**.

Each user gets each announcement once (a second click or a restart never re-sends), only if "Email me when a new
feature launches" is on in their Settings (on by default), and at the address their daily email goes to.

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
2. **Behave like a polite browser.** Real browser headers, a delay between requests to the same site (all Workday
   companies share one pace, because Workday limits per server address), retries with exponential backoff, and
   `Retry-After` is honoured. Workday job details are saved for 30 days, so later searches only fetch new jobs.
3. **Retry, then rescue.** Companies that answer 429 (too many requests) are retried after a 2-minute pause. Any still
   refused are read through **one Chromium page per company**, one company at a time, with pauses of 20/40/60 s if
   even that is refused and a retry if the careers page redirects itself mid-request. Sites that answer 401/403 are
   read the same way.
4. **Read JavaScript-only sites with Chromium.** Microsoft, Google, Goldman Sachs, Uber and careers pages an admin
   adds start at the beginning of the search, alongside the API companies. Only one Chromium runs at a time, and the
   whole search runs in a separate low-priority process, so the website stays fast on the 1 GB server.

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
`~/jobagent/data/backups`), and `make access-report ENV=prod|dev` (who is hitting the site, from a temporary web
server log kept 7 days; how to switch it off is in `deploy/stack/Caddyfile`).

New server? Edit `deploy/hosts.env`; `deploy/setup-server.sh` installs Docker, firewall rules and swap on the first deploy.

## Project layout

```
jobagent/
  sources.py    one adapter per careers platform
  detect.py     new-company detection + verification
  http.py       polite HTTP client: headers, throttling, retries, browser fallback
  browser.py    headless Chromium: one page reused per company, retries on redirects and rate limits
  matching.py   role-title, India-location, experience (±6 months) and date parsing
  pipeline.py   search (early, or reused if < 2 h old) → per-user filter → dedupe → prioritise → Excel → email on the hour
  report.py     Excel sheet + LinkedIn referral message
  emails.py     email design (daily shortlist, notices)
  mailer.py     SMTP / Brevo email
  analytics.py  cookie-free analytics + admin dashboard metrics
  housekeeping.py  daily clean-up of reports, history and the database
  announcements.py new-feature emails (send once per user, from the admin page) + What's new cards
  config.py     defaults, timing constants, built-in company loader
  store.py      SQLite: users, jobs/applications, companies, runs, notifications, job details, waitlists
  auth.py       password hashing, session secret, password-reset and email-confirmation links
  web.py        FastAPI website + scheduler (search 2 h ahead, email at :00)
  templates/    pages (Jobs, Applied, Companies, Settings, Account, login/sign-up, Terms, Privacy)
config/companies.yaml   built-in list, loaded into the database on first start (`careers:` overrides the link)
config/announcements.yaml   new-feature emails + What's new cards (one per customer-facing feature)
config/roles.txt        role suggestions for the Settings autocomplete
tests/                  pytest suite (offline; never sends email)
deploy/                 deploy.sh, server stack (compose + Caddy), hosts, DB backup, access_report.py
.github/workflows/      CI: lint, tests, Docker build
```
