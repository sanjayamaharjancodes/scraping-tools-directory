"""ct-006: every Scrapfly number on the published site, next to the saved Scrapfly pricing text.

Usage (from the repository root):
    python -I ct-006/check_scrapfly.py .            # the check: exit 0 only if every line passes
    python -I ct-006/check_scrapfly.py . --plant    # plants four errors in memory; each must be caught (exit 1)
    python -I ct-006/check_scrapfly.py <tree> --source <saved text>   # e.g. main's pages before ct-006 (must fail)

Expected values are read from sources/2026-12-03-scrapfly-pricing.txt (part A, the vendor's pricing.md, and part B,
the HTML page's text), never typed in here. Figures the site derives from them (per-1,000 prices, requests per plan,
the cheapest plan for a volume) are recomputed from those values. Then, for every published text unit that concerns
Scrapfly (ct-006/site_units.py: it names Scrapfly, the Discovery plan or the Unblocker, or sits under a Scrapfly
heading):
  - each rule's expected text, built from the source values, must appear in its unit;
  - every number left in a unit must be accounted for: a checked Scrapfly figure, a date, a figure named in the rule as
    another vendor's, or a figure named as coming from Scrapfly's billing docs (printed, not re-checked here);
    anything else fails as unclassified, and so does a unit with digits that no rule covers;
  - sentences about Scrapfly must not carry the corrected wording ($5.00 for Discovery, "on signup", "not stated"...);
  - every Scrapfly sentence this branch adds or rewords (compared with BASE, main when ct-006 branched) must use the
    saved page's words: each content word, and each pair of adjacent content words, must occur on the page, unless it
    sits in a declared paraphrase whose saved words the check finds on the page, or in the site's own citation wording;
  - data/vendors.json's Scrapfly record must match the plan table, and differ from BASE's only in that record.
--plant plants four errors; the fourth is the phrase "with no time limit" back in the free-tier row, which the
wording rule must catch on its own line.
"""
import json
import math
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_units  # noqa: E402

SOURCE = "sources/2026-12-03-scrapfly-pricing.txt"
CHECK_DATE = "2026-12-03"
BASE = "85925d964cc295f48c67c54ab15a64e54620ba14"   # main when ct-006 branched: the baseline, which a merge does not move
OTHER_VENDORS = ("ScraperAPI", "ScrapingBee", "ScrapingDog", "Scrapingdog", "Firecrawl", "Oxylabs", "Apify", "Zyte",
                 "Bright Data", "ScrapeCreators", "ScrapeOps")
MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
DATE_RE = re.compile(rf"\b(?:(?:{MONTHS}) \d{{1,2}}, \d{{4}}|\d{{1,2}} (?:{MONTHS}) \d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})\b")
NUM_RE = re.compile(r"(?<![A-Za-z_\d.])\$?\d[\d,]*(?:\.\d+)?(?:%|k\b|MB\b)?")
FORBIDDEN = ("$5.00", "5.00 per", "on signup", "don't say whether", "doesn't say whether", "not stated",
             "use it forever", "refill", "treat it as capped", "except under its fairness policy",
             "but its docs say that protection")


# ---------------------------------------------------------------- the source

class Source:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.text = text
        a0 = text.index("=== PART A:")
        b0 = text.index("=== PART B:")
        self.a = text[a0:b0]
        self.b = text[b0:]
        self.quotes = {}
        self.plans = {}
        for line in self.a.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 6 and cells[0] in ("Free", "Discovery", "Pro", "Startup", "Enterprise"):
                name, base, incl, extra, conc, over = cells
                self.plans[name] = {
                    "monthly": float(base.replace("$", "").replace(",", "")),
                    "included": int(incl.replace(",", "")),
                    "extra": None if extra == "not allowed" else float(extra.replace("$", "")),
                    "concurrency": int(conc), "overflow": over, "row": line.strip()}
            if len(cells) == 6 and cells[0] == "Custom":
                self.custom_row = line.strip()
        self.free = self.num(r"\*\*([\d,]+) API credits every month\*\*, renewed each month; unused credits do not roll over", "free")
        self.no_card = self.need("- No credit card required", "no_card")
        self.dc = self.num(r"\| Scrape on a datacenter IP\s*\|\s*(\d+)\s*\|", "dc")
        self.res = self.num(r"\| Scrape on a residential IP\s*\|\s*(\d+),", "res")
        self.js_add = self.num(r"\| JavaScript rendering\s*\|\s*\+(\d+)\s*\|", "js_add")
        self.rendered = self.num(r"A rendered scrape costs (\d+) credits on a datacenter IP", "rendered")
        self.cap = self.num(r"Pay-as-you-go is capped at \*\*(\d+)% of the monthly quota\*\* by default", "cap")
        self.custom_from = self.num(r"Custom plans start at \$([\d,]+)/mo", "custom_from")
        m = re.search(r"when (\d+)% or more of an account's scrapes over the last (\d+) hours \(on at least ([\d,]+) scrapes\)", self.a)
        self.fair = tuple(int(x.replace(",", "")) for x in m.groups())
        self.quotes["fair"] = m.group(0)
        self.need("**Free and Discovery** stop at their quota: calls are refused until the next billing period, or an upgrade.", "disc_stop")
        self.need("**Pro, Startup and Enterprise** switch to pay-as-you-go at the plan's extra rate per 10k credits", "payg")
        self.need("Custom plans have no such cap.", "custom_nocap")
        self.need("Quotas reset at renewal, on every plan, the Free plan included. The exception is an upgrade: the unused "
                  "credits of the plan you leave are added to the quota of the new one, except when you leave the Free "
                  "plan or move to a custom plan.", "rollover", part="b")
        self.need("The credits renew each month and do not roll over.", "free_renew", part="b")
        self.need("Failed scrapes are not billed (Scrape Failed Protection), except a captcha whose solve has started", "captcha")
        self.need("A captcha whose solve has started (a solve_captcha step's or the Unblocker's) is billed its price", "captcha_billed")
        # part B's Discovery card, cross-checked against part A's table
        card = self.b[self.b.index("// DISCOVERY"):self.b.index("// PRO")]
        self.quotes["disc_card"] = " / ".join(l for l in card.splitlines() if l.strip())
        self.disc_card = {
            "monthly": float(re.search(r"^\$(\d+)$", card, re.M).group(1)),
            "per_1k": float(re.search(r"\$([\d.]+) per 1k credits, prepaid", card).group(1)),
            "included": int(re.search(r"([\d,]+) API credits / month", card).group(1).replace(",", "")),
            "no_payg": "No pay-as-you-go" in card}

    def num(self, pattern, key, part="a"):
        m = re.search(pattern, self.a if part == "a" else self.b)
        if not m:
            raise SystemExit(f"SOURCE: pattern not found for {key}: {pattern}")
        self.quotes[key] = m.group(0)
        return int(m.group(1).replace(",", ""))

    def need(self, phrase, key, part="a"):
        if phrase not in (self.a if part == "a" else self.b):
            raise SystemExit(f"SOURCE: phrase not found for {key}: {phrase}")
        self.quotes[key] = phrase
        return True

    def plan(self, name):
        return self.plans[name]

    def cheapest(self, credits):
        """Cheapest self-serve plan for a monthly credit total, with extra credits up to the default cap."""
        best = None
        for name in ("Discovery", "Pro", "Startup", "Enterprise"):
            p = self.plans[name]
            if p["included"] >= credits:
                cost = p["monthly"]
            elif p["extra"] is not None and credits - p["included"] <= p["included"] * self.cap / 100:
                cost = p["monthly"] + (credits - p["included"]) / 10000 * p["extra"]
            else:
                continue
            if best is None or cost < best[1]:
                best = (name, cost)
        return best


