# Founder Email Engine

`scripts/find_emails.py` finds a work address for each founder in the catalog, checks it as far as public sources and the company's own mail server allow, and publishes only **what was found and how** (a tier and a trail of receipts), never the address. It is an operator-only script that runs outside the web app: the app never runs it, never holds an address and never emails a founder.

| | Measured on release `rel_20261206_45a85d22` (54 founders, 30 companies) |
|:--|:--|
| Founders with a confirmed or published address | **25 of 54** (18 mailbox-confirmed, 7 published), up from 2 of 54 with a manual check of official pages |
| Likely / best guess / shared inbox only / nothing | 8 / 20 / 1 / 0 |
| First guess right, with the company's own addresses hidden | 6 of 8 known founder addresses (top 3: 7 of 8) |
| Mail-server sessions / emails sent / paid APIs | 32 / **0** / **₹0** |

Every number here comes from `email_engine_summary` in [`data/seed/catalog_manifest.json`](../../data/seed/catalog_manifest.json) or from the sanitized `contact_category` rows in [`data/seed/evidence.csv`](../../data/seed/evidence.csv). The same summary is served at `GET /api/v1/catalog/stats` as `emailEngine`.

## 1. The waterfall

One run walks every company once, in five stages. Code lives in [`scripts/email_engine/`](../../scripts/email_engine): `sources.py` (stage 1), `names.py` and `patterns.py` (stage 2), `verify.py` (stage 3), `tiers.py` (stage 4). [`scripts/find_emails.py`](../../scripts/find_emails.py) runs them in order and writes the outputs.

### Stage 0: identity and mail domain

The founder must be listed as current on the company's own site (that is a catalog rule; see the [curation guide](../runbooks/catalog-curation.md)). The company's domain is looked up for MX records; all 30 domains have them (`dns_status = valid_mx` on all 54 rows). Names are folded to plain ASCII and split into first name, last name and initials; a one-word name simply gets the templates that need no last name.

### Stage 1: published sources

Only places where the company or founder chose to publish an address:

- **The company's own pages.** At most 12 fixed paths per domain: `/`, `/about`, `/team`, `/contact`, `/careers`, `/privacy`, `/privacy-policy`, `/terms`, `/legal`, `/press`, `/security.txt`, `/.well-known/security.txt`.
- **robots.txt first, as RFC 9309 asks.** If robots.txt cannot be reached or answers 5xx, the whole site is treated as disallowed; a 4xx means no rules; otherwise each path is checked against the rules for the `unqueued-research` user agent.
- **Polite fetching.** User agent `unqueued-research/0.5 (+https://github.com/vighriday/unqueued)`, 1 request per second per host, 10 s timeout, 1 MB cap, HTML and text only, and redirects followed only within the same site (so `/careers` redirecting to a job board or LinkedIn is not fetched).
- **Cloudflare email obfuscation.** Addresses hidden as `data-cfemail` are decoded (the first byte is an XOR key for the rest), as are `mailto:` links.
- **Grievance officer.** Many Indian companies must publish a grievance officer's name and contact. An address right after "Grievance Officer" is tagged as such, with the name beside it.
- **DNS records.** `mailto:` addresses in the DMARC `rua`/`ruf` tags and the SOA record's contact (`RNAME`), when they sit at the company's domain.
- **Researcher notes.** An address found by hand counts only with the public page it came from (`source_url`); a note without one is ignored.
- **Alternate mail domains.** Addresses at another domain on the company's own pages (free mail, email vendors, helpdesks and asset names like `logo@2x.png` excluded) reveal that its mail may live elsewhere. Up to 2 such domains per company, each with MX records, are checked as their own mail domain. In this run 2 companies had one, which is why 30 companies needed 32 sessions; 2 founders were confirmed there.

Shared inboxes (`hello@`, `careers@`, `founders@` and similar) are kept as routes, never as a founder's address, and never as format evidence.

### Stage 2: address format

