# ct-006 hand-off (Scrapfly lines from Scrapfly's own pricing page, SAN-206)

Worktree: .claude/worktrees/ct-006, branch worktree-ct-006 (from main 85925d9). No push (manager merges).
Record of findings, changes, checks and review: ct-006/README.md.

## State: done, reviewed, reported to the manager
- Source: sources/2026-12-03-scrapfly-pricing.txt (pricing + pricing.md, 2026-12-03 00:48 UTC, no account).
- Three points all confirmed by the page (quotes in ct-006/README.md).
- check: `python -I ct-006/check_scrapfly.py .` -> 115 pass, 2 note (1MB/3MB billing docs), 0 fail;
  --plant 3/3 caught; main's pages 42 fail. calc_probe.mjs: same Scrapfly prices as main up to the 50% cap.
- Repo checks: firecrawl summary/check PASSED; test_no_counter --no-browser 10/10; md-009 gate findings as main
  (cheapest 8,986 px both; cost page 8,556 -> 8,709 px, +"50%" untraced in stored facts; home 10,982 -> 11,035 px,
  too_long pre-existing).
- Review: round 1 PASS; delta FAIL on one clause, fixed, PASS; fresh reviewer on main..HEAD PASS; its delta PASS.

## Attempts
- check run 1: 7 "unmatched rule" fails (date-only units skipped before rules) -> order fixed (1 miss).
- cheapest page height: 9,013 px twice (longer Overage bullet; then captcha clause) -> shortened (2 misses).
- failed-scrape sentence: shortened wording implied scrape billing (reviewer) -> reviewer's wording (1 miss).
- tar read "F:" as a host -> --force-local (1 miss).

## For the manager's report
- content-autopilot published/*/facts.json still carry Scrapfly "5.00" (STOP in place; other repo, untouched).
- Not changed: vendors.json top-level `updated`, freshness stamps, sitemap lastmod (other vendors not re-checked).
- Beyond the email's three points: calculator 50% cap, captcha exception, vendors.json note, _config.yml excludes.
- Dates follow each page's style: "Dec 3, 2026" on index/cheapest/cost pages, "3 Dec 2026" on the free-tier page.