def usd(x, cents=False):
    return f"${x:,.2f}" if cents or x != int(x) else f"${int(x):,}"


def n(x):
    return f"{int(x):,}"


def js(x):
    return str(int(x)) if x == int(x) else repr(x)


# ---------------------------------------------------------------- rules

def rules(S):
    D, P, St, E = (S.plan(k) for k in ("Discovery", "Pro", "Startup", "Enterprise"))
    disc_1k = D["monthly"] / D["included"] * 1000
    c100k, c1m, c5m = S.cheapest(100_000), S.cheapest(1_000_000), S.cheapest(5_000_000)
    mixed = 300_000 + 20_000 * S.rendered
    cmixed = S.cheapest(mixed)
    pro_to_200 = P["included"] + (200 - P["monthly"]) / P["extra"] * 10000
    r100k = S.cheapest(100_000 * S.rendered)
    rates = f"{usd(P['extra'], True)}, {usd(St['extra'], True)} and {usd(E['extra'], True)}"
    tier_js = lambda p, name, tail: f"['{name}', {js(p['monthly'])}, {p['included']}" + tail
    q = S.quotes
    plan_q = lambda *names: " ; ".join(S.plans[k]["row"] for k in names)
    R = []

    def rule(rid, files, key, claims, other=(), docs=()):
        R.append({"id": rid, "files": files, "key": key, "claims": claims, "other": list(other), "docs": list(docs)})

    def C(text, ok, basis):
        return (text, bool(ok), basis)

    # --- the cheapest page's description, also in its JSON-LD, data/pages.json and llms.txt
    for f in ("cheapest-web-scraping-api.html", "data/pages.json", "llms.txt"):
        rule(f"description:{f}", [f], "Scrapfly's $30 plan covers 100,000 basic requests a month", [
            C(f"Scrapfly's {usd(D['monthly'])} plan covers {n(100_000)} basic requests a month",
              c100k[0] == "Discovery" and D["included"] >= 100_000 * S.dc, plan_q("Discovery") + " ; " + q["dc"])])
    # --- cheapest-web-scraping-api.html
    rule("cheapest:answer", ["cheapest-web-scraping-api.html"], "is Scrapfly: its $30 Discovery plan", [
        C(f"for {n(100_000)} requests a month is Scrapfly: its {usd(D['monthly'])} Discovery plan includes {n(D['included'])} credits",
          True, plan_q("Discovery")),
        C(f"a basic request costs {S.dc} credit, about {usd(disc_1k, True)} per 1,000",
          abs(disc_1k - S.disc_card["per_1k"]) < 1e-9, f"{q['dc']} ; $30/200,000 = {disc_1k:.2f}/1k ; card: {q['disc_card']}"),
        C("JavaScript rendering costs 5 to 10 times more credits", 5 <= S.rendered <= 10, f"{q['rendered']} (6 is within 5 to 10)"),
    ], other=["$40", "75,000", "$19", "1"])
    rule("cheapest:table", ["cheapest-web-scraping-api.html"], "Scrapfly | $30/mo Discovery", [
        C(f"Scrapfly | {usd(D['monthly'])}/mo Discovery | {n(D['included'])} credits | {usd(disc_1k, True)}",
          S.disc_card["monthly"] == D["monthly"], plan_q("Discovery") + " ; card: " + q["disc_card"]),
        C(f"Free plan {n(S.free)} credits a month", True, q["free"])])
    rule("cheapest:rendered", ["cheapest-web-scraping-api.html"], "Scrapfly Discovery, $30 |", [
        C(f"Scrapfly Discovery, {usd(D['monthly'])} | {S.rendered} | {n(D['included'] // S.rendered)}", True,
          f"{q['rendered']} ; 200,000 // 6 = {D['included'] // S.rendered}")])
    rule("cheapest:residential", ["cheapest-web-scraping-api.html"], "for a residential request at Scrapfly", [
        C(f"{S.res} credits for a residential request at Scrapfly", True, q["res"])], other=["$40", "10", "25"])
    rule("cheapest:failed", ["cheapest-web-scraping-api.html"], "Scrapfly bills a captcha solve once started", [
        C("Scrapfly bills a captcha solve once started, but not failed scrapes", True, q["captcha"] + " ; " + q["captcha_billed"]),
        C(f"unless {S.fair[0]}% or more of your scrapes over {S.fair[1]} hours (minimum {n(S.fair[2])}) are blocked without its Unblocker",
          True, q["fair"])],
        other=["200", "404"])
    rule("cheapest:overage", ["cheapest-web-scraping-api.html"], "Overage. Scrapfly's Discovery plan", [
        C("Scrapfly's Discovery plan allows no extra credits and stops at its quota",
          D["extra"] is None and D["overflow"] == "quota cap" and S.disc_card["no_payg"], plan_q("Discovery") + " ; " + q["disc_stop"]),
        C("(Scrapfly pricing, checked Dec 3, 2026)", True, "citation")])
    rule("cheapest:sources", ["cheapest-web-scraping-api.html"], "Checked Dec 3, 2026: Scrapfly pricing", [
        C("Checked Dec 3, 2026: Scrapfly pricing.", True, "citation")])
    # --- index.html
    rule("index:answer", ["index.html"], "Among ScrapingBee, Scrapfly, ScrapingDog and ScraperAPI", [
        C(f"{n(100_000)} plain requests cost {usd(c100k[1])} to", c100k == ("Discovery", 30), f"cheapest for 100,000 credits: {c100k}")],
        other=["$19", "$49", "$99", "100,000", "80", "85"])
    rule("index:lowest", ["index.html"], "Lowest list price: Scrapfly", [
        C(f"Scrapfly, {usd(c100k[1])}/mo, for {n(100_000)} plain requests", c100k[0] == "Discovery", f"cheapest for 100,000 credits: {c100k}")],
        other=["$90", "1,000,000", "$90", "100,000", "$350", "1,000,000"])
    rule("index:summary", ["index.html"], "the lowest published paid-plan price is", [
        C(f"at {n(100_000)} plain requests a month the lowest published paid-plan price is {usd(c100k[1])}/month: Scrapfly – {c100k[0]} plan",
          True, f"cheapest for 100,000 credits: {c100k}")])
    rule("index:free-foot", ["index.html"], "Scrapfly's Free plan gives", [
        C(f"Scrapfly's Free plan gives {n(S.free)} credits every month, which also cover it, and unused credits don't roll over",
          True, q["free"]),
        C("(Scrapfly pricing, checked Dec 3, 2026)", True, "citation")], other=["1,000", "1,000"])
    rule("index:cap-foot", ["index.html"], "up to Scrapfly's cap on extra usage", [
        C(f"up to Scrapfly's cap on extra usage, {S.cap}% of a plan's monthly credits", True, q["cap"])])
    rule("index:table", ["index.html"], "Scrapfly | $30 (Discovery)", [
        C(f"Scrapfly | {usd(c100k[1])} ({c100k[0]}) | {usd(c1m[1])} ({c1m[0]})", True, f"cheapest: 100,000 -> {c100k}; 1,000,000 -> {c1m}")])
    rule("index:free-offers", ["index.html"], "Free offers: Scrapfly gives", [
        C(f"Scrapfly gives {n(S.free)} credits a month (Scrapfly pricing, checked Dec 3, 2026)", True, q["free"]),
        C("both with no credit card", True, q["no_card"])],
        other=["100", "1,000", "5,000", "7", "1,000"])
    rule("index:hands", ["index.html"], "The lowest plain-request price changes hands", [
        C(f"Scrapfly Discovery, {usd(D['monthly'])}, up to {n(D['included'])}", True, plan_q("Discovery")),
        C(f"Scrapfly Pro plus extra credits at {usd(P['extra'], True)} per 10,000, {usd(P['monthly'])} to $200, up to {n(pro_to_200)}",
          pro_to_200 - P["included"] <= P["included"] * S.cap / 100,
          f"{plan_q('Pro')} ; 1,000,000 + (200 - 100) / 3.50 x 10,000 = {pro_to_200:,.0f}, within the {S.cap}% cap")],
        other=["$19", "75,000", "$49", "250,000", "$90", "1,000,000", "$200", "3,000,000"])
    rule("index:mixed", ["index.html"], "Add up credits before you compare prices", [
        C(f"{n(mixed)} at Scrapfly", True, f"300,000 x 1 + 20,000 x {S.rendered} = {mixed:,}"),
        C(f"Scrapfly {cmixed[0]} at {usd(cmixed[1])}", True, f"cheapest for {mixed:,} credits: {cmixed} (Discovery allows no extra credits)")],
        other=["300,000", "20,000", "400,000", "500,000", "$90", "$99", "$149"])
    rule("index:credit", ["index.html"], "A credit buys different work at each vendor", [
        C(f"{S.rendered} at Scrapfly", True, q["rendered"])], other=["5", "10", "1"])
    rule("index:run-out", ["index.html"], "Scrapfly Discovery hard-caps at quota", [
        C("Discovery hard-caps at quota, while Pro and above switch to pay-as-you-go",
          D["overflow"] == "quota cap" and all(S.plans[k]["overflow"] == "pay-as-you-go" for k in ("Pro", "Startup", "Enterprise")),
          plan_q("Discovery", "Pro") + " ; " + q["payg"]),
        C(f"cap extra usage at {S.cap}% of monthly quota on non-custom plans by default", True, q["cap"] + " ; " + q["custom_nocap"]),
        C("Quotas reset at renewal on every plan, so unused credits don't roll over; upgrading from a paid plan to a larger "
          "self-serve one adds them to the new quota", True, q["rollover"]),
        C("(Scrapfly pricing, checked Dec 3, 2026)", True, "citation")])
    rule("index:summary-p", ["index.html"], "Browser rendering is off by default.", [
        C(f"Discovery allows {D['concurrency']} concurrent requests", True, plan_q("Discovery")),
        C(f"Pro, Startup and Enterprise allow {P['concurrency']}, {St['concurrency']} and {E['concurrency']}, then bill {rates} per 10,000 extra credits",
          True, plan_q("Pro", "Startup", "Enterprise")),
        C(f"A residential proxy is {S.res} credits", True, q["res"])],
        docs=["1MB", "3MB"])
    rule("index:dates", ["index.html"], "Prices come from vendor pages", [
        C("Scrapfly's Dec 3, 2026", True, "citation")])
    rule("index:sources", ["index.html"], "Checked Dec 3, 2026: Scrapfly pricing", [
        C("Checked Dec 3, 2026: Scrapfly pricing.", True, "citation")])
    rule("index:widget", ["index.html"], "{id: 'scrapfly'", [
        C(f"js: {S.rendered}", True, q["rendered"]),
        C(f"plain: 'A basic request costs {S.dc} credit.', rendered: '{S.rendered} credits per rendered request.'", True, q["dc"] + " ; " + q["rendered"]),
        C(f"extraNote: 'Extra usage is capped at {S.cap}% of monthly quota.'", True, q["cap"]),
        C(f"overLabel: 'Custom plans from {usd(S.custom_from)}', extraCap: {js(S.cap / 100)}", True, q["custom_from"] + " ; " + q["cap"]),
        C("tiers: [" + tier_js(D, "Discovery", "], ") + tier_js(P, "Pro", f", {js(P['extra'])}, 10000], ") +
          tier_js(St, "Startup", f", {js(St['extra'])}, 10000], ") + tier_js(E, "Enterprise", f", {js(E['extra'])}, 10000]]"),
          True, plan_q("Discovery", "Pro", "Startup", "Enterprise"))])
    # --- web-scraping-api-cost-per-1000-requests.html
    cp = "web-scraping-api-cost-per-1000-requests.html"
    k1m, k5m = c1m[1] / 1000, c5m[1] / 5000
    rule("cost:answer", [cp], "A web scraping API costs $0.30 to $0.49", [
        C(f"costs {usd(c100k[1] / 100, True)} to $0.49 per 1,000 basic requests if you make {n(100_000)} requests a month", True, f"cheapest for 100,000: {c100k}"),
        C("At 1,000,000 a month the range drops to $0.09 to $0.149", 0.09 <= k1m <= 0.149, f"Scrapfly at 1,000,000: {c1m} = {k1m:.3f}/1k, inside the range"),
        C("at 5,000,000 to $0.07 to $0.12", 0.07 <= k5m <= 0.12, f"Scrapfly at 5,000,000: {c5m} = {k5m:.3f}/1k, inside the range")])
    rule("cost:table", [cp], "Scrapfly | $0.30 (Discovery, $30)", [
        C(f"Scrapfly | {usd(c100k[1] / 100, True)} ({c100k[0]}, {usd(c100k[1])}) | {usd(k1m, True)} ({c1m[0]}, {usd(c1m[1])}) | "
          f"{usd(k5m, True)} ({c5m[0]}, {usd(c5m[1])})", True,
          f"cheapest: 100,000 -> {c100k}; 1,000,000 -> {c1m}; 5,000,000 -> {c5m} (Startup + {S.cap}% extra reaches only "
          f"{n(St['included'] * (1 + S.cap / 100))})")])
    rule("cost:one-credit", [cp], "ScraperAPI and Scrapfly charge", [
        C(f"Scrapfly charge {S.dc} credit unless you turn rendering on", True, q["dc"] + " ; " + q["js_add"])],
        other=["1", "5", "5"])
    rule("cost:startup", [cp], "Scrapfly's $250 Startup plan stops at", [
        C(f"Scrapfly's {usd(St['monthly'])} Startup plan stops at {n(St['included'])} credits, so {n(5_000_000)} requests land on its "
          f"{usd(c5m[1])} {c5m[0]} plan", c5m[0] == "Enterprise", plan_q("Startup", "Enterprise") + " ; " + q["cap"])],
        other=["$19", "75,000", "100,000", "$49", "250,000"])
    rule("cost:rendered", [cp], "Scrapfly | 6 (1 + 5)", [
        C(f"Scrapfly | {S.rendered} ({S.dc} + {S.js_add}) | {r100k[0]}, {usd(r100k[1])} ({n(100_000 * S.rendered)} used) | "
          f"{usd(r100k[1] / 100, True)}", S.dc + S.js_add == S.rendered, f"{q['js_add']} ; cheapest for 600,000 credits: {r100k}")])
    rule("cost:residential", [cp], "a Scrapfly residential request costs", [
        C(f"a Scrapfly residential request costs {S.res}", True, q["res"])], other=["5", "25", "10", "10", "25"])
    rule("cost:failed", [cp], "Scrapfly does not bill failed scrapes, except", [
        C("Scrapfly does not bill failed scrapes, except a captcha solve once started (Scrapfly pricing, checked Dec 3, 2026)",
          True, q["captcha"])], other=["200", "404"])
    rule("cost:overage", [cp], "Overage and custom plans.", [
        C(f"Scrapfly's Pro, Startup and Enterprise plans continue pay-as-you-go at {rates} per 10k extra credits, up to "
          f"{S.cap}% of the plan's monthly credits by default", True, plan_q("Pro", "Startup", "Enterprise") + " ; " + q["cap"]),
        C("(Scrapfly pricing, checked Dec 3, 2026)", True, "citation")])
    rule("cost:free", [cp], "Free credits. ScrapingBee offers", [
        C(f"Scrapfly's Free plan includes {n(S.free)} credits a month", True, q["free"]),
        C("(Scrapfly pricing, checked Dec 3, 2026)", True, "citation")], other=["1,000", "1,000"])
    rule("cost:sources", [cp], "Checked Dec 3, 2026: Scrapfly pricing", [
        C("Checked Dec 3, 2026: Scrapfly pricing.", True, "citation")])
    rule("cost:comment", [cp], "Extra credits are allowed up to", [
        C(f"Extra credits are allowed up to {S.cap}% of the included credits (Scrapfly's default cap", True, q["cap"])])
    rule("cost:calculator", [cp], '{ n: "Scrapfly"', [
        C(f'{{ n: "Scrapfly", js: {S.rendered}, t: [["Discovery", {js(D["monthly"])}, {D["included"]}], '
          f'["Pro", {js(P["monthly"])}, {P["included"]}, {js(P["extra"])}], ["Startup", {js(St["monthly"])}, {St["included"]}, {js(St["extra"])}], '
          f'["Enterprise", {js(E["monthly"])}, {E["included"]}, {js(E["extra"])}]] }}', True, plan_q("Discovery", "Pro", "Startup", "Enterprise"))])
    # --- web-scraping-apis-with-free-tier.html (the 19 Nov copy, Scrapfly lines corrected)
    ft = "web-scraping-apis-with-free-tier.html"
    rule("free:note", [ft], "This copy stays as it was on 19 Nov 2026, except Scrapfly", [
        C("except Scrapfly's free-plan lines, corrected on 3 Dec 2026", True, "citation")])
    rule("free:how-far", [ft], "Scrapfly Free plan |", [
        C(f"Scrapfly Free plan | {n(S.free)} credits a month | {n(S.free // S.dc)} a month | {S.free // S.rendered} a month "
          f"({S.rendered} credits each) | Monthly; unused credits don't roll over (checked 3 Dec 2026)", True,
          f"{q['free']} ; 1,000 // 6 = {S.free // S.rendered}")])
    rule("free:per-request", [ft], "Credits per request, read 15 Nov 2026", [
        C(f'Scrapfly billing docs ("{S.dc} + {S.js_add} = {S.rendered} credits" with rendering)', S.dc + S.js_add == S.rendered,
          q["js_add"] + " ; " + q["rendered"])],
        other=["1", "10", "5", "25", "1", "5", "5", "1", "5", "100", "20", "1", "1"])
    rule("free:ongoing", [ft], "Scrapfly | 1,000 credits every month", [
        C(f'Scrapfly | {n(S.free)} credits every month; the pricing page says "{q["free_renew"].rstrip(".")}" '
          f'(checked 3 Dec 2026) | No', True, q["free_renew"] + " ; " + q["no_card"])])
    rule("free:sources", [ft], "Sources (verified 11 Nov 2026)", [
        C("Scrapfly (checked 3 Dec 2026)", True, "citation")])
    return R


