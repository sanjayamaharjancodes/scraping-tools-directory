# ct-006 hand-off (Scrapfly lines from Scrapfly's own pricing page, SAN-206)

Worktree: .claude/worktrees/ct-006, branch worktree-ct-006 (from main 85925d9). No push (manager merges).

## Done
- Fetched https://scrapfly.io/pricing and /pricing.md on 2026-12-03 00:48 UTC (curl, no account). Raw copies in
  F:/Lab/ct-006-tmp/ (scratch, delete at the end). Source text: sources/2026-12-03-scrapfly-pricing.txt, made by
  ct-006/extract_source.py (header carries both SHA-256s).
- Findings, page quotes (FAQ "Do unused credits roll over?" / "Is the free tier time-limited?" and pricing.md):
  1. Free: "1,000 API credits every month, renewed each month; unused credits do not roll over", "No credit card required". CONFIRMED.
  2. Paid quotas: "Quotas reset at renewal, on every plan, the Free plan included. The exception is an upgrade: the unused
     credits of the plan you leave are added to the quota of the new one, except when you leave the Free plan or move to a
     custom plan." CONFIRMED (with the two exceptions).
  3. Discovery: pricing.md plan table "Discovery | $30 | 200,000 | not allowed | 5 | quota cap"; "Free and Discovery stop at
     their quota: calls are refused until the next billing period, or an upgrade." No "$5.00" anywhere. CONFIRMED.

## Lines to correct (no build script: pages are hand-written; widgets.js reads data/vendors.json in the browser)
- data/vendors.json: Discovery overage_usd 5 / overage_per 10000 -> removed; Scrapfly verified -> 2026-12-03.
- index.html: cw-free footnote (renewal), "Free offers" (on signup), "$5.00 per 10,000 ... we treat it as capped",
  credits-run-out bullet ("don't say whether unused credits roll over"), sources line.
- cheapest-web-scraping-api.html: Overage bullet ($5.00), table Free option (bare "1,000 credits"), sources line.
- web-scraping-apis-with-free-tier.html (frozen 19 Nov copy, noindex): two Scrapfly rows + sources.
- web-scraping-api-cost-per-1000-requests.html: Free credits bullet (maybe).
- data/pages.json: nothing contradicted. _config.yml: exclude sources/ and ct-006/.

## Status (site edits done, checks green; see ct-006/README.md for the record)
- check_scrapfly.py: 113 pass / 2 note / 0 fail; --plant 3/3 caught; main's pages 36 fail.
- Attempts: check run 1 had 7 "unmatched rule" fails (date-only units skipped before rules; fixed order).
  Gate run 1: cheapest page 9,013 px > 9,000 cap (longer Overage bullet); wording tightened, back to 8,986 px.
  tar "F:" read as a host: --force-local.
- Next: fresh reviewer subagent (diff + source file only), then report DONE to manager. Delete F:/Lab/ct-006-tmp.
- Report: content-autopilot published/*/facts.json still hold Scrapfly "5.00" (STOP in place; other repo, untouched).
