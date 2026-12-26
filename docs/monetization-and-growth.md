# Apply Pie: Revenue, Growth and Fundraising Plan

> **The short version.** Job seekers in India pay for things that clearly speed up getting hired: being early,
> getting a referral, and standing out. Employers pay far more, but only once we can deliver candidates they
> want. So: **(1)** prove that people come back every week; **(2)** charge job seekers for speed (*Pro*) and for
> access to referrers (a *referral marketplace*); **(3)** use the candidate network that builds to sell to
> employers. The referral marketplace is the fundable idea. It turns a job-alert tool into a two-sided
> network that gets stronger with every user.

Companion to [product-overview.md](product-overview.md). Prices and targets here are **hypotheses to test**, not
decisions. Market prices come from public sources listed at the end.

---

## 1. Where we stand

| | Today (Dec 2026) |
|---|---|
| **Product** | Daily email + website with *new* jobs matching the user's roles and experience, from the official careers pages of 221 companies (India + abroad with relocation). Each job has a ready-to-send referral message; an Applied tracker; a cookie-free admin dashboard. Launch-ready basics are in (Terms, 18+ consent, grievance contact, confirmed emails), and "Get Pro" / "Request referral" / practice-interview waitlists measure intent before we build. |
| **Edge** | Jobs come from the company's own site, often within hours of posting, before they spread to job boards. Any role, not only tech. "Abroad only if relocation is offered", which no mainstream board filters for. |
| **Stage** | Private beta, 6 accounts (4 Dec 2026); waitlists went live on 4 Dec with 0 sign-ups so far. **Retention and willingness to pay are unproven.** |
| **Cost** | About ₹0/month (Oracle Always Free server, SMTP email). |
| **Measured already** | Sign-up funnel, activation, job opened / referral copied / marked applied per user (the North Star), roles visitors ask for. |

What we must prove before anything else: **do people still use it in week 4, and do they act on the jobs?**
No revenue model works without that.

---

## 2. Who pays in hiring, and for what

