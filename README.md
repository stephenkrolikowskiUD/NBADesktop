# NBA DFS Dashboard

## Game pages (2026-11-20)

Visual cleanup: signals are grouped once per player and then by market, with roster headshots (initials fallback), team matchups, and labeled last-five charts from loaded game logs. Missing stat components remain unavailable rather than becoming zero; charts use neutral colors and do not imply winning bets. No additional API calls or selection-policy changes.

Click any matchup in the schedule, or use Games, to open its research page. It gathers current Picks and entry-research selections, deduplicating exact player/market/side/line matches and listing their sources. Streaks, heaters and due signals remain separate historical context, not extra recommendations. Player names open the existing research view.

The manual entry tray replaces automatic leg selection on this page. Eligible markets require confirmed availability, a known future start and valid captured odds. Entries persist on this device for the active slate across game navigation; one selection per player, up to eight. Saved quotes are not silently updated: changed prices and unavailable/started selections receive warnings. No synthetic same-game payout is displayed. Mobile includes a compact entry shortcut above navigation.

Frontend only: push and refresh after Pages deployment. No engine/grader run or Odds API credits required. Offline checks: `node tests/test_game_page.cjs` and `node tests/test_nba_dashboard.cjs`.

## Standardized comparison reporting

The grader writes Comparison_Performance and Comparison_Audit under the shared [cross-sport counting policy](docs/COMPARISON_POLICY.md). The dashboard performance page reads these standardized totals from Comparison_Performance: first pregame selections, original captured odds, exact Eastern game-date windows, and explicit publication evidence. Research-feed and public-board results remain labeled separately. Missing reports do not fall back to legacy totals. Push and refresh the page; if the comparison tabs are already populated, no grader or engine rerun is needed.

## Publication evidence (2026-11-13)

### Historical reconstruction

Legacy ID matching correction: older pick-generation IDs differ from engine run IDs, and older logs have no publication_run_id link. Unrelated newer linked runs no longer disable timestamp reconstruction for that history. The fallback checks all overlapping engine runs, requires a unique interval, and rejects a conflicting linked ID. Successful picks writes and pregame completion remain mandatory. Direct receipt failures cannot be rescued.

A read-only audit of the November 13 retained data found 360 previously unmatched rows eligible for this legacy reconstruction; these are not necessarily settled picks or independent bets. Push this correction and rerun the NBA grader, then refresh the dashboard. No engine run or Odds API credits are required. Grades, selection policy, and directly verified publication records are unchanged.

The grader now reads Run_Log to classify older picks as RECONSTRUCTED_PREGAME_FEED when one matching engine run succeeded (OK/WARN, no error), logged a positive Daily_Picks write count, and finished before the stored game start. Matching uses run/publication ID first, then a unique explicit-timezone RUN_TIME interval for legacy rows. Ambiguous, missing, failed, or late evidence never becomes a pregame success. A failed or altered direct receipt cannot be rescued by reconstruction.

Publication_Audit records each row's cohort, source run, completion time, and reason. This is inference from retained logs, not a claim that historical selections were read back or viewed. It does not rewrite Daily_Picks or Publication_Ledger, alter grades, or relax performance eligibility. Run the updated grader to reconstruct available history; no engine run or Odds API credits are required for this classification. Coverage depends on retained run logs and game start times, and has not yet been measured against live Sheets.

The engine assigns each emitted pick a publication ID and verifies its saved player, market, side, line, captured price, and game start against Daily_Picks. After feed/status readback it appends a snapshot to Publication_Ledger and verifies that receipt. Failed verification fails the run and marks the slate failed.

The grader reports publication_cohort separately: VERIFIED_PREGAME_FEED, RECONSTRUCTED_PREGAME_FEED, UNVERIFIED_CAPTURE, and LATE_OR_UNVERIFIED. Stats shows these groups without relabeling the existing overall record. Research labels and selection rules are unchanged. Direct receipts verify availability in the research feed; reconstructed rows infer it from successful run logs. Neither proves a browser impression, dynamic shortlist selection, or predictive validation. Repeated publications are not independent bets; existing sport-specific performance eligibility/deduplication remains in effect.

Deployment: push the helper, grader, and frontend updates together. The updated grader can reconstruct historical evidence from retained Run_Log records without rerunning the engine. The updated engine creates direct receipts going forward. Historical rows are never retroactively marked directly verified. Missing evidence leaves captures unverified; unexpected ledger or run-log read errors stop grading rather than silently downgrade evidence.

Validation: offline publication fixtures cover readback mismatch, late publication, numeric round trips, immutable selection snapshots, and retry identity. Live Sheets publication and physical-device verification are still required after deployment.

### Compact slate banner (2026-11-13)

Replaced the large slate status card with a slim top banner. Slate date, update time, and stale/limited/failed status remain visible; tap to expand the full explanation. Text can wrap on narrow screens rather than clipping warnings. Frontend only; no engine run needed.

## Player analysis polish (2026-11-13)

- Mobile charts reserve space for bars and readable date/opponent labels, with horizontal scrolling contained inside the chart.
- Phone controls use 16px text, the header can wrap, and split cards wrap on narrow screens.
- H2H and home/away distinguish missing values from real zeroes, including incomplete combo metrics. Missing H2H no longer claims a first meeting.
- Recent-chart captions show the displayed and loaded game counts. Split sample sizes are explicitly unavailable until provided by the feed.
- Frontend only; no model, selection, grading, or engine changes. Deploy Pages and refresh. Dashboard regression tests cover zero/missing/combo split values; physical-device visual verification remains outstanding.

A personal NBA player-prop research dashboard for turning daily player data, live prop markets, AI picks, and grader feedback into one mobile-first view.

This repo is the GitHub Pages frontend for the NBA system. The engine writes data to Google Sheets, the grader closes the loop after games, and `index.html` reads the workbook through public Sheets CSV endpoints.

## What It Does

- Shows player logs, opponent context, home/away splits, teammate correlations, props, AI picks, and performance feedback.
- Supports combo-style prop work such as PRA, PR, PA, and RA alongside standard player props.
- Surfaces best bets, smart slips, streaks, due spots, heaters, Props, Stats, and Game Entry views.
- Displays Pick Performance analytics so confidence tiers, prop types, leans, CLV buckets, and ROI can be judged from graded history.
- Surfaces multi-book best-price routing when the engine has current prop data.

## How It Works

