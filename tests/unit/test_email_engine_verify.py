"""Mailbox checker: fake SMTP only, no network (fictional domains and mailboxes)."""

from __future__ import annotations

import smtplib
from pathlib import Path

import pytest
from scripts.email_engine import verify
from scripts.email_engine.verify import calibrate, check_domain, classify_provider

D = "acme.in"
GOOGLE_MX = ["aspmx.l.google.com"]
NO_SUCH = (550, b"5.1.1 <x@acme.in>: Recipient address rejected: User unknown")
OK = (250, b"2.1.5 OK")


class FakeSMTP:
    """Scripted RCPT replies by address (``default`` for anything else, e.g. the random probe)."""

    def __init__(
        self, codes=None, default=NO_SUCH, raise_on=None, mail_reply=OK, ehlo_reply=(250, b"hi")
    ):
        self.codes = codes or {}
        self.default = default
        self.raise_on = raise_on
        self.mail_reply = mail_reply
        self.ehlo_reply = ehlo_reply
        self.calls: list[str] = []
        self.rcpt_count = 0
        self.ehlo_name = None
        self.sender = None
        self.rcpt_addrs: list[str] = []

    def ehlo(self, name):
        self.calls.append("ehlo")
        self.ehlo_name = name
        return self.ehlo_reply

    def mail(self, sender):
        self.calls.append("mail")
        self.sender = sender
        return self.mail_reply

    def rcpt(self, addr):
        self.calls.append("rcpt")
        self.rcpt_count += 1
        self.rcpt_addrs.append(addr)
        if self.raise_on == self.rcpt_count:
            raise TimeoutError("timed out")
        return self.codes.get(addr, self.default)

    def quit(self):
        self.calls.append("quit")
        return 221, b"bye"

    # Present only so the tests can prove they are never reached.
    def data(self, msg):
        self.calls.append("data")
        return 250, b"queued"

    def sendmail(self, *args):
        self.calls.append("sendmail")
        return {}


def run(fake, ordered, **kw):
    return check_domain(
        D, ordered, smtp_factory=lambda host: fake, mx_lookup=lambda d: GOOGLE_MX, **kw
    )


def test_never_sends_data():
    fake = FakeSMTP(codes={"a@acme.in": OK})
    r = run(fake, ["a@acme.in"])
    assert r.results == {"a@acme.in": "accepted"}
    assert "data" not in fake.calls and "sendmail" not in fake.calls
    assert fake.calls == ["ehlo", "mail", "rcpt", "rcpt", "quit"]


def test_session_identity():
    fake = FakeSMTP()
    run(fake, ["a@acme.in"])
    assert fake.ehlo_name == "verify.unqueued.invalid"
    assert fake.sender == ""
    assert smtplib.quoteaddr("") == "<>"  # smtplib renders the empty sender as MAIL FROM:<>


def test_default_connection_uses_port_25_and_12s_timeout(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        verify.smtplib, "SMTP", lambda *a, **k: seen.update(args=a, kwargs=k) or "conn"
    )
    assert verify._connect("mx.acme.in") == "conn"
    assert seen == {"args": ("mx.acme.in", 25), "kwargs": {"timeout": 12}}


def test_source_has_no_data_call():
    src = (Path(verify.__file__)).read_text(encoding="utf-8")
    assert ".data(" not in src and "sendmail" not in src and "send_message" not in src


def test_catch_all_stops():
    fake = FakeSMTP(default=OK)
    r = run(fake, ["a@acme.in", "b@acme.in", "c@acme.in"])
    assert r.catch_all is True
    assert set(r.results.values()) == {"catch_all"} and len(r.results) == 3
    assert fake.rcpt_count == 1 and fake.calls[-1] == "quit"


def test_probe_is_random_14_chars_at_the_domain():
    fake = FakeSMTP()
    run(fake, ["a@acme.in"])
    local, _, host = fake.rcpt_addrs[0].partition("@")
    assert host == D and len(local) == 14 and local not in ("a", "b")


def test_rejected_and_accepted():
    fake = FakeSMTP(codes={"y@acme.in": OK})
    r = run(fake, ["x@acme.in", "y@acme.in"])
    assert r.results == {"x@acme.in": "rejected", "y@acme.in": "accepted"}
    assert r.catch_all is False