# ---------------------------------------------------------------- checks

def take(tokens, tok):
    if tok in tokens:
        tokens.remove(tok)
        return True
    return False


def check_units(S, units, R, out):
    used = set()
    for rel, kind, text in units:
        if rel == "data/vendors.json":
            continue
        work = text
        dates = DATE_RE.findall(work)
        mine = [r for r in R if rel in r["files"] and r["key"] in text]
        if not mine and not NUM_RE.search(DATE_RE.sub(" ", work)):
            out.append(("PASS", "unit", f"{rel} [{kind}]: no figure besides dates {dates}: {text[:90]}"))
            continue
        if len(mine) != 1:
            out.append(("FAIL", "unit", f"{rel} [{kind}]: {len(mine)} rules cover this unit; it carries figures: {text[:160]}"))
            continue
        r = mine[0]
        used.add(r["id"])
        for ctext, ok, basis in r["claims"]:
            if ctext in work and ok:
                work = work.replace(ctext, " ", 1)
                out.append(("PASS", r["id"], f"site: {ctext!r}\n        source: {basis}"))
            else:
                why = "computed check false" if ctext in work else "not on the page"
                out.append(("FAIL", r["id"], f"{why}: expected {ctext!r}\n        source: {basis}\n        unit: {text[:300]}"))
        work = DATE_RE.sub(" ", work)
        tokens = [t.rstrip(",") for t in NUM_RE.findall(work)]
        for d in r["docs"]:
            if take(tokens, d):
                out.append(("NOTE", r["id"], f"{d}: from Scrapfly's billing docs, not on the pricing page, not re-checked by ct-006"))
            else:
                out.append(("FAIL", r["id"], f"billing-docs figure {d} named in the rule is missing"))
        for o in r["other"]:
            if not take(tokens, o):
                out.append(("FAIL", r["id"], f"figure {o} named as another vendor's is missing; the rule is stale"))
        if tokens:
            out.append(("FAIL", r["id"], f"unclassified figures {tokens} in: {text[:300]}"))
        elif r["other"]:
            out.append(("PASS", r["id"], f"other vendors' figures, not Scrapfly's, not checked: {r['other']}"))
        for sent in re.split(r"(?<=[.;])\s+", text):
            if re.search(r"Scrapfly|Discovery", sent):
                for bad in FORBIDDEN:
                    if bad.lower() in sent.lower():
                        out.append(("FAIL", r["id"], f"corrected wording {bad!r} still in: {sent}"))
    for r in R:
        if r["id"] not in used:
            out.append(("FAIL", r["id"], f"no published unit matched the rule key {r['key']!r}"))