| Payer | What they pay for today | Typical price (India) | What it means for us |
|---|---|---|---|
| Job seekers | LinkedIn Premium Career (seeing who viewed you, InMail, applicant insights) | Listed at US$39.99/mo; India checkout prices reported at about ₹1,850–₹2,800/mo | Ceiling for a seeker subscription. We must be far cheaper and more concrete. |
| Job seekers | Naukri paid services, e.g. Resume Display (profile boosted to recruiters for 3–6 months) | About ₹1,395 (third-party figure, unconfirmed) | People pay to "be seen", even without guarantees. |
| Job seekers | 1:1 "referral" sessions with employees on Topmate | ₹25 to ₹1,500 per session (₹199 for 10 min, ₹800 for 45 min are typical listings) | **A referral-help market already exists, scattered across creators' pages with no quality control.** We can organise it around live jobs. |
| Employers | Recruitment agencies, on a successful hire | 8.33% (one month's salary) to ~16.67% of annual CTC, plus 18% GST; 25–33% for executive search | The biggest pool of money. One hire at ₹12 lakh CTC is ₹1 lakh+ in fees. |
| Employers | Job boards' CV databases and job posts (Naukri Resdex, LinkedIn Recruiter) | Annual contracts | Where Naukri earns most of its revenue. |

**Takeaways**
1. Job seekers pay for **outcomes, speed and access**, in short bursts while they are searching, rarely for "more jobs".
2. Job searches come in **episodes** (a layoff, a notice period, the end of an appraisal cycle). **Short passes**
   (30 or 90 days, paid by UPI) fit better than auto-renewing subscriptions.
3. Employers pay roughly 10–100× more per hire than a seeker pays per month. Seekers fund validation; employers fund scale.

---

## 3. Features people will pay for

Ranked by how likely people are to pay, given how much work each one is. "Builds on" shows what already exists in the code.

| # | Feature | Who pays | Price idea | Why they'd pay | Effort | Builds on |
|---|---|---|---|---|---|---|
| 1 | **Instant alerts**: WhatsApp/push within ~1 hour of a matching job being posted | Seeker (Pro) | Part of Pro | Being among the first applicants is the whole promise; hours matter | Medium | Freshness ranking (P1), scheduler, delivery |
| 2 | **Referral marketplace**: request a referral review from a verified employee for a specific live job | Seeker per request; referrer earns | ₹199–₹999 per request, 20–30% fee | A referral is the strongest single lever in Indian hiring; today it means cold LinkedIn messages | Large | Referral messages, live job feed, Applied tracker |
| 3 | **AI tailoring per job**: resume bullet points + referral note rewritten for that posting | Seeker (Pro) | Part of Pro, or credits | Saves 20–30 minutes per application; better replies | Medium | Job descriptions already fetched; referral templates |
| 4 | **Employer side**: sponsored jobs to matched active seekers; access to an opt-in candidate pool; success fee | Employer | Per job/week, subscription, or 4–8.33% of CTC | Fresh, intent-verified candidates for less than an agency | Large | Matching engine, user roles and experience, intent data (opened/applied) |
| 5 | **Institutions**: colleges, bootcamps, and companies running layoffs (outplacement) buy seats | Institution | ₹X per seat per month, billed in bulk | Placement numbers are their KPI; outplacement has an HR budget | Small–medium | Whole product as-is + an admin view per cohort |
| 6 | **Abroad track**: more countries, country filters, visa-sponsoring roles, relocation checklists, partner offers | Seeker (Pro) + affiliate partners | Part of Pro; affiliate fees from forex, international health insurance, relocation services | High-value moves; nobody filters for relocation offered | Medium | Relocation detection (already unique) |
| 7 | **Insights and coaching**: weekly report (applications, reply rate), mock interviews, profile reviews | Seeker | Per session, 20–30% fee | Clear value; mentors already sell this | Medium | Applied tracker, events |

**Not doing:** display ads (they cheapen a trust product), and selling user data (breaks trust and the DPDP Act).

### 3.1 Apply Pie Pro (job seekers)

| | Free | **Pro** |
|---|---|---|
| Daily email of fresh matching jobs | ✓ | ✓ |
| Roles | Up to 3 | Up to 8 |
| Alert speed | Once a day at your hour | **Within ~1 hour of posting** (WhatsApp/push) for P1 jobs |
| Add your own companies | 1 | Unlimited |
| AI-tailored resume points + referral note per job | 3 per month | Unlimited (fair use) |
| Abroad: country filters, visa-only filter | – | ✓ |
| Referral requests | Pay per request | Discounted requests |
| Weekly progress report | – | ✓ |

**Pricing to test:** ₹299 for 30 days, ₹699 for 90 days, paid once by UPI (Razorpay/Cashfree), no auto-renewal.
Students and freshers on a cheaper tier. Anyone laid off gets a free 30-day pass, which earns goodwill and word of mouth.

**Cost note:** instant alerts mean crawling more often. Do it only for the companies and roles that Pro users
follow, and keep the free tier daily.

### 3.2 Referral marketplace (the big bet)

Referrals already work for this product: every job comes with a referral message. Today the user still has to
find someone at the company and hope they reply. The marketplace closes that gap.

```mermaid
flowchart LR
    S[Seeker sees a fresh job<br/>in the daily email] --> L[Verified employees<br/>at that company]
    L --> P[Pays for a referral review<br/>money held until done]
    P --> R{Referrer reviews profile<br/>10-min call or written}
    R -- fits --> F[Refers through the<br/>company's own portal]
    R -- doesn't fit --> B[Honest feedback<br/>and better-fit roles]
    F --> T[Status in Applied tab]
    B --> T
    R -- no reply in 72 h --> X[Automatic refund]
```

**Referrers (supply)**
- Verified by a one-time code sent to their **work email** at the company's domain. Visible only to signed-in seekers.
- They set their price (within a range), how many requests they take per week, and which roles they'll review.
- Their own company's referral bonus stays theirs; our payout is for their *time and review*.
- Sources: our own users (who are employed somewhere), communities of professionals, and a "give referrals,
  get Pro free" loop.

**Seekers (demand)**
- See referrers only on jobs that match them and are fresh, so requests are relevant and referrers aren't spammed.
- Pay ₹199–₹999 per review (in line with existing Topmate pricing). Platform fee 20–30%. Refund if no reply in 72 hours.

**Rules that protect the business (non-negotiable)**
- **Seekers pay for the review and feedback, never for the referral itself.** Referrers are free to decline;
  nothing is guaranteed. Many companies' referral policies forbid referring for money, so referrers must follow
  their employer's policy, and our terms say so.
- Ratings, response-time badges, and limits per referrer; fraud checks (fake employees, reselling referrals).
- In-app chat or scheduled calls with contact details hidden until both agree; reporting and blocking.
- Get legal review of the terms and payouts before launch (see §8).

**Why investors care:** it's a two-sided network. Each referrer makes the product better for every seeker
targeting that company, and each seeker brings demand that attracts referrers. Over time we learn which
profiles get referred and hired at which companies. That data is the foundation of the employer business.

**Cold start:** don't build it first. Run it **by hand** (WhatsApp group + Google Meet + UPI) for 2–3 companies
that our "roles visitors want" data shows are most in demand. Build the product only once 50+ paid reviews
show people pay and referrers deliver.

### 3.3 Employer side (where the big revenue is)

Once there are a few thousand weekly active seekers:
1. **Sponsored fresh jobs**: an employer's job is shown, labelled "Sponsored", to seekers whose roles and
   experience match. Price per job per week, or per click. Easiest first sale, especially to startups without recruiters.
2. **Active candidate pool**: seekers can opt in to "open to offers" profiles. Employers see intent signals
   no CV database has ("applied to 4 similar roles this week"). Sold as a subscription or per contact unlocked.
3. **Success fee**: when a hire comes through Apply Pie (a referral or the pool), charge 4–8.33% of CTC, half
   of an agency's rate.

Needs: profiles and resume upload, employer accounts, explicit consent for sharing profiles (DPDP), GST invoicing.

### 3.4 Institutions (fastest cash)
- **Colleges and bootcamps**: a per-seat plan for final-year students and alumni, with a cohort dashboard
  (who applied where, who got interviews). They pay because placement numbers are their marketing.
- **Outplacement**: companies running layoffs pay to give affected employees 90 days of Pro plus referral
  credits. It's a real HR budget line and good press.

### 3.5 Abroad track
Relocation detection is already a unique feature. Extend it: more countries, filters by country and visa
sponsorship, and relocation checklists. Partner offers (forex, international health insurance, relocation
services) can pay affiliate fees. **Legal note:** under the Emigration Act, 1983, recruiting for jobs abroad
needs a licence. Keep this an *information* service: never charge seekers for overseas *placement*, and get a
lawyer to confirm.

---

## 4. Revenue model (illustrative)

Assumptions, not forecasts: **10,000 monthly active seekers** about 12–18 months after a public launch.

| Stream | Assumption | Monthly revenue |
|---|---|---|
| Pro passes | 3% of actives buy a ₹299 pass each month | ₹89,700 |
| Referral marketplace | 500 paid reviews × ₹499 × 25% platform fee | ₹62,375 |
| Institutions | 5 colleges/bootcamps × 200 seats × ₹49 | ₹49,000 |
| Employer success fees | 10 hires × ₹8 lakh CTC × 8.33% | ₹6,66,400 |
| **Total** | | **≈ ₹8.7 lakh / month** |

**What this shows:** seeker revenue validates the product and pays the bills; **employer revenue is what makes it a
venture-scale business**. The referral marketplace connects the two.

**Costs at that scale (rough):** a paid server instead of Always Free, a transactional email provider (if the
current SMTP account is a Gmail account, it is capped at roughly 500 recipients a day, so this is needed well
before 10,000 users), WhatsApp Business messages (charged per conversation), AI calls for tailoring (credits keep
them bounded), payment fees (~2%), and moderation time for the marketplace.

---

## 5. Growth strategy

### 5.1 Positioning
**"Fresh jobs from companies' own careers pages, before the crowd, with a path to a referral."**
Simple to say and easy to show ("posted 3 hours ago on Razorpay's own site").

### 5.2 Channels

| Channel | How | Cost | Tracked by |
|---|---|---|---|
| WhatsApp, college and alumni groups | Tagged invite links (`?ref=college-x`); a ready-to-forward message | Free | `ref` in Acquisition |
| LinkedIn content | Daily "fresh PM/analyst jobs posted today at…" posts generated from our feed; founder's story | Free | `?ref=linkedin` |
| Search (after going public) | Auto-generated pages from live data: "Product Manager jobs at Razorpay posted this week" (official links, no copied descriptions) | Free, slow | Organic sources |
| Invite loop | Invite 3 friends → a month of Pro | Discount | Sign-ups by referrer |
| Referrer loop | Referrers invite colleagues; companies with several referrers get a badge | Free | Referrers per company |
| Layoff moments | Free Pro for anyone laid off, shared through communities and layoff trackers | Discount | Sign-ups with tag |
| Partnerships | Bootcamps, college placement cells, career creators | Revenue share | Cohort sign-ups |

### 5.3 Growth loops

```mermaid
flowchart LR
    A[Seeker gets a fresh job early] --> B[Applies / asks for a referral]
    B --> C[Gets interview or hired]
    C --> D[Tells friends<br/>invite link]
    D --> A
    C --> E[Becomes a referrer<br/>at new company]
    E --> F[More referrers per company]
    F --> B
    B --> G[Intent data: who applies where]
    G --> H[Employers pay to reach<br/>active candidates]
    H --> A
```

### 5.4 Metrics that matter (all already on the admin dashboard, except paid ones)

| Stage | Metric | Target to hit before the next stage |
|---|---|---|
| Value | North Star: weekly job actions per active user | ≥ 3 |
| Retention | Week-4 retention of new users | ≥ 25% |
| Activation | New users who open a job within 48 h | ≥ 60% |
| Willingness to pay | Fake-door "Get Pro" clicks; then paid conversion | ≥ 5% clicks; ≥ 2% paid |
| Marketplace | Referral reviews completed within 72 h; repeat referrers | ≥ 80%; ≥ 50% |
| Employer | Sponsored-job click rate; hires attributed | ≥ 5%; first 5 hires |

---

## 6. Phased plan

```mermaid
flowchart LR
    P0["Phase 0 · now–3 months<br/>Prove value<br/>(free beta, fake doors,<br/>manual referral pilot)"] --> P1["Phase 1 · 3–9 months<br/>Pro passes + instant alerts<br/>referral marketplace v1"]
    P1 --> P2["Phase 2 · 9–18 months<br/>Employer side:<br/>sponsored jobs, pool,<br/>success fees"]
    P2 --> P3["Phase 3<br/>Scale the network:<br/>more cities, countries,<br/>institutions"]
```

| Phase | Build | Prove | Funding moment |
|---|---|---|---|
| **0. Prove value** | Public launch readiness (terms, consent, email verification); "Get Pro" and "Request a referral" fake-door buttons with a waitlist; WhatsApp alerts for 20 pilot users | Week-4 retention ≥ 25%; 1,000+ sign-ups; 30+ paid passes sold by hand; 50 manual referral reviews | Friends & family / angels on traction |
| **1. Seeker revenue** | Payments (UPI), Pro, instant alerts, AI tailoring, referral marketplace v1 (verified referrers, escrow, chat, ratings) | Paid conversion ≥ 2%; marketplace completion ≥ 80%; growing referrers per company | **Pre-seed**: story = fresh-job engine + referral network, with retention and revenue |
| **2. Employer revenue** | Employer accounts, sponsored jobs, opt-in candidate pool, attribution of hires | First employer contracts and success fees | **Seed**: revenue from both sides |
| **3. Scale** | More cities, countries and roles; institutions; mobile app | Hires per month, net revenue retention | Series A |

---

## 7. Making the product ready to scale

| Area | Today | Needed |
|---|---|---|
| Email | SMTP account | Transactional email provider with a sending domain (SPF/DKIM); WhatsApp Business API for alerts |
| Searching | One search per delivery hour (reused within 2 hours) on a 1 GB free server. Reading every matching Workday job made searches thorough but slower; on days Workday rate-limits the server, emails can be hours late. Moving to a free 2-core / 12 GB Ampere server once Oracle has capacity | Separate search workers; more frequent crawls only for Pro-followed companies; larger server; per-site rate limits |
| Data | SQLite, one process | PostgreSQL once there are several app processes or workers |
| Payments | None | Razorpay or Cashfree (UPI), invoices with GST, refunds, payouts to referrers |
| Trust & safety | Basic security, private beta, Terms + 18+ consent, confirmed emails | Work-email verification for referrers, chat moderation, reporting, audit log |
| Sources | Official feeds + 4 browser-read sites | Prefer official job-board feeds; drop or license sites whose terms forbid automated access |

---

## 8. Risks and how we handle them

| Risk | Why it matters | Mitigation |
|---|---|---|
| People don't pay | Job seekers in India are price-sensitive | Short passes, UPI, outcome-linked features; test with fake doors before building |
| Free alternatives | LinkedIn and Naukri alerts are free | Win on freshness (official pages, hours not days), any role, relocation filter, referral path |
| Referral policies | Companies may forbid paid referrals; referrers risk their job | Pay for *review time*, never the referral; referrers follow their employer's policy; clear terms |
| Marketplace cold start | No referrers → no value | Concierge pilot by hand, start with the 2–3 most-wanted companies, "give referrals, get Pro" |
| Data protection (DPDP Act) | Profiles, chats and payments are personal data | Consent at sign-up, minimal data, grievance contact, breach plan, deletion; legal review |
| Overseas jobs (Emigration Act) | Charging for overseas placement needs a licence | Information service only; no placement fees from seekers; legal review |
| Careers sites' terms | Automated access may be restricted | Official feeds first; polite crawling; identify as Apply Pie; drop sites that object |
| Fraud | Fake referrers, resold referrals | Work-email verification, escrow, ratings, limits, manual review of new referrers |

---

## 9. Next 90 days

1. ✅ **Make it launchable** (built 4 Dec 2026): Terms of Service, consent and 18+ confirmation at sign-up, a grievance
   contact, email verification. Still to do: a lawyer's review of the Terms.
2. ✅ **Measure intent** (built 4 Dec 2026): "Get Pro" and "Request referral" buttons on the Jobs page join a waitlist;
   the admin dashboard shows the counts and the most-requested companies.
3. **Sell by hand:** offer a ₹299 30-day pass by UPI link to active beta users; deliver instant alerts manually
   or by a simple WhatsApp script for 20 people.
4. **Referral pilot by hand:** recruit 20 referrers from friends' companies; run 50 paid reviews over WhatsApp +
   Google Meet; record completion, satisfaction and outcomes.
5. **Two institution conversations:** one college placement cell, one bootcamp.
6. **Launch publicly** (turn off private mode) when week-4 retention holds at ≥ 25% for two cohorts.
7. **Prepare the pre-seed story:** the problem (being late and having no referral), the engine (fresh official
   jobs for any role), the network (referrers), the evidence (retention, paid passes, review outcomes), the path
   to employer revenue.

---

## 10. Roadmap: Now / Next / Later

*Updated 4 December 2026. Owners: **Founder** (decisions, outreach, legal, anything sent to users) and **Build**
(engineering). Status labels: **Done**, **On Track**, **At Risk**, **Blocked**, **Not Started**.*

### Status overview
**10 items shipped** from 2 to 4 December; **2 in progress**, 1 of them blocked by Oracle's capacity; **1 at risk**
(on-time emails); everything else not started. One person's capacity is the main constraint, so Now holds only
what protects retention (our gating metric) and what makes launch possible.

### Now (December 2026): reliable daily email, launch basics
| Item | What and why | Status | Owner | Depends on |
|---|---|---|---|---|
| **On-time emails (delivery cut-off)** | At the email hour, send what the search has found; unfinished companies are checked in the next search (jobs stay eligible for 30 days, so nothing is lost, only delayed). Emails were 1–4 hours late on 2–3 Dec. | **Done** (5 Dec 2026): search 2 h ahead, cut-off 5 min before the hour, Workday read once per company | Build | — |
| **Bigger free server** | Oracle Ampere A1, 2 cores / 12 GB (this account's limit) instead of 1 GB: room for parallel browser tabs, faster searches, no swap. | **Blocked**: Oracle "out of capacity"; automatic retry running since 4 Dec | Build; Founder switches DNS | Oracle capacity (option: Pay As You Go upgrade, still ₹0 within free limits) |
| **Fewer Workday requests** | Stop reading a company's results after 3 pages in a row with no matching title (Workday ranks matches first). Must be verified against full reads before shipping, given the no-lost-jobs rule. | **Not Started**: awaiting go-ahead | Build | Verification against full reads |
| **Send the 3 feature emails** | Every matching Workday job; role picker; Pro / referral waitlists. Written, previewable on `/admin`. | **Not Started** | Founder | None |
| **Legal follow-ups** | Lawyer review of the Terms; choose the public grievance address (`GRIEVANCE_EMAIL`). | **Not Started** | Founder | A lawyer |
| **Read the waitlists** | Pro and referral waitlists live since 4 Dec (0 of 6 accounts so far); the admin card shows which companies people want referrals at. | **On Track**: measuring | Founder | More users (public launch) |

### Next (January to March 2027): prove people come back and pay
| Item | What and why | Status | Owner | Depends on |
|---|---|---|---|---|
| **Share role searches across hours** | Search each role once and reuse it for other users within a window (3 hours suggested). Saves Workday requests as users grow. | **Not Started**: window to be chosen | Build | Founder picks the window |
| **Public launch** | Turn off private mode when week-4 retention is ≥ 25% for two cohorts. | **Not Started** | Founder | On-time emails; lawyer-reviewed Terms |
| **Sell by hand** | ₹299 30-day pass by UPI link; WhatsApp alerts for 20 people by script. | **Not Started** | Founder | Waitlist signal; public launch |
| **Referral pilot by hand** | 20 referrers, 50 paid reviews over WhatsApp + Google Meet; start with the companies the waitlist asks for most. | **Not Started** | Founder | Waitlist companies |
| **Institution conversations** | One college placement cell, one bootcamp. | **Not Started** | Founder | None |

### Later (from April 2027): build what was proven by hand
| Item | What and why | Depends on |
|---|---|---|
| **Apply Pie Pro** | Payments (UPI), instant alerts, AI-tailored resume points and referral notes, abroad filters, weekly report. | 30+ passes sold by hand |
| **Referral marketplace v1** | Verified referrers, payment held until the review is done, chat, ratings, refunds. | 50 manual reviews with ≥ 80% completion; legal review |
| **Employer side** | Sponsored jobs, opt-in candidate pool, success fees. | Thousands of weekly active seekers |
| **Institutions plan** | Seats with a cohort dashboard. | Institution conversations |
| **Abroad track** | Country and visa filters, partner offers. | Legal check (Emigration Act) |
| **Scale the platform** | Separate search workers, PostgreSQL, a transactional email provider. | Growth beyond one server |

### Risks and dependencies
- **Workday's per-server rate limit** is the biggest risk to the daily promise. A bigger server doesn't lift it.
  Mitigations: saved job details (done), the cut-off, fewer requests, shared role searches. We won't spread
  requests across other IP addresses to get around the limit.
- **Oracle capacity** blocks the server move. The retry can take days; upgrading to Pay As You Go usually helps
  and stays free within the limits, with a $1 budget alert.
- **Six accounts is too small a sample.** Waitlist and retention numbers mean little until the public launch,
  which itself waits on on-time emails and a reviewed Terms.
- **Legal:** the Terms are an unreviewed draft. Paid referrals touch employers' referral policies and the
  DPDP Act; overseas jobs touch the Emigration Act.

### Changes in this update (4 Dec 2026)
- **Done:**
  - Launch readiness: Terms, 18+ consent, grievance section, email confirmation.
  - Pro and referral waitlists, with an admin card.
  - Every matching Workday job is now read (no 200-result cap), with saved job details and a browser rescue
    for rate-limited companies.
  - Oracle reads every page.
  - What's new sliding cards on each tab, and announcement emails written for every customer-facing feature.
  - Role picker with 360+ suggestions; role chips that toggle off; name required at sign-up.
  - Pop-ups for calls to action.
  - Admin shows each user's email time and search status.
  - Browser-only sites run alongside the rest of the search.
  - Thoughtworks moved to its new job board; Cursor paused (no open roles).
- **Added:** delivery cut-off, server move, fewer Workday requests, shared role searches, legal follow-ups.
- **Reprioritized:** reliable emails moved **ahead of selling by hand**. Late emails on 2–3 Dec showed the daily
  promise can break, and retention is the gate for everything after it.

---

## Sources

- LinkedIn Premium pricing in India: [subskart.in](https://subskart.in/blog/linkedin-premium-price-india-2026),
  [trysidedoor.com](https://www.trysidedoor.com/blog/linkedin-premium-cost-india),
  [socialrails.com](https://socialrails.com/blog/linkedin-premium-pricing) (third-party; the exact price shows at checkout).
- Naukri paid services: [Naukri FastForward FAQ](https://resume.naukri.com/frequently-asked-questions-faq/what-is-naukri-fastforward-2/),
  [Resume Display FAQ](https://resume.naukri.com/frequently-asked-questions-faq/category/resume-spotlight),
  [subger.com](https://subger.com/en/service/naukri) (price is third-party, unconfirmed).
- Referral sessions on Topmate (individual creators' prices, ₹25–₹1,500): [topmate.io/s/referrals](https://topmate.io/s/referrals),
  [topmate.io/s/referral](https://topmate.io/s/referral), example listings
  [1](https://topmate.io/aarushi_chopra/1593486), [2](https://topmate.io/corporatewithaditya/2227349),
  [3](https://topmate.io/raghav_aggarwal23/2243571).
- Recruitment agency fees in India: [goodspace.ai](https://goodspace.ai/blogs/709434/recruitment-agency-fees-in-india-what-employers-actually-pay-in-2026),
  [hyring.com](https://hyring.com/blog/recruitment-agency-fees-india/),
  [cutshort.io](https://cutshort.io/blog/hiring/naukri-resdex-linkedin-and-recruitment-agency-pricing-and-trends-in-india)
  (mostly vendors' own figures).
