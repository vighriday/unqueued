"""Regenerate the README graphics from the measured email-engine numbers.

    .venv/Scripts/python scripts/build_readme_graphics.py

Reads data/seed/catalog_manifest.json (email_engine_summary) and writes
email-engine-{light,dark}.svg and at-a-glance-{light,dark}.svg into
docs/assets/readme/. Stdlib only; output is deterministic (byte-identical on re-run).
"""

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets" / "readme"
MANIFEST = ROOT / "data" / "seed" / "catalog_manifest.json"

m = json.loads(MANIFEST.read_text(encoding="utf-8"))["email_engine_summary"]
T = m["tiers"]
N, FOUND = m["attempted"], m["found"]
BEFORE_FOUND = (m.get("baseline") or {}).get("found", 2)  # pre-engine manual audit; 2 if absent
SMTP, CATCH, BLOCK = m["smtp_sessions"], m["catch_all_domains"], m["blocked_domains"]
CASH = m["cash_inr"]
assert sum(T.values()) == N and T["verified"] + T["published"] == FOUND
assert CASH == 0

FONT = 'ui-sans-serif,-apple-system,"Segoe UI",Inter,Roboto,sans-serif'

PAL = {
    "light": dict(
        bg="#F8F8F3",
        ink="#111614",
        muted="#566059",
        hair="#DCDDD3",
        panel="#EFEFEA",
        accent="#194B3B",
        forest="#194B3B",
        mint="#B8F4D1",
        tiers=dict(
            verified="#194B3B",
            published="#3E7A63",
            likely="#6FAE92",
            guess="#B8F4D1",
            shared="#CBDAD0",
        ),
        tier_txt=dict(verified="#F8F8F3", published="#F8F8F3", likely="#111614", guess="#111614"),
        none_stroke="#194B3B",
        seg_stroke="#F8F8F3",
    ),
    "dark": dict(
        bg="#111614",
        ink="#F8F8F3",
        muted="#9CA8A1",
        hair="#26302B",
        panel="#181F1C",
        accent="#B8F4D1",
        forest="#194B3B",
        mint="#B8F4D1",
        tiers=dict(
            verified="#B8F4D1",
            published="#7FCBA3",
            likely="#4D9A7B",
            guess="#24604D",
            shared="#2F3D37",
        ),
        tier_txt=dict(verified="#111614", published="#111614", likely="#111614", guess="#F8F8F3"),
        none_stroke="#B8F4D1",
        seg_stroke="#111614",
    ),
}

CSS = """
text{font-family:%(font)s;font-variant-numeric:tabular-nums}
.eb{font-size:10.5px;font-weight:600;letter-spacing:.14em;fill:%(accent)s}
.eb2{font-size:10px;font-weight:600;letter-spacing:.14em;fill:%(muted)s}
.h{font-size:21px;font-weight:600;fill:%(ink)s;letter-spacing:-.01em}
.m{font-size:11px;fill:%(muted)s}
.m2{font-size:10.5px;fill:%(muted)s}
.v{font-size:12px;font-weight:600;fill:%(ink)s}
.n{font-size:30px;font-weight:600;fill:%(ink)s;letter-spacing:-.02em}
.l{font-size:12.5px;font-weight:600;fill:%(ink)s}
.st{font-size:10px;letter-spacing:.1em;fill:%(muted)s}
.sg{font-size:13px;font-weight:600}
.big{font-size:40px;font-weight:600;letter-spacing:-.02em}
.of{font-size:20px;font-weight:500}
.g{transform-box:fill-box;transform-origin:0 50%%;\
animation:grow 1.2s cubic-bezier(.16,.84,.3,1) both}
.d1{animation-delay:.05s}.d2{animation-delay:.15s}.d3{animation-delay:.25s}\
.d4{animation-delay:.35s}.d5{animation-delay:.45s}.d6{animation-delay:.6s}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@media (prefers-reduced-motion:reduce){.g{animation:none}}
"""


def head(w, h, title, desc, p):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'role="img" aria-labelledby="t d">\n'
        f'<title id="t">{escape(title)}</title>\n<desc id="d">{escape(desc)}</desc>\n'
        f"<style>{CSS % dict(font=FONT, **p)}</style>\n"
    )