1. `NBAEnginev5-4.py` pulls NBA data, props, opponent context, and Gemini picks.
2. The engine writes dashboard tabs to the NBA Google Sheet.
3. `index.html` loads those tabs through Google Sheets CSV endpoints.
4. `NBAGrader5-4.py` grades completed picks and writes `HIT`, `ACTUAL_STAT`, and `RESULT` back to `Daily_Picks`.
5. Pick Performance turns that graded history into the Stats tab.

## Key Tabs

- **Dash**: selected-player context, logs, props, splits, matchup notes, and teammate context.
- **Log**: game-log focused view.
- **Picks**: AI picks, best bets, slips, streaks, due spots, props, and heaters.
- **Stats**: Pick Performance hit rate, ROI, CLV, confidence tiers, prop types, and drift checks.
- **Game Entry**: single-game auto-entry builder.
- **Info**: method notes and glossary.

## Run Mode

NBA runs through GitHub Actions on the Eastern-time schedule below, with manual workflow dispatch still available. NBA Stats requests can time out on runners; the engine uses verified ESPN fallbacks where configured.

## Data Sources

- Google Sheets workbook: `12gBgVx_RCsIytjZHjfZWgLtG-R-zcPbYYE-CVFd4EDw`
- NBA API through `nba_api`
- The Odds API
- Gemini output from the engine

## Current Experiments

- Pick Performance driven prompt tuning.
- Multi-book best-price routing.
- Game Entry, a fast single-game entry builder.
- Re-evaluating the NBA AST rule when the next regular season produces fresh data.

## Important Notes

- Keep the dashboard file named `index.html`; GitHub Pages depends on it.
- No private API keys live in this repo or in the HTML.
- Public Sheet IDs are identifiers, not secrets.
- This is a personal research tool, not betting advice.

## October 2026 Launch QA

The launch fixes retain Stats, Game Entry, multi-book pricing, and the existing Odds API cost controls. `nba_readiness.py`, `nba_sources.py`, and `nba_injuries.py` must be alongside the engine and grader, including when running in Colab. Install `requirements-nba.txt` before running.

The dashboard requires a dated, completed `NBA_Status` sheet from the updated engine. Deploy the engine and dashboard together; until the engine publishes that status, the dashboard withholds unverified or mixed snapshots. Availability that cannot be verified also withholds affected picks.

The engine runs daily at 10 a.m., 6 p.m., and 9 p.m. America/New_York time. The grader runs daily at 2 a.m. and 10 a.m.; the second pass catches late finals and corrections. Both retain manual dispatch and share a concurrency group to avoid overlapping sheet writes, including the simultaneous 10 a.m. triggers. Live authenticated execution and injury coverage still need launch QA.

Offline checks (no live sheet writes):

```sh
NBA_CACHE_DIR=/tmp/nba-qa-cache python3 -m unittest discover -s tests -q
node tests/test_nba_dashboard.cjs
```

## Review Follow-up

The review fixes allow off-day status pages to load alongside older historical tabs, publish ISO timestamps for Safari, and leave missing player boxes pending. Game Entry requires verified availability, no minutes restriction, a future game start, an exact market line, and valid odds. Player-name joins normalize accents and suffixes; unmatched injury-report names disable healthy-by-absence inference for the affected team. AI generation failures appear as publication warnings. GitHub Actions retains Sheet backups as artifacts for seven days, including after failed runs.

For staging, set `NBA_SHEET_ID` for both Python scripts (or the GitHub Actions repository variable). Open the dashboard with `?sheetId=STAGING_SHEET_ID`. With no override, all components use the existing production workbook. Stage the engine and frontend together: the frontend now requires `NBA_Status.UPDATED_AT_UTC` for freshness.

Published slate data stays visible as it ages. The header shows the engine update time and warns after four hours; age alone never clears picks, props, or history. Published picks remain visible after tipoff with lock badges, while started, unavailable, or minutes-restricted players are excluded from new entries. Rerun the engine when updated prices and injury reports are needed. Do not overlap Colab writers with the engine or grader; Actions concurrency cannot coordinate a separate Colab session. An authenticated Python 3.12 staging run, current official injury PDF access/layout, postponed/suspended ESPN coverage, real API quota consumption, and actual iPhone QA remain release requirements. Direct dependency pins are not a complete transitive lockfile.

Selection identity intentionally includes line, book, and event. A changed market can be a distinct selection, while an identical market is not appended again. Latest-run convergence does not currently record a separate observation when Gemini repeats an existing selection; that behavior needs a separate observation log rather than duplicate graded picks.

## New-season Launch Tracking

The grader publishes season-specific tabs such as `Pick_Performance_2026_27` and `Pick_Performance_2026_27_Snapshots`. The original historical tabs and Daily_Picks rows are retained. Performance excludes other seasons, duplicate selections, unvalidated markets, invalid odds, missing book/event identity, stale quotes, and unverified publication timing. New engine picks record UTC publication time, market-validation policy, and baseline/sample metadata. Returns use equal units at each recorded entry price; these are research-selection returns, not a record of placed wagers. Closing-line metrics remain unavailable until closing quote provenance is verified.

Game Entry uses equal weights for every AI tier and metric. Historical Wilson scores cannot affect its ranking. AI labels remain visible as unvalidated research labels. No AST/PR penalties, baseline blending, or new AI-agreement filters were added.

The frontend reads `Dashboard_Player_Stats`, containing only tonight's roster and each player's explicitly selected analysis season (prior season until five current-season games, where prior history exists), plus the columns needed by existing views. Full `Player_Stats` remains the engine/grader history. The new feed is resized after a successful write to avoid unused grid allocation. This reduces frontend payload and allocation; it does not establish that the entire workbook is below Google's capacity limit. Deploy the engine before switching the frontend, and verify the new feed in the staging workbook.

`research/2025-26/` contains an unchanged original ledger and a deduplicated research copy with five verified regrades. Unsupported historical lines are flagged; none qualifies for new-season performance. Claude's claimed ten regrades cannot be reconciled without the row-level list, so the manifest records this unresolved item. These are local import-ready exports; no live historical tab has been created.

Additional offline contract check:

```sh
NBA_CACHE_DIR=/tmp/nba-qa-cache NBA_BACKUP_DIR=/tmp/nba-qa-backups python3 tests/export_engine_fixture.py /tmp/nba-contract.json
NBA_CONTRACT_FIXTURE=/tmp/nba-contract.json node tests/test_nba_dashboard.cjs
```

