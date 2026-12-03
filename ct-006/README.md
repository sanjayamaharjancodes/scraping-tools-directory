# ct-006: Scrapfly's lines corrected from Scrapfly's own pricing page (Linear SAN-206)

Scrapfly wrote on 30 Nov that the site understates its Free plan and lists a Discovery rate that no longer exists.
Each claim was checked against the vendor's page, never the email: https://scrapfly.io/pricing and its Markdown
version https://scrapfly.io/pricing.md, fetched 2026-12-03 00:48 UTC with no account. The text is saved in
`sources/2026-12-03-scrapfly-pricing.txt` by `extract_source.py`; the file header records both SHA-256 hashes.
`_config.yml` keeps `sources/` and `ct-006/` out of the Pages build.

## What the page says (exact words)

1. **Free plan: 1,000 credits every month, no card, no rollover. Confirmed.** pricing.md: "**1,000 API credits every
   month**, renewed each month; unused credits do not roll over" and "No credit card required". FAQ: "The Free plan
   gives 1,000 credits every month, no card required, every product usable. The credits renew each month and do not
   roll over."
2. **Paid quotas reset at renewal; only an upgrade carries credits over. Confirmed, with two exceptions.** FAQ "Do
   unused credits roll over?": "No. Quotas reset at renewal, on every plan, the Free plan included. The exception is
   an upgrade: the unused credits of the plan you leave are added to the quota of the new one, except when you leave
   the Free plan or move to a custom plan."
3. **The $5.00 per 10,000 Discovery rate is gone; Discovery stops at its quota. Confirmed.** pricing.md plan table:
   "| Discovery | $30 | 200,000 | not allowed | 5 | quota cap |" and "**Free and Discovery** stop at their quota: calls
   are refused until the next billing period, or an upgrade." The Discovery card says "No pay-as-you-go". "5.00"
   appears nowhere in the saved page.

## What changed

| File | Scrapfly lines |
|---|---|
| `data/vendors.json` | Discovery's `overage_usd: 5` and `overage_per` removed; `verified` 2026-11-08 to 2026-12-03; the note's failed-scrape rule completed |
| `index.html` | widget footnote (renewal), "Free offers" (on signup), Discovery $5.00 sentence, credits-run-out bullet (rollover), check dates |
| `cheapest-web-scraping-api.html` | Free option "1,000 credits a month", Overage bullet ($5.00), failed scrapes (the started-captcha exception was missing), sources line |
| `web-scraping-api-cost-per-1000-requests.html` | Free credits "a month"; failed scrapes (captcha exception); calculator and Overage bullet now stop extra credits at the page's 50% default cap, as the home widget already did (only Scrapfly's rows carry an extra-credit rate in that calculator); sources line |
| `web-scraping-apis-with-free-tier.html` | the 19 Nov copy: both Scrapfly rows (were "on signup", "Not stated", and a quote no longer on the page), its source, and the note box now names the 3 Dec correction |

The failed-scrape lines and the "by default" on the home page's 50% cap came from the review (below): the page says
"Failed scrapes are not billed (Scrape Failed Protection), except a captcha whose solve has started", and the site
named only the fairness rule.

Unchanged: `data/pages.json` and `llms.txt` (their Scrapfly line, "$30 plan covers 100,000 basic requests", still
matches). The top-level `updated` in `data/vendors.json` and each page's freshness stamp and sitemap `lastmod` stay as
they were, because the other vendors' figures were not re-checked. Figures from Scrapfly's billing docs (1MB, 3MB
on the home page) are not on the pricing page and were not re-checked.

## Checks

- `python -I ct-006/check_scrapfly.py .`: expected values are read from the saved source and derived figures are
  recomputed. Every Scrapfly unit on the published site is covered, and every number in it is accounted for.
  Result: 54 units, 42 rules, 160 pass, 2 notes (1MB, 3MB), 0 fail, exit 0. One of the passes asserts that only
  Scrapfly's rows in the cost-per-1,000 calculator carry an extra-credit rate, so the new cap condition touches no
  other vendor.
- Wording rule (added in the manager's rework): every Scrapfly sentence this branch adds or rewords is checked against
  the saved page. A sentence counts as rewritten when it differs from 85925d9, main when ct-006 branched, which stays
  fixed after a merge.
  - **What it checks:** each content word, and each pair of adjacent content words, must occur on the page. A
    hyphenated word stays whole, so the page's "time-limited" does not supply "time limit".
  - **Allowed exceptions:** 20 declared paraphrases, each the shortest site clause next to the saved words it
    restates (the check finds those words on the page), and 10 pieces of the site's own wording (citations,
    attributions, the free-tier page's note about itself, other vendors' clauses).
  - **Result:** 24 sentences read, all pass; 53 sentences unchanged since 85925d9 are counted, not read.
  - **Limit:** it reads words, not meaning. "No" and "not" are stop words, so a flipped negation is caught by the
    exact claim texts, not by this rule.