# ---------------------------------------------------------------- wording
# Every Scrapfly sentence this branch adds or rewords (one not found, word for word, among BASE's Scrapfly sentences of
# the same file) is read against the saved page: each content word, and each pair of adjacent content words, must occur
# there. Stop words, figures and dates are set aside and words are cut to a crude stem first, so "credits"/"credit" and
# "stops"/"stop" match; a hyphenated word stays one word, so the page's "time-limited" does not supply "time limit".
# A word or pair not on the page passes only inside a declared paraphrase (PARAPHRASES: the site's clause and the saved
# words it restates, which the check finds in the page text) or the site's citation wording (SITE_WORDING); anything else
# fails. The rule reads words, not meaning: "no" and "not" are stop words, so a flipped negation is caught by the exact
# claim texts in rules(), not here. Sentences unchanged since BASE are counted, not read: their figures are checked above.

STOP = frozenset("""a an the and or nor of to in on at by for with from as is are was be been being it its this that these
those than then so but if do does did any each every per up into via also only which who what when where while there their
they them you your our we us can could may might will would should has have had no not""".split())
CONTRACTIONS = (("don't", "do not"), ("doesn't", "does not"), ("isn't", "is not"), ("aren't", "are not"),
                ("can't", "can not"), ("won't", "will not"), ("didn't", "did not"))