Authenticated staging still requires credentials and a separate workbook: run the engine, load the dashboard with `?sheetId=STAGING_ID`, and run the grader with the same `NBA_SHEET_ID`. Verify fresh and off-day states, eligible performance, exact prices, prior-season context, game locks, and Safari/mobile behavior before production publication. Offline contract checks do not establish live API coverage or deployment readiness.

## Upcoming Slates

The engine defaults to `NBA_SLATE_DATE=next`: it selects the first date with an upcoming regular-season game, looking from today through the next seven days. Use `NBA_SLATE_DATE=today` to force today's slate, or an explicit Eastern date such as `2026-10-20` for opening day. Invalid dates, past dates, and dates beyond seven days are rejected. A failed schedule lookup stops selection rather than silently skipping an unknown date.

GitHub Actions exposes this as the **slate_date** field under **Run workflow**, defaulting to `next`. On Monday October 19, running with `next` or `2026-10-20` selects Tuesday's opening slate. The dashboard uses the published target date consistently for player rows, AI picks, convergence, and Game Entry, and shows the date in the feed status. Publication/quote timestamps remain actual UTC times; future game statistics are never fabricated.

On GitHub runners, seeded player history is refreshed through ESPN final boxes first, avoiding known stats.nba.com timeouts. `NBA_PLAYER_LOG_SOURCE=nba` restores NBA Stats as the first source if needed. The complete historical seed remains available for explicitly labeled prior-season context.

Targeting tomorrow does not bypass availability or market validation. Official reports must cover the target slate and still be fresh at run time. Missing reports, missing quoted lines, or restricted players can therefore leave picks withheld. Rerun when those inputs are available and again before tipoff; the dashboard keeps the saved snapshot visible with its age and an aging-data warning. Engine quote and injury freshness checks still apply when generating new picks.

The injury reader reconstructs PDF rows from their displayed coordinates, including reports whose extraction order is reversed. Regression tests include the public October 19, 2026 4:30 p.m. report. Teams marked `NOT YET SUBMITTED` remain unknown; a submitted team's unlisted players can pass the existing availability checks. Engine logs show report time, pending teams, availability counts, and report-fetch/parser failures. Game-level Vegas context is restricted to the target Eastern date and exact scheduled matchup before team rows are merged.

Team logos are served locally from `assets/team-logos/`, sourced from the official NBA logo CDN. Abbreviations remain visible when an image is unavailable.

ESPN roster fallback uses verified numeric team IDs for all 30 teams, avoiding NBA/ESPN abbreviation differences such as NOP/NO. Returned roster team identity is still checked. Uncaught engine errors publish `FAILED` when possible and record `CRASH` in Run_Log; the original traceback and failing process exit remain visible.

GitHub schedules use `timezone: America/New_York`, following Eastern daylight-saving changes. The 2 a.m. grader advances to the next valid time on spring-forward day. Scheduled engine runs target `today`; manual runs retain the `slate_date` input and default `next`. Schedules become active after these workflows are pushed to the default branch.

### Scheduled run timing: actual behavior (checked November 7, 2026)

GitHub `schedule` triggers are best-effort, and in this repo they arrive hours late. GitHub's docs say scheduled runs can be delayed under load (especially at the top of the hour) and can be dropped.

- From October 23 to November 7, no scheduled engine run was created before 1:08 PM ET. The 10 AM engine run usually shows up between 1 and 4:30 PM, a few minutes after the grader's 10 AM run. Evening runs show up 2 to 5.5 hours late. Some days have fewer runs than scheduled.
- The lateness happens before any runner is involved. The run record is created late, then jobs start about 2 seconds later and runs finish within about 8 minutes. Nothing waits on the `nba-sheet-writer` group for long.
- It is not caused by `timezone:`. In May 2026 the crons were plain UTC (some at :15 and :45 past the hour) and were still 1 to 4 hours late.
- Splitting the cron entries (November 2) did not change delivery. Each time now has its own entry only so that `github.event.schedule` tells us which slot fired.

Each run starts with a **Log trigger** step (`nba_schedule.py`). It prints the event, cron, slot, slot date, minutes late, run ID, SHA, and requested slate to the log and the job summary. It reads no secrets and does not change the slate. A late 9 PM trigger that arrives after midnight is flagged `crossed_date=yes`. Because scheduled runs use `today`, that run processes the new day's slate, not the evening it was meant to refresh.

A green run does not mean a fresh slate. Check `NBA_Status` and `Run_Log` too. If the dashboard must refresh at 10:00 sharp, an external trigger that calls `workflow_dispatch` is needed; GitHub's native cron cannot promise that. This is proposed and has not been set up.

Assists (AST) are eligible for AI selection alongside other supplied metrics. They use the same quoted-market and availability validation and the existing three-picks-per-metric cap; there is no AST-wide blacklist.

October 24 reliability follow-up: the ESPN history refresh reports and skips malformed records while retaining verified seed rows, and retries a seven-day correction window. The grader's final-box reader remains strict by default. Scheduled runners explicitly use ESPN for seeded game logs. All 30 roster IDs are checked against ESPN's team identities.

Early-season analysis uses an unmixed prior season until five current-season games are available; current-only players retain their actual limited sample. Hit-rate cells show the source season and sample size. Existing prior-season edge discounts and market/injury validation remain in effect. Gemini HTTP 402 prepaid-credit failures stop additional model passes and appear explicitly in NBA_Status and the AI Picks empty state. Adding credits to the configured Google AI Studio project is an account action the user must complete; code changes cannot clear that billing block.
# October 30 Injury Feed Repair

- Official injury fetching now prefers report links published on the current
  season's NBA index, then uses the existing bounded filename fallback. Only
  approved NBA PDF URLs and reports within six hours are accepted. Player
  availability remains unknown when official access fails.
- The official index returned HTTP 403 during local diagnosis. Discovery and
  parser regressions pass, but live recovery is NOT verified; this code cannot
  guarantee restoration of an upstream denied request. The existing explicit
  injury CSV input remains available for a verified dated report.
- Dashboard picks must match the current publication RUN_ID. Failed generation
  cannot reuse earlier same-day picks. Daily_Picks remains append-only history.
- Removed the hardcoded May 4 snapshot label; the summary now identifies the
  actual target slate and run. No live engine or Sheets writes during repair.

### November 2 selection audit repair

- Removed UNDER-only quotas and LEAN rejection. Gemini receives both sides'
  estimated returns; PRA is checked against the selected side, not OVER edge.