`names.py` knows 9 templates: `first`, `first.last`, `firstlast`, `flast`, `f.last`, `first_last`, `firstl`, `last`, `last.first`. For each founder (at most 4 candidates per mail domain), in order:

1. **This company's own formats**, learned only from person addresses it published (a named colleague's address or any `first.last`-shaped one counts; a role inbox or a bare word nobody owns does not).
2. **Priors:** the share of *other* catalog companies whose top format is each template.
3. A fixed fallback (`first`, `first.last`, `firstlast`, `flast`), then any remaining template.

Each candidate keeps its basis: `domain_format` (learned here) or `prior` (borrowed). A borrowed pattern on its own never makes an address *likely*.

**Accuracy, leave-one-out.** For each founder whose address is known, the engine hides that company's own addresses and its vote in the priors, then ranks candidates. On the 8 known founder addresses the first guess was right for **6** and the top three held **7**. Eight is a small truth set; treat this as an indication, not a rate.

### Stage 3: mailbox check (SMTP `RCPT`, never `DATA`)

`verify.py` asks the company's most-preferred MX whether a mailbox exists, the same question every mail server answers before accepting a message, and leaves before any message could be sent.

```mermaid
sequenceDiagram
    autonumber
    participant E as Engine (operator's machine)
    participant M as Company mail server (MX)
    E->>M: connect to port 25 (12 s timeout)
    M-->>E: 220 ready
    E->>M: EHLO verify.unqueued.invalid
    M-->>E: 250
    E->>M: MAIL FROM:#lt;#gt; (null sender)
    M-->>E: 250
    E->>M: RCPT TO:#lt;14 random hex chars at acme.example#gt;
    alt random address accepted (250)
        Note over E,M: catch-all server, so every candidate is catch_all and nothing more is asked
    else refused by policy (5.7.x, 4xx, no answer)
        Note over E,M: every candidate is blocked
    else rejected (550 5.1.x)
        loop candidates in priority order, at most 10 RCPT per session counting the probe
            E->>M: RCPT TO:#lt;first.last at acme.example#gt;
            M-->>E: 250 accepted, 550 5.1.1 rejected, anything else blocked
        end
    end
    E->>M: QUIT
    Note over E,M: DATA is never sent, so no message can exist
```

**Rules that keep it safe and honest:**

- **One session per mail domain per run**, at least 3 s between sessions, at most 10 `RCPT` commands per session (the random probe included), 12 s socket timeout. `MAIL FROM:<>` is the null sender, so the session names no one as the sender.
- **The catch-all probe comes first.** A random 14-character local part that no one owns. If the server accepts it, a "yes" for a founder means nothing, so no founder is asked about.
- **Reply codes:** `250`/`251` is *accepted*; `550`, `551` or `553` whose enhanced status **leads** with `5.1.x` is *rejected*; everything else (a `5.7.x` policy block, other 5xx, any 4xx, a dropped connection) is *blocked*. A failure can never read as *accepted*. After a `421` or a dropped connection nothing more is asked.
- **Only addresses at the session's domain** are ever sent to that server.
- **Order within the cap:** published founder addresses, each founder's top candidate, shared routes (they double as the run's positive control), then further candidates round-robin.
- **Calibration from the run's own sessions** (no extra session): a shared route on a non-catch-all server came back *accepted* (positive), that server's random probe came back *rejected* (negative), and a catch-all server's random probe was read as *catch_all* (ambiguous).
- **Profile picture, corroboration only.** For the top candidate where the server is catch-all or blocked and nothing was published, the engine asks Gravatar whether an image is registered to that address's hash. A hit can lift a borrowed pattern to *likely*, never to *confirmed*.

"Accepted" means the server said the mailbox exists at that moment. It does not mean a message would be delivered or read, and the app never says "delivered".

### Stage 4: tiers, receipts and the sanitizer

Each founder gets one tier, best first:

