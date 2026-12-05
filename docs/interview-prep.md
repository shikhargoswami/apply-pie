# Apply Pie: Interview Preparation (Product Manager / Product Analyst)

How to talk about Apply Pie in interviews: the pitch, what I did, the problems I hit, the experiments I ran,
and structured answers to the technical, functional and behavioural questions I'm likely to get.
Every number here is real and comes from the project's own data, logs or tests (see the fact sheet in §1.3).

**Frameworks used in this doc**

| Framework | Use it for | Shape of the answer |
|---|---|---|
| **Pyramid Principle / SCQA** (McKinsey) | Pitches, "why", strategy, any open question | Answer first → 3 supporting points → evidence. SCQA = Situation, Complication, Question, Answer |
| **MECE issue tree** (McKinsey) | Diagnosing a problem, metric drops | Split the problem into parts that don't overlap and together cover everything; test the biggest branch first |
| **STAR-L** | Behavioural questions | Situation, Task, Action, Result, **Learning** |
| **CIRCLES** | "Design / improve a feature" | Comprehend, Identify users, Report needs, Cut (prioritise), List solutions, Evaluate trade-offs, Summarise |
| **RICE** | Prioritisation | Reach × Impact × Confidence ÷ Effort |
| **North Star + input metrics, AARRR, HEART** | Metrics questions | One outcome metric, the inputs that drive it, guardrails |
| **5 Whys** | Root cause | Ask "why" until you reach something you can change |

---

## 1. Ground rules