- Historical non-push rates are shrunk toward the two-sided no-vig market
  probability using 20 prior observations. Prior-season/returning reliability
  reduces effective historical weight, not just the displayed edge.
- Exact-market-validated candidates must have positive side edge and estimated
  return of at least 5% (8% for PRA). These are explicit provisional policy
  settings, not backtest-validated thresholds or guaranteed profits.
- No confidence promotion from repeated Gemini answers. New qualified picks
  remain LEAN until higher confidence is supported by prospective evidence.
- Rows record MODEL_POLICY=nba-symmetric-market-prior-v1, MODEL_PROBABILITY,
  MODEL_EV_PCT and MODEL_GAMES. Existing historical grades are unchanged.
- Gemini still nominates candidates; this repair does not establish exhaustive
  market coverage or calibrated predictive accuracy. Live deployment and an
  engine run are required before the board changes.

### Publication correctness repair (2026-11-09)

- Revalidated selections are published under each new run ID, even when the
  same selection appeared earlier that day. Deduplication applies within a
  publication, not across publications. Old rows and entry prices are retained;
  the grader's existing selection-identity deduplication counts the first
  eligible graded publication once, not each refresh as a separate bet.
- This is not automatic carry-forward: a selection must pass the current run's
  existing eligibility, exact-market, model and pre-tipoff checks again.
- Before final status publication, the engine reads back Daily_Picks and checks
  that the current run contains exactly the expected selection identities.
  A mismatch publishes FAILED and exits with an error rather than reporting READY.
- A credit-guard abort records the credit warning, publishes FAILED and exits
  nonzero. Missing Gemini credentials produce a DEGRADED publication with a
  reason instead of silently implying that pick generation succeeded.
- Offline verification: 86 Python tests and the dashboard regression suite pass.
  No live engine, paid API request, or Google Sheets write was used for testing.
  Push these changes and run the engine to deploy; a second successful run should
  retain any repeated qualifying picks under the latest NBA_Status RUN_ID.
  These changes do not repair GitHub schedule delivery or alter model policy.

### Grading and history integrity repair (2026-11-09)

- The grader installs the crash logger and raises an error on missing required
  grading columns. An empty ledger remains a normal no-work case.
- Verified final player boxes can be graded even when other players or games
  have incomplete data. Gaps produce Run_Log warnings; missing participation
  evidence never becomes an automatic DNP or loss. Unresolved missing boxes
  older than seven days are flagged for review and remain retryable.
- Before writing grades, the grader re-reads the ledger and rejects edits or
  reorders to its original snapshot. Appended rows are allowed. This is an
  optimistic safety check, not an atomic Sheets transaction: avoid manual edits
  during grading, and keep engine/grader writes serialized.
- Name matches must be unambiguous; an explicitly mismatched team is rejected.
  Invalid line/side/stat inputs are warned about rather than written as grades.
- Mixed ESPN fallback IDs and NBA IDs are reconciled only when normalized names
  and an overlapping game date/team agree, with exactly one positive NBA ID.
  Two positive IDs or an unproven bridge fail closed. Matching records are
  deduplicated before metrics; the newest supplied record wins. This also repairs
  already mixed seeds when sufficient evidence exists, without name-only merging.
- These repairs do not change pick probabilities, thresholds, or scheduling.
  Validation uses mocked APIs and Sheets only; production history has not been
  rewritten. Push, then run the engine and grader to apply the repairs live.

### Player panel corrections (2026-11-11)

The player panel corrections on 2026-11-11 let Home/Away and H2H mini charts
grow to fit bars and labels without overlapping headings. L5/L10 hit counts
use available games, capped at five/ten. Season scope and H2H calculations
are unchanged. Frontend deployment and refresh only; no engine run required.
Regression coverage includes one, three, nine and twelve available games.

### Static Pages deployment (2026-11-10)

The root `.nojekyll` file disables Jekyll processing for this plain HTML/JS
dashboard. Keep it tracked: documentation contains GitHub Actions expressions
that Liquid otherwise interprets as invalid template syntax. This change needs
a Pages deployment, not an engine or grader run.

### External 10 AM dispatcher (2026-11-11)

Dispatcher v2 fixes a Workers runtime incompatibility: `redirect: "error"` threw
before sending GitHub requests. Use `manual` and reject redirects without
forwarding credentials. The authenticated POST /connectivity endpoint tests
GitHub read access without starting an engine. Error diagnostics identify the
operation and exception category without exposing tokens. Redeploy Worker code;
keep existing cron triggers and GITHUB_TOKEN. Production success remains unverified.

Cloudflare dispatcher code and slot guards are implemented locally. **Not yet
deployed or verified unattended.** Follow [the activation guide](docs/SCHEDULE_DISPATCHER_SETUP.md)
after pushing these changes. The personal Cloudflare Worker needs the new code
and two UTC cron triggers; creating a Hello World Worker is not sufficient.

The dispatcher sends an explicit Eastern slate date and 10:00 slot. Native GitHub
crons remain backups. A pre-API guard skips a duplicate only after a verified
READY/NO_GAMES publication; failed/degraded slots remain retryable. Run_Log and
NBA_Status carry the slot and publication identity. The 10:20 watchdog checks
both GitHub and the published status. Notifications require a separate personal
webhook; until configured, failures are logged only. All tests are offline and
no paid engine run was triggered as part of implementation.

### Pregame props and diagnostic safety (2026-11-10)

- Paid player-props requests exclude started games and unknown/invalid start
  times. Start time is checked again before every market batch.
- Timeouts, HTTP errors and malformed response structures are isolated per
  batch. Successful pulls remain available; failed coverage is recorded in
  NBA_Status and Run_Log and produces DEGRADED rather than a normal empty-market
  state. A low-credit abort still stops the run explicitly.
- Gemini is not called when there are no priced player markets.
- Engine/grader console diagnostics, uncaught errors handled by RunLogger,
  persisted Run_Log diagnostics and NBA_Status warnings redact registered API
  secrets and credential query parameters. Environment, Colab and prompted
  engine keys are registered. This does not retroactively clean historical logs
  or control third-party library logging; rotate any previously exposed key.
- Include the new nba_markets.py and nba_security.py modules in the commit.
  All verification is offline with mocked APIs/Sheets; model policy and workflow
  schedules are unchanged.

## NBA performance breakdowns

### Player research layout (November 19)

