# Apply Pie: Product Overview

> **Fresh jobs. Before the crowd.** Apply Pie is a job-discovery service for **any role**: engineering, product,
> data, design, marketing, sales, operations and more. Every day it reads the official careers pages of 221
> companies in India and abroad. It keeps only new roles that fit the user's role and experience, and sends them
> exactly at the hour each user picks (default 7 PM), freshest first, each with a referral message ready to send.

| | |
|---|---|
| **Product** | Apply Pie: web app + daily email agent. Free during beta. |
| **Live** | Production: https://applypie.in · Test (dev): https://dev.applypie.in |
| **Status** | Private beta: both sites need an access code or an account (see [§11.1](#111-private-beta)). |
| **Code** | https://github.com/shikhargoswami/apply-pie (private): `jobagent/` Python package, `config/companies.yaml`, `deploy/` |
| **Doc owner** | Product |
| **Last updated** | 25 Nov 2026 |

**Contents:**
1. [Summary](#1-summary)
2. [The problem](#2-the-problem)
3. [Who it's for](#3-who-its-for)
4. [What Apply Pie is](#4-what-apply-pie-is)
5. [Goals, non-goals and success metrics](#5-goals-non-goals-and-success-metrics)
6. [Features](#6-features): [landing page](#61-landing-page), [onboarding](#62-sign-up-and-onboarding), [admin dashboard](#65-admin-dashboard-admin-admins-only)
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

Job seekers waste hours checking dozens of careers pages. They see stale reposts on job boards, wade through roles
far above or below their level, and see the same listings again and again. By the time they find a good role,
hundreds of people have applied. Apply Pie does the checking for them:

- **Where it looks:** each company's **official careers page or hiring system**, not job boards or reposts. That's
  221 companies today: 144 hiring in India (product companies, Indian startups and multinationals with India tech centres) and 77 international companies that hire from India.
- **What it keeps:** jobs whose title matches **any role the user chooses**, with an experience requirement within
  **±6 months** of theirs, posted in the last 30 days. It **never sends the same job twice**.
- **How it ranks them:** jobs posted in the **last 24 hours** go to the top.
- **What the user gets:** a 7 PM email with an Excel sheet and a web shortlist. Each job comes with a
  **personalised LinkedIn referral message**.
- **Jobs abroad:** included only when the posting offers **relocation or visa sponsorship**.
- **The product loop:** land → sign up in under a minute → choose roles → first batch of jobs within minutes →
  daily shortlist → copy referral → apply → track.
- **Built to scale:** cookie-free analytics on every step of that loop, an admin dashboard, and gated, tested,
  reversible releases.

## 2. The problem

| Pain | What happens today |
|---|---|
| **Too many places to check** | Every company has its own careers site (Workday, Greenhouse, Lever, custom pages…). Nobody checks 100+ of them daily. |
| **Freshness decides outcomes** | Early applicants and referrals win. A job seen on day 5 already has hundreds of applicants. |
| **Noisy job boards** | Aggregators repost stale or duplicate listings, promote paid posts, and filter poorly by seniority. |
| **Seniority mismatch** | Searching "Software Engineer" returns intern to principal. Candidates waste time on roles they can't get. |
| **Referrals are tedious** | A personal referral note for every job works, but writing them is repetitive. |
| **Relocation is opaque** | For jobs abroad, candidates can't tell which companies will actually move them. |
| **Tracking is scattered** | Applications live in spreadsheets, notes and inboxes. |

## 3. Who it's for

Apply Pie is **role-agnostic**: the user types the role, and matching works on any title. The sweet spot is
experienced professionals (roughly 1–12 years) at, or wanting to join, product and technology-led companies.

| Persona | Situation | What they need from Apply Pie |
|---|---|---|
| **The switcher** (primary) | 2–8 years in a role (engineer, analyst, PM, designer, marketer…), employed, time-poor | A short daily list of real, fresh, level-appropriate roles, and quick referrals |
| **The relocator** | Open to Singapore, Dubai, Berlin, Amsterdam, Bangkok, but only with support | Only jobs that offer relocation or a visa |
| **The active searcher** | Between jobs or on notice period | Speed: be first to apply; track every application |
| **The helper** | Mentor, placement cell, community lead | Point others to a free tool; see what's working |
| **The admin** (internal) | Runs Apply Pie | Growth, activation, delivery and system health in one place |

**Market:** India has one of the world's largest pools of tech and professional talent, and a large share of it
looks abroad. Job discovery today is split between job boards (noisy), LinkedIn (crowded) and referrals (manual).
Apply Pie sits upstream of all three: it is the earliest reliable signal that a relevant job exists.

## 4. What Apply Pie is

Apply Pie has two parts that work together:

1. **The agent** runs every hour and picks up each user at their chosen time (default 19:00 IST). It reads job
   postings straight from the companies' hiring systems, then filters, ranks and emails the results.
2. **The website** is where people discover the product (landing page), sign up and onboard. Users then work their
   shortlist, track applications and add companies. Admins watch the business.

It is **not** a job board, an auto-apply bot, a scraper of LinkedIn or Naukri, or a CAPTCHA solver. It only reads
public job listings that the company itself publishes.

### 4.1 Positioning
**For** experienced professionals looking for their next role, **Apply Pie is** a daily job-discovery service that
reads companies' own careers pages, **so they** see relevant roles first, before job boards and before the crowd.
**Unlike** job boards, it shows only new, level-appropriate, official roles, never repeats one, and makes the
referral step one tap.

### 4.2 Vision
Be the first place a professional hears about the right job: across every role, every major employer and every
country that hires from India. Then help them land it.

### 4.3 Business model (to validate after product–market fit)
Free during beta. Options to test later, in order of fit with the product:
1. **Pro for candidates:** more companies, more frequent checks (e.g. hourly alerts), resume-tailored referral
   notes, application insights.
2. **Employer side:** companies pay to be featured *to matching, consenting candidates*, without breaking the
   "official sources only" promise.
3. **Partnerships:** colleges, bootcamps and communities get cohort dashboards.

Pricing is a later decision; the analytics in [§5](#5-goals-non-goals-and-success-metrics) are designed to show
which segment values the product most.

## 5. Goals, non-goals and success metrics

**Goals:**
- Deliver **every relevant new job** from tracked companies **within a day of posting**, for any role.
- Keep the shortlist **high-signal**: right role, right level, never a repeat.
- Get a new visitor to their **first shortlist within minutes** of landing.
- Turn a job into an action in **under a minute**: open, copy referral, mark applied.
- Grow coverage by letting users **add companies safely**.

**Non-goals for now:** auto-applying; logging in to third-party sites; covering every company in the world; a native
mobile app (the site is mobile-first).

### 5.1 North Star and metric tree
**North Star: weekly job actions per active user.** A job action is copying a referral message, opening a job
or marking it applied. It captures the product's value: people *act* on what we send.

```mermaid
flowchart TD
    NS["North Star<br/>weekly job actions per active user"]
    NS --> A["Acquisition<br/>visitors, sources, landing click-through"]
    NS --> B["Activation<br/>sign-up → onboarding → first shortlist,<br/>time to first email"]
    NS --> C["Value delivered<br/>jobs per user, freshness, relevance (apply rate)"]
    NS --> D["Retention<br/>DAU/WAU/MAU, 7-day retention, email → site visits"]
    NS --> E["Health<br/>search time vs budget, errors, source health"]
```

### 5.2 Funnel (AARRR) and how each step is measured

| Stage | Metric | Event / source | Target (beta) |
|---|---|---|---|
| Acquisition | Visitors per day, by source | `view` with `ref` (`?ref=linkedin`) | growing week on week |
| Interest | Landing click-through | `landing_cta` ÷ landing visitors | ≥ 15% |
| Intent | Sign-up form completion | `signup` ÷ `signup_started` | ≥ 60% |
| Activation 1 | Finished onboarding | `onboarding_done` ÷ sign-ups | ≥ 80% |
| Activation 2 | Got first shortlist | `first_email` ÷ sign-ups; median time to it | ≥ 70%; < 1 hour |
| Value | Took a job action | `copy_referral` / `open_job` / `applied` ÷ sign-ups | ≥ 50% in week 1 |
| Retention | 7-day retention; stickiness | activity events; DAU ÷ MAU | ≥ 40%; ≥ 20% |
| Referral (future) | Invites sent / accepted | to be added | – |

All of these are on the [admin dashboard](#65-admin-dashboard-admin-admins-only).

## 6. Features

### 6.1 Landing page
The first impression for anyone arriving from LinkedIn, WhatsApp, Google or a friend. It's built on Apple's
product-page principles: one idea per screen, very large type, quiet colour, and the product shown rather than
described.

| Section | Purpose |
|---|---|
| **Hero** | "Fresh jobs. Before the crowd." The live company count, a **role input** ("What role are you looking for?") with quick-pick roles, and a product shot of the shortlist and the 7 PM notification |
| **How it works** | Three steps: tell us → we check daily → you get the fresh ones |
| **Why timing matters** (dark) | The core insight: early applicants get noticed |
| **Why Apply Pie** (bento) | Official sources, experience match, no repeats, one-tap referral, add any company, abroad with relocation, application tracking |
| **Companies** | Live scrolling list of every company checked |
| **Job boards vs Apply Pie** | A side-by-side comparison on six dimensions |
| **Numbers** | Only real figures: companies checked, 7 PM, ±6 months, and jobs delivered (shown only once over 100) |
| **FAQ** | The eight questions that block sign-ups (cost, roles, auto-apply, data, abroad, emails…) |
| **Final call to action** | The role input again |
| **Mobile** | A sticky "Get started" button appears once the hero's button scrolls away |

Also: search-engine and social-preview tags (`og:image` is `static/og.png`), `robots.txt`, `sitemap.xml`, and
`noindex` on non-production sites.

### 6.2 Sign-up and onboarding
```mermaid
flowchart LR
    L["Landing: types 'Data Scientist'"] -->|/signup?role=Data Scientist| S["Sign-up<br/>name + email + password<br/>'Let's find you Data Scientist jobs'"]
    S --> W1["Step 2 of 3: roles + experience<br/>quick-pick roles, ± stepper"]
    W1 --> W2["Step 3 of 3: email time, abroad switch,<br/>optional referral profile"]
    W2 --> J["Jobs: 'Your first batch is baking'<br/>+ getting-started checklist"]
    W2 -.->|starts immediately| R["First search + email<br/>(no waiting for 7 PM)"]
```
- No "confirm password" field; there's a show-password toggle instead. The role typed on the landing page is
  carried through, so it's never typed twice.
- Accounts can't reach Jobs until onboarding is done. The app tabs are hidden during onboarding.
- **The first search starts the moment onboarding finishes**, so the first value arrives in minutes, not at 7 PM.
- A **getting-started checklist** on Jobs (choose roles → first batch → copy a referral → mark applied) stays
  until every step is done.
- **Consent:** sign-up needs a ticked "I'm 18 or older and agree to the Terms and Privacy Policy"; the time is
  stored (`terms_accepted_at`). Terms live at `/terms`; both legal pages name a grievance contact
  (set `GRIEVANCE_EMAIL`; until then the pages say "reply to any email").
- **Email confirmation:** new accounts get a "Confirm your email" link (signed, 7 days, tied to the address).
  Until they click it, a pop-up on the Jobs page (once per sign-in) offers "Send a new link", "Search now & email"
  opens the same pop-up instead of searching, and **daily emails are held back, not lost**: the jobs stay unseen, and confirming sends the first shortlist straight away. Changing the login email
  asks for confirmation again. Accounts from before 4 Dec 2026 count as confirmed.

### 6.3 Emails
All emails share one design (`jobagent/templates/email/`) that matches the website: warm neutral background,
a white card, the Apply Pie logo, one orange pill button, and the same tags as the site. They're built as
email-safe tables with inline styles, declared light-only (email apps' automatic dark modes vary), and each has a
plain-text version.

**Daily shortlist**
- **Subject:** `6 new Software Engineer jobs · 2 posted today`, with no `[Apply Pie]` prefix since the sender
  name already says it (`[DEV]` is added on the test site). A hidden **preview line** names the top jobs, so the
  inbox snippet is useful.
- **Body:** "N new jobs for you, M posted today"; three stat tiles (new, posted in 24h, abroad + relocation);
  an **Open your shortlist** button; up to 10 **job cards** (company avatar, title, company · location, tags
  for freshness, relocation, experience and age, and a "View →" link); "+N more"; and a nudge to ask for a
  referral while the post is fresh.
- **Attachment:** the Excel sheet (New Jobs + Source Status) with every job and its referral message.
- **Footer:** why you're getting it (your roles and time), Settings, a one-click "Turn off daily email" link and
  Privacy. Site links carry `?ref=email`, so email-driven visits are measured.
- **No empty emails:** if there's nothing new, no email is sent, except the very first one, which says "No
  matches yet, and we're on it" and suggests how to get more matches.

**Notices** (company added or needs confirmation, test email) use the same layout with a short headline, one
sentence and one button.

### 6.4 Website tabs

| Tab | What users can do |
|---|---|
| **Jobs** | What's new card; stats (to apply, fresh, applied, last search); search and filter by freshness or "Abroad"; **copy the referral message**, open the job, mark applied; **Request referral** (waitlist); **Practice** (practice-interview waitlist); Pro card (waitlist); run a search now (needs a confirmed email) or a preview |
| **Applied** | Counts by status, filters, edit date, status and notes per application, add applications found elsewhere. Statuses: Applied, Referral requested, Interviewing, Offer, Rejected, Withdrawn. |
| **Interview** | **Practice interviews** for a job from your list: pick a type (recruiter screen, behavioural, product and case) and 15 or 25 minutes; an AI interviewer asks one question at a time and follows up; type or speak; then a scored report with quotes, fixes and a better answer. 1 free a month. Past interviews with scores. Without an API key on the server it shows the **coming soon** waitlist instead ([ai-mock-interview.md](ai-mock-interview.md)) |
| **Companies** | What's new card; all companies with health dots and an International badge; search and filters; a button to **open each company's careers page**; **add a company** (optionally "based abroad"), verified before going live; pause, resume or remove |
| **Settings** | Roles (any, up to 8) picked as chips from an autocomplete of ~360 common job titles (`config/roles.txt`), or typed freely; years of experience, tolerance, max job age, unknown-experience and abroad switches; daily email on/off, time and recipient; new-feature emails on/off; referral profile and template with live preview; search history |
| **Account** | Name, login email (changing it needs the current password), password, "Send test email" |
| **Admin** (admins) | The analytics dashboard (§6.5), announcements, waitlists, users with email time and search status |

### 6.5 Admin dashboard (`/admin`, admins only)
One page for running the business, with a 7 / 30 / 90-day range. Every headline number is compared with the
previous period.

| Section | What it answers |
|---|---|
| **Announcements** (top of the page) | New-feature emails from `config/announcements.yaml`: sent / still to send per announcement; "Email me a preview" and "Send to N users" |
| **What to watch** | Plain-language flags: weak landing click-through, sign-up form abandonment, onboarding drop-off, slow time to first email, searches near their 2-hour head start, low memory, full disk, slow pages, errors, failing sources, unsent emails, low sign-up rate, poor retention |
| **Growth** | Visitors (vulnerability scanners and visits that stop at the private-beta access-code page aren't counted; the page header shows how many were left out), sign-ups, visitor → sign-up conversion, active users; visitors per day; total accounts |
| **Sign-up funnel** | Visited → opened sign-up → started the form → created account → finished onboarding → first job email → marked applied, with step-to-step conversion |
| **Engagement** | DAU / WAU / MAU, stickiness, 7-day retention, share of new users who customised their profile |
| **Landing page & sign-up** | Landing visitors, click-through, roles typed, form completion; scroll depth; sections seen; buttons clicked by position; **roles visitors want** (demand signal for which companies to add); FAQ questions opened |
| **Activation** | Finished onboarding %, got first jobs % and median hours to them, took an action %, email → site click rate |
| **Acquisition** | Traffic sources (referrers and `?ref=` / `?utm_source=`), top pages, devices |
| **Value delivered** | Emails, jobs delivered, applications, apply rate; delivered vs applied per day; freshness and abroad share; application pipeline; feature use; top companies; roles searched; experience levels |
| **Scale & health** | Time to search every company vs its 2-hour head start, response times per page, errors, memory, disk, database, search outcomes, failing sources |
| **Users** | Every account: joined, last seen, roles, **email time** (or Off), **search status** (searching now, or the latest search's result, age, new jobs and whether it was emailed), jobs delivered and applied; make or remove admins |

The first account is the admin; more can be added from the Users table or with `python -m jobagent admin <email>`.

### 6.6 Referral messages
Placeholders: `{referrer} {role} {company} {link} {job_id} {years} {name} {current_title} {experience_summary}`.
The default template also uses `{as_title}` and `{summary}`, which fill in only when the user gave a title or a
one-line summary, so the message reads naturally either way:
*"…I have 3 years of experience as a Software Engineer at Infosys, where I built payment APIs used by 2M people."*

### 6.6a Waitlists: "Get Pro", "Request referral" and practice interviews
Neither feature exists yet. These buttons measure who would use them before we build them (see
[monetization-and-growth.md](monetization-and-growth.md) §9):
- A **Pro card** on Jobs ("coming soon", planned ₹299 for 30 days) with **Get Pro**, which opens a pop-up describing
  Pro with **Join the waitlist** / **Not now**.
- A **Request referral** button on every job, which opens a pop-up explaining referral reviews at that company and
  records the company on **Join the waitlist**.
- Each tap adds a row to the `waitlist` table (once per person, feature and company) and a `waitlist_pro` /
  `waitlist_referral` event. Nobody is charged or promised anything; the flash message says we'll email them at launch.
- The admin page shows **"Would people pay? Waitlists"**: people on the Pro list (and % of accounts), people wanting
  referral reviews, and the companies most requested, which is where to start the manual referral pilot.
- **Practice interviews** (since 26 Dec 2026, phase 0 of [ai-mock-interview.md](ai-mock-interview.md)): the
  **Interview** tab, a **Practice** button on every job, and a pop-up ("Interview coming up at X?") when an
  application moves to Interviewing (once per company, not if they've already joined). All three add a
  `feature='interview'` row, with the company when known, and a `waitlist_interview` event. Taps on Practice
  (`practice_click`) and pop-ups shown (`interview_prompt`) are counted too, so the admin can see taps → sign-ups.
  The admin card shows the people (and % of accounts) and the companies named. Go-ahead signal for building:
  3+ active users join. **Since phase 1** (built 26 Dec 2026), with `ANTHROPIC_API_KEY` set these entry points
  open the real interview set-up page instead, and over the free limit the pop-up offers the Pro waitlist.

### 6.7 Accounts and sharing
- Anyone can sign up. The **first account is the admin**.
- Each user has their **own** roles, settings, emailed-job history, applications and reports.
- The **company list is shared**, so every company someone adds benefits everyone. Only the admin, or the person
  who added a company, can change it.

## 7. How it works

### 7.1 The daily search, in plain words

```mermaid
flowchart LR
    A["2 h before each hour<br/>(e.g. 17:00)"] --> B{Any user due<br/>in 2 hours?}
    B -- no --> Z[Wait]
    B -- yes --> R{"A search under 2 h old<br/>covers their roles?"}
    R -- yes --> D
    R -- no --> C[Fetch jobs once from all active companies<br/>for everyone's roles]
    C --> D["On the hour (e.g. 19:00), for each user:<br/>role, experience, age, abroad filters"]
    D --> E[Drop jobs already sent<br/>to this user]
    E --> F[Rank P1 → P4,<br/>write referral messages]
    F --> G[Excel + email]
    G --> H{Email sent?}
    H -- yes --> I[Mark jobs as sent<br/>show on Jobs tab]
    H -- no --> J[Keep them for the next run]
```

**On time.** A search of every company takes 15 minutes to 2 hours, so it starts **2 hours before**
the hour (45 minutes until 5 Dec 2026, when every user's email also moved to **19:00**) and the emails go out **on the hour**. Since every matching Workday job is read (2 Dec), a day when Workday
rate-limits the server can stretch a search to 1–2.5 hours: the email then waits up to an hour for it, then searches
again, and goes out late but complete (2–3 Dec: 1–4 hours late). Later hours queue behind a slow search rather than
being skipped, and a search stuck past **3 hours** is stopped so the next hours still run. Since 5 Dec a **cut-off**
stops the scheduled search **5 minutes before the hour** and the emails go out on time with what was found; companies
it didn't reach are marked "out of time" and searched again for the next email (jobs stay eligible for 30 days). If the server restarted in between, or a user changed their roles
or hour after the early search, those users are searched for again at the hour (their email is then a little late,
never skipped). A search that finished **less than 2 hours ago** and covers the users' roles is reused instead of
crawling every site again. This roughly halves the crawls; a job posted in that window arrives the next day.

### 7.2 The rules

| Rule | How it's decided |
|---|---|
| **Role match** | Works for **any role**: the job title must contain the role's words in order, with seniority and suffixes allowed. "Software Engineer" matches "Senior Software Engineer II" and "Software Engineers"; "Data Scientist" matches "Lead Data Scientist" but not "Data Science Manager"; "…Manager" also matches "…Management". Intern, internship and trainee titles are excluded. |
| **Experience (±6 months)** | Read from the job description. For a range like "2–4 years" you must be within 1.5–4.5. For an open-ended "3+ years" or "minimum 3 years" you must be within 2.5–3.5, a strict reading that avoids senior roles. Jobs with no stated experience are skipped unless you opt in. |
| **Location** | India companies: India jobs only. International companies: India jobs, plus jobs abroad **only if the posting offers relocation**. |
| **Relocation** | Counts: "relocation support/package/assistance", "we can help you relocate", "visa sponsorship". Doesn't count: "must be willing to relocate" (at your own cost), "no relocation", "unable to sponsor", "must already have the right to work". |
| **Age** | Posted within the last 30 days (adjustable). |
| **Priority** | P1 posted < 24h · P2 24–48h · P3 older · P4 date not shown |
| **No repeats** | A job (company + job id) is never sent to the same user twice. It counts as sent only **after the email goes out**, so a failed email never loses jobs. |

### 7.3 Reading careers sites reliably

Many sites block automated access. Apply Pie works in layers, from the cheapest and most reliable to the heaviest:

1. **Official hiring-platform APIs.** Most careers pages run on a hiring platform. Apply Pie reads the same public
   job data those pages load: Greenhouse (102 companies), Workday (42; Accenture, Citi, Hitachi Vantara and PwC,
   each with 500+ India jobs, were switched off on 5 Dec), Ashby (34), Lever (20), SmartRecruiters (12),
   Oracle Recruiting (JPMorgan), plus custom sources for Amazon and Atlassian. On Workday, each search asks Workday itself for India jobs only (its country filter on 31 of 46 sites, its list
   of Indian locations on the rest) and reads **every** one, with no caps; checked against a full crawl (PayPal 9/9,
   Nike 25/25). A company whose India list is short (at most 3 pages per role searched, true for all 42 at 15 roles)
   is read **once for all roles** and titles are matched here, so adding roles or users doesn't add Workday requests;
   a longer list is searched role by role. A job's detail page is saved and reused by later searches, so Workday is only asked about new
   postings. Oracle (JPMorgan) reads every page, newest first, until jobs are older than the cut-off.
2. **Polite behaviour.** Real browser headers, at least 0.6 s between requests to the same site, retries with
   exponential backoff, and respect for the site's "retry after" signal. All Workday sites share one pace (one
   request a second), because Workday limits per client across its customers. A company that still answers
   "429 Too Many Requests" is retried at the end of the search after a pause, and if it is still refused, once more
   through a browser page kept open for all of that company's requests, so no company drops out of the day. Inside
   that page, a refusal waits 20, 40 then 60 s, and a careers page that redirects itself mid-request (GE HealthCare,
   FIS, Northern Trust, Sabre) is waited out and asked again.
3. **Real-browser fallback.** Only if a site blocks the request outright (401 or 403), it is replayed from inside
   a real headless Chrome page on that careers site.
4. **Full browser reading** for JavaScript-only sites: Microsoft, Google, Goldman Sachs and Uber. They start at the
   beginning of the search, alongside the API companies, instead of after them (measured on dev: the four take
   ~36 minutes for many roles, now hidden behind the rest of the search). Still one Chromium at a time, because of
   memory on the 1 GB server.

It never solves CAPTCHAs or logs in. Failures appear in the email's Source Status and on the Companies tab.

### 7.3.1 Search speed: from minutes to hours, and back (Nov–Dec 2026)

**The situation.** In November a full search took **4–17 minutes**. By 4 Dec one user's search took **1 h 44 min**,
emails arrived **1–4 hours late** on 2–3 Dec, and on 4 Dec a 17:00 email was lost when a deploy stopped a search
that was still running. The owner asked whether to go back to the early, fast search.

**Timeline**

| Date (2026) | What changed | Search time | Effect |
|---|---|---|---|
| 2 Nov | v1: 50 companies, 15 on Workday. Workday capped at ~60 detail pages per company; jobs that looked foreign skipped | minutes | Fast, but jobs past the caps were never seen |
| 25 Nov | 118 companies | 4–17 min | Emails 3–17 min late (search started at the hour) |
| 30 Nov | 221 companies, **46 on Workday**; search starts 45 min before the hour | 15–45 min | On time |
| 2 Dec | Workday refused ~100 requests/min (429 "too many requests") for 48 companies, which silently returned 0 jobs. Fix: one shared Workday pace (1 request/s), **no caps** (every India job read), retry after a 2-min pause, browser rescue | **1–2.5 h** | No lost jobs, but searches far longer than the 45-min head start |
| 2–3 Dec | Workday's bad days | up to 2.5 h | Emails **1–4 h late**; the scheduler skipped some hours (fixed 4 Dec) |
| 4 Dec | Measured: 1 user with 7 roles **6,229 s (1 h 44 min)**; Accenture alone 852 matches, ~12 min | 50 min–1 h 44 min | A deploy at 17:23 stopped the 17:00 search; that email never went out |
| 5 Dec, morning | Measured a 7-role search: first pass over all companies **9 min**; then **45 of 46** Workday companies had been refused (**449 of 824** Workday requests, 54%) and were retried one at a time; Accenture sat in the browser rescue for 40+ min | 1 h+ | The cause, in numbers |

**Why it got slow.** Not the number of companies on their own: the 158 Greenhouse, Lever, Ashby and Atlassian
companies are read with one request each and finish in minutes. Workday was searched **once per role** (keyword
search, several pages each), at one request a second, and refused more than half of those requests. So search time
grew with *Workday companies × roles × pages*, and every refusal added a pause and a retry. Moving everyone to one
19:00 email made it worse: one search now covers everyone's roles together (**15**, against 7 for the largest
single user).

**Options considered**

| Option | Outcome | Decision |
|---|---|---|
| Go back to the early search | Fast only because it dropped Workday companies (every search from 25 Nov to 3 Dec ended "partial") | Rejected: loses most Workday jobs again |
| Just start earlier | Helps on average; a bad Workday day still overruns, and a search past 3 h is stopped | Kept as one part (2 h ahead) |
| Read each Workday company once for all roles | Cost depends on the company's India job count, not on roles | **Done** |
| Remove companies whose India lists are huge | Measured all 46: Accenture 2,000+ (Workday's counting limit), Citi 895, Hitachi Vantara 773, PwC 555; the other 42 have 13–367 | **Done**: those 4 off |
| Cut-off before the email hour | The email is on time; unread companies wait a day | **Done** |

**What changed on 5 Dec** (releases v2026.12.05.1133 and later)

1. **Everyone's email at 19:00**, and the scheduled search starts **2 hours ahead (17:00)** instead of 45 minutes.
   Users can still pick another hour in Settings.
2. **Workday read once per company.** The search asks for the company's whole India list once and matches every
   user's roles itself. A company is read this way when its India list is at most 3 pages per role being searched
   (all 42 at 15 roles); otherwise it is searched role by role. On the live sites with 15 roles: **PayPal 3
   requests, Nike 5**, where role-by-role needed 30+ each. Adding roles or users no longer adds Workday requests.
3. **Accenture, Citi, Hitachi Vantara and PwC switched off** (216 companies, 42 on Workday).
4. **Cut-off at 18:55.** Companies the search hasn't reached by then are marked "out of time" and searched again
   for the next email. Jobs stay eligible for 30 days, so they arrive a day late, not never.

**Results so far.** First search on the new code (5 Dec, 11:35, 7 roles): **28 min in total** (1 h 44 min for a
7-role search on 4 Dec), status "ok" (nothing missing), first pass 12 min. Workday requests **824 → 470**, refused
**449 → 174** (54% → 37%), rate-limited companies **45 → 15**. First scheduled run for all 6 users (5 Dec, every
role at once): search 17:00 → 18:25, **60 min for 216 companies, 0 failed**, cut-off not reached; all 6 users done by
19:00:17 (3 emailed; 3 had no new jobs because a manual run earlier that day had already sent them).

**Trade-offs accepted.** Accenture's jobs are gone (852 matches on 4 Dec). Jobs posted in the 2 hours before the
email arrive the next day. On a bad Workday day some companies arrive a day late. A deploy between 17:00 and 19:00
stops that evening's search, so releases avoid that window.

**Next.** If Workday still refuses a lot: read each Workday company once a day and share it across all searches;
stop paging once jobs are older than needed (needs verifying that Workday lists newest first).

### 7.4 Adding a company safely

A new company joins the search **only after Apply Pie has actually pulled real jobs from it**:

1. Is the URL itself a job board (Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle)?
2. Does the careers page link to one? Checked in the raw page first, then (for admins) in a real browser.
3. Does the company name match a board? These matches **need user confirmation**, because a name can belong to a
   different company. The user picks the right one from sample jobs.
4. Otherwise, read the careers page with headless Chrome. **Admins only**: the browser runs without its sandbox,
   so pages from unknown users never reach it.

Links must point to a **public website**: addresses inside the server, its network or the cloud metadata service are
refused. The user is notified on the site and by email with sample job titles and how many current jobs match their roles.

### 7.5 Careers-page links

Every company on the Companies tab links to the page where it lists its jobs, worked out from how Apply Pie reads it:
the Greenhouse, Lever, Ashby or SmartRecruiters board (most forward to the company's own careers site), the Workday
or Oracle careers site, Amazon's and Atlassian's careers pages, or the search page of browser-read sites. When a
platform's own page is gone even though its job feed still works, a `careers:` link in `config/companies.yaml`
takes priority (Cursor, Thoughtworks).

### 7.6 Feature announcements

When something users will notice ships, an admin tells existing users by email:

1. Write it in `config/announcements.yaml`: launch date, subject, what's new, numbered steps to use it, why it helps,
   and the page the button opens (with `?ref=announcement`, so clicks show under Acquisition). **Every
   customer-facing feature gets an entry in the same change**, so the website card and the email are ready.
2. Deploy it with the feature.
3. On the admin page, **Email me a preview**, then **Send to N users**.

Each user gets each announcement **once**: they're recorded right after their own email goes out, so a second click
or a restart never re-sends, and anyone whose email failed is tried again on the next send. Only users with
"Email me when a new feature launches" on (Settings, on by default) get it, at the address their daily email goes to.
Every announcement email has a link to turn these off.

Each announcement also appears in the **What's new** card at the top of the tab its button opens (Jobs, Settings or
Companies), for everyone, for 30 days after its launch date, so the feature is explained where it's used. With several,
the card is a sliding window (newest first, up to 5): swipe, arrows, dots or ←/→ keys, and it moves on every 8 seconds
unless the reader is hovering, focused on it, or has reduced motion turned on.

---

## 8. User journeys

### 8.1 First-time visitor: landing to first shortlist

```mermaid
journey
    title A new visitor's first ten minutes
    section Discover
      Clicks a shared link (?ref=linkedin): 4: Visitor
      Reads the hero, sees the product shot: 5: Visitor
      Types "Data Scientist", clicks Get started: 5: Visitor
    section Sign up
      Email + password, role already filled in: 5: Visitor
    section Onboard
      Adds a second role with a quick-pick chip: 5: User
      Sets years of experience: 4: User
      Picks email time, keeps "abroad" on: 4: User
    section First value
      Sees "Your first batch is baking": 4: User
      Gets the first email minutes later: 5: User
      Copies a referral, marks a job applied: 5: User
```

Every step above is measured (see [§9.7](#97-analytics-events)), so drop-offs show up on the funnel.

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

### 8.6 Behavioural design across the flow

| Principle | Where it's applied |
|---|---|
| **Clear value in five seconds** | One-line hero promise plus a product shot, above the fold |
| **Foot in the door** | The first ask is tiny ("What role are you looking for?") and the answer is carried into sign-up and onboarding |
| **Reduce friction** | Two required sign-up fields; no confirm-password; show-password toggle; quick-pick roles; a ± stepper for experience |
| **Show progress** | Step bars across sign-up and onboarding (1 → 2 → 3); getting-started checklist with a progress bar |
| **Immediate reward** | The first search starts the moment onboarding finishes; "Your first batch is baking" sets expectations |
| **Focus** | App tabs are hidden during onboarding; one primary button per screen |
| **Defaults that help** | 7 PM delivery, abroad-with-relocation on, a referral template that reads well with no profile |
| **Trust** | Official sources only; real numbers only (no invented stats or testimonials); privacy and "stop any time" in the FAQ and email |
| **Reduce anxiety** | FAQ answers the blocking questions (cost, auto-apply, data, emails) right before the final call to action |
| **Contrast** | The "Job boards vs Apply Pie" comparison makes the difference concrete |
| **Habit** | A daily email at the same time each day, freshest first, with one-tap actions |
| **Mobile first** | Sticky call to action on phones; bottom tab bar in the app; no horizontal scroll anywhere |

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
            SCH[Scheduler<br/>search 2 h ahead · email :00]
            PIPE[Pipeline<br/>fetch in own low-priority process<br/>→ filter → rank → report]
            DET[Company verifier]
            CHR[Headless Chrome<br/>one at a time]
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
| Scheduler | `web.py` (APScheduler) | 2 hours ahead, searches for the users due at that hour; at :00, emails them |
| Pipeline | `pipeline.py` | Fetch once for all users' roles (or reuse a search under 2 h old) in a separate, lower-priority process so the website stays fast, then per-user selection, report, email and history; tracks whose search is running |
| Source adapters | `sources.py` | One adapter per platform; turns each into a common `Job` |
| HTTP client | `http.py` | Headers, per-site throttling, retries, browser fallback |
| Browser | `browser.py` | Headless Chromium: API calls from inside a page, scraping JS sites |
| Matching | `matching.py` | Title, India, experience, dates, relocation |
| Verifier | `detect.py` | Works out how to read a new company and proves it |
| Reports | `report.py`, `emails.py`, `mailer.py` | Excel, referral messages, email design, sending (SMTP or Brevo) |
| Analytics | `analytics.py` | Cookie-free tracking, admin dashboard metrics and signals |
| Housekeeping | `housekeeping.py` | Daily clean-up of reports, history and the database |
| Announcements | `announcements.py`, `config/announcements.yaml` | New-feature emails: content, who still needs each one, sending once per user |
| Storage | `store.py` | SQLite schema, migrations, queries |
| Auth | `auth.py` | Password hashing, session secret, sign-up policy |
| Company list | `config/companies.yaml` | 221 built-in companies, loaded into the database |

### 9.3 Daily run: sequence

```mermaid
sequenceDiagram
    participant T as Scheduler (17:00 → 19:00 IST)
    participant P as Pipeline
    participant A as Adapters (8 threads)
    participant Br as Browser sources (2 threads)
    participant DB as SQLite
    participant E as Email
    T->>P: 17:00 search for users due at 19:00
    P->>DB: active companies + users' settings
    par API sources
        P->>A: fetch(company, roles)
    and JS sources
        P->>Br: fetch(company, roles)
    end
    A-->>P: jobs (+ errors per company)
    Br-->>P: jobs
    P->>DB: record source health, search time
    Note over T,P: 19:00: deliver the prefetched results
    loop each user
        P->>DB: jobs already sent to user
        P->>P: filter, rank, referral messages
        P->>P: write Excel
        P->>E: send email
        E-->>P: ok
        P->>DB: mark sent, save run
    end
```

**Concurrency:** only one search runs at a time. A scheduled search waits for a manual one rather than skipping
the day, and the 19:00 delivery waits for a search that overruns instead of starting another. "Search now" (and the
first search after sign-up) queues behind a running search instead of being refused, and usually reuses its results.
Only the person who asked sees "search running"; everyone else keeps using the site normally.

### 9.4 Data model

```mermaid
erDiagram
    USERS ||--o{ USER_JOBS : "sent / applied"
    USERS ||--o{ RUNS : "searches"
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ ANNOUNCEMENT_SENDS : "feature emails"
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
    ANNOUNCEMENT_SENDS {
        text announcement_id "id in config/announcements.yaml"
        int user_id
        text sent_at
    }
```

When a release adds new built-in companies, they're added to existing databases automatically. Built-ins an
admin removed are **not** brought back.

### 9.5 Scale and limits today

| Item | Today |
|---|---|
| Companies | 221 (144 India, 77 international) |
| Full search time on the server | Usually 15–45 min; 1–2.5 h on days Workday rate-limits the server (2–3 Dec), because every matching Workday job is now read. Shown on the admin page against the 2-hour head start; each user's search status is in the admin Users table. |
| Server under a search | 1 GB RAM and a shared CPU: the host takes 60–78% of the CPU under load (`st` in `vmstat`). Before 2 Dec, Chromium launched for every Workday rate limit pushed the website into swap and pages took 5–12 s. Now: search in its own `nice 10` process, one Chromium at a time (a rate-limited company gets one reused page, only as a last resort), `vm.swappiness=10`. Measured during a search after the change: slowest 5% of pages 20 s → 6 s, worst 40 s → 7.8 s; the admin dashboard is still 4–8 s, and a full search takes ~31 min because it backs off on rate limits |
| Users | 6 accounts (4 Dec 2026); designed for tens. One search per delivery hour, shared by everyone due then and reused within 2 hours. |
| Data | One SQLite file (well under 1 MB today); gzip backups, newest 10 kept. See [Storage](#96-storage-and-housekeeping). |

### 9.6 Storage and housekeeping

The server has a small disk and runs unattended, so nothing is allowed to grow without limit:

| What | Rule |
|---|---|
| **Excel reports** | Deleted **right after they're emailed**, since the inbox keeps the copy. Previews, and reports whose email failed, are kept **7 days** for download. |
| **Search history** | Trimmed to **90 days** |
| **Notifications** | Read ones removed after **30 days**, any after **90 days** |
| **Analytics events** | Per-request timing, scanner and access-code-page rows 30 days; page views, landing and product events 365 days |
| **Web server access log** | Temporary (started 26 Nov 2026 to see who visits): IP, browser, page, kept **7 days**, reset tokens and cookies stripped. Read with `make access-report ENV=prod`; removal steps are in the Caddyfile |
| **Database** | Compacted (`VACUUM`) after each clean-up |
| **Emailed-job history** | **Never trimmed**: it's what guarantees a job is never sent twice |
| **Database backups** | Taken before every production deploy; gzip-compressed, **newest 10** kept |
| **Container logs** | Capped at 3 × 10 MB per container |
| **System journal** | Capped at 200 MB |
| **Docker images and build cache** | Old images, and build cache older than 7 days, removed on every deploy |

The clean-up runs **daily at 03:30 IST** and on every start. Run it by hand with `python -m jobagent cleanup`.

### 9.7 Analytics events

All analytics go to one `events` table (see [§9.4](#94-data-model)). Visitors are counted **without cookies**, as a
daily-rotating hash of IP + browser + server secret; raw IPs are never stored and bots are ignored. Visits that never
get past the private-beta access-code page, and anyone who probes for secrets (`/.env`, `/wp-login.php`, `/.git/…`),
are logged but **left out of every visitor count** for that day. Browser events
are sent with `navigator.sendBeacon`, are same-site only, and are rate-limited for anonymous visitors (150 per
visitor per day). Writes are buffered and flushed every 10 seconds.

| Event | When | Who | Meta |
|---|---|---|---|
| `view` | Any HTML page view (with timing) | anyone | `ref` = source (referrer or `?ref=` / `?utm_source=`) |
| `req` | Other requests (forms, downloads), for latency and errors | anyone | – |
| `gate_view` | The private-beta access-code page (not counted as a visit) | anyone | – |
| `probe` | A request for a scanner path such as `/.env` (that visitor's day isn't counted) | anyone | – |
| `fetch` | One full search of every company | system | duration in `ms`, number of companies |
| `landing_cta` | A call-to-action click on the landing page | visitor | position: `hero`, `final`, `sticky`, `nav-signup`, `footer`… |
| `role_entered` / `role_chip` | Role typed in a landing form / quick-pick clicked | visitor | the role |
| `scroll_depth` | Landing scrolled to 25 / 50 / 75 / 100% | visitor | depth |
| `section_view` | A landing section came into view | visitor | section id |
| `faq_open` | A FAQ answer opened | visitor | question id |
| `signup_started` | First keystroke in the sign-up form | visitor | – |
| `signup` | Account created | user | role carried from the landing page |
| `onboarding_roles` / `onboarding_done` | Onboarding steps completed | user | roles |
| `first_search_started` / `first_email` | First search kicked off / first shortlist emailed | user | jobs in it |
| `login` / `login_failed` | Log-in outcome | user / visitor | – |
| `copy_referral` / `open_job` | Copied a referral message / opened a job | user | company |
| `applied` / `unapplied` / `application_added` | Application tracking | user | – |
| `settings_saved`, `search_now`, `preview`, `company_added` | Feature use | user | company name for `company_added` |
| `announcement_sent` | An admin sent a new-feature email | system | announcement id, sent and failed counts |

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
- `make access-report ENV=prod`: who is hitting the site, from the temporary 7-day web server log.
- `python -m jobagent cleanup`: run the storage clean-up now.

**Quality:**
- 129 automated tests and lint checks, run before every push and every deploy.
- GitHub Actions CI (lint, tests, Docker build) runs on every push to `main` and `dev` and on pull requests.

**Code:** https://github.com/shikhargoswami/apply-pie (private). `main` = production, `dev` = integration,
`feature/*` for work in progress.

**Hosting:** Oracle Cloud Always Free (Mumbai), Docker Compose, Caddy with free Let's Encrypt certificates.
Domain `applypie.in` (GoDaddy DNS; `www` and the old `sslip.io` addresses redirect).

---

## 11. Security and privacy

### 11.1 Private beta
Both sites run in **private mode** (`PRIVATE_MODE=1`, set per site in `deploy/stack/docker-compose.yml`).
- Visitors see only a neutral gate ("Apply Pie is in private beta"), the log-in page and the privacy page. The gate
  page carries no product description and no social preview, and the design files (landing styles and scripts,
  preview image) aren't served.
- An **access code** (`ACCESS_CODE` in `.env.prod` / `.env.dev`, several allowed, comma-separated) unlocks the site
  for that browser. **Existing users just log in.**
- Every page tells search engines not to list it (`noindex` header and tag). `robots.txt` allows crawling on purpose:
  a crawler that is blocked never reads the `noindex` and can keep the bare address listed.
- Code attempts are rate-limited (10 per 15 minutes per IP).
- **Going public later:** set `PRIVATE_MODE` to `"0"` for production and redeploy.

### 11.2 Security principles

| Principle | How it's applied |
|---|---|
| **Encrypt in transit** | HTTPS everywhere (Caddy + Let's Encrypt), HTTP → HTTPS redirect, HSTS for a year |
| **Protect credentials** | Passwords stored as PBKDF2-SHA256 (240k rounds, per-user salt); constant-time comparisons |
| **Stop brute force** | Log-in limited to 8 failures per 15 min per IP and per email; access-code and reset-email requests limited too |
| **Safe account recovery** | Changing the login email (where reset links go) needs the current password. "Forgot password?" sends a signed link that expires in 1 hour and works once (it dies when the password changes); the same answer is shown whether or not an account exists; the reset page never sends its link to other sites; resetting signs out every other device |
| **Secure sessions** | Signed cookie, HttpOnly, Secure, SameSite=Lax, 30-day expiry; **changing your password signs out every other device**; signed-in pages are never cached |
| **Block cross-site attacks** | Form posts from other sites are rejected (Origin check); a strict Content-Security-Policy allows only our own scripts, with no inline scripts or handlers; the site can't be framed (clickjacking); no MIME sniffing |
| **Least privilege** | Each user sees only their own data; report downloads are owner-checked; admin pages are admin-only; nobody can remove their own admin access, and the last admin can't delete their account |
| **Minimise attack surface** | API docs and schema endpoints are turned off; private mode hides everything else; redirects only go to our own pages |
| **Safe outgoing requests** | Company links must be public websites (no internal or cloud-metadata addresses); only admins' companies reach the headless browser; Playwright and Chromium kept current |
| **Keep secrets out of code** | Email password and access codes live only in `.env.*` files on the server (mode 600), never in git; git history was scanned before the first push |
| **Recoverable** | Database backup before every production deploy; tagged releases with one-command rollback; automatic rollback if a deploy fails its health check |
| **Verified changes** | 129 automated tests (including security tests) and lint run before every push and deploy; CI on GitHub |

### 11.3 Privacy principles

| Principle | How it's applied |
|---|---|
| **Collect the minimum** | Email, name, job preferences. No phone, no CV, no location tracking |
| **No tracking cookies** | One sign-in cookie. Visitors are counted with a daily-rotating hash, so **visit statistics never store IP addresses**; bots excluded. The temporary web server log (7 days, see §9.6) does keep IPs, and the privacy page says so |
| **Purpose limitation** | Data is used only to find and send jobs and to improve the product; never sold or shared |
| **Retention limits** | Emailed reports deleted on send, previews after 7 days; history 90 days; analytics 30 days (timings) to 1 year |
| **Transparency** | A plain-language [privacy page](https://applypie.in/privacy), linked from every page footer and the gate |
| **User control** | **Download my data** (JSON) and **Delete my account** (immediate, complete erasure) on the Account page; separate switches for the daily email and new-feature emails, linked from every email |
| **Data location** | Single server in Mumbai, India |

### 11.4 Still open (see [Roadmap](#14-roadmap))
- Two-factor sign-in for admins; an admin audit log.
- Run the app container as a non-root user, so headless Chromium can keep its sandbox; automated dependency and image vulnerability scanning.
- A lawyer's review of the Terms and Privacy Policy (DPDP Act) before public launch, and a public grievance address
  (`GRIEVANCE_EMAIL`). Terms, 18+ consent and email confirmation shipped on 4 Dec 2026.
- Review the browser fallback (401/403 refusals, and rate-limited companies as a last resort), and identify as Apply
  Pie, to stay within careers sites' terms of use.
- Switch off the temporary web server access log once its purpose is served.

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
| **Fetch once, filter per user** | Cheap on a tiny server; polite to sites | Everyone due in a window shares one search |
| **Search early, email on the hour** | Emails arrive exactly at the chosen time | Jobs posted in the last 2 hours wait a day |
| **Reuse a search under 2 hours old** | About half the crawls; "Search now" is often instant | A job posted in that window arrives the next day |
| **Server-rendered pages, little JavaScript** | Fast, simple, works without JS | Less "app-like" interactivity |
| **Free hosting (Oracle Always Free)** | ₹0 running cost | 1 GB RAM limits heavy browser scraping |
| **Any role, user-typed** | One product for every job seeker; demand data (roles typed) tells us which companies to add | Matching is title-based, so unusual titles need the user to add variants |
| **Onboarding before the app** | Every account has roles, so every search and email is relevant | One extra step before the first screen |
| **First search on sign-up** | First value in minutes; activation is the biggest early lever | A burst of sign-ups queues searches (one runs at a time), softened by reusing recent searches |
| **Cookie-free analytics** | Privacy-friendly, no consent banner needed, fast | A person counts once per day; no cross-day user journeys before sign-up |
| **Real numbers only on the landing page** | Trust is the product's promise | Less "social proof" until real figures are large |

---

## 13. Limitations and risks

| Area | Limitation / risk | Mitigation |
|---|---|---|
| Coverage | Some big names (Booking.com, Zalando, Revolut, Shopify, Klarna, Skyscanner) need heavy browser scraping, which is too much for the 1 GB server | Larger server later; users can add them manually |
| Source changes | Careers sites change their systems, which can silently break a source | Source Status in every email; health dots on Companies |
| Blocking | Sites may tighten bot protection | Layered fetching; no CAPTCHA solving by design |
| Parsing | Experience and relocation are read from free text, so some will be missed or misread | Tests built from real postings; opt-in for unknown experience |
| Open sign-up | Abuse of the email feature | Daily emails and "Search now & email" need a confirmed email; confirmation links are rate-limited (5 an hour). The "Send report to" address in Settings is not confirmed yet |
| Single server | One VM, no off-site backups, Ubuntu 20.04 out of support | Off-site backups, uptime monitoring, OS upgrade |
| Small, shared CPU | The free Micro VM has 1 GB and loses most of its CPU to the host under load; searches compete with the website | Search isolated at low priority, lighter fetching. Moving to a free Ampere A1 (this account's limit: 2 cores / 12 GB); Oracle has been out of capacity in Mumbai, so an automatic retry has been running since 4 Dec |
| Idle reclaim | Oracle can reclaim idle Always Free VMs | Daily activity; upgrading to Pay-As-You-Go (still free) removes the risk |
| Sign-up bursts | Each new user's first search can need a full search; many sign-ups at once queue up | Queued searches reuse a recent one when it covers the roles; a separate worker for the new user's roles is on the roadmap |
| Rate limits | Workday limits each server address across all its customers; reading every matching job means many requests, and a bad day delays emails by hours | One shared Workday pace, back-off, retry after a pause, then one browser page per company; job details saved for 30 days; India filter from Workday itself. Since 5 Dec: one read per company for all roles, the 4 biggest Workday companies off, and a cut-off 5 min before the email hour. Next: stop-early paging (verified) |
| Terms of use | Some careers sites' terms forbid automated access, mainly a risk for the 4 browser-read sites | Prefer official job-board feeds; legal review before public launch |
| Role coverage | The company list leans towards tech and product employers; some roles (e.g. healthcare, retail) will see few matches | Use the "roles visitors want" chart to add companies for unmet demand |
| Anonymous events | Landing events can be spammed | Same-site check, bot filter and a 150-per-visitor daily cap |

---

## 14. Roadmap

The live **Now / Next / Later** roadmap, with status, owners and dependencies, is in
[monetization-and-growth.md §10](monetization-and-growth.md#10-roadmap-now--next--later). Its **Now** column is reliable
daily emails (a delivery cut-off, a bigger free server, fewer Workday requests) and launch basics (send the feature
emails, legal review). Done on 4 Dec: email confirmation, Terms, 18+ consent, grievance section, waitlists.

Product backlog beyond that roadmap:
- **Trust:** two-factor sign-in for admins, an admin audit log, a cap on test emails; confirm the "Send report to"
  address too.
- **Activation:** search only the new user's roles for their first batch, in a separate worker, so it takes seconds.
- **Reliability:** uptime monitoring, error reporting, an alert when an email hour fails; nightly off-site backups.
- **Growth:** weekly A/B tests on the landing headline; add companies for the roles visitors type most; invite-a-friend
  and shareable job cards.
- **Value:** country and city preferences abroad; resume upload with tailored referral notes; insights (applications
  per week, response rate); auto-fill the Applied tab (ask "Did you apply?" after a job is opened, then forwarded
  confirmation emails; a "Connect Gmail" button needs Google's paid security review).
- **Platform:** browser-heavy companies (Booking.com, Zalando…) once the bigger server is in; versioned migrations.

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
| 25 Nov 2026 | Forgot password + new emails | Self-serve password reset; emails redesigned to match the site, with no empty daily emails |
| 25 Nov 2026 | Private beta + security | Access-code gate, security headers and CSP, CSRF check, log-in rate limits, sign-out-everywhere on password change, privacy page, download and delete my data |
| 25 Nov 2026 | Any role + landing page | Role-agnostic product; Apple-style landing page; 2-step onboarding with instant first search; getting-started checklist; landing, activation and demand analytics; SEO and social previews |
| 26 Nov 2026 | Trustworthy visitor numbers | Scanners and access-code-page-only visits left out of visitor counts; crawlers can read `noindex`; temporary 7-day access log with `make access-report`; deploys now really apply web server config changes |
| 30 Nov 2026 | 221 companies | 103 more: global product companies with India offices, Indian startups, multinationals' India tech centres (Workday), relocation-friendly employers; each checked against its live job board |
| 30 Nov 2026 | On-time emails | Search starts 45 min early and emails go out exactly on the hour; the admin page now times the search itself |
| 30 Nov 2026 | Audit fixes | Broken referral template no longer breaks the Jobs page or email; Manila "NCR" no longer counted as India; fair per-role Workday lookups; public-only company links and admin-only browser; Playwright 1.65; search reuse; Settings checks; password needed to change login email; unused Hugging Face backup removed |
| 30 Nov 2026 | Per-person search status | Only the person searching sees "search running"; "Search now" queues instead of being refused |
| 2 Dec 2026 | Careers-page links | Every company on the Companies tab opens its careers page; all 221 links checked |
| 2 Dec 2026 | Feature announcements | New-feature emails written in `config/announcements.yaml`, previewed and sent from the admin page, once per user, with an opt-out in Settings |
| 2 Dec 2026 | Fast website during searches | Search moved to its own low-priority process; rate limits no longer open Chromium; Workday detail requests cut 69%; one Chromium at a time; server keeps the website in RAM; containers reap exited Chromium processes (271 zombies found) |
| 2 Dec 2026 | No job left behind | Workday reads every India job through its own filters (no caps, verified against a full crawl); saved detail pages; shared Workday pace; rate-limited companies retried, then rescued through one reused browser page; Oracle reads every page; India check knows states and more cities |
| 3 Dec 2026 | Browser rescue hardening | A careers page that redirects itself mid-request is waited out and asked again (GE HealthCare, FIS, Northern Trust, Sabre had lost their jobs); a refusal inside the browser waits 20/40/60 s instead of dropping the company |
| 5 Dec 2026 | On-time 19:00 emails | Everyone's email at 19:00; search starts 2 h ahead with a cut-off at 18:55; Workday read once per company for all roles; Accenture, Citi, Hitachi Vantara and PwC off (216 companies). See [7.3.1](#731-search-speed-from-minutes-to-hours-and-back-nov-dec-2026) |
| 4 Dec 2026 | Launch readiness + waitlists | Terms of Service, 18+ consent at sign-up, grievance contact, email confirmation before daily emails; "Get Pro" and "Request referral" waitlists with an admin card |
| 4 Dec 2026 | Easier role picking | Name required at sign-up; onboarding role chips toggle off; Settings roles box is an autocomplete with chips |
| 4 Dec 2026 | What's new everywhere + admin search status | What's new cards on Jobs, Settings and Companies (30 days per announcement); 3 new announcements ready to send; admin Users table shows email time and search status; scheduled searches show as running |
| 4 Dec 2026 | Calls to action as pop-ups | Anything asking the user to act (confirm email, send a new link, join a waitlist) is a pop-up with the action button; plain feedback stays a toast |
| 4 Dec 2026 | Fewer partial searches | Thoughtworks read from its new Ashby board; Cursor paused (no open roles); browser-only sites run alongside the rest of the search |
| 4 Dec 2026 | No skipped emails, no frozen searches | Later email hours now queue behind a slow search instead of being skipped (users 2–4 had missed 2–3 Dec emails); the browser rescue frees its Chromium slot before a one-off fallback, and a failed Chromium start gives the slot back; a search stuck past 3 hours is killed so later hours still run; accounts with an unconfirmed email no longer widen the search |
| 26 Dec 2026 | Practice interviews: fake door | New **Interview** tab (coming soon, early-access waitlist), **Practice** on each job, a pop-up when an application moves to Interviewing; admin card with sign-ups and companies; announcement ready. Measures demand before building ([ai-mock-interview.md](ai-mock-interview.md)) |
| 26 Dec 2026 | Practice interviews: live (phase 1) | AI interviewer for a job from your list (Claude Opus 5.5, streaming): 3 interview types, 15 or 25 min, scripted stages with follow-ups, browser voice, scored report with verified quotes, 1 free a month then the Pro waitlist, admin cost card, 90-day retention. Needs `ANTHROPIC_API_KEY` on the server; without it the waitlist stays |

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
| **North Star** | Weekly job actions (referral copied, job opened, marked applied) per active user |
| **Activation** | A new user reaching value: onboarding done, first shortlist received, first job action |
| **Click-through (CTR)** | Share of landing visitors who click a call to action |
| **Demand** | Roles visitors type or pick on the landing page |
