<div align="center">

<img src="docs/assets/readme/hero.png" alt="The unqueued. home page: the headline “Don't wait for the opening.” beside a dotted globe turned to face India" width="100%">

<h3>Find Indian startups worth working at, meet the people building them,<br>and write each founder a short email where every sentence is true.</h3>

<a href="https://unqueued.onrender.com"><b>Try it live → unqueued.onrender.com</b></a>

[![CI](https://github.com/vighriday/unqueued/actions/workflows/ci.yml/badge.svg)](https://github.com/vighriday/unqueued/actions/workflows/ci.yml) ![Tests](https://img.shields.io/badge/tests-134%20passing-194B3B) ![API keys](https://img.shields.io/badge/API%20keys-none%20needed-194B3B) ![Emails sent to founders](https://img.shields.io/badge/emails%20sent%20to%20founders-0-194B3B) [![License: MIT](https://img.shields.io/badge/license-MIT-194B3B)](LICENSE)

[**Try it live**](https://unqueued.onrender.com) · [**See it**](#see-it-in-30-seconds) · [**Run it**](#run-it-on-your-computer) · [**How it works**](#how-it-works) · [**The startup data**](#where-the-startup-data-comes-from) · [**Founder emails**](#how-founder-emails-are-found-and-checked) · [**Costs**](#what-it-costs) · [**Limits**](#limits-and-trade-offs)

</div>

---

## What this is

Most job hunting means waiting for a posting. **unqueued.** helps an early-career engineer go first: it reads your CV, picks out what is true about your work, ranks real founders at Indian startups by how well you fit, and drafts a short personal email to each one. You check every claim, then send it yourself.

It is built around one rule: **nothing is made up.** Every fact about a startup links to the public page it came from, every sentence in an email shows where it came from, and anything the app doesn't know is shown as *unknown*, not guessed.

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
| **1. Add your background** | Drop in a PDF CV or paste some text, and answer four quick questions (role, sector, city, stage). | Reads the file **inside your browser** and suggests your skills, past companies, college, interests and projects, each with the line it came from. Nothing counts until you confirm it. |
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

The list lives as plain spreadsheet files in [`data/seed/`](data/seed). One command checks every row: that the link matches the kind of source it claims to be, that dates are real, and that every founder belongs to a real company. It then builds a read-only database file. Each build gets an ID made from the content itself, so the same data always gives the same ID on any computer (current: `rel_20261205_e78b9a6f`). Rows that fail are listed with the reason, not quietly dropped. The full rules are in the [curation guide](docs/runbooks/catalog-curation.md).

The India map and globe are drawn from [Natural Earth](https://www.naturalearthdata.com/)'s public-domain borders, using the edition that shows India's official boundary.

</details>

## How founder emails are found and checked

The database deliberately holds **no founder email addresses**. Finding them is treated as a separate research step, and the app reports how well that step really works.

**The method, per founder:**

1. **Confirm the person.** Are they still a founder at this company, on its current website?
2. **Look where they publish.** Check the company's own about, team, contact, press and careers pages for an address the company published itself.
3. **Learn the company's email pattern**, but only from addresses the company published itself. Never guess someone's address and present it as theirs.
4. **Check the domain can receive mail.** A quick public lookup (a DNS check) confirms the company's email domain accepts mail at all.
5. **Test only on inboxes you own.** Knocking on strangers' mail servers to "verify" an address is unreliable and impolite, so it is never done.

**What happened when all 54 founders were tried:**

| Result | Founders | Share |
|:--|--:|--:|
| A personal work address, published by the company, on a working domain | 2 | 3.7% |
| A shared team address only (`careers@`, `founders@`, `hello@`) | 15 | 27.8% |
| Nothing published (contact forms only), though every domain accepts mail | 37 | 68.5% |
| Broken or out of date | 0 | 0% |

**Cost per 1,000 founders.** The method uses no paid tools, so the cost is research time. At about 1.2 minutes per founder and ₹300 an hour, checking 1,000 founders costs **about ₹6,000 (20 hours)**. But only 3.7% yield a personal address, so getting **1,000 personal addresses would need about 27,000 attempts, roughly ₹1.6 lakh**. If shared team addresses are acceptable, the yield rises to 31% and the cost falls to **about ₹19,000**. At scale the sensible plan is to run this free check on everyone first and pay for a lookup service only on the founders it can't resolve. The [data page](docs/trackers/data-and-audit-tracker.md) has the full numbers, and the app includes a calculator for your own time and rate.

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
| Running it | Fits a **free** hosting tier: one small server process using about 200 MB of memory. Ranking all 54 founders takes about 17 ms. |
| Growing to 1,000 founders | Ranking stays around a tenth of a second per request in tests, so compute stays near free. |
| The real cost at scale | Research time for founder emails (see above), not servers. |

## Results, honestly

| Check | Result |
|:--|:--|
| Ranking quality on 5 test candidates, graded by hand | 0.68 of the top 5 are good matches. **The goal is 0.8, and it isn't met yet.** The [evaluation](docs/eval/ranking-and-draft-eval.md) shows which candidate types it struggles with. |
| Emails stay short and only cite real sources | Length checked on 1,296 generated emails; sources checked on 810 of them |
| Automated tests | 134 passing, run on every change |
| Works on a phone | All 12 pages checked at phone width, with no sideways scrolling |

## Limits and trade-offs

- **A small, hand-checked list.** 30 startups is a deliberate choice: checked facts over a big scrape. Growing it means more research hours.
- **Few personal founder emails.** Most startups publish none, which is why the shared-address route and a paid lookup for the rest are in the plan.
- **CV reading is rule-based.** It recognises common skills and formats. Unusual layouts or scanned PDFs fall back to typing things in.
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
scripts/     build the database, check emails' domains, measure ranking, run the app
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
- [Data rules](docs/runbooks/catalog-curation.md) and [founder email method](docs/runbooks/contact-audit-methodology.md)
- [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

</details>

---

<div align="center">
<sub>Released under the <a href="LICENSE">MIT License</a>. Built frugally: open-source tools, free data, no API keys.</sub>
</div>