### 1.1 Be precise about scale
Apply Pie is a **live product in private beta with 6 accounts** (friends and early testers, Dec 2026), at
[applypie.in](https://applypie.in). Don't claim user growth or revenue that doesn't exist. The strength of this
project is **end-to-end ownership, product judgement and data-driven debugging on a real system**, not scale.

### 1.2 Be upfront about building with an AI coding assistant
I built Apply Pie with an AI coding assistant (Claude Code). Say so if asked, or proactively when talking about the
code. It's how product people increasingly ship, and hiding it is a risk if they dig in. Frame your role clearly:

> "I wrote the product decisions and the specs, and ran it like a PM with a very fast engineer: I defined the
> problems, chose between options, set acceptance criteria, reviewed every change, decided what shipped to
> production and when, and verified results in production data. The assistant wrote most of the code. Every
> debugging story I'll tell you started from my question and ended with my decision."

### 1.3 Fact sheet (numbers you can quote)

| Fact | Number | Source |
|---|---|---|
| Companies searched daily | **216** (221 until 5 Dec; Accenture, Citi, Hitachi Vantara, PwC switched off) | `config/companies.yaml` |
| Job-board systems read | Greenhouse 102, Workday 42 (46 until 5 Dec), Ashby 34, Lever 20, SmartRecruiters 12, + Oracle, Amazon, Atlassian, 4 browser-read sites | production database |
| Candidate companies screened to add 103 | **744** names, ~4,300 API checks; 103 kept | probe scripts, 30 Nov |
| New companies with matching jobs on first full fetch | **93 of 103**, 851 jobs, 0 errors | test fetch, 30 Nov |
| Visitor metric before / after cleaning | **101 → 14** visitor-days (87 never passed the access-code page, 19 were scanners) | events table, 26 Nov |
| Email lateness before the fix | **3–17 minutes** late | production logs, 29–30 Nov |
| Full search duration | **4–17 min** (Nov, 118 companies); usually 15–45 min at 221; up to **~2.5 h** on Workday's bad days after the no-cap change | `fetch` events, logs |
| Page load during searches before the fix | up to **12 s** (typical page < 150 ms) | request timings |
| CPU taken by the host on the free VM under load | **60–78%** (`st` in `vmstat`) | server, 2 Dec |
| Workday rate limits that each launched Chromium | ~**70 in 30 hours** | production logs |
| Workday detail requests avoided by location pre-filter | **69%** (69 of 100 on NVIDIA, Cisco, Adobe, PayPal, Visa) | sample, 2 Dec |
| Leftover Chromium "zombie" processes found | **271** | server, 2 Dec |
| Page times during a search, before → after the fix | median **1.6 s → 1.2 s**, slowest 5% **20 s → 6 s**, worst **40 s → 7.8 s**; browser launches on rate limits **~70/day → 0** | request timings, 2 Dec |
| Code audit findings fixed | **12** (4 must-fix) | audit, 30 Nov |
| Careers-page links verified | **221**: 215 open, 4 block scripts but work in browsers, 2 dead → fixed | link check, 2 Dec |
| Lossless Workday search, verified | Every India job read, no caps: **PayPal 9/9, Nike 25/25** vs a full crawl | brute-force comparison, 2 Dec |
| Email lateness after it, on Workday's bad days | **1–4 hours** late (one search took ~2.5 h; Accenture alone 890 matches, 37 min) | production logs, 2–3 Dec |
| Searches marked "partial" | **22 of 22** since 28 Nov, from 2 dead job boards (Thoughtworks moved, Cursor closed); fixed 4 Dec | runs table |
| Browser-only sites, overlapped with the rest of the search | 4 sites took **36 min** on dev; free memory never below **224 MB** | dev measurement, 4 Dec |
| Waitlist (fake-door) sign-ups | **0 of 6** accounts, first day (4 Dec) | admin dashboard |
| Search time by stage, 5 Dec (7 roles, old code) | First pass **9 min**; Workday retries **1 h+**: **449 of 824** Workday requests refused, **45 of 46** companies | prod log |
| One 7-role search, before → after 5 Dec | **1 h 44 min → 28 min**; Workday requests 824 → 470; refused 54% → 37% | prod log |
| First 19:00 run for all 6 users, 5 Dec | search 17:00 → 18:25 (**60 min**, 216 companies, **0 failed**); all done by 19:00:17 | prod log |
| Workday requests for 15 roles, per company | role by role **30+** → once per company **3** (PayPal), **5** (Nike) | live test, 5 Dec |
| Workday India job counts | Accenture 2,000+, Citi 895, Hitachi Vantara 773, PwC 555; other 42: 13–367 | measured, 5 Dec |
| Automated tests | **176**, run before every deploy and in CI | `make check` |
| Running cost | **₹0 / month** (Oracle Always Free + SMTP) | — |
| Releases | dev → prod with tagged releases, DB backup, health check and automatic rollback | `deploy/deploy.sh` |

### 1.4 Timeline

| Date (2026) | Milestone |
|---|---|
| 2 Nov | v1 "Job Agent": daily search of 50 Indian companies, Excel email, referral messages, accounts |
| 3 Nov | Engineering foundation (git, tests, CI, dev/prod, gated deploys); renamed **Apply Pie** |
| 22 Nov | Own domain applypie.in; new UI and landing page |
| 25 Nov | International jobs (relocation-only rule), admin analytics dashboard, private beta + security, any-role onboarding with instant first search |
| 26 Nov | Fixed inflated visitor numbers; search-engine and access-log fixes |
| 30 Nov | +103 companies (221); emails exactly on the hour; 12-finding code audit; per-person search status |
| 2 Dec | Careers-page links; feature-announcement emails; fixed site slowness during searches; lossless Workday search (no lost jobs) |
| 2–3 Dec | Emails 1–4 hours late on Workday's bad days; browser rescue made faster and sturdier |
| 4 Dec | Launch basics (Terms, 18+ consent, email confirmation); Pro and referral waitlists; What's new cards; role picker; pop-ups for calls to action; admin search status; Now / Next / Later roadmap |
| 5 Dec | Search made fast again without losing jobs: Workday read once per company, 4 giant companies off, everyone's email at 19:00 with a 17:00 start and an 18:55 cut-off |

---

## 2. The pitch

### 2.1 30 seconds (SCQA)
- **Situation:** In India, good jobs at top companies get hundreds of applicants within days, and referrals decide
  a lot of hires.
- **Complication:** Job boards show reposts days late, alerts are noisy, and candidates don't know who to ask for a
  referral.
- **Question:** How do you get a candidate to the right fresh job early, with a way in?
- **Answer:** Apply Pie checks the official careers pages of 221 companies every day, keeps only *new* jobs that
  match your role and experience (±6 months), and emails them at the exact hour you choose, freshest first, each
  with a ready-to-send referral message. Abroad jobs show up only when the company offers relocation.

### 2.2 2 minutes (Pyramid: answer → 3 pillars → proof)
**Answer:** I built and run Apply Pie end to end, a live job-discovery product, and it taught me product discovery,
metrics and running a real system under constraints.

1. **The insight:** speed and referrals matter more than more listings. So the product reads companies' own
   careers systems (the same feeds their careers pages use) instead of job boards, and ranks by freshness (P1 =
   posted < 24 h).
2. **What I shipped:** onboarding to first shortlist in minutes, daily email on the hour, an Applied tracker, a
   relocation filter no mainstream board has, verify-before-add for new companies, and a cookie-free analytics
   dashboard with a full funnel.
3. **How I ran it:** data first. I caught an inflated visitor metric (101 → 14), fixed 3–17-minute-late emails,
   screened 744 companies to add 103 verified ones, and traced site slowness to its real cause on a 1 GB server.

**Proof:** 221 companies, 167 automated tests, tagged releases with automatic rollback, ₹0 running cost. Next:
validating willingness to pay with a referral marketplace pilot.

---

## 3. What I did (MECE by area)

| Area | What I did |
|---|---|
| **Discovery & strategy** | Defined the problem (late discovery, no referral path), the user (job seekers in India, any role), the edge (official sources, freshness, relocation-only abroad), a monetisation plan (`docs/monetization-and-growth.md`), and a legal-risk review (scraping terms, DPDP Act, Emigration Act) |
| **Product & UX** | Two-step onboarding with instant first search; Jobs / Applied / Companies / Settings tabs; referral messages with an editable template; on-the-hour delivery; per-person search status; careers-page links; sliding "What's new" cards and feature emails; role picker with 360+ suggestions; pop-ups for calls to action; launch basics (Terms, 18+ consent, email confirmation); fake-door waitlists for Pro and referrals |
| **Data & analytics** | North Star (weekly job actions per active user), sign-up funnel, activation, retention, demand signal (roles visitors type); cookie-free visitor counting; fixed metric quality (scanners, access-code page) |
| **Engineering & quality** | Adapters for 8 job-board systems; matching rules (title, experience ±6 months, India location, relocation language); 167 tests; dev/prod; CI; deploy gates, backups, rollback; 12-finding audit |
| **Operations & reliability** | Server on Oracle Always Free; HTTPS; housekeeping; performance diagnosis and fixes; monitoring through the admin dashboard and logs |
| **Security & privacy** | Hashed passwords, rate limits, CSRF and security headers, private beta gate, reset links, export/delete my data, protection against fetching internal addresses (SSRF), minimal data collection |

---

## 4. Problems I faced (story bank)

Short STAR-L versions. Pick 3–4 to know cold; they answer most behavioural questions.

### 4.1 The visitor number was wrong (data quality) ★
- **S:** The admin dashboard showed **101 visitors** for a product that wasn't public.
- **T:** Decide whether that was real interest or a measurement problem before using it.
- **A:** I broke visitors down by page, source, device and pages per visit. **87 of 101** saw only the private-beta
  access-code page and left; requests for `/.env`, `/wp-login.php`, `/.git/config` showed vulnerability
  scanners that claimed to be normal browsers. I redefined a visit: the access-code page doesn't count, and anyone
  probing for secrets is excluded for that day. I also fixed `robots.txt` so search engines could read "don't
  index", and added a temporary 7-day access log to see who was hitting the site.
- **R:** **101 → 14** real visitor-days; the dashboard now shows how many were left out, so the number can be trusted.
- **L:** Define metrics against the product's real states (here, the private gate). Check the raw data before
  celebrating a number.

### 4.2 Emails arrived late (reliability vs promise) ★
- **S:** Users pick the hour for their email ("7 PM"). Logs showed emails going out **3–17 minutes late**.
- **T:** Make the promise true: email exactly at the chosen hour.
- **A:** Found the cause: the search started *at* the hour and took 4–17 minutes. Moved it **45 minutes earlier**
  and sent at :00 from those results. Designed the edge cases: if the search overruns, wait for it rather than start
  another; if the server restarted or a user changed roles after the early search, search again for just them. Fixed
  the dashboard metric, which had been timing only the email step, to time the search against its 45-minute budget.
- **R:** Emails go out on the hour; 6 new tests cover the edge cases. Trade-off accepted: a job posted in the last
  45 minutes arrives the next day.
- **L:** A product promise ("at 7 PM") is a requirement; measure it, don't assume it. (It came back on 2–3 Dec
  when completeness and timeliness collided; see §4.10.)