def engine(variant):
    p = PAL[variant]
    W, H = 900, 380
    tt = p["tiers"]
    title = f"From {BEFORE_FOUND} of {N} founders with a known address to {FOUND} found"
    desc = (
        f"unqueued found an address for {FOUND} of {N} founders, up from {BEFORE_FOUND} of {N} "
        "before the email engine. "
        f"{T['verified']} are confirmed by the company's own mail server, "
        f"{T['published']} are published by the company, "
        f"{T['likely']} are likely, {T['guess']} are best guesses, "
        f"{T['shared']} is a shared inbox and {T['none']} have nothing usable. "
        f"The engine held {SMTP} short mail-server conversations, "
        "sent no email and used no paid APIs."
    )
    o = [head(W, H, title, desc, p)]
    o.append(
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" '
        f'fill="{p["bg"]}" stroke="{p["hair"]}"/>'
    )
    # header
    o.append('<text x="40" y="46" class="eb">HOW EACH ADDRESS IS FOUND</text>')
    o.append(
        f'<text x="40" y="80" class="h">From {BEFORE_FOUND} known addresses to {FOUND}, '
        "with nothing sent.</text>"
    )
    # before / now
    tw = 120
    for i, (lab, n, col) in enumerate(
        (("Before", BEFORE_FOUND, p["muted"]), ("Now", FOUND, p["accent"]))
    ):
        y = 46 + i * 24
        o.append(f'<text x="612" y="{y}" class="m">{lab}</text>')
        o.append(f'<rect x="662" y="{y - 8}" width="{tw}" height="8" rx="4" fill="{p["hair"]}"/>')
        o.append(
            f'<rect class="g d{1 + i * 2}" x="662" y="{y - 8}" width="{max(4, tw * n / N):.1f}" '
            f'height="8" rx="4" fill="{col}"/>'
        )
        o.append(f'<text x="794" y="{y}" class="v">{n} of {N}</text>')
    # flow
    bw = 128
    cols = [
        ("01", N, "Founders", [f"Only {BEFORE_FOUND} had a known", "address to start"], None),
        (
            "02",
            T["published"],
            "Company pages &amp; DNS",
            ["Addresses a company", "already publishes"],
            tt["published"],
        ),
        (
            "03",
            T["likely"],
            "Marked likely",
            # true for every likely row: its own format evidence or a registered profile picture
            ["Company's own pattern or", "a public profile picture"],
            tt["likely"],
        ),
        (
            "04",
            T["verified"],
            "Mail server asked",
            ["The company's own server", "confirms. Nothing sent."],
            tt["verified"],
        ),
        (
            "05",
            FOUND,
            "Founders found",
            [f"{T['verified']} confirmed and", f"{T['published']} published"],
            None,
        ),
    ]
    # stage 5 tile
    o.append(
        f'<rect x="704" y="98" width="156" height="148" rx="14" fill="{p["forest"]}" '
        f'stroke="{p["mint"]}" stroke-opacity=".25"/>'
    )
    for i, (step, n, label, cap, col) in enumerate(cols):
        last = i == 4
        x = 40 + i * 166 + (14 if last else 0)
        ink, mut = ("#F8F8F3", "#B8F4D1") if last else (p["ink"], p["muted"])
        o.append(f'<text x="{x}" y="118" class="st" style="fill:{mut}">{step}</text>')
        track = "#B8F4D1" if last else p["hair"]
        track_opacity = 'fill-opacity=".22"' if last else ""
        o.append(
            f'<rect x="{x}" y="128" width="{bw}" height="6" rx="3" fill="{track}" {track_opacity}/>'
        )
        if last:
            wv = bw * T["verified"] / N
            wp = bw * T["published"] / N
            o.append(
                f'<g class="g d5"><rect x="{x}" y="128" width="{wv + wp:.1f}" height="6" rx="3" '
                'fill="#7FCBA3"/>'
                f'<rect x="{x}" y="128" width="{wv:.1f}" height="6" rx="3" fill="#B8F4D1"/></g>'
            )
        else:
            c = col or p["muted"]
            o.append(
                f'<rect class="g d{i + 1}" x="{x}" y="128" width="{bw * n / N:.1f}" height="6" '
                f'rx="3" fill="{c}"/>'
            )
        num_fill = "#B8F4D1" if last else ink
        o.append(f'<text x="{x}" y="172" class="n" style="fill:{num_fill}">{n}</text>')
        o.append(f'<text x="{x}" y="196" class="l" style="fill:{ink}">{label}</text>')
        for k, line in enumerate(cap):
            o.append(
                f'<text x="{x}" y="{213 + 15 * k}" class="m" style="fill:{mut if last else p["muted"]}">'
                f"{escape(line)}</text>"
            )
    o.append(f'<line x1="40" y1="262" x2="860" y2="262" stroke="{p["hair"]}"/>')
    # stacked bar
    o.append(f'<text x="40" y="285" class="eb2">WHERE ALL {N} FOUNDERS LANDED</text>')
    o.append(
        '<text x="860" y="285" text-anchor="end" class="m2">'
        "Found = confirmed or published. Likely and best guess stay labelled as estimates.</text>"
    )
    BX, BY, BW, BH = 40, 295, 820, 24
    o.append(
        f'<clipPath id="c"><rect x="{BX}" y="{BY}" width="{BW}" height="{BH}" rx="8"/></clipPath>'
    )
    order = [
        ("verified", "Mailbox confirmed"),
        ("published", "Published"),
        ("likely", "Likely"),
        ("guess", "Best guess"),
        ("shared", "Shared inbox"),
        ("none", "None"),
    ]
    o.append('<g clip-path="url(#c)"><g class="g d6">')
    x = BX
    for key, _ in order:
        n = T[key]
        w = BW * n / N
        if key == "none":
            o.append(
                f'<rect x="{x + 1:.1f}" y="{BY + 1}" width="{w - 2:.1f}" height="{BH - 2}" rx="3" '
                f'fill="{p["bg"]}" stroke="{p["none_stroke"]}" stroke-opacity=".6" '
                'stroke-dasharray="3 2"/>'
            )
        else:
            o.append(
                f'<rect x="{x:.1f}" y="{BY}" width="{w:.1f}" height="{BH}" fill="{tt[key]}" '
                f'stroke="{p["seg_stroke"]}" stroke-width="2"/>'
            )
        if w >= 60:
            o.append(
                f'<text x="{x + 12:.1f}" y="{BY + 16.5}" class="sg" '
                f'style="fill:{p["tier_txt"][key]}">{n}</text>'
            )
        x += w
    o.append("</g></g>")
    # legend
    lx = 40
    for key, lab in order:
        n = T[key]
        if key == "none":
            swatch_stroke = (
                f'stroke="{p["none_stroke"]}" stroke-opacity=".6" stroke-dasharray="2 1.5"'
            )
        else:
            swatch_stroke = f'stroke="{p["ink"]}" stroke-opacity=".35"'
        o.append(
            f'<rect x="{lx}" y="334" width="10" height="10" rx="2.5" '
            f'fill="{tt.get(key, p["bg"])}" {swatch_stroke}/>'
        )
        o.append(
            f'<text x="{lx + 16}" y="343" class="m" style="fill:{p["ink"]}">{lab} '
            f'<tspan style="font-weight:600">{n}</tspan></text>'
        )
        lx += 16 + (len(lab) + 3) * 5.9 + 24
    o.append(
        f'<text x="40" y="364" class="m2">{SMTP} mail-server conversations. '
        f"{CATCH} domains accept any address and {BLOCK} refuse the check, "
        "so those stay unconfirmed.</text>"
    )
    o.append("</svg>\n")
    return "\n".join(o)