WORD_RE = re.compile(r"[a-z]+(?:-[a-z]+)*")
BREAK_RE = re.compile(r"(?<=[.;:!?])\s+|\s*\|\s*|[(),\[\]{}\"“”·]|\s[–—]\s|\s-\s|\n")
SCRAPFLY_SENT = re.compile(r"Scrapfly|\bDiscovery\b|\bUnblocker\b")
FAIR = "when 30% or more of an account's scrapes over the last 24 hours (on at least 1,000 scrapes)"
# (the site's clause, the saved words it restates): the saved words must be in the page text (spacing aside)
PARAPHRASES = (
    ("$30/mo Discovery", "| Discovery | $30 |"),
    ("Free plan 1,000 credits", "The Free plan gives 1,000 credits"),
    ("captcha solve once started", "except a captcha whose solve has started"),
    ("captcha solve, once started, is", "A captcha whose solve has started (a solve_captcha step's or the Unblocker's) is billed its price"),
    ("unless 30% or more of your scrapes over 24 hours (minimum 1,000)", FAIR),
    ("unless 30% or more of at least 1,000 scrapes over 24 hours", FAIR),
    ("Discovery plan allows no extra credits", "| Discovery | $30 | 200,000 | not allowed |"),
    ("cap extra usage at 50% of monthly quota", "Pay-as-you-go is capped at **50% of the monthly quota** by default"),
    ("on non-custom plans by default", "Custom plans have no such cap."),
    ("then suspend the account until renewal or upgrade",
     "Past that, the account is suspended and API requests are refused until renewal or upgrade"),
    ("Quotas reset at renewal on every plan", "Quotas reset at renewal, on every plan"),
    ("upgrading from a paid plan to a larger self-serve one",
     "The exception is an upgrade: the unused credits of the plan you leave are added to the quota of the new one, except "
     "when you leave the Free plan or move to a custom plan."),
    ("adds them to the new quota", "the unused credits of the plan you leave are added to the quota of the new one"),
    ("does not bill failed scrapes", "Failed scrapes are not billed (Scrape Failed Protection)"),
    ("protection is disabled and failed scrapes are billed if too many are blocked without its Unblocker",
     FAIR + " are blocked by the website without the Unblocker, failed scrapes are billed"),
    ("plans continue pay-as-you-go at", "**Pro, Startup and Enterprise** switch to pay-as-you-go at the plan's extra rate per 10k credits"),
    ("up to 50% of the plan's monthly credits by default", "up to 50% of your monthly quota by default"),
    ("basic request", "Scrape on a datacenter IP"),
    ("datacenter proxy", "Scrape on a datacenter IP"),
    ("both with no credit card", "No credit card required"),
)
# (the site's own wording, why it is not a statement of Scrapfly's terms)
SITE_WORDING = (
    ("Scrapfly pricing, checked", "citation: the link to the saved page, and its check date"),
    ("Scrapfly billing docs", "citation: link text naming Scrapfly's billing docs, which the page links"),
    ("Its billing docs", "attribution to Scrapfly's billing docs, which the page links for the cap"),
    ("its docs say that", "attribution to Scrapfly's billing docs"),
    ("the pricing page says", "attribution to the saved page, quoted word for word after it"),
    ("which also cover it", "the site's own sum: the footnote's volume of plain requests, at 1 credit each"),
    ("This copy stays as it was on 19 Nov 2026, except Scrapfly's free-plan lines, corrected on 3 Dec 2026, and is not "
     "listed in search.", "the page's note about itself"),
    ("Free offers:", "the paragraph's label"),
    ("ScrapingDog a 100-credit free plan", "ScrapingDog's offer, not Scrapfly's"),
    ("ScrapingBee offers 1,000 free API credits", "ScrapingBee's offer, not Scrapfly's"),
)