### 4.3 The site got slow with 3–4 users (root cause, hypothesis rejected) ★
- **S:** With 3–4 people online, pages took **up to 12 s** (normally < 150 ms).
- **T:** Find the real cause on a ₹0, 1 GB server and fix it without new spend.
- **A:**
  1. Matched slow requests to search times: every slow page happened during a search.
  2. **First hypothesis:** the search, running inside the web process, was hogging Python, so pages waited. I
     moved the search into its own low-priority process, then **tested the hypothesis**: on my laptop, pages
     stayed at ~5 ms either way. **Hypothesis rejected**; the code wasn't the bottleneck.
  3. Measured the server instead: the host took **60–78% of the CPU** (shared "Micro" VM), memory was full, the
     website had been **swapped to disk**, and logs showed Workday answering "429 Too Many Requests" **~70 times**,
     each time launching a fresh Chromium (~250 MB).
  4. Fixes: stop opening a browser on 429 (back off instead), skip Workday detail pages for jobs clearly outside
     India (**69% fewer requests**), one Chromium at a time, tell Linux to keep programs in RAM, and keep the
     search isolated at low priority. Also found **271 zombie Chromium processes** and fixed process cleanup.
- **R:** During a search, the slowest 5% of pages went from **20 s to 6 s** and the worst from **40 s to 7.8 s**;
  browser launches on rate limits went to **zero**. Not fully solved: the admin dashboard (dozens of queries) still
  took 4–8 s, and the search itself got slower (31 min) because it now backs off politely. Next: cache the
  dashboard, and move to a bigger VM.
- **Honest framing in an interview:** "it improved a lot, not to target; here's what I'd do next and why".
- **L:** Test your first hypothesis cheaply before scaling the fix. The data pointed somewhere else: memory and
  rate limits, not code speed.

### 4.4 Scaling coverage from 118 to 221 companies without polluting results
- **S:** Users wanted more product, startup and international companies.
- **T:** Add at least 100, and only ones that really return relevant jobs.
- **A:** Screened **744 candidate names** with ~4,300 checks against 4 job-board systems, then ran every hit through
  the real search code (India jobs, relocation offers). Rejected false matches: "STAGE" was KKR's board, "River"
  was a US company, "Leap"/"Navi" pointed at foreign firms with the same names. Kept companies with India jobs or
  real relocation offers; dropped ~60 US/EU companies whose postings never offer relocation (they'd only return
  nothing).
- **R:** **103 added**; on a full fetch **93 of 103** returned matching jobs (851), with 0 errors. Measured the cost
  too: search time grows ~10 minutes, still within the window.
- **L:** "Add 100" is a means; the goal is relevant jobs. Acceptance criteria and data beat a long list.

### 4.5 A code audit that found real bugs
- **S:** After fast growth, I ran a full audit of the codebase.
- **A/R:** 12 findings, all fixed with tests. The most interesting:
  - **Manila jobs sent as India jobs:** the location check treated any "NCR" as Delhi NCR, but "Taguig, NCR,
    Philippines" is Manila. One word removed, test added.
  - **One typo in a user's message template crashed their Jobs page and stopped their emails.**
  - **Workday roles starving each other:** a shared 60-page budget let the first role (alphabetically) use it all.
  - **Security:** any user could make the server fetch internal addresses (cloud metadata) and open them in an
    unsandboxed browser. Fixed with a public-address check and admin-only browser use.
- **L:** Silent wrong results are worse than crashes; they need tests that check output, not just "no error".