@pytest.mark.parametrize(
    ("reply", "want"),
    [
        ((250, b"ok"), "accepted"),
        ((251, b"user not local; will forward"), "accepted"),
        ((550, b"5.1.1 no such user"), "rejected"),
        ((551, b"5.1.6 mailbox has moved"), "rejected"),
        ((553, b"5.1.3 bad address syntax"), "rejected"),
        ((553, b"5.1.3 The recipient address is not a valid RFC-5321 address"), "rejected"),
        (
            (550, b"5.1.1 The email account that you tried to reach does not exist."),
            "rejected",
        ),
        ((550, b"5.7.1 Service unavailable; client blocked using Spamhaus"), "blocked"),
        # a 5.1.x lookalike inside a policy block (client IP echo, doc reference) is no proof
        ((550, b"5.7.1 Client host [49.15.1.7] blocked using Spamhaus"), "blocked"),
        ((550, b"5.7.1 Blocked, see https://help.example/5.1.1"), "blocked"),
        ((550, b"Mailbox unavailable 5.1.1"), "blocked"),
        ((550, b"relay denied"), "blocked"),  # a bare 550 without 5.1.x is not proof of absence
        ((554, b"5.1.1 transaction failed"), "blocked"),
        ((450, b"4.2.0 greylisted, try again later"), "blocked"),
        ((421, b"4.7.0 too many connections"), "blocked"),
    ],
)
def test_reply_codes(reply, want):
    r = run(FakeSMTP(codes={"a@acme.in": reply}), ["a@acme.in"])
    assert r.results == {"a@acme.in": want}


def test_rcpt_cap_counts_the_probe():
    addrs = [f"u{i}@acme.in" for i in range(15)]
    fake = FakeSMTP(default=NO_SUCH)
    r = run(fake, addrs)
    assert fake.rcpt_count == 10  # 1 probe + 9 addresses
    assert [a for a, v in r.results.items() if v == "not_tested"] == addrs[9:]
    assert all(r.results[a] == "rejected" for a in addrs[:9])
    assert fake.calls[-1] == "quit"


def test_custom_cap():
    fake = FakeSMTP()
    r = run(fake, ["a@acme.in", "b@acme.in"], max_rcpt=2)
    assert fake.rcpt_count == 2
    assert r.results == {"a@acme.in": "rejected", "b@acme.in": "not_tested"}


def test_timeout_mid_session():
    fake = FakeSMTP(raise_on=2)  # probe passes, first address times out
    r = run(fake, ["a@acme.in", "b@acme.in", "c@acme.in"])
    assert r.results == {
        "a@acme.in": "blocked",
        "b@acme.in": "not_tested",
        "c@acme.in": "not_tested",
    }
    assert fake.rcpt_count == 2 and fake.calls[-1] == "quit"
    assert ("rcpt a@acme.in", 0, "TimeoutError") in r.transcript


def test_421_ends_the_session_early():
    fake = FakeSMTP(codes={"a@acme.in": (421, b"4.3.2 shutting down")})
    r = run(fake, ["a@acme.in", "b@acme.in"])
    assert r.results == {"a@acme.in": "blocked", "b@acme.in": "not_tested"}


def test_probe_blocked_blocks_everything():
    fake = FakeSMTP(default=(550, b"5.7.1 blocked using Spamhaus"))
    r = run(fake, ["a@acme.in", "b@acme.in"])
    assert r.catch_all is None
    assert set(r.results.values()) == {"blocked"}
    assert fake.rcpt_count == 1 and fake.calls[-1] == "quit"


def test_mail_from_refused_blocks_everything():
    fake = FakeSMTP(mail_reply=(550, b"5.7.1 sender policy"))
    r = run(fake, ["a@acme.in"])
    assert r.catch_all is None and r.results == {"a@acme.in": "blocked"}
    assert fake.rcpt_count == 0 and fake.calls[-1] == "quit"


def test_ehlo_refused_blocks_everything():
    fake = FakeSMTP(ehlo_reply=(554, b"5.5.1 go away"))
    r = run(fake, ["a@acme.in"])
    assert r.results == {"a@acme.in": "blocked"}
    assert "mail" not in fake.calls and fake.calls[-1] == "quit"


def test_connection_failure_blocks_everything():
    def boom(host):
        raise OSError("connection refused")

    r = check_domain(D, ["a@acme.in"], smtp_factory=boom, mx_lookup=lambda d: GOOGLE_MX)
    assert r.catch_all is None and r.results == {"a@acme.in": "blocked"}
    assert r.transcript == [("connect", 0, "OSError")]


def test_quit_failure_is_swallowed():
    class BadQuit(FakeSMTP):
        def quit(self):
            raise OSError("reset")

    r = run(BadQuit(codes={"a@acme.in": OK}), ["a@acme.in"])
    assert r.results == {"a@acme.in": "accepted"}


def test_no_mx_means_nothing_tested():
    def factory(host):
        raise AssertionError("must not connect without an MX host")

    r = check_domain(D, ["a@acme.in"], smtp_factory=factory, mx_lookup=lambda d: [])
    assert (r.mx_host, r.provider, r.catch_all) == ("", "none", None)
    assert r.results == {"a@acme.in": "not_tested"}


def test_dedupes_preserving_order():
    fake = FakeSMTP()
    r = run(fake, ["b@acme.in", "a@acme.in", "b@acme.in"])
    assert list(r.results) == ["b@acme.in", "a@acme.in"]
    assert fake.rcpt_addrs[1:] == ["b@acme.in", "a@acme.in"]


