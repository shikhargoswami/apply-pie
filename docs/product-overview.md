# Apply Pie: Product Overview

> **Job hunting, easy as pie.** Every evening, Apply Pie reads the official careers sites of 118 companies. It keeps
> only the new roles that fit your role and experience, and emails them to you as an Excel sheet. Each job comes with
> a LinkedIn referral message ready to send.

| | |
|---|---|
| **Product** | Apply Pie (web app + daily email agent) |
| **Live** | Production: https://applypie.in · Test (dev): https://dev.applypie.in |
| **Status** | Production and dev both run release `v2026.11.25.1434` (rename, redesign, applypie.in, 68 international companies, storage housekeeping). |
| **Code** | https://github.com/shikhargoswami/apply-pie (private): `jobagent/` Python package, `config/companies.yaml`, `deploy/` |
| **Doc owner** | Product |
| **Last updated** | 25 Nov 2026 |

**Contents:**
1. [Summary](#1-summary)
2. [The problem](#2-the-problem)
3. [Who it's for](#3-who-its-for)
4. [What Apply Pie is](#4-what-apply-pie-is)
5. [Goals, non-goals and success metrics](#5-goals-non-goals-and-success-metrics)
6. [Features](#6-features) (incl. the [admin dashboard](#63-admin-dashboard-admin-admins-only))
7. [How it works](#7-how-it-works)
8. [User journeys](#8-user-journeys)
9. [System design](#9-system-design)
10. [Environments, releases and operations](#10-environments-releases-and-operations)
11. [Security and privacy](#11-security-and-privacy)
12. [Key product decisions](#12-key-product-decisions)
13. [Limitations and risks](#13-limitations-and-risks)
14. [Roadmap](#14-roadmap)
15. [Release history](#15-release-history)
16. [Glossary](#16-glossary)

---

## 1. Summary

Job seekers for roles like **Product Manager** and **Business Analyst** waste hours checking dozens of careers
pages. They miss fresh postings and see the same jobs again and again. Apply Pie does the checking for them:

- **Where it looks:** the companies' **official careers sites**, not job boards or reposts. That's 50 top employers
  hiring in India plus 68 international companies that hire from India.
- **What it keeps:** jobs matching your **role** and your **experience within ±6 months**, posted in the last 30 days.
  It **never sends the same job twice**.
- **How it ranks them:** jobs posted in the **last 24 hours** go to the top (P1), then 24–48 hours (P2), then older ones.
- **What you get:** an **email at 7 PM IST** with an Excel sheet. Each job has the company, link, posted date,
  experience required and a **personalised LinkedIn referral message**.
- **Jobs abroad:** included **only when the company offers relocation or visa sponsorship**.
- **The website:** triage jobs, copy referral messages, track applications through to an offer, and add
  companies. A new company is added only after the system proves it can read that company's jobs.

---

## 2. The problem

| Pain | What happens today |
|---|---|
| **Too many places to check** | Each company has its own careers site (Workday, Greenhouse, custom pages…). Checking 50+ of them daily isn't realistic. |
| **Freshness matters** | Early applicants and referrals win. A job seen on day 5 already has hundreds of applicants. |
| **Noisy job boards** | Aggregators repost stale or duplicate listings, and filter poorly by experience. |
| **Experience mismatch** | Searching "Product Manager" returns roles from intern to director, so candidates waste time on roles they can't get. |
| **Referrals are tedious** | A personal LinkedIn referral note for every job is valuable but repetitive to write. |
| **Relocation is unclear** | For jobs abroad, candidates can't tell which companies will actually move them. |
| **Tracking is scattered** | Applications live in spreadsheets, notes and inboxes. |

---

## 3. Who it's for

**Primary persona: "The switcher".** Has 2–6 years of experience as an analyst or associate PM in India. Wants a
better PM/BA role at a top product company, in India or abroad. Is time-poor, with a full-time job. Relies on
referrals, and checks email and LinkedIn daily.

**Secondary personas:**
- **The relocator:** open to Bangkok, Berlin, Amsterdam, Dubai or Singapore, but only with relocation or visa support.
- **The helper:** a mentor or friend who sets up accounts for others. Several users share one company list, each
  with their own roles and experience.
- **The admin:** whoever runs the site. Their account is the first one created; they curate the company list and
  watch for sources that stop working.

---

## 4. What Apply Pie is

Apply Pie has two parts that work together:

1. **The agent** runs every hour and picks up each user at their chosen time (default 19:00 IST). It reads job
   postings straight from the companies' hiring systems, filters and ranks them, and emails the result.
2. **The website** is where users set preferences, review and act on jobs, track applications and manage companies.

It's **not** a job board, an auto-apply bot, a scraper of LinkedIn or Naukri, or a CAPTCHA solver. It only reads
public company job listings, the same ones the company's own careers page shows.

---

## 5. Goals, non-goals and success metrics

**Goals:**
- Deliver **every relevant new job** from the tracked companies **within a day of posting**.
- Keep the email **high-signal**: right role, right experience, never a repeat.
- Turn a job into an action in **under a minute**: open, copy the referral note, mark applied.
- Let users **extend coverage themselves** by adding companies safely.

**Non-goals for now:**
- Auto-applying, or logging in to any third-party site.
- Coverage of every company in the world. The list is curated and can be extended.
- A mobile app. The site works on phones.

**Success metrics** (now visible on the [admin dashboard](#63-admin-dashboard-admin-admins-only)):

| Metric | Why it matters | Target |
|---|---|---|
| Daily email delivered on time | Core promise | ≥ 99% of days |
| Source health (companies read without error) | Coverage | ≥ 95% of active companies |
| Share of emailed jobs that are P1 (< 24h) | Freshness | Rising over time |
| Jobs marked Applied ÷ jobs emailed | Relevance | ≥ 20% |
| Referral messages copied per active user per week | Action-driving | ≥ 3 |
| Time from "add company" to verified | Self-serve coverage | < 2 minutes |
| Duplicate jobs re-sent | Trust | 0 |

---

## 6. Features

### 6.1 Daily job email
- An Excel sheet with two tabs: **New Jobs** and **Source Status** (which companies couldn't be read today).
- New Jobs columns: Priority, Job Role, Company, Job Link, Posted Date, Experience Required, Location, Relocation,
  LinkedIn Referral Message. Rows are sorted freshest first; P1 and P2 rows are highlighted.
- The email body shows the top 15 jobs and lists any failed sources.
- The subject looks like `[Apply Pie] 5 new Product Manager/Business Analyst roles – 25 Nov 2026 (2 fresh)`.

### 6.2 Website tabs

| Tab | What users can do |
|---|---|
| **Landing page** (logged out) | Learn what it does, create an account, log in |
| **Jobs** | See stats (to apply, fresh, applied, last search). Search and filter by freshness or "Abroad". **Copy the referral message**, open the job, mark it applied. Run a search now (with or without email). |
| **Applied** | See counts by status, filter and search, edit date, status and notes per application, and add applications found elsewhere. Statuses: Applied, Referral requested, Interviewing, Offer, Rejected, Withdrawn. |
| **Companies** | See all 118 companies with a health dot and an International badge, plus search and filters. **Add a company** (optionally "based abroad"); it's verified before going live. Pause, resume or remove. |
| **Settings** | Roles, years of experience, tolerance, max job age; whether to include jobs without a stated experience; whether to include abroad jobs with relocation. Daily email on/off, time and recipient. Name, title and experience overview, a referral template with **live preview**, and search history with Excel downloads. |
| **Account** | Name, login email, password change, and a "Send test email" button |
| **Header** | Notifications bell, light/dark toggle, account menu. On phones a bottom tab bar replaces the header tabs. |

### 6.3 Admin dashboard (`/admin`, admins only)
A single page for the person running the site. It has a 7 / 30 / 90-day range, and every figure is compared with
the previous period.

| Section | What it answers |
|---|---|
| **What to watch** | Plain-language flags: searches near their 1-hour limit, low memory, a full disk, slow pages, server errors, failing sources, unsent emails, low sign-up rate, poor retention |
| **Growth** | Visitors, sign-ups, visitor → sign-up conversion, active users; visitors per day; total accounts |
| **Sign-up funnel** | Visited → opened sign-up → created account → received a job email → marked a job applied, with step-to-step conversion |
| **Engagement** | Daily, weekly and monthly active users; stickiness (DAU/MAU); 7-day retention; share of new users who customised settings |
| **Acquisition** | Traffic sources (referring sites and `?ref=` / `?utm_source=` tags), top pages, devices |
| **Value delivered** | Emails sent, jobs delivered, applications, apply rate; delivered vs applied per day; fresh and abroad share; application pipeline; feature use (e.g. referral copies); top companies; searched roles |
| **Scale & health** | Daily search time against its 1-hour budget, response times (median and slowest 5%) per page, server errors, memory, disk, database size, search outcomes, company sources failing |
| **Users** | Every account with join date, last seen, what they search, jobs delivered and applied; make or remove admins |

**How it's measured, and privacy:**
- Page views, response times and product events (sign-up, log-in, applied, referral copied, job opened…) go to
  an `events` table.
- Visitors are counted **without cookies**: a daily-rotating hash of IP, browser and a server secret. Raw IPs are
  never stored, the same person counts once per day, and bots and monitors are ignored.
- Writes are buffered and flushed every 10 seconds.
- Per-request timing rows are kept 30 days; other events 365 days.

The first account is the admin. More admins can be made from the Users table, or with
`python -m jobagent admin someone@example.com`.

### 6.4 Referral messages
The template supports these placeholders: `{referrer} {role} {company} {link} {job_id} {years} {name}
{current_title} {experience_summary}`. Each job gets its own filled-in message, in the Excel sheet and through
the **Referral msg** button.

### 6.5 Accounts and sharing
- Anyone can sign up. The **first account is the admin**.
- Each user has their **own** settings, emailed-job history, applications and reports.
- The **company list is shared**. Only the admin, or the person who added a company, can change it.

---

## 7. How it works

### 7.1 The daily search, in plain words

```mermaid
flowchart LR
    A[Hourly tick] --> B{Any user due<br/>this hour?}
    B -- no --> Z[Wait]
    B -- yes --> C[Fetch jobs once from all active companies<br/>for everyone's roles]
    C --> D[For each user:<br/>role, experience, age, abroad filters]
    D --> E[Drop jobs already sent<br/>to this user]
    E --> F[Rank P1 → P4,<br/>write referral messages]
    F --> G[Excel + email]
    G --> H{Email sent?}
    H -- yes --> I[Mark jobs as sent<br/>show on Jobs tab]
    H -- no --> J[Keep them for the next run]
```

### 7.2 The rules

| Rule | How it's decided |
|---|---|
| **Role match** | Job title contains one of your roles. "Product Manager" also matches "Senior Product Manager" and "Product Management Lead"; "Business Analyst" also matches "Business Analysts". Titles with intern, internship or trainee are excluded. |
| **Experience (±6 months)** | Read from the job description. For a range like "2–4 years" you must be within 1.5–4.5. For an open-ended "3+ years" or "minimum 3 years" you must be within 2.5–3.5, a strict reading that avoids senior roles. Jobs with no stated experience are skipped unless you opt in. |
| **Location** | India companies: India jobs only. International companies: India jobs, plus jobs abroad **only if the posting offers relocation**. |
| **Relocation** | Counts: "relocation support/package/assistance", "we can help you relocate", "visa sponsorship". Doesn't count: "must be willing to relocate" (at your own cost), "no relocation", "unable to sponsor", "must already have the right to work". |
| **Age** | Posted within the last 30 days (adjustable). |
| **Priority** | P1 posted < 24h · P2 24–48h · P3 older · P4 date not shown |
| **No repeats** | A job (company + job id) is never sent to the same user twice. It counts as sent only **after the email goes out**, so a failed email never loses jobs. |

### 7.3 Reading careers sites reliably

Many sites block automated access. Apply Pie works in layers, from the cheapest and most reliable to the heaviest:

1. **Official hiring-platform APIs.** Most careers pages run on a hiring platform. Apply Pie reads the same public
   job data those pages load: Greenhouse (60 companies), Workday (15), Lever (15), Ashby (12), SmartRecruiters (9),
   Oracle Recruiting (JPMorgan), plus custom sources for Amazon and Atlassian.
2. **Polite behaviour.** Real browser headers, at least 0.6 s between requests to the same site, retries with
   exponential backoff, and respect for the site's "retry after" signal.
3. **Real-browser fallback.** If a site refuses (401, 403 or 429), the request is replayed from inside a real
   headless Chrome page on that careers site.
4. **Full browser reading** for JavaScript-only sites: Microsoft, Google, Goldman Sachs and Uber.

It never solves CAPTCHAs or logs in. Failures appear in the email's Source Status and on the Companies tab.

### 7.4 Adding a company safely

A new company joins the search **only after Apply Pie has actually pulled real jobs from it**:

1. Is the URL itself a job board (Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle)?
2. Does the careers page link to one? Checked in the raw page first, then in a real browser.
3. Does the company name match a board? These matches **need user confirmation**, because a name can belong to a
   different company. The user picks the right one from sample jobs.
4. Otherwise, read the careers page with headless Chrome.

The user is notified on the site and by email with sample job titles and how many current jobs match their roles.

---

## 8. User journeys

### 8.1 First-time user: sign up to first email

```mermaid
journey
    title First day with Apply Pie
    section Discover
      Opens applypie.in, reads the landing page: 4: User
      Clicks "Create a free account": 5: User
    section Set up
      Signs up (name, email, password): 4: User
      Lands on Settings, sets roles and years: 4: User
      Adds name, title, one-line experience: 3: User
      Checks the referral preview, saves: 5: User
    section First results
      Clicks "Preview" or waits for 7 PM: 3: User
      Receives the email with the Excel sheet: 5: User
      Opens Jobs tab, copies referral message: 5: User
```

```mermaid
flowchart TD
    L[Landing page] --> S[Create account]
    S -->|first account ever| ADM[Becomes admin]
    S --> ST[Settings: roles, years, profile, referral template]
    ADM --> ST
    ST --> SV[Save]
    SV --> J[Jobs tab: empty state<br/>'Your pie is still baking']
    J -->|Preview| P[Search runs ~5-15 min<br/>banner + auto-refresh]
    P --> R[Excel in Search history<br/>nothing is marked as sent]
    J -->|Search now & email / 7 PM| E[Email arrives]
    E --> JT[Jobs tab fills up]
```

### 8.2 The daily loop: email to application

```mermaid
flowchart TD
    E[7 PM email:<br/>N new roles, P1 on top] --> O[Open applypie.in/jobs]
    O --> F{Filter}
    F -->|Fresh < 24h| L[Job list]
    F -->|Abroad| L
    F -->|Search company/city| L
    L --> A[Open the job on the official site]
    L --> C[Copy referral message]
    C --> LI[Send on LinkedIn to an employee]
    A --> AP[Apply on company site]
    AP --> M[Mark applied]
    M --> T[Applied tab:<br/>status, date, notes]
    T --> U[Update status over time:<br/>Referral requested → Interviewing → Offer]
```

### 8.3 Adding a company

```mermaid
sequenceDiagram
    actor U as User
    participant W as Website
    participant V as Verifier (background)
    participant S as Careers site / job board
    U->>W: Companies → name + careers URL (+ "based abroad")
    W-->>U: "Checking…" (company is NOT searched yet)
    W->>V: start verification
    V->>S: detect platform, pull sample jobs
    alt jobs pulled from a board linked by the company
        V->>W: status = active
        W-->>U: Notification + email: "Verified, 7 jobs match your roles"
    else matched only by name
        V->>W: status = needs confirmation (options with sample jobs)
        U->>W: picks the right board
        W-->>U: "Added"
    else nothing readable
        V->>W: status = not added (what was tried)
        U->>W: Re-check with a better URL, or remove
    end
```

### 8.4 Looking for jobs abroad

1. Settings → "Include jobs abroad that offer relocation". It's on by default.
2. The evening email includes roles like *Agoda: Senior Business Analyst (Bangkok-based, relocation package)*.
3. On the Jobs tab, the **Abroad** filter shows only these jobs, each with a blue **✈ Relocation** tag.
4. Excel: the Relocation column reads "Abroad - relocation offered".

### 8.5 Screen map

```mermaid
flowchart LR
    LP[Landing /] --> LG[Log in]
    LP --> SU[Create account]
    LG --> JB[Jobs]
    SU --> SE[Settings]
    JB <--> AP[Applied]
    JB <--> CO[Companies]
    JB <--> SE
    JB <--> AC[Account]
    JB -.-> NB[Notifications]
    JB -.-> XL[Excel download]
```

---

## 9. System design

### 9.1 Architecture

```mermaid
flowchart TB
    subgraph Users
        B[Browser / phone]
        M[Email inbox]
    end
    subgraph Server["Oracle Cloud Always Free VM (1 GB RAM + 2 GB swap)"]
        C[Caddy<br/>HTTPS, redirects]
        subgraph APP["app container (prod)"]
            WEB[FastAPI website<br/>Jinja pages]
            SCH[Scheduler<br/>hourly tick]
            PIPE[Pipeline<br/>fetch → filter → rank → report]
            DET[Company verifier]
            CHR[Headless Chrome<br/>max 2 pages]
        end
        DEV[app-dev container<br/>same code, own data,<br/>no scheduled emails]
        DB[(SQLite<br/>data/jobagent.db)]
        RP[/Excel reports/]
    end
    subgraph Sources["Official careers sources"]
        GH[Greenhouse / Lever / Ashby /<br/>SmartRecruiters / Workday / Oracle]
        CU[Amazon / Atlassian APIs]
        JS[JS-only careers pages]
    end
    SMTP[Gmail SMTP<br/>or Brevo API]

    B -->|applypie.in| C --> WEB
    B -->|dev.applypie.in| C --> DEV
    WEB --> DB
    SCH --> PIPE
    WEB -->|Search now| PIPE
    WEB -->|Add company| DET
    PIPE --> GH & CU
    PIPE --> CHR --> JS
    DET --> GH & CHR
    PIPE --> DB & RP
    PIPE --> SMTP --> M
```

### 9.2 Components

| Component | File | Responsibility |
|---|---|---|
| Website | `jobagent/web.py`, `templates/`, `static/` | Pages, forms, sessions, notifications, hosting the scheduler |
| Scheduler | `web.py` (APScheduler) | Hourly tick at :00; runs users whose hour has come |
| Pipeline | `pipeline.py` | Fetch once for all users' roles, then per-user selection, report, email and history |
| Source adapters | `sources.py` | One adapter per platform; turns each into a common `Job` |
| HTTP client | `http.py` | Headers, per-site throttling, retries, browser fallback |
| Browser | `browser.py` | Headless Chromium: API calls from inside a page, scraping JS sites |
| Matching | `matching.py` | Title, India, experience, dates, relocation |
| Verifier | `detect.py` | Works out how to read a new company and proves it |
| Reports | `report.py`, `mailer.py` | Excel, referral messages, email (SMTP or Brevo) |
| Storage | `store.py` | SQLite schema, migrations, queries |
| Auth | `auth.py` | Password hashing, session secret, sign-up policy |
| Company list | `config/companies.yaml` | 118 built-in companies, loaded into the database |

### 9.3 Daily run: sequence

```mermaid
sequenceDiagram
    participant T as Scheduler (19:00 IST)
    participant P as Pipeline
    participant A as Adapters (8 threads)
    participant Br as Browser sources (2 threads)
    participant DB as SQLite
    participant E as Email
    T->>P: run(users due now)
    P->>DB: active companies + users' settings
    par API sources
        P->>A: fetch(company, roles)
    and JS sources
        P->>Br: fetch(company, roles)
    end
    A-->>P: jobs (+ errors per company)
    Br-->>P: jobs
    P->>DB: record source health
    loop each user
        P->>DB: jobs already sent to user
        P->>P: filter, rank, referral messages
        P->>P: write Excel
        P->>E: send email
        E-->>P: ok
        P->>DB: mark sent, save run
    end
```

**Concurrency:** only one search runs at a time. A scheduled run waits for a manual run to finish rather than
skipping the day.

### 9.4 Data model

```mermaid
erDiagram
    USERS ||--o{ USER_JOBS : "sent / applied"
    USERS ||--o{ RUNS : "searches"
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ COMPANIES : "added (user companies)"
    USERS {
        int id
        text email
        text password_hash
        text name
        bool is_admin
        json settings "roles, years, template, run_hour..."
    }
    USER_JOBS {
        int id
        int user_id
        text key "company + job id (dedup)"
        text title
        text company
        text url
        text location
        text posted_at
        text experience
        text priority
        bool relocation
        text emailed_at
        text applied_at
        text app_status
        text notes
        text source "agent or manual"
    }
    COMPANIES {
        int id
        text name
        text ats
        json config "how to read it"
        text status "active, checking, needs_confirmation, failed"
        bool enabled
        text origin "builtin or user"
        text region "india or international"
        int last_found
        text last_error
    }
    RUNS {
        int id
        int user_id
        text status "ok, partial, failed"
        int new_jobs
        text report "Excel file"
    }
    NOTIFICATIONS {
        int id
        int user_id
        text level
        text message
        bool read
    }
    SEEDED_COMPANIES {
        text name "built-ins already added once"
    }
```

When a release adds new built-in companies, they're added to existing databases automatically. Built-ins an
admin removed are **not** brought back.

### 9.5 Scale and limits today

| Item | Today |
|---|---|
| Companies | 118 (50 India, 68 international) |
| Full search time on the server | About 5–15 min. The 68 international companies alone take ~36 s; the JS-only sites are the slow part. |
| Memory headroom during a search | ~280 MB free on the 1 GB VM |
| Users | Designed for tens. Fetching happens once per hour for all due users. |
| Data | One SQLite file (well under 1 MB today); gzip backups, newest 10 kept. See [Storage](#96-storage-and-housekeeping). |

### 9.6 Storage and housekeeping

The server has a small disk and runs unattended, so nothing is allowed to grow without limit:

| What | Rule |
|---|---|
| **Excel reports** | Deleted **right after they're emailed**, since the inbox keeps the copy. Previews, and reports whose email failed, are kept **7 days** for download. |
| **Search history** | Trimmed to **90 days** |
| **Notifications** | Read ones removed after **30 days**, any after **90 days** |
| **Analytics events** | Per-request timing rows 30 days; page views and product events 365 days |
| **Database** | Compacted (`VACUUM`) after each clean-up |
| **Emailed-job history** | **Never trimmed**: it's what guarantees a job is never sent twice |
| **Database backups** | Taken before every production deploy; gzip-compressed, **newest 10** kept |
| **Container logs** | Capped at 3 × 10 MB per container |
| **System journal** | Capped at 200 MB |
| **Docker images and build cache** | Old images, and build cache older than 7 days, removed on every deploy |

The clean-up runs **daily at 03:30 IST** and on every start. Run it by hand with `python -m jobagent cleanup`.

---

## 10. Environments, releases and operations

| Environment | URL | Data | Daily emails | Ships from |
|---|---|---|---|---|
| Local | `make run` → localhost:8000 | `data/` | Off | Working copy |
| Dev (test) | https://dev.applypie.in | server `data-dev/` | Off. Manual runs only; emails tagged `[DEV]` | Any commit |
| Production | https://applypie.in | server `data/` | On | `main` only |

Non-production sites show an environment badge, and the footer shows the running version.

```mermaid
flowchart LR
    F[feature/* branch] -->|make check| D[dev branch]
    D -->|make deploy-dev| DS[dev.applypie.in]
    DS -->|tested| MN[main]
    MN -->|make deploy-prod| GATE{Gates}
    GATE -->|clean tree, on main,<br/>lint + tests pass| BK[Back up prod DB]
    BK --> BUILD[Build + start]
    BUILD --> HC{Health check<br/>new version?}
    HC -- yes --> TAG[Tag release vYYYY.MM.DD.HHMM]
    HC -- no --> RB[Automatic rollback]
```

**Operations:**
- `make status`: container health and the version running on each site.
- `make logs-prod` and `make logs-dev`: follow the logs.
- `make backup`: on-demand database backup.
- `make rollback TAG=…`: redeploy an earlier release.
- `python -m jobagent cleanup`: run the storage clean-up now.

**Quality:**
- 64 automated tests and lint checks, run before every push and every deploy.
- GitHub Actions CI (lint, tests, Docker build) runs on every push to `main` and `dev` and on pull requests.

**Code:** https://github.com/shikhargoswami/apply-pie (private). `main` = production, `dev` = integration,
`feature/*` for work in progress.

**Hosting:** Oracle Cloud Always Free (Mumbai), Docker Compose, Caddy with free Let's Encrypt certificates.
Domain `applypie.in` (GoDaddy DNS; `www` and the old `sslip.io` addresses redirect).

---

## 11. Security and privacy

- Passwords are hashed with PBKDF2-SHA256 (240k iterations). Sessions use signed cookies, HTTPS-only on hosted sites.
- Each user sees only their own jobs, applications and reports. Report downloads are checked against the owner.
- Secrets (email password, keys) live in `.env.*` files on the server, never in the code repository.
- Redirects after actions never send users to other websites.
- Apply Pie reads only public job listings. It stores no third-party credentials.
- **Open gaps** (see [Roadmap](#14-roadmap)):
  - No email verification at sign-up, so someone could make the site email an address they don't own.
  - No CSRF tokens on forms.
  - No login rate limiting.

---

## 12. Key product decisions

| Decision | Why | Trade-off |
|---|---|---|
| **Official sources only** | Freshest, most accurate, no reposts | Coverage limited to companies we can read |
| **Strict "N+ years" reading** (±6 months around N) | Keeps senior roles out of a 3-year candidate's list | Some stretch roles are hidden |
| **Unknown experience excluded by default** | Higher signal | Some good jobs hidden (opt-in switch) |
| **Mark as sent only after email succeeds** | A failed email never loses jobs | A job may wait a day if email breaks |
| **Abroad only with stated relocation** | Matches the "only with relocation" requirement; avoids false hope | Misses companies that relocate without saying so in the posting |
| **Verify before adding a company** | Bad sources never pollute results | Adding takes a minute and sometimes a confirmation |
| **Fetch once, filter per user** | Cheap on a tiny server; polite to sites | All users share one search time per hour |
| **Server-rendered pages, little JavaScript** | Fast, simple, works without JS | Less "app-like" interactivity |
| **Free hosting (Oracle Always Free)** | ₹0 running cost | 1 GB RAM limits heavy browser scraping |

---

## 13. Limitations and risks

| Area | Limitation / risk | Mitigation |
|---|---|---|
| Coverage | Some big names (Booking.com, Zalando, Revolut, Shopify, Klarna, Skyscanner) need heavy browser scraping, which is too much for the 1 GB server | Larger server later; users can add them manually |
| Source changes | Careers sites change their systems, which can silently break a source | Source Status in every email; health dots on Companies |
| Blocking | Sites may tighten bot protection | Layered fetching; no CAPTCHA solving by design |
| Parsing | Experience and relocation are read from free text, so some will be missed or misread | Tests built from real postings; opt-in for unknown experience |
| Open sign-up | Abuse of the email feature (no verification yet) | Email verification and rate limits are the top roadmap item |
| Single server | One VM, no off-site backups, Ubuntu 20.04 out of support | Off-site backups, uptime monitoring, OS upgrade |
| Idle reclaim | Oracle can reclaim idle Always Free VMs | Daily activity; upgrading to Pay-As-You-Go (still free) removes the risk |

---

## 14. Roadmap

**Now: trust and safety** (before promoting the site)
1. Email verification at sign-up, plus "forgot password".
2. CSRF protection, login rate limiting, and a cap on test emails.

**Next: reliability**
3. Nightly off-site database backups (Oracle Object Storage) and tested restores.
4. Uptime monitoring on `/healthz`, error reporting, and an alert when the 7 PM run fails.
5. Move searches into a separate worker so the site stays fast during searches.
6. Auto-deploy dev from GitHub; production deploys need approval. Protect `main`: CI is in place, but branch
   protection on a private repo needs GitHub Pro.
7. Versioned database migrations.

**Later: product**
8. Country and city preferences for abroad jobs (e.g. "only Singapore, Netherlands").
9. Resume upload, with referral messages tailored to each job.
10. Insights: applications per week, response rate, funnel by status.
11. Per-user company lists (follow or mute companies).
12. Bigger server to add browser-heavy companies (Booking.com, Zalando…).
13. Upgrade the server OS, and move to an Ampere VM if capacity frees up.

---

## 15. Release history

| Date | Release | Highlights |
|---|---|---|
| 2 Nov 2026 | Job Agent v1 | Daily search of 50 India companies, Excel email, referral messages, accounts, Applied and Companies tabs, verify-before-add; hosted on Oracle Cloud |
| 3 Nov 2026 | Engineering foundation | Git, tests, CI file, dev/prod environments, gated deploys with backups and rollback; open sign-up |
| 3 Nov 2026 | Apply Pie | Renamed across site, emails and reports |
| 22 Nov 2026 | applypie.in | Own domain; old addresses redirect |
| 22 Nov 2026 | UI refresh | Landing page, modern light/dark design, stats, filters, one-click referral copy, mobile tab bar |
| 25 Nov 2026 | International | 68 companies abroad; relocation-only rule; ✈ tags, Abroad filter, settings switch |
| 25 Nov 2026 | Storage + GitHub | Emailed reports deleted, daily housekeeping, capped logs, compressed backups; blank-recipient fix; code on GitHub with CI |
| 25 Nov 2026 | Admin dashboard | Cookie-free analytics, sign-up funnel, engagement, delivery and scale metrics, "what to watch" signals, user and admin management |

---

## 16. Glossary

| Term | Meaning |
|---|---|
| **ATS** | Applicant Tracking System, the hiring platform behind a careers page (Workday, Greenhouse…) |
| **Source** | One company's job feed as Apply Pie reads it |
| **P1–P4** | Freshness priority: < 24h, 24–48h, older, date unknown |
| **Tolerance** | How far (± months) your experience may be from the job's requirement |
| **International company** | A company marked `region: international`; its jobs abroad count only with relocation |
| **Relocation job** | A job outside India whose posting offers relocation support or visa sponsorship |
| **Preview** | A search that builds the Excel sheet without emailing or marking jobs as sent |
| **Dev / Prod** | The test site and the real site |