### 4.6 A deploy that "succeeded" but didn't apply
- **S:** I changed the web server config and the deploy reported success.
- **A:** I verified the outcome instead of trusting the log: the log files weren't being created. The running
  server was still reading the *old* file. Docker's single-file mount keeps the original file, and the deploy
  replaced it with a new one. Fixed the deploy to update in place and reload from the current file.
- **L:** Verify the user-visible result, not the success message.

### 4.7 "Search running" shown to everyone
- **S:** When one person's search ran, every user saw a "search running" banner, their page auto-refreshed (losing
  typed input) and their buttons were disabled.
- **A:** Tracked whose search it is; others can now queue a search instead of being refused, and usually get
  results instantly by reusing a recent search.
- **L:** Shared state in a multi-user product needs an owner.

### 4.8 Saying "not yet" to a requested feature (Gmail integration)
- **S:** I wanted to read users' Gmail to auto-fill their Applied tab.
- **A:** Checked feasibility before building: Gmail inbox access is a *restricted* permission. Public use needs
  Google's review plus a paid yearly security audit; unverified, it's capped at 100 test users and access expires
  every 7 days. Compared 3 options (Connect Gmail / forward confirmation emails / ask "Did you apply?" after a
  click) on effort, privacy and coverage.
- **R:** Chose "ask after a click" first, forwarding next, Gmail later. Documented in the roadmap.
- **L:** The best answer to "build X" is often "here's 80% of the value for 10% of the cost and risk".

