"""One-click antispam: which domains get blocked from a diagnosed mail (pure logic, no mailbox)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mailweb  # noqa: E402


def _summary(frm="genbunny.com", rp="rsend.genbunny.com", rt="", spf="pass", notes=("return_path_differs",), spam="state=HAM score=0"):
    return {"domains": {"from": frm, "return_path": rp, "reply_to": rt, "sender": ""},
            "auth": {"spf": spf, "dkim": "pass", "dmarc": None}, "notes": list(notes),
            "spam": [{"name": "X-ProXaD-SC", "value": spam}],
            "identity": {"from": "Votre Agence <info@genbunny.com>"}}


def test_registered_domain_handles_subdomains_and_two_level_tlds():
    assert mailweb.registered_domain("rsend.genbunny.com") == "genbunny.com"
    assert mailweb.registered_domain("a.b.example.co.uk") == "example.co.uk"
    assert mailweb.registered_domain("example.fr") == "example.fr"


def test_sender_and_return_path_become_header_conditions():
    p = mailweb.plan_block(_summary(), "Récapitulatif d'achat par carte", {"genbunny.com": 3}, "", ["free.fr"])
    got = [(c["field"], c["header"], c["value"]) for c in p["conditions"]]
    assert got == [("from", "", "@genbunny.com"), ("header", "Return-Path", "@rsend.genbunny.com")]
    assert p["filter"]["actions"] == [{"type": "junk"}] and p["filter"]["name"] == "genbunny.com → Spam"
    assert p["verdict"] == "hostile" and {"return_path_differs", "suspect_subject", "generic_sender_name"} <= set(p["reasons"])


def test_shared_infrastructure_is_never_blocked():
    p = mailweb.plan_block(_summary(frm="gmail.com", rp="amazonses.com"), "hello", {}, "", ["free.fr"])
    assert p["conditions"] == [] and p["filter"] is None
    assert {s["domain"] for s in p["skipped"]} == {"gmail.com", "amazonses.com"}


def test_own_domain_is_never_blocked():
    p = mailweb.plan_block(_summary(frm="free.fr", rp="free.fr", notes=()), "x", {}, "", ["free.fr"])
    assert p["conditions"] == [] and all(s["why"] == "shared" or s["why"] == "own" for s in p["skipped"])


def test_unsubscribe_host_is_added_and_body_links_are_informational():
    p = mailweb.plan_block(_summary(frm="spam.example", rp="", notes=()), "promo", {"evil.xyz": 2, "spam.example": 1, "amazonses.com": 1},
                           "<https://track.evil.xyz/u?id=1>, <mailto:u@spam.example>", ["free.fr"])
    assert [c["value"] for c in p["conditions"]] == ["@spam.example", "track.evil.xyz"]
    by = {x["domain"]: x for x in p["links"]}
    assert by["amazonses.com"]["shared"] and by["spam.example"]["covered"] and not by["evil.xyz"]["shared"]


def test_clean_looking_mail_is_unknown_but_still_blockable():
    s = _summary(frm="boutique.example", rp="boutique.example", notes=())
    s["identity"]["from"] = "Boutique <a@boutique.example>"
    p = mailweb.plan_block(s, "Notre newsletter", {}, "", ["free.fr"])
    assert p["verdict"] == "unknown" and [c["value"] for c in p["conditions"]] == ["@boutique.example"]