The research dashboard retains the NBA layout and adds a compact, horizontally
scrollable schedule above player identity. It uses only `Tonights_Opponent`
rows with the exact active `SLATE_DATE`, canonicalizes team aliases, and merges
duplicate/reversed pairs. Cards use existing local team logos and neutral `vs`
labels (ordering does not imply home/away). Verified Eastern tipoffs sort first;
missing, invalid, off-date, timezone-less or conflicting times show
`Time unavailable`. ISO timestamps and valid Date objects are supported.
Unavailable feeds and empty schedules are explicit; no new data calls are made.

For a self-contained visual fixture with 12 logs and known matchups, run
`NBA_RESEARCH_PREVIEW=1 node tests/test_nba_dashboard.cjs` from this repository.
It exports `/tmp/nba-research-preview.html` with inline styles and embedded logos.
This is a static rendered fixture, not a live data session.

Matchup labels on Picks and the player market panel include weekday, tipoff and
Eastern timezone from the current Tonight feed. Missing or conflicting times
show `Time unavailable`; no additional API call or engine change is required.

- Player identity, current matchup, Eastern tipoff and availability now sit above
  the research panels. Headshots use a supplied HTTPS URL when available, with
  initials on missing/failed images; no new image API is required.
- Chart controls: last 5, last 10, or the loaded analysis season; opponent and
  home/away. Filters apply to the chart only, not season averages or the model.
  Opponent and venue reset when changing players. Empty matches are explicit.
- Mobile uses a non-sticky compact header, full-width player search, contained
  chart scrolling, and supports browser zoom. Fonts and background are retained.
- Porting contract for NFL/NHL: freshness banner, player identity and availability,
  market controls, evidence chart, averages/splits, then markets. Retain each
  sport's typography, background, metric definitions and publication rules.
- Deploy with a page refresh only; no engine/grader run or model changes needed.

The grader now publishes `Comparison_Selections`, containing exactly the first
pregame selections used by `Comparison_Performance`. Push the update, run the
NBA grader once, then refresh Stats. No engine run is needed.

Stats shows market-by-direction, Monday-start weeks, model versions, and an
expandable individual pick history with original lines, prices, actuals and
publication times. Missing model versions remain `Unrecorded`. All breakdowns
respect the selected Eastern-date window and reconcile counts and net units to
the headline before displaying. Missing or mismatched details show an explicit
message, never legacy totals. Methodology and publication evidence are collapsed.
Average decimal odds cover priced settled selections; small samples are flagged
below 30 decisive results, not treated as evidence for betting the opposite side.

### NBA accuracy audit (November 20)

See [the accuracy audit](docs/NBA_ACCURACY_AUDIT_2026-11-20.md) for direction,
role-change, calibration and chronological findings. `nba_role_audit.py` audits
read-only CSV exports and validates numeric replay inputs. New engine picks
retain `ROLE_*` diagnostics; these are not automatic probability adjustments.
The existing market cap now runs after qualification in EV order, recorded as
`SELECTION_POLICY=qualified-ev-ranked-cap-v1`. No EV floors were lowered.
With approved 90-day retention, Actions archives numeric candidate inputs,
paired prices, histories, player context and pre-publication selection stages.
Artifacts are run/attempt-specific and contain no credentials. They are not
publication receipts. Local runs archive only when `NBA_AUDIT_DIR` is set.

### Ranking alignment (November 30)

Dashboard Best Bets now uses the engine's `nba-symmetric-market-prior-v1`
calculation: paired prices, a 20-observation market prior, push-aware return,
and the same prior-season/returning reliability weights. Research candidates
are sorted by estimated return rather than raw historical hit-rate gaps.
Entry-leg ordering uses that estimate without AI, streak or blowout bonuses.
Historical hit rates remain descriptive; model estimates are not validated
probabilities. Run `node tests/test_ranking_parity.cjs` for Python/JS parity.

This is calculation alignment, not full selection-policy alignment: dashboard
market filters and entry combination rules remain distinct, and published picks
still pass through the engine's AI candidate pool and qualification gates.
Role diagnostics and H2H have not been assigned new prediction weights. Those
changes require archived-input evaluation before production adoption.

### Lower workload protection (November 30)

Unders now require `WORKLOAD_STATUS=STABLE` before entering ranked picks or
entry suggestions. Changing and unknown workloads are `RESEARCH_ONLY`; they
remain in the current `Under_Research` tab and archived candidate inputs, not
the published-pick ledger. The dashboard has a collapsible research-only list,
and its market rankings, current picks and entry builder enforce the same gate.
An excluded lower is not automatically replaced with an over. Existing grades
and historical ledger rows are unchanged.

`nba-rotation-v6` compares the last three pregame, current-season games
with five to ten earlier games. A minutes change of at least max(3 minutes, 15%),
or an opportunity change of at least max(2, 25%), triggers review. Opportunity is
FGA + 0.44 FTA + TOV, not official usage percentage. Team/starting-role changes,
returning or restricted players, and new absent/uncertain teammates also trigger
review. Missing measurements or contradictory duplicate logs are unknown.
These thresholds are safety rules, not fitted accuracy improvements.

Stable additionally requires a fresh, submitted official team injury report
and verified current starting-role context. The context contract is
`STARTER_STATUS` (explicit STARTER/BENCH, also present in historical rows),
`LINEUP_DATE`, `LINEUP_CHECKED_AT` (timezone-aware), `LINEUP_SOURCE`, and
`LINEUP_VERIFIED`. Neither minutes nor an injury report establishes starting
status. `nba_roles.py` now connects the NBA public, dated daily-lineup JSON
feed. Explicit position slots identify starters; explicit active reserves
identify bench players. Expected lineups remain labeled PROJECTED; confirmed
lineups are labeled CONFIRMED. Sourced context does not mean a projection
is confirmed. In-progress games, partial starting fives, conflicting identities,
and unrecognized response shapes do not establish current roles.

When only five projected starters are listed, v4 can label a reserve
`PROJECTED_BENCH`. All five must resolve to available, unrestricted current
roster members, with one game, a fresh observation and a submitted, fresh
official injury report. The candidate must be available, not returning or
restricted, and have the same positive NBA ID in played logs and confirmed
final bench listings for the last eight consecutive team games. A missing
team, partial five, missed game, prior start, ambiguous ID, or conflicting
tipoff prevents projection. An explicit bench or inactive list is not
supplemented. These roles expire at the earliest lineup/report expiry or
tipoff and never enter Role_History or the v3 replay. Normal workload,
teammate, trade, price and publication checks still apply.