| Tier | Rule | Founders |
|:--|:--|--:|
| `verified` | A non-catch-all server accepted the address | 18 |
| `published` | The founder or company published it, and the server did not reject it | 7 |
| `likely` | Unconfirmed, but learned from this company's own addresses, or a public profile picture is registered to it | 8 |
| `guess` | Unconfirmed, borrowed from other companies' formats | 20 |
| `shared` | Only a shared company inbox | 1 |
| `none` | Nothing usable | 0 |
| `stale` | Every published address was rejected and nothing else is usable | 0 |

Every tier carries **receipts**: fixed sentences keyed by kind (`site_page`, `grievance_officer`, `dmarc`, `soa`, `researcher_note`, `format_evidence`, `format_prior`, `mailbox_accepted`, `mailbox_rejected`, `catch_all`, `blocked`, `avatar`, `mail_domain`) with the time observed. No scraped text, address or format ever becomes a label. `public_value()` then raises if any string in a public row still contains `@`, and `find_emails.py` checks the manifest aggregates the same way before writing them. Full addresses, candidates and SMTP transcripts stay in `data/private/` (gitignored). `scripts/check_repo_hygiene.py` fails CI on any address at a catalog domain in a tracked file.

Contact evidence expires 30 days after it was checked, and contact never changes a founder's rank. A suppression list (`data/private/suppress.txt`) removes an address, a whole founder or a whole domain from every stage, including the stored findings.

### Running it

```bash
uv run python scripts/find_emails.py --no-smtp           # pages and DNS only
uv run python scripts/find_emails.py                     # full run, private outputs only
uv run python scripts/find_emails.py --update-seed       # also rewrite the sanitized public rows
uv run python scripts/find_emails.py --recheck DOMAIN[,DOMAIN...] --update-seed
uv run python scripts/find_emails.py --offline           # no network, reuse the last findings
```

`--recheck` runs the network stages only for the listed company domains; every other company keeps its cached rows exactly, so new priors from one company cannot move another's tier.

## 2. Results

**Where the 25 found addresses came from.** 8 founders had an address the company published (4 on its website, 2 in its DNS records, 2 found by researching public pages); one of the 8 was also accepted by its server, so it counts as confirmed. The other 17 confirmed addresses came from format candidates the server accepted, 2 of them on an alternate mail domain.

**The 8 likely addresses.** 6 match the company's own published format; 2 have a public profile picture registered to the guessed address. All 8 sit on servers that could not confirm them (5 catch-all, 3 blocked).

**Why 36 founders have no mailbox confirmation.**

| Reason | Founder rows | Mail domains |
|:--|--:|--:|
| Catch-all: the server accepts any address, so asking proves nothing | 26 | 15 |
| Blocked: the server refused the check from the home connection the run used (every reply was a `5.7.1` block listing the client IP on a Spamhaus blocklist; all 5 are Microsoft-hosted) | 8 | 5 |
| Not asked: the session's 10-`RCPT` cap ran out first | 1 | |
| Shared inbox only: the route was accepted, but it is not the founder's | 1 | |

7 of these 36 still have a published address, so they count as found. Sessions by provider: Google 26, Microsoft 5, Proofpoint 1.

**Tried, measured, not adopted.** Two more discovery stages were run as a one-off yield test against the guess, likely and shared-only domains:

- Following each site's own links and its sitemap: 17 more staff addresses, **0 founders**.
- Internet Archive snapshots of the same pages: **0 named addresses**.

Neither found a founder, so neither is in the engine.

## 3. What is excluded, and why

| Source | Why not |
|:--|:--|
| GitHub (commit emails, profiles) | GitHub's Acceptable Use Policies forbid using information from the service, scraped or via the API, for sending unsolicited email. |
| LinkedIn | Its User Agreement forbids scraping and automated copying of profiles. The crawler refuses redirects that leave the company's site, so a `/careers` link to LinkedIn is never followed. |
| Breach and leak data | Nobody made it public, it was taken. |
| Paid email finders | The rule is ₹0 in paid APIs, and their answers come without a receipt this engine could show. |
| Search-engine scraping | Search engines disallow automated queries in their terms and robots.txt; only the company's own pages and DNS are read automatically. |
| Sign-up or password-reset probes | They make a service act on someone's behalf under false pretences. |