### 4.9 Closing the loop with users (feature announcements)
- **A:** Built new-feature emails (what's new, how to use it, why it helps) sent once per user with an opt-out,
  plus an in-app "What's new" card on the relevant tab. First one: careers-page links, after verifying all 221
  links (2 dead ones fixed with overrides).
- **L:** A feature users don't notice doesn't exist; adoption needs a channel. Rule since 4 Dec: every
  customer-facing feature ships with its announcement (a What's new card on its tab plus an email ready to send).

### 4.10 "Don't lose a single job" vs "email on the hour" (conflicting requirements) ★
- **S:** After a speed fix, I asked whether it had traded away jobs. It had: big Workday sites were capped at 200
  results per role, and some companies dropped out when rate-limited. My rule became **no lost jobs**.
- **T:** Read every matching job without breaking the "email at your hour" promise.
- **A:**
  1. Used Workday's own India filter and read every page, with no caps. Verified it against a full crawl
     (PayPal 9/9, Nike 25/25).
  2. Added one shared pace for all Workday sites (Workday limits per server address), a retry after a pause, and
     a last-resort browser rescue. Saved job details for 30 days. Made Oracle read every page.
  3. When emails then ran **1–4 hours late** on 2–3 Dec (Accenture alone had 890 matches), I read the logs per
     company: each refused request was opening a fresh browser. I changed it to one reused page per company and
     added retries for self-redirecting pages and in-browser refusals.
  4. I also owned a mistake: my own tests from the production server had worn down Workday's patience that day.
- **R:** Nothing is capped any more, and "partial" searches dropped to their real causes. Timeliness is still at
  risk on Workday's bad days, so the next roadmap item is an explicit trade-off: a **cut-off** that sends on time
  and checks unfinished companies in the next search. Jobs stay eligible for 30 days, so that means delayed, not lost.
- **L:** Two good requirements can conflict. Make the trade-off explicit ("delay, never lose") instead of letting the
  system choose silently. Don't run load tests against a partner's rate limit from your production address.

### 4.11 Measuring willingness to pay before building (fake doors + launch basics)
- **S:** The revenue plan bets on Pro (₹299 / 30 days) and paid referral reviews, but there is no evidence anyone
  would pay.
- **T:** Get a signal cheaply, honestly, and legally ready for a public launch.
- **A:** Shipped "Get Pro" and "Request referral" buttons that open a pop-up saying clearly it's *coming soon*, free
  and non-binding, then record the person and the company. The admin page shows the counts and the companies
  people want referrals at, which is where the hand-run referral pilot should start. Shipped launch basics first:
  Terms, 18+ consent, a grievance contact, email confirmation.
- **R:** Live since 4 Dec: **0 of 6** accounts so far. A sample of 6 can't answer the question, so the decision
  waits for the public launch. I wrote that threshold into the roadmap rather than reading tea leaves.
- **L:** A fake door is only ethical if it's labelled as "coming soon" and costs the user nothing. Decide in advance
  how much data the decision needs.

### 4.12 Every search said "partial" (a status that stopped meaning anything)
- **S:** The Jobs page showed "partial" for almost every search.
- **A:** Counted errors per company across all 22 runs since 28 Nov. Two companies failed every time: Thoughtworks
  had moved job boards, and Cursor had closed its board ("No open positions"). Before switching Thoughtworks, I
  checked that the new board listed exactly the jobs on its own site (38 = 38).
- **R:** Thoughtworks fixed, Cursor paused with the reason shown; "partial" now flags a real problem again.
- **L:** A warning that is always on is noise. Fix the chronic cause so the signal means something.

### 4.13 Search went from 5 minutes to 2 hours (diagnose before you roll back) ★
- **S:** In November a full search took 4–17 minutes. By early December it took up to 1 h 44 min, emails ran
  1–4 hours late, and one 17:00 email was lost to a deploy. The obvious ask: "go back to the old, fast search."
- **T:** Find out why it got slow, then make emails reliably on time **without losing jobs**.
- **A:**
  1. Timed one search by stage: the first pass over all 221 companies took **9 min**; the remaining hour was
     Workday. **45 of 46** Workday companies had been refused, **449 of 824** requests (54%).
  2. Found the multiplier: Workday was searched **once per role**, so time grew with companies × roles × pages,
     and moving everyone to one 19:00 email meant **15 roles** in one search.
  3. Rejected the rollback with evidence: the old search was fast because it *dropped* rate-limited Workday
     companies (every search 25 Nov–3 Dec ended "partial").
  4. Measured every Workday company's India job count (46 requests from a different address, so the server's
     limit wasn't touched): Accenture 2,000+, Citi 895, Hitachi Vantara 773, PwC 555, the rest 13–367.
  5. Shipped four changes on 5 Dec: read each Workday company **once for all roles** (PayPal 3 requests instead
     of 30+ at 15 roles); switched off the 4 giants; everyone at **19:00** with the search starting at 17:00; a
     **cut-off at 18:55** that sends on time and searches unfinished companies next time.
- **R:** First run on the new code: **28 min** end to end (1 h 44 min the day before), complete ("ok"); Workday
  requests 824 → 470, refused 449 → 174, rate-limited companies **45 → 15**. First 19:00 run for all 6 users: **60 min**, 216 companies, 0 failed,
  every email by 19:00:17. Search cost no longer
  grows with users or roles. 176 automated tests, including both Workday read modes and the cut-off.
- **L:** "It used to be fast" is a hypothesis, not a fix; the old speed was hiding lost data. Measure where the time
  goes before choosing. Make the trade-off explicit: we gave up one company (Accenture) and same-day delivery for
  jobs posted after 17:00, in exchange for on-time emails.

---

## 5. Tests and experiments I ran

| # | Question | Method | Result | Decision |
|---|---|---|---|---|
| E1 | Is the visitor spike real? | SQL breakdown of events by page, source, device, pages per visit, probe paths | 87/101 access-code page only; 19 scanners | Redefine "visitor"; 101 → 14 |
| E2 | Which candidate companies have real boards? | Scripted checks of 744 names on Greenhouse, Lever, Ashby, SmartRecruiters; Workday through the app's adapter | 238 with a live board (plus ~50 Workday sites), many false matches | Shortlist by evidence |
| E3 | Do they return *relevant* jobs? | Ran each through the real pipeline (India jobs, relocation offers) | e.g. Anthropic 167 relocation jobs; Brex/Plaid 0 | Keep 103; drop ~60 |
| E4 | What does adding them cost? | Full fetch of the 103 with the popular roles | 589 s, 851 jobs, 93/103 with matches, peak 183 MB | Ship; adjust timing |
| E5 | How late are emails? | Scheduled-run start vs delivery time in logs | 3–17 min late | Search 45 min early |
| E6 | Does code-level contention slow pages? | Local A/B: search inside the web process vs separate process, timing pages | ~5 ms both | Hypothesis rejected |
| E7 | What is the server short of? | `vmstat` during a search (CPU steal, swap), process memory | 60–78% steal, website swapped out | Target memory |
| E8 | Why so much Chromium? | Log analysis of status codes before browser fallbacks | ~70 × 429 → Chromium | No browser on 429 |
| E9 | How much does a location pre-filter save? | 100 Workday results from 5 big employers | 69% skippable | Ship pre-filter |
| E10 | Do all careers links work? | Requested all 221 links | 215 OK, 4 bot-blocked, 2 dead | Override 2 |
| E11 | Did the performance fix work in production? | Server-side page times during a search, before vs after the release | Slowest 5%: 20 s → 6 s; worst 40 s → 7.8 s; 0 browser launches; admin page still 4–8 s; search 31 min | Cache the admin dashboard; bigger VM |
| E12 | Do access logs leak secrets? | Sent a request with a fake reset token and cookie, inspected the log line | Token and cookie stripped | Keep log 7 days only |
| E13 | Does reading every Workday job miss anything? | Workday's India filter vs a full crawl of every result | PayPal 9/9, Nike 25/25 | Ship lossless search |
| E14 | Why is every search "partial"? | Errors per company across 22 runs | 2 dead boards caused all of them | Move Thoughtworks, pause Cursor |
| E15 | Is the "new" Thoughtworks board really theirs? | Compare its jobs with Thoughtworks' own careers API | 38 = 38 | Switch |
| E16 | Do browser-only sites overlap safely? | Dev search with the 4 sites + API companies, timing and free memory every 10 s | Overlap confirmed; 36 min; min free 224 MB | Ship |
| E17 | Would people pay? (fake door) | "Get Pro" / "Request referral" waitlists, labelled "coming soon" | 0 of 6 on day 1 (running) | Decide after public launch |
| E18 | Where does a slow search spend its time? | Stage timings and Workday refusals in one 7-role search | First pass 9 min; 449 of 824 Workday requests refused; 45 of 46 companies retried | Read Workday once per company |
| E19 | Is one read per company cheaper? | India job count for all 46 Workday companies; live test with 15 roles | 42 have ≤ 367 India jobs; PayPal 3 requests vs 30+ | Ship; switch off the 4 over 500 |
| — | Correctness | 167 automated tests (matching, adapters with canned replies, security, scheduling, announcements), CI on every push, tests gate every deploy | — | — |

**Planned, not yet run (say so):** a hand-run referral-review pilot (20 referrers, 50 paid reviews); verifying a
"stop after 3 pages with no match" rule for Workday against full reads before shipping it; landing-page A/B test
once traffic allows.

---

## 6. Question bank with structured answers

### 6.1 Product sense

**Q1. Why did you build this? What problem does it solve?** *(Pyramid)*
- **Answer:** Job seekers lose mostly on *timing* and *access*, not on the number of listings, so I built a tool
  that gets them to fresh jobs early with a referral path.
- **Points:** (1) Early applicants get noticed; job boards repost days late. (2) Referrals carry a lot of weight in
  Indian hiring, and asking is awkward and slow. (3) Alerts are noisy: wrong seniority, wrong location.
- **So:** official sources + freshness ranking + experience match ±6 months + referral message per job.

**Q2. Who is your user?**
- Primary: working professionals in India, 1–8 years' experience, actively or passively looking, any role (tech,
  product, data, design, marketing, sales).
- Secondary: people targeting jobs abroad *with relocation*, and final-year students and freshers.
- Not now: senior executives (retained search), blue-collar hiring.
- Needs: (1) see relevant jobs early, (2) know I'm qualified, (3) get a referral, (4) keep track.

**Q3. How is it different from LinkedIn or Naukri alerts?** *(3 differentiators)*
1. **Source:** companies' own careers systems, not reposts, so it's earlier and never stale.
2. **Precision:** experience matched to ±6 months from the job text; abroad only if relocation is offered.
3. **Action:** each job comes with a referral message; Applied tracker built in.
- Honest limit: coverage is 221 companies, not the whole market.

**Q4. Design a feature: auto-fill the Applied tab.** *(CIRCLES)*
- **Comprehend:** users forget to mark applications; the Applied tab is incomplete, which weakens insights.
- **Identify users:** active applicants (10+ applications/week) get the most value.
- **Report needs:** zero effort, privacy, accuracy, covers jobs found elsewhere.
- **Cut:** focus on capturing *that* they applied (status changes later).
- **List solutions:** (A) connect Gmail and read confirmation emails; (B) user forwards confirmations to a private
  address; (C) ask "Did you apply?" after they open a job.
- **Evaluate:** A is most automatic but needs Google's restricted-permission review and a paid audit, plus 7-day
  token expiry before approval. B needs one filter setup and covers everything. C is trivial and private but only
  covers our jobs.
- **Summarise:** ship C now, then B, then A when scale justifies it. Success: % of opened jobs with a known
  outcome; guardrail: prompt dismissal rate.

**Q5. How would you improve Apply Pie?** *(RICE, top 3)*

| Idea | Reach | Impact | Confidence | Effort | Why |
|---|---|---|---|---|---|
| "Did you apply?" prompt | All active users | Medium | High | Low | Feeds the North Star; tiny build |
| Instant alerts for P1 jobs (Pro) | Active seekers | High | Medium | Medium | Core promise is speed; likely to be paid for |
| Referral-review pilot (by hand) | Users targeting top companies | High | Low (unproven) | Low as a pilot | Tests the fundable bet before building |

**Q6. What would you not build?**
- Ads (they cheapen a trust product), selling data, a CV database before there are employers, and Gmail access
  before the user base justifies Google's audit.

**Q7. How did you decide what to build first?**
- Activation before acquisition: onboarding with an instant first search, because "value in minutes" drives
  retention. Then trust (correct jobs, on-time email), then coverage (more companies), then monetisation tests.

### 6.2 Metrics & analytics

**Q8. What's your North Star and why?**
- **Weekly job actions per active user:** referral copied, job opened, or marked applied.
- **Why:** it captures value (a relevant job the user acted on), not vanity (emails sent, visitors).
- **Inputs:** jobs delivered per user, share that are fresh (P1), match quality, email open/click.
- **Guardrails:** unsubscribe rate, empty-email rate, email delivery failures.

**Q9. Walk me through your funnel.**
Visited → opened sign-up → started form → created account → finished onboarding → got first jobs email → marked
applied. Activation = finished onboarding + first email + first job action. I track median hours to first email and
the % who act within 48 hours (target ≥ 60%).

**Q10. Your visitor count suddenly jumps. What do you do?** *(MECE tree, real story)*
1. **Is it real?** Split by page, source, device, pages per visit, time of day. (Here: 87/101 were access-code-page
   only and left.)
2. **Is it bots?** Look for scanner paths (`/.env`, `/wp-login.php`) and browser-like user agents. (19 scanners.)
3. **Is the definition right?** Does a visit to a gate page count? (No.)
4. **Then fix the definition**, re-compute history, and show what's excluded so people trust the number.

**Q11. How would you measure the success of on-time emails?** *(Goal → metric → guardrail)*
- **Goal:** emails arrive at the chosen hour.
- **Primary metric:** % of emails sent within 60 s of the hour (target ~100%).
- **Health metric:** search time vs its 45-minute head start (on the dashboard; warning at 50%, alert at 80%).
- **Outcome:** email open rate and same-day job actions (expected up if timing matters).
- **Guardrail:** share of jobs posted in the last 45 minutes now arriving a day later.

**Q12. Design an A/B test for the landing page with very little traffic.**
- Hypothesis: a headline about *speed* ("Fresh jobs before the crowd") beats one about *volume*.
- Metric: landing click-through (CTA clicks ÷ landing visitors); secondary: sign-up completion.
- Low traffic: a 15% → 20% lift needs on the order of a thousand visitors per arm for a reliable read, which we
  don't have yet. Options: run sequentially with care, use a bigger effect (radically different pages), or use
  qualitative tests (5-second tests, user interviews) until traffic grows.
- Guardrail: sign-up quality (onboarding completion).

**Q13. How do you think about retention here?**
Job search is episodic, so measure **week-4 retention of active seekers** (target ≥ 25%) and "returns after a
gap" rather than daily use. Users who stop because they got hired are a success; ask at churn ("Did you get a job?").

**Q14. (Analyst) Write SQL for daily visitors excluding scanners.**
```sql
SELECT date(ts, '+5 hours', '+30 minutes') AS day,           -- IST
       COUNT(DISTINCT visitor)             AS visitors
FROM events
WHERE kind = 'view'                                           -- real pages; the gate page is 'gate_view'
  AND visitor NOT IN (SELECT visitor FROM events
                      WHERE kind = 'probe' AND visitor IS NOT NULL)  -- anyone who probed for secrets
GROUP BY day
ORDER BY day;
```
Talking point: `visitor` is a daily-rotating hash (no cookies, no stored IPs), so "visitors" means visitor-days;
`NOT IN` with a NULL in the subquery returns nothing, so filter NULLs explicitly.

**Q15. A key metric (jobs delivered) dropped 20% this week. Diagnose.** *(MECE)*
- **Supply:** did a source break? (Companies tab shows failed sources; a board moved, like Thoughtworks.) Did
  companies post fewer jobs?
- **Matching:** did a rule change (e.g. the NCR fix correctly removed Manila jobs)? Did users change roles or
  experience?
- **Delivery:** did emails fail (SMTP limits), or did searches overrun?
- **Mix:** new users with narrow roles diluting the average?
- Check each against logs and the dashboard; fix the biggest branch first.

### 6.3 Technical & execution

**Q16. Walk me through the architecture.**
- Python web app (FastAPI, server-rendered pages) with a scheduler, SQLite, and a search pipeline, in Docker on one
  Oracle Cloud free VM behind Caddy (HTTPS).
- **Search:** once for everyone due in a window, for the union of their roles; adapters per job-board system; jobs
  filtered per user (role, experience, location, age, already sent), ranked by freshness, emailed with an Excel
  sheet.
- **Timing:** search starts 2 hours early (45 minutes until 5 Dec 2026); emails at :00; a search under 2 hours old is reused.
- **Ops:** dev and prod sites, tests before every deploy, DB backup, health check, automatic rollback, tagged
  releases.

**Q17. How do you get jobs without being blocked?**
Layers: (1) read the public job feeds that careers pages themselves use (Greenhouse, Lever, Ashby, SmartRecruiters,
Workday, Oracle); (2) be polite: 0.6 s between requests per site, back-off, respect "retry after", and on a rate
limit, stop rather than push; (3) a real browser only for sites that block plain requests outright, and for 4
JavaScript-only sites. Result: in production, one failing source of 118 checked (a moved board, not a block).

**Q18. Hardest technical problem?** → Story 4.3 (slow site): hypothesis tested and rejected, then measured CPU
steal, swap and rate limits; the fix targeted memory and request volume.

**Q19. How did you ensure quality?**
- 167 automated tests; adapters tested with saved replies (no network); security tests (CSRF, rate limits,
  access); scheduling tests with simulated clocks.
- Every deploy: lint + tests on the exact commit, DB backup, health check that the new version is live, automatic
  rollback.
- Verify in production: e.g. checked the access log really strips reset tokens; checked a "successful" deploy
  actually applied (it hadn't).

**Q20. Key trade-offs you made?**

| Choice | Why | Cost |
|---|---|---|
| SQLite, one server | ₹0, simple, enough for tens of users | Move to PostgreSQL + workers to scale |
| Fetch once, filter per user | Polite to sites, cheap | Users due in the same window share a search |
| Search 45 min early | Email exactly on time | A job from the last 45 min waits a day |
| Reuse searches < 2 h old | ~half the crawls, instant "Search now" | Slightly older results |
| Strict experience match (±6 months) | High signal | Hides some stretch roles |
| Abroad only with stated relocation | Avoids false hope | Misses companies that relocate without saying |

**Q21. Security and privacy decisions?**
Hashed passwords (PBKDF2), log-in and reset rate limits, single-use 1-hour reset links, CSRF and strict content
security policy, private beta gate, no tracking cookies (visitor hash, no IPs in analytics), export and delete my
data, password required to change login email, company links must be public addresses (no internal/metadata
fetches), browser limited to admin-added sites.

**Q22. How would you scale to 100,000 users?**
Separate search workers and a queue; PostgreSQL; a transactional email provider (an SMTP account is capped, e.g.
~500/day for Gmail); per-site rate-limit budgets; cache search results per company and role; more frequent
crawls only for paid "instant alerts"; a bigger server or managed hosting; monitoring and alerting.

**Q23. How did you work with your "engineering team" (the AI assistant)?**
Like a PM with an engineer: clear problem statements, acceptance criteria ("at least 100 companies, each verified
to return relevant jobs"), reviewing the plan before code, asking for evidence ("prove it on real data"), approving
every production deploy, and holding the bar on tests. I learned to ask for measurement before solutions; my first
performance hypothesis was wrong, and data caught it.

### 6.4 Business & strategy

**Q24. How will it make money?** *(Pyramid)*
- **Answer:** Job seekers fund validation; employers fund scale; the referral network connects them.
- (1) **Pro pass** for speed and tools (₹299 / 30 days, ₹699 / 90 days, one-off UPI, since job search is episodic).
  (2) **Referral marketplace:** paid reviews by verified employees (₹199–₹999, 20–30% fee); that market already
  exists on creator platforms at ₹25–₹1,500. (3) **Employers:** sponsored jobs to matched active seekers and a
  success fee below agencies' 8.33–16.67% of salary.
- Illustration at 10,000 monthly users: ~₹8.7 lakh/month, most of it employer fees.

**Q25. How do you solve the marketplace cold start?**
Concierge first: run it by hand (WhatsApp + calls + UPI) for the 2–3 companies most in demand, using our "roles
visitors want" data; recruit referrers from our own users; "give referrals, get Pro free". Build software only after
~50 paid reviews prove demand and delivery.

**Q26. Go-to-market?**
WhatsApp, college and alumni groups with tagged links; daily LinkedIn posts generated from our fresh-job feed;
search pages per company and role once public; invite loop; free Pro for laid-off people (goodwill + word of mouth);
partnerships with bootcamps and placement cells.

**Q27. Competition and moat?** *(3Cs)*
- **Customer:** wants early, relevant jobs and a referral.
- **Competitors:** LinkedIn/Naukri (breadth, free alerts), Topmate (referral calls, unstructured).
- **Company (us):** official-source freshness, precise matching, relocation filter, referral path.
- **Moat over time:** the referrer network per company and the data on who gets referred and hired.

**Q28. What are the risks?**
Willingness to pay; free alternatives; careers sites' terms of use (prefer official feeds, back off on rate
limits); company referral policies (pay for review time, never the referral); DPDP Act (consent, grievance
contact); Emigration Act (no fees for overseas placement); a small free server.

**Q29. Would users pay? How would you know?**
Not proven yet; I'd say that plainly. Test: fake-door "Get Pro" button (target ≥ 5% click), then sell 30 passes by
hand, then measure paid conversion (target ≥ 2%) and repeat purchase.

### 6.5 Behavioural (STAR-L)

| Question | Story to use |
|---|---|
| Tell me about a time you used data to make a decision | 4.1 visitor metric, or 4.4 which companies to add |
| A time you were wrong / changed your mind | 4.3: my first performance hypothesis, rejected by a cheap test |
| Your biggest failure or mistake | 4.1: I shipped a "visitor" metric that counted scanners and gate-page bounces; I caught it, fixed the definition and made exclusions visible |
| A difficult problem you solved | 4.3 slow site, or 4.2 on-time emails |
| Prioritising with limited resources | ₹0 budget, 1 GB server: activation first; reuse searches; Gmail deferred (4.8) |
| Handling ambiguity | 4.8 Gmail request → three options with trade-offs |
| Saying no / pushing back | 4.8; and holding the feature announcement until the feature was live in production |
| Ownership | 4.5 audit, 4.6 verifying a "successful" deploy |
| Attention to detail | 4.5 Manila "NCR" bug; 221 links checked one by one |
| Working with users | Friends beta: feedback questions (new jobs found? confusing? would you keep using it?), feature emails, "What's new" cards |
| What did you learn? | Measure before fixing; define metrics against real product states; ship small, verify in production; a promise to users (time, accuracy) is a requirement |
| What would you do differently? | Set up page-speed and email-timeliness alerts on day one; start with a bigger server or a separate search worker; run the willingness-to-pay test earlier |

**Model answer: "Tell me about a time you were wrong."** *(STAR-L, ~90 seconds)*
- **S:** Users reported the site slowing to ~12 s when 3–4 people were online.
- **T:** Fix it on a free 1 GB server without new spend.
- **A:** My first hypothesis was that the search, running inside the website's process, was hogging Python. Before
  scaling that fix, I tested it on my laptop: pages stayed at ~5 ms either way, so I was wrong. I then measured the
  server: the host was taking 60–78% of the CPU, memory was full and the website had been swapped to disk; logs
  showed ~70 rate-limit responses each launching a 250 MB browser.
- **R:** I targeted memory and request volume instead: no browser on rate limits, 69% fewer Workday requests, one
  browser at a time, keep the website in RAM.
- **L:** A cheap test of my own hypothesis saved me from optimising the wrong thing.

**Model answer: "Why product management?"**
Building Apply Pie, the hardest and most valuable parts weren't writing code. They were deciding what problem
mattered, defining "correct" (a visitor, an on-time email, a relevant job), choosing what not to build, and proving
outcomes with data. That's the job I want.

---

## 7. Questions to ask the interviewer
- How do PMs here decide what "good" looks like for a metric before a launch?
- How are experiments run when traffic is small (new markets, B2B)?
- What's a recent decision the team reversed because of data?
- How do PMs and engineers split ownership of reliability and quality?

---

## 8. Last-minute cheat sheet
- **One line:** fresh jobs from 221 companies' own careers pages, matched to your experience, emailed on the hour,
  with a referral message.
- **Three stories:** 101 → 14 visitors (data quality); 3–17 min late → on the hour (promise as requirement);
  12 s pages → root cause was memory and rate limits, not code (hypothesis tested and rejected).
  Backup: "no lost jobs" vs "on the hour", conflicting requirements made explicit (§4.10).
- **Three numbers:** 744 screened → 103 added, 93 with matches; 69% fewer requests; 167 tests.
- **Be honest:** private beta, 6 accounts, 0 waitlist sign-ups so far; emails were hours late on 2–3 Dec; built with an AI coding assistant, decisions and validation are
  mine; willingness to pay not yet tested.