Each run retains role observations in `Role_History` for 90 days and publishes
`Role_Feed_Status` (coverage and errors). CURRENT_PLAYERS counts only raw
accepted source rows; PROJECTED_BENCH and STABLE_PROJECTED_BENCH separately
count derived roles and those passing workload checks at assessment time,
not published picks. TEAM_COVERAGE breaks this out by team with skip reasons.
WARNINGS includes scheduled pregame teams missing or rejected by the parser.
No new key is needed. Historical
confirmed final lineups are fetched for up to 30 missing dates per run and
labeled FINAL_LINEUP: actual past role evidence, NOT pregame publication proof.
Current records are timestamped observations, not inferred source update times.
Failed history reads never overwrite the saved history. Failed feed requests
leave affected roles unknown. Existing schedules already include later runs;
no extra odds requests or new schedule has been added.

The most recent eight or
more consecutive measured games must share today's team, starting role and
material teammate-availability set, with stable minutes/opportunities. The
comparison stops at the first mismatch or missing observation; it cannot
cherry-pick older matching games. Official injury uncertainty still overrides
a lineup roster. New absences and returning teammates therefore require a new
baseline. NBA historical inactive lists include non-injury absences too; the
policy deliberately makes no claim about injury causality.

The player must also have played the last three team games. A projected
lineup may omit inactive players, so official OUTs supplement it. An OUT
conflicting with a starter or confirmed active lineup fails closed. Unresolved
rotation statuses remain holds for lowers. Missing context on its own is
UNKNOWN, not a measured change. A reserve flag can be discounted with
5-10 sourced bench appearances for that team this season, each under 18
minutes, both recent-three and sample averages below 12 minutes, and no
current starting assignment. If combined reserve absences or uncertainty
reach 15 average minutes, count them again. Apply the same rules to past
absences. These are safety heuristics, not measured gains.

V4 uses the full current-season logs (including players with fewer than five
games), not a prior-season fallback, to reconstruct the rotation:

- Over the last eight team games, an established OUT can bridge differences in
  inactive labels if each game has verified inactivity or a final bench listing
  without a played line and at least 230 recorded team minutes. Only this window
  can benefit from the adjustment. A potential return of a former starter or
  substantial contributor is a separate warning.
- Spot reserves with 1-4 verified bench appearances under 12 minutes in that
  window, no season starts or 18-minute game, and sourced evidence for all eight
  games count against the same combined 15-minute budget at their maximum.
- An explicit trade-pending OUT with an unambiguous playing history only
  elsewhere does not cost the new team rotation minutes. Recent rotation
  departures, arrivals and unresolved trades still block lowers. A departure
  means absent from the current roster after a start, 18-minute appearance or
  12-minute average in the last eight team games, not proof of a transaction.
- Overs go to research for a material drop in minutes or opportunities,
  a verified move to bench after three starts, return or minutes restriction.
  This is a workload proxy, not a market-specific projection. Missing role
  evidence alone does not disqualify an over. Neither side flips automatically.

`WORKLOAD_BASELINE_SINCE` records the start of the comparable stretch (up to
13 games). Engine estimates and dashboard market rankings use this stretch
when workload is stable; historical charts and grades retain their original
scope. Missing history may still require a warm-up period.

Context expires after six hours at most; the earlier injury/lineup expiry is
exported as `WORKLOAD_VALID_UNTIL`. Browser checks fail closed for older feeds,
wrong dates, absent policies and expired verification. Selection policy is
`qualified-ev-workload-gated-v6`; the probability formula is unchanged,
but its sample is now the comparable-role stretch when available.
Run `PYTHONDONTWRITEBYTECODE=1 NBA_BACKUP_DIR=/tmp/nba-workload-test-backups python3 -m unittest discover -s tests -p 'test_*.py'`
and `node --test tests/*.cjs` for regression checks.

### Team changes and featured picks

V6 changes eligibility, not the ranking formula. Compare the current
roster team with pre-slate game teams before choosing the analysis season.
Count distinct positive-minute dates in the latest current-season stint only.
An earlier stint with the same team does not count. If no in-season move is
visible, also check the last retained earlier-season team. These are team
changes inferred from the logs, not confirmed transactions.

- 0-2 appearances: both sides are research only.
- 3-7: observation only. NEW_TEAM_MIN averages only minutes with the new team.
- 8+: normally require a fresh STABLE baseline entirely in the new stint. Conflicting
  identities or duplicate box scores remain on hold. Check expiry again when
  publishing, including overs.
- ESTABLISHED: if the only change is from an earlier season, 20 distinct
  positive-minute appearances this season with one team and a consistent
  player ID retire the extra trade gate. An in-season move never graduates
  this way. Keep the normal directional over holds. Lowers still require a
  fresh STABLE role, including at publication; graduation cannot unlock one.

V6 keeps the eight-game comparable stretch and the existing minutes and
opportunity thresholds. Historical-only inactive churn can be reconciled
for verified idle reserves without an earlier substantial role, or light
reserves who played the last three team games, all appearances in the
window verified off the bench and under 12 minutes. These light reserves
use peak minutes against the shared 15-minute limit. This adjustment
cannot ignore a new OUT, uncertainty, starter, arrival or injury update.
Eight verified dressed-but-unused games with complete team boxes are not
by themselves a rotation return. A newly projected starter or an official
injury update still triggers review for a former rotation contributor.
Missing game lines alone never establish nonparticipation.

Tonights_Opponent and Prop_EV expose TRADE_STATUS, PREVIOUS_TEAM,
NEW_TEAM_GAMES, NEW_TEAM_MIN and NEW_TEAM_SINCE. Historical EV on held
markets remains available for the old-rule replay; it is not a new-team
forecast. Holds are applied before the existing diversity cap. Best Bets
features open published ranks 1-3 without promoting later ranks when quotes
expire. Other eligible picks still publish and grade. See the
[ranks 4-7 audit](docs/nba-rank-audit-2026-12-19.md).

### Forward-only NBA quality comparison

The engine appends `Quality_Captures` after publication verification. No
historical prices or decisions are invented. The grader refreshes
`Quality_Results` and `Quality_Summary` after captures exist.

- ACCEPTED: actual published picks, graded against the matching verified
  receipt and Daily_Picks outcome. UNDER / REOPENED isolates lower selections
  for which the prior workload rule was not stable.
- REJECTED: market- and model-qualified nominations held for TRADE_HOLD, WORKLOAD or
  DIVERSITY_CAP, not every unselected prop. A lower stays a lower.
