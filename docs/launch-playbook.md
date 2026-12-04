# Going Public on LinkedIn: Protect the Idea, Survive the Traffic, Capture the Evidence

A checklist for sharing the Apply Pie beta on LinkedIn without being copied cheaply, without the product breaking
under new sign-ups, and while collecting the numbers incubators and pre-seed investors ask for. Companion to the
[fundraising guide](fundraising-guide.md) and the [roadmap](monetization-and-growth.md#10-roadmap-now--next--later).

> **Short version.** Share it. Obscurity is a bigger risk than copying. Before posting: **(1)** file the "Apply Pie"
> trademark and keep the internals private; **(2)** fix the two things that would break first (Gmail's daily
> sending limit, and late emails); **(3)** give every channel its own access code and tagged link, and track
> retention by sign-up week from day one. Then post a story with one concrete example and a specific ask.

*Prepared 4 December 2026. Fees and limits change; check the linked official pages before paying or filing.
Not legal advice.*

---

## 1. How worried to be about copying

- **The idea isn't secret.** "Job alerts from companies' careers pages" can be found with a search, and similar tools
  exist. Hiding it doesn't make it ownable.
- **What's hard to copy is the execution around it:**
  - 221 working sources, including the Workday and rate-limit handling it took weeks to get right;
  - matching that works for any role, with experience within ±6 months;
  - on-time delivery, the referral angle, and above all **your users and, later, your referrers**.
- **Who would actually copy?** The big job boards won't react to a beta. A small builder who copies starts months
  behind and without your users.
- **Investors want public traction.** A stealth beta with 6 users is a weaker story than a public one with 500,
  with week-4 retention measured.

The moat to build is the one in the plan: **users who come back, then a referral network per company**, which no
copycat can download.

---

## 2. Protect what can be protected (this week)

| Action | Why | How | Cost |
|---|---|---|---|
| **File the "Apply Pie" trademark before posting** | Your filing date becomes your priority date; stops someone registering the name after seeing the post | Online on [IP India](https://ipindia.gov.in/Trademarks/form_and_fees_tm) (form TM-A), or through a CA or trademark agent. Classes **35** (employment and recruitment information) and **42** (software as a service). File as an individual now; it can be assigned to the company after incorporation | About **₹4,500 per class** for individuals and startups via e-filing, so ~₹9,000 for two ([fee guide](https://clevercoins.org/trademark-government-fees-india-individual-msme-vs-company-2026/)). One source reports a fee increase, so confirm on the official table |
| **Keep the code and company list private** | The 221-company list, adapters and rate-limit handling are the real work | The GitHub repo is already private; keep it so. Don't publish `config/companies.yaml` or write-ups of how each job system is read | Free |
| **Share outcomes, not internals** | Outcomes sell the product; internals teach a competitor | ✅ "This PM role at Razorpay was posted 3 hours ago and was in my inbox at 7 PM." ✗ "Here's how I read Workday's India filter." | Free |
| **Claim the names everywhere** | Someone else taking them is a real nuisance | Apply Pie LinkedIn page, Instagram, X; the domain applypie.in is already yours | Free |
| **Keep a dated record** | Evidence of who built what, and when | Git history (already there), the trademark filing, your first public post | Free |

**Not worth doing:** patents. Software and business methods are generally not patentable in India, and a patent
would cost lakhs and years. NDAs for every conversation aren't worth it either: investors won't sign them, and
the idea isn't the secret.

---

## 3. Make sure it doesn't break when people arrive

The bigger risk of a successful post is a bad first week: emails that don't arrive, arrive late, or land in spam.

| Risk | What happens | Fix before posting | Who |
|---|---|---|---|
| **Gmail's sending limit** | Production sends through a Gmail account, capped at roughly **500 emails a day**. 300 sign-ups from one post means a confirmation email each, then a daily shortlist each, so the limit is hit within days, and Gmail may flag the account | Move to a sending service with your own domain: **Brevo** (already supported by the app), Resend or Amazon SES, with SPF and DKIM records on applypie.in so mail doesn't land in spam | You create the account and the DNS records; then the code switch and a test |
| **Late emails** | On days Workday rate-limits the server, a search can run past the email hour (1–4 hours late on 2–3 Dec). A late email on day 2 loses new users | Ship the **delivery cut-off**: send at the hour with whatever has been found, and check unfinished companies in the next search (jobs stay eligible for 30 days, so delayed, not lost) | Build |
| **Sign-up bursts** | Each new user's first search can take minutes on the 1 GB server; many at once queue up | Acceptable: the "first batch is baking" screen covers it. The free Ampere server (2 cores / 12 GB) helps when Oracle has capacity; a retry is running | Build (server move) |
| **Too many at once** | A viral post could bring more users than the server handles | Keep the **private beta** and give each channel its own access code (next section). You decide how many people get in | Build (a small change) |
| **Terms** | Public users means real legal exposure | The Terms, 18+ consent and email confirmation are live; set `GRIEVANCE_EMAIL`, and have a lawyer review the Terms before a big push | You |

---

## 4. Capture the evidence from day one

Incubators and pre-seed investors ask the same few questions. Set up the answers before the first sign-up.

| Evidence | How to capture it | Status |
|---|---|---|
| **Where users came from** | Post `applypie.in/?ref=linkedin`; the admin dashboard reports sources | ✅ Works today |
| **Which post, which group** | One **access code per channel** (`LINKEDIN`, `ALUMNI`, `COLLEGE-X`). The `ACCESS_CODE` setting already accepts a list; recording which code each person used makes every channel measurable | Small change to build |
| **Week-4 retention by sign-up cohort** | Of the people who signed up in a given week, how many still open jobs in week 4? **The first number incubators ask for** | To build: the dashboard shows 7-day retention, not week-4 cohorts |
| **Activation** | New users who open a job within 48 hours | ✅ On the dashboard |
| **Willingness to pay** | Pro and referral waitlists (live since 4 Dec); later, passes sold by hand | ✅ Waitlists live |
| **Testimonials** | Ask the first 20 users for one sentence each ("got an interview at X from a job Apply Pie sent the same day"), with permission to quote | You |
| **A weekly snapshot** | Every Monday, one row: sign-ups, active users, week-4 retention, waitlist, jobs opened, jobs marked applied. Twelve weeks of these is the traction slide | You (numbers from the admin page) |

---

## 5. The post

**Structure that works:**
1. **The story, one line:** "I was checking 20 careers pages every day, so I built something that does it for me."
2. **One concrete example:** "Yesterday Razorpay posted a Product Analyst role at 11 AM. It was in my inbox at 7 PM,
   days before it showed up on job boards." Use a real example from your own shortlist.
3. **What it does, in three lines:**
   - new jobs from 221 companies' own careers sites;
   - matched to your role and experience;
   - at the hour you choose, each with a referral message ready to send.
4. **A 30-second screen recording:** the email, the Jobs tab, copying a referral message.
5. **A specific ask:** "Looking for 100 beta testers in product, data and analyst roles. Sign up at
   applypie.in/?ref=linkedin with code LINKEDIN, and tell me what's missing."

**Leave out:** architecture diagrams, the company list, how each job system is read, revenue plans, and "we'll
disrupt Naukri".

**After posting:**
- Reply to every comment within the day; each reply is another chance for the post to be seen.
- Welcome the first 50 users personally (a two-line email) and ask one question: "What made you sign up?"
- Post a follow-up after two weeks with something learned ("the most-wanted company for referrals is…"), not a
  sales pitch.

---

## 6. Order of work

| When | What | Who |
|---|---|---|
| Days 1–2 | File the trademark; claim the social handles; set `GRIEVANCE_EMAIL` | You |
| Days 1–3 | Create a Brevo (or Resend / SES) account, add SPF and DKIM DNS records in GoDaddy; send the key | You |
| Days 1–3 | Delivery cut-off; per-channel access codes; week-4 cohort retention on the dashboard; switch email to the new service and test | Build |
| Day 4 | Record the 30-second demo; pick the concrete example; write the post | You |
| Day 5 | Post. Watch the admin dashboard (sources, sign-ups, email problems) that evening | You |
| Weeks 2–12 | Weekly snapshot row; testimonials; follow-up posts; fix what users report | Both |

After about 12 weeks of this, the deck's traction slide has real numbers, and the
[fundraising guide](fundraising-guide.md) takes over from step 3 (incorporation, DPIIT, incubators).

---

## Sources
- [IP India: trademark forms and official fees](https://ipindia.gov.in/Trademarks/form_and_fees_tm)
- [Trademark government fees, individual/MSME ₹4,500 vs company ₹9,000 (Clevercoins)](https://clevercoins.org/trademark-government-fees-india-individual-msme-vs-company-2026/)
- [Trademark registration government fees (IndiaFilings)](https://www.indiafilings.com/trademark-registration/trademark-registration-govt-fees)
- [Report of a trademark fee increase (Intepat)](https://www.intepat.com/blog/indian-trademark-fees-hiked-150)