- `--plant`: 4 of 4 planted errors caught, exit 1. The fourth puts "with no time limit" back in the free-tier row, and
  the wording rule fails it on its own line: "not on the saved page: ['time limit']". On main's pages (`--source` with
  the same file): 72 fails, exit 1 (the 42 before, plus 30 wording-rule fails, its declarations matching nothing there).
- `node ct-006/calc_probe.mjs <page>` runs the cost-per-1,000 calculator against a stubbed page. Main and this branch
  print the same Scrapfly price at every volume up to Enterprise's cap (8,250,000 credits). Above it, at 9,000,000
  and 12,000,000 basic and 1,500,000 rendered, main showed "Enterprise + overage", which the page does not allow by
  default; this branch shows "no published plan this large".
- `scripts/firecrawl_benchmark.py summary` and `check ... index.html methodology.html`: CHECK PASSED.
  `ct-005/test_no_counter.py --no-browser`: 10 of 10, ALL PASS.
- `md-009/run_gate.py` (content-autopilot gate), main's page compared with this branch's. Cheapest page: the same 6
  failing findings (six md-009 facts fetched 22 Nov, older than the gate's 3 days) and 8,986 px tall on both (the
  cap is 9,000; two longer drafts reached 9,013 and were shortened). Home page: the same 8 failing findings with the
  same messages, except the height; its `too_long` was already failing on main, and the page went from 10,982 to
  11,035 px (12.2 to 12.3 phone screens). A duplicate Discovery sentence was removed to keep this small. The
  cost-per-1,000 page went from 8,556 to 8,709 px, under the 9,000 cap. It shows no JavaScript errors, and the
  calculator interaction passes (8 states). The one new finding there is `untraced_number: 50%`: the gate's stored
  facts for that page predate the cap sentence, and the check above traces 50% to the saved page. Both runs also warn that the gate's stored 5 Nov
  Scrapfly fact expects "5.00", which the live pricing page no longer shows. That is a second, live confirmation of
  point 3, and it means content-autopilot's stored facts (outside this repo, paused by STOP) still carry the old rate.

## Review

A fresh reviewer read only the site diff and the saved source. Verdict: **PASS**. Every changed Scrapfly statement
matched the source, no other vendor's fact changed, and no superlatives were added. Points it raised and what was done:
- Missed contradiction: failed scrapes, where the site named only the fairness rule. Fixed on both pages.
- "no time limit" had been dropped from the free-tier row, though the FAQ still says the tier is not time-limited.
  Restored.
- The home page's 50% cap lacked "by default". Added.
- Two citation details were tidied: the link text now reads "Scrapfly pricing", and a semicolon separates the two
  dates. The widget footnote again says the free credits cover the volume.
- Not changed: the cheapest page's "The widget does not model overage at any vendor" is about that page's own
  widget (widgets.js), which does not model overage. The home page has its own widget.
The changes made after the review went back to the same reviewer as a diff. Verdict: FAIL on one clause, PASS on the
other five. The shortened cheapest-page sentence ("does not bill failed scrapes unless a captcha solve has started")
implied that the scrape itself is billed, but the page bills only the captcha. It now reads, in the reviewer's
wording, "Scrapfly bills a captcha solve once started, but not failed scrapes unless 30% or more of your scrapes over
24 hours (minimum 1,000) are blocked without its Unblocker." Final check of that line: PASS (only the Scrapfly
sentence changed, and all four fairness conditions are kept).

Because rounds 2 and 3 went to the reviewer already briefed on the work, a new reviewer read the cumulative site diff
(`main..HEAD`, 10 lines of context) with the round-1 brief unchanged. Verdict: **PASS**, 24 items, every Scrapfly
statement matching the source. Of its observations, three were acted on:
- Scrapfly's `data/vendors.json` note, now stamped 3 Dec, gave an incomplete failed-scrape rule. It now names the
  captcha exception and the 1,000-scrape minimum, and its billing-docs URL gave way to the pricing page, which states
  each of its figures.
- The free-tier "How far" row carries its own date.
- The cost page's sources line no longer opens with "All checked Nov 10".
The same reviewer then checked that delta and returned **PASS**: every figure left in the note is supported by the
pricing page alone, and only Scrapfly's lines and citations changed.

Left as they are: "by default" in the home page sentence that cites the billing docs, which the pricing page itself
supports and points to; the free-tier page's 11 Nov hero stamp, which its note box explains; and ScraperAPI's renewal
wording, which is another vendor's line.

## Manager rework, round 1

The manager accepted everything else. Two changes followed:
- **"with no time limit" dropped** from the free-tier row's "Ongoing" cell, as instructed. The page's own words are the
  FAQ's "Is the free tier time-limited? No." (lines 783 and 911 of the saved text); a search for "time limit" misses
  them because of the hyphen. This reverses the round-1 "Restored" above; the manager can put it back.
- **Wording rule added** to `check_scrapfly.py` (see Checks), with its own planted case. The vendors.json scope check
  now also compares against 85925d9 rather than `main`, for the same reason: after a merge, `main` already holds
  these changes.

The reviewers' PASS verdicts predate this three-word deletion.