- PRIOR_RULES: replay of v5 trade and workload gates (`nba-rotation-v4`),
  its own comparable sample, EV floors, caps and release checks on the
  same nominations and prices. It does not regenerate the AI
  nominations. This is a comparison, not a live board.

In `Quality_Summary` filter COMPARISON to `V6 vs V5` and DIMENSION to
`lean` for separate OVER and UNDER counts, hit rates and returns. For changes
only, use DIMENSION = OVER or UNDER and SEGMENT = V6_ONLY or V5_ONLY.
BOTH identifies the same selection and quote on both boards at capture.
Earlier `V3 vs V2`, `V4 vs V3` and `V5 vs V4` captures retain their original keys and grade separately.
ACCEPTED / BOARD_RANK splits publication ranks into 1-3, 4-7 and 8+.
Each policy comparison and group keeps the first pregame book, price and line
per event, player, market and side. Groups can overlap after refreshes; never
add them together. A replay is conditional on the actual nominations, not
an independent run of the old model.
Hypothetical outcomes use the grader's final boxes or unique same-day,
same-team and opponent player logs. Missing evidence stays pending. Net
units and ROI assume one unit per settled selection including zero-profit
pushes. Hit percentage excludes pushes. DNPs and pending rows count toward
neither return nor hit rate. Compare over multiple slates before interpreting
differences. None of these study rows feed back into rankings.

### Daily strategies (observation only)

Run the grader, not the engine, to populate `Strategy_Daily` from annotated
`Daily_Picks`. Stats > Daily strategies uses the Stats date window. The first
timestamped board governs each Eastern game date. Never replace a short board,
missing grade, late quote or duplicate rank with a later refresh. Historical
spring records without any priced publication are outside the study.

One row per date stores ranks 1-7 in `LEGS`, original odds and grade, pricing
and publication flags, and four net returns per unit of daily budget.
`STATUS_2` can settle separately; the four-way display uses only `STATUS_3`
settled dates. The same budget goes on a single parlay or is divided equally
among singles. DNP/push shares return their stake. Parlay prices are modeled
products, not ticket quotes. The separate-games filter tests all three original
legs before voids. Select a date to inspect its legs. Rank rows compare singles
on the subset with all seven ranks settled. Daily return uses budget, including
refunded amounts; maximum drop is measured from the prior cumulative peak.
The report is rebuilt for grade corrections and never read by the engine.

### Paired sides of held lowers (observation only)

Run the engine before tip, then the grader after the slate date. No extra odds
request, live pick, model input, or change to Daily_Picks. These are alternative
outcomes, not two positions to combine.

- `Held_Sides_Captures` is created on the first eligible engine run. It freezes
  the first unresolved lineup/clock SCREEN under per date, event, player and
  market that V6, V7 and V8 all declined. A later line or book cannot replace it.
  `ODDS` is the original lower. `OVER_ODDS` must come from that same candidate,
  with the same event, player, market, book, line, lower price, start and quote time.
- `Held_Sides_Results` grades both sides off a single verified final box, with
  minutes and prior-five context. Missing or ambiguous pairs remain visible but
  are excluded from both returns. Missing boxes stay pending; a DNP has no stake
  and a push returns the stake. The grader reuses existing box requests and
  retries up to three additional outstanding dates per run.
- `Held_Sides_Summary` compares one unit per paired, settled quote. `ORIGINAL_15`
  is the fixed Dec 22 study, joined to the same run and exact pregame market in
  Minutes_Shadow_History, which recorded the over price. `FORWARD` shows new
  engine captures separately, with daily rows and an ALL total. Do not add
  daily rows to ALL. Multiple markets on the same player can move together.

### Held lowers (observation only)

The grader follows the 15 unresolved SCREEN unders from the Dec 22, 2026
4:04 PM ET lineup recovery run. The source is the original `Lineup_Recovery`
history, not the moving V8 screen. Later runs cannot add or reprice these trials.
Missing or altered quotes stop this report without changing the live board.

- `Held_Lowers_Results`: one row per original quote. A unique final box matching
  date, team, opponent and player supplies actual minutes and the prop result.
  After the slate date the grader retries missing boxes even without live picks.
  Missing or ambiguous results remain pending. Only explicit final DNPs count as DNP.
- `Held_Lowers_Summary`: overall results plus one row per player. Minutes change
  is actual minutes minus the prior five same-team appearances this season, blank
  when unavailable. The baseline is descriptive, not a pregame forecast.
  One hypothetical unit per settled lower at captured American odds; pushes
  refund the stake. DNP and pending rows do not count toward return.
  `HOLD_DELTA_UNITS` is zero minus the hypothetical net: positive means holding
  avoided losses, negative means it missed gains. These are five correlated
  player outcomes across two games, not 15 independent workload tests.

### Lineup recovery (observation only)

After saving V8, the engine replays missing lineup checks at the same captured quotes.
It can keep a clean current five when malformed rows are clearly unrelated active
bench slots. Otherwise it checks a single earlier same-game projection less than
90 minutes old. Projected starters need two starts in their last three verified
games. Bench inference still requires a trusted five and eight consistent bench
appearances. Conflicting newer evidence blocks the fallback.

- `Lineup_Recovery_Summary` counts V6-selected SCREEN overs missing lineup/clock
  evidence, the same definition as the original 41 checks. Each run has its own
  denominator. `RECOVERED` counts roles by source (`CLEAN_CURRENT`, `EARLIER_FIVE`,
  `EARLIER_BENCH`); `PASSED_V8` counts those that also clear every other V8 gate.
  Check `STILL_MISSING` and `TEAM_DIAGNOSTICS` for unresolved cases.
- `Lineup_Recovery` records missing checks across sides and scopes when present.
  Filter by `RUN_ID` and `TARGET_OVER` to match the summary. Compare `BASE_CHECK`
  with `REPLAY_CHECK` and inspect the role, source, expiry and diagnostics.

These are engine observations, not a grader backfill. Refreshes can repeat markets;
do not sum them as distinct picks. Nothing writes back to role history, V8 or live picks.

### V8 prop workload study (observation only)

Run the normal **NBA Engine** and then **NBA Grader**. No extra secrets,
odds requests or separate workflow. The study starts with the first new
pregame run; it does not recreate predictions from completed games. The
live V6 board, its model, prices, EV floors, ranks and entries are unchanged.