## 4. Personal data framing (India)

Founders' work addresses are personal data under the Digital Personal Data Protection Act, 2023. Section 3(c)(ii) says the Act does not apply to personal data made publicly available by the person it relates to, or by someone under a legal obligation to publish it. The engine is built around that line:

- The **published** tier comes only from places the founder or company chose to publish (their own pages, their own DNS records), or a grievance officer contact that companies publish because the law requires it. Each keeps a receipt pointing to that source.
- **Inferred** addresses (built from a format: most `verified` rows and every `likely` and `guess` row) were not made public by anyone, so the exemption is not relied on for them. No address of either kind leaves the operator's machine: the catalog, API, static snapshot and UI carry only the tier and receipts. The app never sends to a founder; every email it builds goes to a capture sink, and a real send is the user's own act from their own mail app.
- Anyone can be removed for good with the suppression list.

This is a design rationale, not legal advice.

## 5. Cost per 1,000 founders

All inputs are from `email_engine_summary` except the two marked as assumptions, which match the calculator on the app's Data page.

| Input | Value | Source |
|:--|:--|:--|
| Founders attempted | 54 | measured |
| Founders found (confirmed or published) | 25 | measured |
| Research time logged in researcher notes, whole run | 35.39 min | measured |
| Engine time per founder (median, throttle pauses excluded) | 4.38 s | measured |
| Mail-server sessions | 32 | measured |
| Paid APIs | ₹0 | measured |
| Research rate | ₹300 per hour | assumption |
| Clean-IP host, one run of 1,000 founders a month | ₹500 per month | assumption |

**Per 1,000 founders researched:**

```text
research time  = 35.39 min / 54 founders    = 0.655 min per founder
               x 1,000 founders             = 655 min = 10.9 h
               x ₹300 per hour              = ₹3,277
paid APIs      = ₹0 / 54 x 1,000            = ₹0
host           = one run a month            = ₹500 (assumption)
total                                       = ₹3,777

engine time    = 4.38 s x 1,000             = 73 min of machine time
mail sessions  = 32 / 54 x 1,000            = about 593, at most 10 RCPT each
```

**Per 1,000 founders found:** 25 of 54 founders were found (46.3%), so 1,000 found addresses take 1,000 × 54 / 25 = **2,160** founders researched, at ₹3,777 × 2.16 = **₹8,158**. The manual check of official pages that preceded the engine found 2 of 54 (3.7%); at that rate the same 1,000 would have taken 27,000 founders researched.

Not counted: the operator's time to review results, and the deliberate pauses (1 request per second per site, 3 s between mail servers), which add wall-clock time but no cost.

## 6. Limits

- **Catch-all servers cannot be confirmed by asking.** 15 of 32 mail domains accept any address; a better connection does not change that.
- **Blocked checks are an IP problem.** The 5 Microsoft-hosted domains refused a home connection; a static IP with reverse DNS (the assumed ₹500 host) would likely be answered, but this was not tested.
- **Small truth set.** Format accuracy rests on 8 known addresses.
- **Accepted is not delivered.** A server can accept at `RCPT` and still bounce or filter later.
- **A fixed `RCPT` order.** One session cannot stop early per founder, so the 10-command cap left 1 founder unasked.
- **Known shortcuts in code:** no A-record fallback for domains without MX; robots.txt wildcards and `Crawl-delay` are not parsed (the 1 request per second limit applies regardless); only the company's own domain and up to 2 alternates are checked.
- **Results age.** Contact rows expire 30 days after checking and should be re-run with `--recheck` or a full run.