def stem(w):
    if len(w) > 4 and w.endswith(("ies", "ied")):
        w = w[:-3] + "y"
    elif len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 3 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("es") and w[-3] in "sxz":
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "ls":
        w = w[:-1]
    if len(w) > 2 and w.endswith("e"):
        w = w[:-1]
    return w


def word_segments(text):
    """Content-word stems per segment; segments break at sentence ends, table cells, brackets, quotes and other vendors."""
    t = DATE_RE.sub(" | ", text.replace("’", "'").replace("‘", "'"))
    t = NUM_RE.sub(" ", t)
    for v in OTHER_VENDORS + ("Scrapfly",):
        t = t.replace(v, " | ")
    t = t.lower()
    for a, b in CONTRACTIONS:
        t = t.replace(a, b)
    t = re.sub(r"'s\b", "", t)
    return [[(stem(w), w) for w in WORD_RE.findall(seg) if w not in STOP] for seg in BREAK_RE.split(t)]


def scrapfly_sentences(units, record):
    """What the site says about Scrapfly: sentences naming it (all of a unit that starts with it or sits under its
    heading), the string literals and comments of its script entries, and its vendors.json note."""
    for rel, kind, text in units:
        if rel == "data/vendors.json":
            continue
        if kind == "script":
            if text.lstrip().startswith("//"):
                yield rel, kind, text.lstrip()[2:]
            for m in re.finditer(r"'([^'\\]*)'|\"([^\"\\]*)\"", text):
                s = m.group(1) or m.group(2) or ""
                if len(s.split()) > 1:
                    yield rel, kind, s
            continue
        whole = SCRAPFLY_SENT.match(text) or re.search(r"under '[^']*Scrapfly", kind)
        for sent in re.split(r"(?<=[.;!?])\s+|\s*·\s*", text):   # a sources line's items are split at its dots
            if whole or SCRAPFLY_SENT.search(sent):
                yield rel, kind, sent
    for sent in re.split(r"(?<=[.;!?])\s+", record.get("note", "")):
        yield "data/vendors.json", "note", sent