- `Workload_V8_Current`: latest qualified quotes for the run, including
  holds. Confirm DATE/RUN_ID against NBA_Status. Compare V6_PICK, V7_PICK and
  V8_PICK. V8_CHECK explains holds, COMPONENTS lists the market inputs, and
  ROTATION_DETAIL shows the comparable sample for each change. V7_LOWER_CHECK
  is not an over decision. Blank measurements mean missing evidence.
- `Workload_V8_Captures`: first quote at which any of the three selects,
  keyed by study, scope, date, event, player, prop and side. Refreshes cannot
  change the captured line, odds, book, decision or timestamp. A first
  unanimously held SCREEN rotation case is frozen separately under
  ROTATION_AUDIT. It cannot consume the first actionable quote.
- `Workload_V8_Results`: one outcome shared by all arms on that quote,
  including minutes, actual stat, shooting volume and turnovers where available.
  Same settlement rules as V7 below. The grader starts with prior game dates.
- `Workload_V8_Summary`: start with BOARD / UNDER / ALL (prop), then
  examine individual props. V8_ONLY means neither baseline selected it.
  V8_NOT_V6 and V8_NOT_V7 show pairwise additions; reverse groups show
  removals. Hit rates exclude pushes, ROI includes pushes at zero net,
  and DNP/pending do not count toward either. ROTATION_AUDIT / ALL_HELD
  measures hypothetical outcomes only. Never add overlapping groups or scopes.

BOARD compares the verified V6 publication with capped replays of the same
nominations. SCREEN measures uncapped eligibility, not publication. V8
uses the same instant and exact V7 snapshot, not separate historical tabs.
Compare arms within this study, not V7's earlier first prices. Selection
may change after a later lineup update. Neither replay feeds live picks.

**Policy `v8-prop-workload-shadow-1`.** Apply stability checks to both
sides, retaining V6 over exclusions, trade safeguards and V7's pregame
identity, freshness, injury, role and 13-game requirements. A shift is a
hold, not a prediction in the opposite direction. Compare the last three
games with the preceding five and ten, in volume and per 36 minutes.
Flag a change at the larger of the absolute and relative thresholds:

| Prop | Workload proxy | Absolute | Relative |
| --- | --- | ---: | ---: |
| All | Minutes (not per 36) | 3 | 15% |
| PTS | FGA + 0.44 FTA, **excluding turnovers** | 2 | 25% |
| FG3M | Three-point attempts | 1.5 | 25% |
| REB | Rebounds | 1.5 | 25% |
| AST | Assists | 1 | 30% |
| STL / BLK | Corresponding count | 0.75 | 50% |

PR, PA, RA and PRA must pass each relevant component; a change in shots
alone cannot veto RA. Report TOV separately. Rebounds and assists are box
proxies, not chances or potential assists. More than two minutes outliers
in eight is a hold. Require three matches in the last eight for adjusted
absences outside the rotation study; check both the combined context and
individual absences for shifts. These thresholds are prospective hypotheses.

For arrivals, departures and possible returns, compare actual appearances
vs supported absences in the 13 games. Require three of each per changed
teammate and three games matching the intended combination together.
Control for the other high-minute teammates (at least three appearances
averaging 24+ minutes) against current absence reports. Missing logs alone
do not establish absence: use inactive lists, final bench listings with
230+ team minutes, or other-team appearances bracketing a transfer.
Unresolved trades, new starters without comparable roles, thin evidence
or material minutes/component shifts remain holds. Same-game appearances
are not proof of shared floor time or causation.

### V7 workload challenger (observation only)

The engine runs this study **after** live v6 publication and the existing
quality and minutes studies. No new odds calls, nominations, ranking weights,
dashboard inputs or entries. Both arms use the same pregame quotes, v6 model
estimates and EV floors. Over eligibility is unchanged. The existing diversity
cap can still change the mix when a lower enters or leaves the replay.

- `Workload_V7_Current`: most recent run's market-qualified checks, including
  HELD (neither arm selected the quote). Check DATE and RUN_ID against NBA_Status.
  V7_LOWER_CHECK describes the player, not an over recommendation.
- `Workload_V7_Captures`: first valid quote where either arm selects, per
  scope, date, event, player, market and side. Later refreshes do not overwrite
  that decision, line, book or American price. No historical backfill.
- `Workload_V7_Results`: grader matches prior dates by player, team, opponent
  and game date, using existing final boxes or unique played logs. Published
  rows also need a matching verified receipt. Missing or ambiguous results
  stay pending. A DNP requires explicit final evidence.
- `Workload_V7_Summary`: filter POLICY to `v7-workload-shadow-2` and start
  with BOARD / UNDER; compare V6, V7, BOTH,
  V7_ONLY (would add) and V6_ONLY (would remove). One unit per settled side;
  wins pay at the captured odds, pushes return stake and are excluded from
  hit rate. Pending and DNP rows have no return. Overlapping groups are not
  additive and props on one game or player are not independent.

BOARD compares published v6 picks to a capped replay on the same qualified
nominations. SCREEN compares uncapped eligibility across priced, model-qualified
markets, even if never nominated. SCREEN is not a second board. Do not sum
the two or interpret screen-only rows as publication receipts. The first paired
decision can precede a later v6 publication. This is not a replacement for the
live publication ledger or the v6 versus v5 quality study.

The second observation policy evaluates lowers from evidence, not V6's
CHANGING/UNKNOWN label or reason text. V6_WORKLOAD remains the comparison
label. A verified absence can differ from the last appearance if enough
comparable games exist and measured workloads agree. Trade holds (including
expired trade clearance), missing or stale lineup and injury evidence,
unresolved availability, rotation arrivals/departures, returns, restrictions
and role changes still block lowers. Where history permits, V7 records trends
even on a hold. Blank match counts mean no context comparison was made, not
zero matches. Only STABLE can pass the V7 lower check.

The original `v7-workload-shadow-1` rows still grade under their original
keys. Each version freezes its own first price and has its own summary.
Do not pool the two versions or count a repeated quote twice across versions.

Require 13 same-team appearances with consistent identity
and verified starter/bench assignment, including the latest eight team games.
Compare the last three with both the preceding five and preceding ten. Use
v6 minutes and opportunity bands plus a per-36 opportunity shift of at least
max(2, 25%). More than two of the last eight outside either individual band
against the earlier ten is volatile. Opportunities = FGA + 0.44 FTA + TOV.
Require at least three matches to today's adjusted absences in the eight.
Compare matching vs different games and each changed teammate listed out vs
not listed out, using the same bands where both groups have at least two games.
These are prospective heuristics, not fitted probabilities or causal evidence.