def glance(variant):
    p = PAL[variant]
    W, H = 900, 120
    title = (
        f"{FOUND} of {N} founders found, {T['verified']} mailboxes confirmed, "
        "0 emails sent, ₹0 in paid APIs"
    )
    desc = (
        f"At a glance: unqueued found an address for {FOUND} of {N} founders. "
        f"{T['verified']} mailboxes were confirmed by the company's own mail server. "
        "No emails were sent and no money was spent on paid APIs."
    )
    o = [head(W, H, title, desc, p)]
    tiles = [
        (
            f'{FOUND}<tspan class="of" style="fill:#B8F4D1;fill-opacity:.7"> / {N}</tspan>',
            ["founders found"],
            True,
        ),
        (f"{T['verified']}", ["mailboxes confirmed by", "the company's own server"], False),
        ("0", ["emails sent"], False),
        (f"₹{CASH}", ["in paid APIs"], False),
    ]
    tw, gap = 215, 12
    for i, (num, lab, hl) in enumerate(tiles):
        x = 2 + i * (tw + gap)
        fill = p["forest"] if hl else p["bg"]
        stroke = p["mint"] if hl else p["hair"]
        so = ".25" if hl else "1"
        ink = "#F8F8F3" if hl else p["ink"]
        rule = "#B8F4D1" if hl else p["accent"]
        o.append(
            f'<rect x="{x}" y="4" width="{tw}" height="112" rx="14" fill="{fill}" '
            f'stroke="{stroke}" stroke-opacity="{so}"/>'
        )
        o.append(
            f'<rect class="g d{i + 1}" x="{x + 22}" y="22" width="22" height="3" rx="1.5" '
            f'fill="{rule}"/>'
        )
        num_fill = "#B8F4D1" if hl else ink
        o.append(f'<text x="{x + 22}" y="68" class="big" style="fill:{num_fill}">{num}</text>')
        for k, line in enumerate(lab):
            o.append(
                f'<text x="{x + 22}" y="{89 + 15 * k}" class="m" '
                f'style="font-size:11.5px;fill:{ink if hl else p["muted"]}">{escape(line)}</text>'
            )
    o.append("</svg>\n")
    return "\n".join(o)


OUT.mkdir(parents=True, exist_ok=True)
for v in ("light", "dark"):
    for name, fn in (("email-engine", engine), ("at-a-glance", glance)):
        (OUT / f"{name}-{v}.svg").write_text(fn(v), encoding="utf-8", newline="\n")
        print("wrote", OUT / f"{name}-{v}.svg")