def base_text(rel):
    """A file as it was at BASE, from the repository this script lives in ('' if it did not exist)."""
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run(["git", "-C", repo, "show", f"{BASE}:{rel}"], capture_output=True, encoding="utf-8", timeout=60)
    return r.stdout if r.returncode == 0 else ""


def base_sentences(rels):
    units, record = [], {}
    for rel in rels:
        text = base_text(rel)
        if not text:
            continue
        for kind, t in site_units.units_from_text(rel, text):
            if site_units.is_scrapfly(kind, t):
                units.append((rel, kind, t))
    vj = base_text("data/vendors.json")
    if vj:
        record = next(v for v in json.loads(vj)["vendors"] if v.get("id") == "scrapfly")
    return {(rel, sent) for rel, _, sent in scrapfly_sentences(units, record)}


def cut(text, phrase):
    """Replace a declared phrase, as whole words, by a segment break; return (new text, found)."""
    pat = re.compile(r"(?<![A-Za-z])" + re.escape(phrase) + r"(?![A-Za-z])", re.I)
    return pat.subn(" | ", text)[0], bool(pat.search(text))


def check_wording(S, units, record, out):
    page = S.a + "\n" + S.b
    words, pairs = set(), set()
    for seg in word_segments(page):
        stems = [s for s, _ in seg]
        words.update(stems)
        pairs.update(zip(stems, stems[1:]))
    flat = " ".join(page.split())
    for site, saved in PARAPHRASES:
        ok = " ".join(saved.split()) in flat
        out.append(("PASS" if ok else "FAIL", "wording:paraphrase",
                    f"site {site!r} restates the saved words {saved!r}" + ("" if ok else " (NOT ON THE PAGE)")))
    sents = list(scrapfly_sentences(units, record))
    base = base_sentences(sorted({rel for rel, _, _ in sents}))
    used, nread, nsame = set(), 0, 0
    for rel, kind, sent in sents:
        if (rel, sent) in base:
            nsame += 1
            continue
        nread += 1
        rest = sent
        for site, _ in tuple(PARAPHRASES) + tuple(SITE_WORDING):
            rest, found = cut(rest, site)
            if found:
                used.add(site)
        bad = []
        for seg in word_segments(rest):   # (stem, the site's word); failures print the site's words
            bad += [w for s, w in seg if s not in words]
            bad += [f"{a[1]} {b[1]}" for a, b in zip(seg, seg[1:]) if (a[0], b[0]) not in pairs]
        out.append(("FAIL" if bad else "PASS", "wording",
                    (f"{rel} [{kind}]: not on the saved page: {bad}\n        sentence: {sent[:300]}" if bad else
                     f"{rel}: {sent[:160]}")))
    for site, _ in tuple(PARAPHRASES) + tuple(SITE_WORDING):
        if site not in used:
            out.append(("FAIL", "wording:stale", f"declared {site!r} is in no sentence this branch wrote"))
    out.append(("PASS", "wording", f"{nread} Scrapfly sentences written by this branch read word by word against the saved "
                f"page; {nsame} unchanged since {BASE[:7]} counted, not read"))


def check_vendors(S, root, record, out):
    D = S.plans
    want = []
    for name in ("Discovery", "Pro", "Startup", "Enterprise"):
        p = D[name]
        t = {"name": name, "monthly_usd": int(p["monthly"]), "included": p["included"]}
        if p["extra"] is not None:
            t.update(overage_usd=p["extra"] if p["extra"] != int(p["extra"]) else int(p["extra"]), overage_per=10000)
        want.append(t)
    got = record.get("tiers")
    out.append(("PASS" if got == want else "FAIL", "vendors.json:tiers",
                f"site: {json.dumps(got)}\n        source: {json.dumps(want)} from {' ; '.join(D[k]['row'] for k in ('Discovery', 'Pro', 'Startup', 'Enterprise'))}"))
    for key, val, basis in (("js_credits_per_request", S.rendered, S.quotes["rendered"]), ("verified", CHECK_DATE, "check date"),
                            ("source_url", "https://scrapfly.io/pricing", "the page saved")):
        out.append(("PASS" if record.get(key) == val else "FAIL", f"vendors.json:{key}", f"site: {record.get(key)!r}  source: {val!r} ({basis})"))
    note = record.get("note", "")
    for ctext, basis in ((f"costs {S.dc} credit", S.quotes["dc"]),
                         (f"rendering makes it {S.rendered} credits and a residential request {S.res}", S.quotes["rendered"] + " ; " + S.quotes["res"]),
                         ("Failed scrapes are not billed (a captcha solve, once started, is)", S.quotes["captcha"] + " ; " + S.quotes["captcha_billed"]),
                         (f"unless {S.fair[0]}% or more of at least {n(S.fair[2])} scrapes over {S.fair[1]} hours are blocked without the Unblocker",
                          S.quotes["fair"])):
        out.append(("PASS" if ctext in note else "FAIL", "vendors.json:note", f"site: {ctext!r}\n        source: {basis}"))
    left = [t.rstrip(",") for t in NUM_RE.findall(note)]
    for t in (str(S.dc), str(S.rendered), str(S.res), f"{S.fair[0]}%", n(S.fair[2]), str(S.fair[1])):
        take(left, t)
    out.append(("PASS" if not left else "FAIL", "vendors.json:note", f"unclassified figures in the note: {left}"))
    # against BASE (main when ct-006 branched): only the Scrapfly record may differ
    with open(os.path.join(root, "data/vendors.json"), encoding="utf-8") as f:
        now = json.load(f)
    base = json.loads(base_text("data/vendors.json"))
    same_top = {k: v for k, v in now.items() if k != "vendors"} == {k: v for k, v in base.items() if k != "vendors"}
    others_same = len(now["vendors"]) == len(base["vendors"]) and all(
        a == b for a, b in zip(now["vendors"], base["vendors"]) if a.get("id") != "scrapfly")
    out.append(("PASS" if same_top and others_same else "FAIL", "vendors.json:scope",
                f"against {BASE[:7]}: top-level fields unchanged {same_top}; every other vendor record unchanged {others_same}"))
    old = next(v for v in base["vendors"] if v.get("id") == "scrapfly")
    changed = sorted(k for k in set(old) | set(record) if old.get(k) != record.get(k))
    out.append(("PASS" if set(changed) <= {"tiers", "verified", "note"} else "FAIL", "vendors.json:scope",
                f"Scrapfly record fields changed against {BASE[:7]}: {changed}"))