def test_domain_check_fields_and_transcript():
    r = run(FakeSMTP(codes={"a@acme.in": OK}), ["a@acme.in"])
    assert (r.domain, r.mx_host, r.provider) == (D, "aspmx.l.google.com", "google")
    assert [(label.split(" ")[0], code) for label, code, _ in r.transcript] == [
        ("ehlo", 250),
        ("mail", 250),
        ("rcpt", 550),
        ("rcpt", 250),
    ]
    assert r.transcript[-1][2] == "2.1.5 OK"


@pytest.mark.parametrize(
    ("mx", "want"),
    [
        ("aspmx.l.google.com", "google"),
        ("alt1.gmail-smtp-in.l.google.com", "google"),
        ("acme-in.mail.googlemail.com", "google"),
        ("acme-in.mail.protection.outlook.com", "microsoft"),
        ("acme.mail.outlook.com", "microsoft"),
        ("mx.zoho.in", "zoho"),
        ("mxa-0001.gslb.pphosted.com", "proofpoint"),
        ("mail.acme.in", "other"),
        ("", "none"),
        ("ASPMX.L.GOOGLE.COM", "google"),
    ],
)
def test_classify_provider(mx, want):
    assert classify_provider(mx) == want


def test_default_mx_lookup_orders_by_preference(monkeypatch):
    monkeypatch.setattr(
        verify, "_dns_resolve", lambda name, rtype: ["20 b.mx.acme.in.", "10 a.mx.acme.in."]
    )
    assert verify._mx_lookup(D) == ["a.mx.acme.in", "b.mx.acme.in"]
    monkeypatch.setattr(verify, "_dns_resolve", lambda name, rtype: [])
    assert verify._mx_lookup(D) == []


def test_stray_addresses_are_never_sent_to_this_mx():
    fake = FakeSMTP(codes={"a@acme.in": OK, "b@ACME.in": OK})
    r = check_domain(
        "Acme.IN",
        ["stray@other.in", "a@acme.in", "nodomain", "b@ACME.in"],
        smtp_factory=lambda host: fake,
        mx_lookup=lambda d: GOOGLE_MX,
        max_rcpt=3,  # probe + 2: strays must not eat the budget
    )
    assert fake.rcpt_addrs[1:] == ["a@acme.in", "b@ACME.in"]
    assert r.results == {
        "stray@other.in": "not_tested",
        "a@acme.in": "accepted",
        "nodomain": "not_tested",
        "b@ACME.in": "accepted",
    }


def test_strays_stay_not_tested_on_catch_all_and_on_a_blocked_session():
    for fake in (FakeSMTP(default=OK), FakeSMTP(mail_reply=(554, b"5.7.1 no"))):
        r = run(fake, ["stray@other.in", "a@acme.in"])
        assert r.results["stray@other.in"] == "not_tested"
        assert r.results["a@acme.in"] in ("catch_all", "blocked")
        assert all(not a.startswith("stray") for a in fake.rcpt_addrs)


@pytest.mark.parametrize("cap", [0, -1])
def test_non_positive_cap_opens_no_session(cap):
    def factory(host):
        raise AssertionError("must not connect when max_rcpt <= 0")

    r = check_domain(
        D, ["a@acme.in"], smtp_factory=factory, mx_lookup=lambda d: GOOGLE_MX, max_rcpt=cap
    )
    assert r.results == {"a@acme.in": "not_tested"} and r.catch_all is None


def test_calibrate_positive_negative_ambiguous():
    fakes = {
        "mx.acme.in": FakeSMTP(codes={"info@acme.in": OK}),
        "mx.catchall.example": FakeSMTP(default=OK),
    }
    mx = {"acme.in": ["mx.acme.in"], "catchall.example": ["mx.catchall.example"]}
    out = calibrate(
        "info@acme.in",
        "catchall.example",
        smtp_factory=lambda host: fakes[host],
        mx_lookup=lambda d: mx[d],
        sleep=lambda s: None,
    )
    assert out == {"positive": "accepted", "negative": "rejected", "ambiguous": "catch_all"}
    # the negative probe is a random local part at the positive address's own domain
    probed = fakes["mx.acme.in"].rcpt_addrs
    assert probed[2].endswith("@acme.in") and probed[2] != "info@acme.in"
    assert fakes["mx.catchall.example"].rcpt_count == 1
    assert all("data" not in f.calls for f in fakes.values())


def test_calibrate_waits_the_throttle_gap_between_its_two_sessions():
    events: list[str] = []
    fakes = {
        "mx.acme.in": FakeSMTP(codes={"info@acme.in": OK}),
        "mx.catchall.example": FakeSMTP(default=OK),
    }
    mx = {"acme.in": ["mx.acme.in"], "catchall.example": ["mx.catchall.example"]}

    def factory(host):
        events.append(f"connect {host}")
        return fakes[host]

    calibrate(
        "info@acme.in",
        "catchall.example",
        smtp_factory=factory,
        mx_lookup=lambda d: mx[d],
        sleep=lambda s: events.append(f"sleep {s}"),
    )
    assert events == [
        "connect mx.acme.in",
        f"sleep {verify.MIN_GAP_S}",
        "connect mx.catchall.example",
    ]
    assert verify.MIN_GAP_S == 3.0
