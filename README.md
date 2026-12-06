<div align="center">

<img src="docs/assets/readme/hero.png" alt="The unqueued. home page: the headline “Don't wait for the opening.” beside a dotted globe turned to face India" width="100%">

<h3>Find Indian startups worth working at, meet the people building them,<br>and write each founder a short email where every sentence is true.</h3>

<a href="https://unqueued.onrender.com"><b>Try it live → unqueued.onrender.com</b></a>

[![CI](https://github.com/vighriday/unqueued/actions/workflows/ci.yml/badge.svg)](https://github.com/vighriday/unqueued/actions/workflows/ci.yml) ![Tests](https://img.shields.io/badge/tests-456%20passing-194B3B) ![API keys](https://img.shields.io/badge/API%20keys-none%20needed-194B3B) ![Emails sent to founders](https://img.shields.io/badge/emails%20sent%20to%20founders-0-194B3B) [![License: MIT](https://img.shields.io/badge/license-MIT-194B3B)](LICENSE)

[**Try it live**](https://unqueued.onrender.com) · [**See it**](#see-it-in-30-seconds) · [**Run it**](#run-it-on-your-computer) · [**How it works**](#how-it-works) · [**The startup data**](#where-the-startup-data-comes-from) · [**Founder emails**](#how-founder-emails-are-found-and-checked) · [**Costs**](#what-it-costs) · [**Limits**](#limits-and-trade-offs)

</div>

---

## What this is

Most job hunting means waiting for a posting. **unqueued.** helps an early-career engineer go first: it reads your CV, picks out what is true about your work, ranks real founders at Indian startups by how well you fit, and drafts a short personal email to each one. You check every claim, then send it yourself.

It is built around one rule: **nothing is made up.** Every fact about a startup links to the public page it came from, every sentence in an email shows where it came from, and anything the app doesn't know is shown as *unknown*, not guessed. Founder email addresses follow the same rule: a free engine looks for them in public sources, infers the rest from each company's own address format, asks the company's mail server whether each one exists without sending anything, and labels every address with how sure it is and why.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/at-a-glance-dark.svg">
  <img src="docs/assets/readme/at-a-glance-light.svg" alt="At a glance: 25 of 54 founders found, 18 mailboxes confirmed by the company's own mail server, 0 emails sent, ₹0 in paid APIs" width="100%">
</picture>

> [!IMPORTANT]
> The app never emails a founder. A finished email is saved as a test file addressed to `capture-sink@example.invalid`, an address that can never receive mail. To try a real send, you open the email in **your own** mail app, addressed to **yourself**.

## See it in 30 seconds

<div align="center">
<img src="docs/assets/readme/walkthrough.gif" alt="Walkthrough: reading a CV, the ranked founder list, the match explanation, the email studio, review and approval, the outreach tracker, and the data page" width="92%">
</div>

## How it works

```mermaid
flowchart LR
    CV["Your CV<br/><i>read inside your browser</i>"] --> F["Facts you confirm<br/><i>skills, past companies,<br/>college, projects, interests</i>"]
    DB[("30 startups · 54 founders<br/><i>every fact linked to<br/>a public source</i>")] --> R
    F --> R["Ranked founders<br/><i>with the reason for each</i>"]
    R --> E["A short email<br/><i>every sentence sourced</i>"]
    E --> A["You edit and approve"]
    A --> T["Test copy to you<br/><i>never to a founder</i>"]
    T --> K["Track what happens next"]
```

| Step | What you do | What the app does |
|:--|:--|:--|
| **1. Add your background** | Drop in a PDF CV or paste some text, and answer four quick questions (role, sector, city, stage). | Reads the file **inside your browser** and suggests your skills (any skill your CV lists, not a fixed list), past companies, college, interests and projects, each with the line it came from. Nothing counts until you confirm it. |
| **2. Find the right people** | Browse the list, filter by city or theme. | Ranks 54 founders at 30 startups for *you*, shows each person's role and company, and explains why they're a match. |
| **3. Look someone up** | Open a founder's page. | Shows their background, what the company does, its current hiring news, and what you have in common, all with dated links. |
| **4. Write and review** | Pick an angle, edit the draft, approve it. | Writes a 70 to 130 word email from facts only. If you add a new claim, it asks you to confirm it before approval. |
| **5. Send a test and track** | Open the email in your mail app, addressed to yourself, and mark what happens. | Keeps a timeline per founder: test sent, sent by you, replied, meeting booked, closed. |

<details>
<summary><b>See every screen</b></summary>
<br>

| | |
|:--:|:--:|
| <img src="docs/assets/readme/profile-review.png" alt="Profile page with facts read from a CV, grouped for confirmation"><br>**Your background**: facts read from a CV, waiting for your OK | <img src="docs/assets/readme/discover.png" alt="Ranked list of founders with fit ranges and reasons"><br>**Ranked founders**, each with a reason and a fit range |
| <img src="docs/assets/readme/explain-fit.png" alt="Panel explaining how one match was scored"><br>**Why this match**: every point of the score explained | <img src="docs/assets/readme/dossier.png" alt="Founder page with company facts, hiring news and shared interests"><br>**Founder page**: background, company, hiring news |
| <img src="docs/assets/readme/studio.png" alt="Email studio with each sentence traced to its source"><br>**Email studio**: each sentence traced to its source | <img src="docs/assets/readme/review.png" alt="Review page showing the exact approved email"><br>**Review**: the exact text, approved for a test |
| <img src="docs/assets/readme/tracker.png" alt="Outreach tracker with a panel for sending a test to yourself"><br>**Tracker**: send a test to yourself, then log the outcome | <img src="docs/assets/readme/data.png" alt="Data page with counts, the founder email study and a cost calculator"><br>**Data page**: sources, the email study and its costs |

</details>

## Run it on your computer

You need **Python 3.12**, the [`uv`](https://docs.astral.sh/uv/) package manager, and **Node.js 22**. No accounts, API keys or paid services.

```bash
uv sync --dev                                             # 1. install
uv run python scripts/import_catalog.py --build-vectors   # 2. build the startup database
uv run python scripts/run.py                              # 3. start the app
```

Then open **http://127.0.0.1:8000** and click **Explore live demo** to load a sample candidate, or **Get started** to use your own CV. Prefer not to install anything? The same app runs at **[unqueued.onrender.com](https://unqueued.onrender.com)**.

> [!TIP]
> Step 2 downloads one small open-source model (66 MB) that compares your projects with what each startup builds. On a machine with very little memory, start the app with `UNQUEUED_RANK_MODE=lexical` to leave it unloaded; ranking then compares words instead of meaning, and says so on screen.

<details>
<summary><b>Put it online for free</b></summary>
<br>

The repository includes a [`render.yaml`](render.yaml) Blueprint for Render's free web service; it is what runs **[unqueued.onrender.com](https://unqueued.onrender.com)**. On Render choose **New → Blueprint**, connect the repository and apply: it builds the frontend, the database and the model into one service with a health check at `/api/v1/health`, and redeploys on every push to `main`. Free services sleep after 15 minutes idle; an uptime monitor that requests the health check every 5 minutes keeps it awake.

</details>

## Where the startup data comes from

The app recommends from its own hand-built list of **30 startups and 54 founders across 8 Indian cities**. Every fact was read from a public page and saved together with its link and the date it was checked.

<table>
<tr>
<td width="50%"><img src="docs/assets/readme/globe.gif" alt="A dotted globe that opens facing India, spins to the Americas when dragged, and eases back to India"></td>
<td width="50%"><img src="docs/assets/readme/hub-map.png" alt="Map of India with six startup hubs; Mumbai is selected and lists its four startups"></td>
</tr>
<tr>
<td align="center"><sub>The globe opens on India and drifts back after you drag it.</sub></td>
<td align="center"><sub>Pick a city to see who is building there.</sub></td>
</tr>
</table>

**How startups were found.** By hand, from three kinds of public pages: the companies' own websites and careers pages, Indian investors' portfolio pages (Blume Ventures, Peak XV, Antler, Z47), and the Y Combinator directory. A portfolio page only counts as a *lead*; the facts themselves come from the company's own pages. No site was scraped against its rules.

**How a startup earned a place.** It had to pass all of these:

1. A real presence in India: headquarters, an engineering team, or active hiring there.
2. Still operating, with a working website.
3. A named, current founder listed on an official page.
4. A believable way in for an early-career engineer.
5. Every fact traceable to a public link with a date.

**What the list looks like.**

| Measure | Value |
|:--|:--|
| Startups / founders | **30** / **54** |
| Cities | **8**: Bengaluru, Chennai, Mumbai, New Delhi, Gurugram, Noida, Hyderabad, Pune |
| Outside Bengaluru | **67%** |
| Not from Y Combinator | **83%** |
| Facts with a source link | **185**, none rejected |
| Fresh hiring or launch news | **30** items, each dated |

<details>
<summary><b>How the list becomes a database</b></summary>
<br>

The list lives as plain spreadsheet files in [`data/seed/`](data/seed). One command checks every row: that the link matches the kind of source it claims to be, that dates are real, and that every founder belongs to a real company. It then builds a read-only database file. Each build gets an ID made from the content itself, so the same data always gives the same ID on any computer (current: `rel_20261206_45a85d22`). Rows that fail are listed with the reason, not quietly dropped. The full rules are in the [curation guide](docs/runbooks/catalog-curation.md).

The India map and globe are drawn from [Natural Earth](https://www.naturalearthdata.com/)'s public-domain borders, using the edition that shows India's official boundary.

</details>

## How founder emails are found and checked

Before the email engine, a manual check of the companies' official pages turned up a personal address for **2 of 54** founders. The engine finds one for **25 of 54**, each with receipts showing how it was found, and the app still never emails any of them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/email-engine-dark.svg">
  <img src="docs/assets/readme/email-engine-light.svg" alt="From 2 known addresses to 25 of 54 founders: 7 published by the company, 8 likely, 18 confirmed by the company's mail server, 20 best guesses and 1 shared inbox; 32 mail-server conversations, nothing sent" width="100%">
</picture>

**The method, per company.** Free, automatic and polite: one pass, no paid service, no account.

| Step | What happens |
|:--|:--|
| **0. Identity** | The founder is listed as current on the company's own site, and its domain accepts mail (all 30 do). |
| **1. Published sources** | Up to 12 of the company's own pages (about, team, contact, careers, privacy, terms, press, security.txt), with robots.txt obeyed and one request a second. Addresses hidden by Cloudflare are decoded, the grievance officer contact many Indian companies must publish is read, and so are the company's DMARC and SOA DNS records. An address on another domain shows where the company's mail really lives. |
| **2. Format** | The company's own pattern (`first.last`, `flast` and so on), learned only from addresses it published. Without one, the pattern most common at the other companies. |
| **3. Mailbox check** | Ask the company's mail server whether the mailbox exists, then hang up before anything could be sent (below). |
| **4. Tier and receipts** | One label per founder and a trail of fixed sentences saying what was seen. The address stays on the operator's machine, and the engine refuses to write any public value that contains an `@`. |

The mailbox check asks the question every mail server answers before accepting a message, and leaves before a message could exist:

```mermaid
sequenceDiagram
    participant E as unqueued
    participant M as Company mail server
    E->>M: EHLO verify.unqueued.invalid
    E->>M: MAIL FROM:#lt;#gt; (no sender)
    E->>M: RCPT TO a random address nobody has
    alt server says yes
        M-->>E: 250, it accepts every address (catch-all), so nothing more is asked
    else server refuses the check
        M-->>E: 5.7.x policy block or 4xx, marked blocked
    else server says no such user
        M-->>E: 550 5.1.1
        loop up to 9 candidate addresses
            E->>M: RCPT TO a candidate address
            M-->>E: 250 exists, or 550 5.1.1 does not
        end
    end
    E->>M: QUIT
    Note over E,M: DATA is never sent, so no email is ever delivered
```

**What happened for all 54 founders:**

| Result | Founders |
|:--|--:|
| **Mailbox confirmed** by the company's own mail server | 18 |
| **Published** by the company or founder | 7 |
| **Likely**: matches the company's own format (6) or has a public profile picture registered to it (2), unconfirmed | 8 |
| **Best guess**: a pattern common at other companies, unconfirmed | 20 |
| **Shared inbox only** (`hello@`, `careers@` and similar) | 1 |

- **How good is the guess?** For the 8 founders whose address is known, with each company's own addresses hidden, the first guess was right for 6 and the top three held 7.
- **Why 36 mailboxes stay unconfirmed.** 26 founders' domains are *catch-all*: they accept every address, so a "yes" proves nothing. 8 sit on servers that refused the check from a home internet connection. One founder was not reached within the 10-question limit per server, and one has only a shared inbox. 7 of the 36 still have a published address.
- **Tried, measured, dropped.** Following each site's own links and sitemap found 17 more staff addresses but no founders; Internet Archive snapshots found no named addresses. Neither is in the engine.
- **Never used:** GitHub, LinkedIn, breach data, paid email finders or search-engine scraping. Each is ruled out by the source's own terms, by never having been made public by the person, or by the ₹0 rule.

**Cost per 1,000 founders.** No paid service is used. Measured research time (35.39 minutes for 54 founders) at an assumed ₹300 an hour comes to **₹3,277 per 1,000 founders**; with an assumed ₹500 a month for a clean-IP host, **₹3,777**. With 46% found, that is **about ₹8,200 per 1,000 founders found**. The engine itself needs about 73 minutes of machine time per 1,000 (a median of 4.38 seconds per founder). The full method, the arithmetic and the limits are in [the email engine notes](docs/architecture/email-engine.md), and the app's data page has a calculator for your own time and rate.

## How each email stays true

- **Only confirmed facts go in.** Each sentence comes from either a sourced fact about the founder, marked `[1]`, or something you confirmed about yourself, marked `[2]`. Sentences that use both are marked `[1][2]`. The markers help you review and are removed from the email itself.
- **Your words, not new ones.** Your project is quoted from what you wrote. A skill is mentioned only if you confirmed it *and* the company uses it.
- **Edits are re-checked.** If you change a sentence into a new claim, approval waits until you confirm it. Out-of-date facts block approval.
- **What you approve is what gets saved.** Approval is tied to the exact text and expires after 15 minutes, so a changed email can't slip through.
- **No AI writing.** Emails are assembled from your facts by fixed rules, so nothing can be invented. They stay short: 70 to 130 words.

## How the ranking works

Each founder gets a score out of 100 from five parts, and every part is shown to you:

| Part | Weight | Plain meaning |
|:--|:--:|:--|
| Skills and role | 35 | Do your confirmed skills and target role match what the company uses and hires for? |
| Project fit | 30 | Does what you have built resemble what they build? This compares meaning, not just words, using a small model that runs on your computer. |
| Timing | 15 | Is there fresh, dated news that they are hiring or growing? |
| Your preferences | 15 | Sector, city, stage and role you asked for. Mark any of them as a must-have. |
| Common ground | 5 | A shared college, past company or interest with the founder. |

When something is unknown, for example a startup's stage isn't published, the app does **not** count it as a zero. It shows a **range** instead (say *69 to 72*) and how much of the score is backed by evidence. Fame plays no part: a well-known investor or college never raises a score. A college only counts when you *share* it with the founder.

## Privacy

- Your CV is read **inside your browser** and never uploaded.
- Only the facts you confirm are sent for ranking, and the server stores **nothing** about you.
- Your profile, drafts and tracker live in the open tab. Your own profile survives a page reload only if you switch that on in Settings.

## What it costs

| Item | Cost |
|:--|:--|
| Paid APIs and AI services | **₹0**. None are used. |
| Running it | Fits a **free** hosting tier: one small server process using about 200 MB of memory. Ranking all 54 founders takes about 26 ms. |
| Growing to 1,000 founders | Ranking takes about 0.18 seconds per request in tests (median), so compute stays near free. |
| Finding founder emails | About ₹3,800 per 1,000 founders researched, almost all of it research time (see above). |

## Results, honestly

| Check | Result |
|:--|:--|
| Ranking quality on 5 test candidates, graded by hand | 0.68 of the top 5 are good matches. **The goal is 0.8, and it isn't met yet.** The [evaluation](docs/eval/ranking-and-draft-eval.md) shows which candidate types it struggles with. |
| Emails stay short and only cite real sources | Length checked on 1,296 generated emails; sources checked on 810 of them |
| Founder emails found | 25 of 54 (18 mailbox-confirmed, 7 published), up from 2 of 54; first format guess right for 6 of 8 known addresses |
| Automated tests | 456 passing (392 server, 64 website), run on every change |
| Works on a phone | All 12 pages checked at phone width, with no sideways scrolling |

## Limits and trade-offs

- **A small, hand-checked list.** 30 startups is a deliberate choice: checked facts over a big scrape. Growing it means more research hours.
- **Many mailboxes can't be confirmed.** 15 of 32 mail domains accept any address, so asking proves nothing there. 5 more refused a home internet connection; a clean, static IP would likely get answers but has not been tried.
- **CV reading is rule-based.** It reads skills from the CV's own skills section and from "using X, Y" phrases, so any skill counts, not only a fixed list. Unusual layouts or scanned PDFs fall back to typing things in.
- **The meaning-based model ties with simple word matching** on a list this small. It is kept because it helps when your wording differs from the company's.
- **Templates over AI writing.** The emails are honest but can read alike. That is the price of never inventing a fact.

## What's next

- **A bigger, self-refreshing list:** re-check every source on a schedule and flag facts that have gone stale.
- **Warm paths before cold emails:** show when a shared college or past company could lead to an introduction.
- **Replies that update the tracker:** with your permission, notice when a founder replies.
- **Better rankings from real outcomes:** learn from which emails get replies, not just from hand-graded tests.
- **Built for hiring teams too:** let startups describe what they need and match candidates the same evidence-first way.

<details>
<summary><b>Built with</b></summary>
<br>

| Part | Tool | Why |
|:--|:--|:--|
| Website | React, TypeScript, Vite, Tailwind CSS | Fast, typed, small to ship |
| Reading CVs | PDF.js, run inside the browser | The file never leaves your computer |
| Server | Python, FastAPI | Simple, checks every request strictly |
| Database | SQLite, opened read-only | One file, no database server to run |
| Meaning model | BGE-small (open source, MIT), run with FastEmbed on the CPU | Free, private, no GPU or API key |
| Globe and map | Three.js, Natural Earth borders | Real geography, drawn in the browser |
| Checks | pytest, Vitest, Ruff, GitHub Actions | Every change is tested automatically |

</details>

<details>
<summary><b>Project layout</b></summary>
<br>

```text
backend/     the server: startup database, ranking, email writing, test capture
frontend/    the website: pages, CV reader, globe and map
data/seed/   the hand-built startup list, as spreadsheet files
scripts/     build the database, find and check founder emails, measure ranking, run the app
tests/       automated tests for the server
docs/        design notes, data rules, measurements and decisions
```

</details>

<details>
<summary><b>Checks you can run</b></summary>
<br>

```bash
uv run pytest                                   # server tests
cd frontend && npm test && npm run build        # website tests and build
uv run python scripts/eval_rank.py              # measure ranking quality
uv run python scripts/check_repo_hygiene.py     # make sure no secrets or private data are committed
```

</details>

<details>
<summary><b>More documentation</b></summary>
<br>

- [Design overview](DESIGN.md): how the parts fit together
- [Ranking and email writing](docs/architecture/ranking-and-drafting.md): the scoring rules in full
- [API reference](docs/api/contract.md): every request and response
- [Founder email engine](docs/architecture/email-engine.md): every stage, the measured results, costs and limits
- [Data rules](docs/runbooks/catalog-curation.md) and [contact audit method](docs/runbooks/contact-audit-methodology.md)
- [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

</details>

---

<div align="center">
<sub>Released under the <a href="LICENSE">MIT License</a>. Built frugally: open-source tools, free data, no API keys.</sub>
</div>