def check_code(root, out, texts=None):
    for rel, lit, why in (
            ("index.html", "need - t[2] <= t[2] * cap", "home widget allows extra credits only up to the cap"),
            ("index.html", "cap = v.extraCap === undefined ? EXTRA_CAP : v.extraCap", "home widget reads Scrapfly's extraCap"),
            ("web-scraping-api-cost-per-1000-requests.html", "else if (t[3] && credits - t[2] <= t[2] * 0.5)", "calculator allows extra credits only up to 50%")):
        text = texts.get(rel) if texts else None
        if text is None:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                text = f.read()
        out.append(("PASS" if lit in text else "FAIL", f"code:{rel}", f"{why}: {lit!r}"))
    # The calculator's cap condition applies to any row with a 4th element (an extra-credit rate): only Scrapfly's may.
    rel = "web-scraping-api-cost-per-1000-requests.html"
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        text = f.read()
    block = text[text.index("var V = ["):]
    block = block[:block.index("];")]
    rated = {}
    for entry in re.split(r"\{\s*n:\s*", block)[1:]:
        name = re.match(r'"([^"]+)"', entry).group(1)
        tiers = re.findall(r'\[\s*"[^"]+"\s*,([^\[\]]*)\]', entry)
        rated[name] = sum(1 for t in tiers if t.count(",") >= 2)
    bad = {k: v for k, v in rated.items() if k != "Scrapfly" and v}
    out.append(("PASS" if not bad and rated.get("Scrapfly") == 3 else "FAIL", f"code:{rel}",
                f"rows with an extra-credit rate per vendor (only Scrapfly's Pro, Startup, Enterprise may have one): {rated}"))


def run(root, plant=False, source=None):
    S = Source(source or os.path.join(root, SOURCE))
    out = []
    # the source itself
    out.append(("PASS" if "5.00" not in S.text else "FAIL", "source", "no \"5.00\" anywhere in the saved page (the old Discovery rate)"))
    for k in ("free", "no_card", "rollover", "free_renew", "disc_stop", "payg", "cap"):
        out.append(("PASS", "source", f"{k}: {S.quotes[k]}"))
    dc = S.disc_card
    out.append(("PASS" if (dc["monthly"], dc["included"], dc["no_payg"]) == (S.plans["Discovery"]["monthly"], S.plans["Discovery"]["included"], True)
                and S.plans["Discovery"]["extra"] is None else "FAIL",
                "source", f"part B's Discovery card agrees with part A's table: {S.quotes['disc_card']}"))
    units, files, _ = site_units.scrapfly_units(root)
    record = json.loads(next(t for rel, k, t in units if rel == "data/vendors.json"))
    texts = None
    if plant:
        units = [(rel, k, t.replace("1,000 credits a month", "1,000 credits") if rel == "cheapest-web-scraping-api.html" else t)
                 for rel, k, t in units]
        units = [(rel, k, t + " Scrapfly adds 7 bonus credits." if t.startswith("ScraperAPI and ScrapingBee also list") else t)
                 for rel, k, t in units]
        units = [(rel, k, t.replace("1,000 credits every month; the pricing page says",
                                    "1,000 credits every month, with no time limit; the pricing page says")
                  if rel == "web-scraping-apis-with-free-tier.html" else t) for rel, k, t in units]
        record["tiers"][0].update(overage_usd=5, overage_per=10000)
    R = rules(S)
    check_units(S, units, R, out)
    check_wording(S, units, record, out)
    check_vendors(S, root, record, out)
    check_code(root, out, texts)
    return out, len(files), len(units), len(R)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    root = sys.argv[1]
    plant = "--plant" in sys.argv[2:]
    source = sys.argv[sys.argv.index("--source") + 1] if "--source" in sys.argv else None
    out, nfiles, nunits, nrules = run(root, plant, source)
    for status, rid, msg in out:
        print(f"{status:4} {rid}: {msg}")
    fails = [o for o in out if o[0] == "FAIL"]
    passes = sum(1 for o in out if o[0] == "PASS")
    notes = sum(1 for o in out if o[0] == "NOTE")
    print(f"\nSUMMARY: {nfiles} published files, {nunits} Scrapfly units, {nrules} rules: {passes} pass, {notes} note, {len(fails)} fail")
    if plant:
        caught = [any("cheapest:table" == f[1] for f in fails), any("unclassified figures ['7']" in f[2] for f in fails),
                  any(f[1] == "vendors.json:tiers" for f in fails),
                  any(f[1] == "wording" and "'time limit'" in f[2] for f in fails)]
        print(f"PLANT: {sum(caught)} of 4 planted errors caught (free plan 'a month' dropped, unclassified figure, "
              f"Discovery overage, 'with no time limit' back in the free-tier row)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
