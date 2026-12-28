# NBA made threes: observation only (nba-threes-v1)

Run the NBA engine before tip, then the grader after the Eastern game date.
No backfill: the first eligible capture starts the test. No extra odds or box
score requests. The engine runs this after publication. Neither the live
selection policy nor Slips reads these tabs.

## Start here

- Threes_Captures: frozen FG3M pairs, inputs, decision and reason. Both odds
  must come from the same reference quote at most four hours old; no best-book
  mixing. Requires an available, unrestricted player and matching matchup.
  The engine logs matched versus published FG3M counts. A missing pair is not
  a pass. Each ranked run is saved; unranked screens keep the first quote.
- Threes_Results: original observations plus status, minutes, attempts, makes,
  both hypothetical returns, live return and challenger return. Published
  rows require a matching verified receipt and consistent grade. A grade
  alone can settle returns without filling in missing attempts or minutes.
  Unresolved games stay pending. DNPs are excluded; pushes refund the stake.
- Threes_Summary: begin with GROUP=TOP_2_LIVE_OVER and DECISION=ALL.
  DELTA_NET is challenger minus live on the same settled opportunities.
  Positive means better than live, not necessarily profitable. Each side
  risks one unit per play at its own captured American price. PASS risks
  zero; ALWAYS_OVER_NET and ALWAYS_UNDER_NET still show both alternatives.
  ROI_PCT divides by challenger bets, LIVE_ROI_PCT by settled live picks.
  Neither uses pending picks. These are singles, not parlays.

Groups overlap; do not add them. ALL_MARKETS uses the first matched player
quote per event, even if unranked. PUBLISHED uses the first ranked capture
per player/event. Unverified receipts stay pending and are not used for rank
splits. TOP_2 means rank 1 or 2 on that first ranked capture, not the best
two threes on the slate. TOP_2_10AM restricts this to the day's first verified
board published in the 10 AM Eastern hour. TOP_2_REFRESH_DEBUT is a first
appearance at rank 1 or 2 on a later board. TOP_2_ANYTIME includes promotions
at their first captured Top 2 price; TOP_2_PROMOTED isolates those promotions.
The 2.5 line and last-five 7-attempt splits are descriptive, not filters.

## Frozen hypothesis

Estimate minutes from equal parts last 3 and last 10. Multiply by the mean of
attempts/minute over the last 5 and up to 15 appearances. Use only earlier
current-season, current-team games, respecting a stable role baseline for
volume (minimum 5 appearances). Estimate sustainable shooting from up to 30
games plus 40 prior attempts at 36%. The prior, windows and thresholds are
test assumptions, not calibrated probabilities.

Blend Poisson made-three probabilities equally with the margin-removed
two-sided market, retaining push mass for integer lines. Take the higher
estimated return only at 5% or above, subject to trade, return and workload
holds. Lowers require fresh verified stable workload. Otherwise pass.
A negative VOLUME_3PM_DELTA means fewer expected makes due to fewer attempts;
SHOOTING_3PM_DELTA compares actual makes to the forecast rate on actual
attempts. Together they equal actual minus projected makes. Zero attempts
leave shooting percentage blank. ATTEMPT_MAE covers only ATTEMPT_N rows
with both forecast and actual attempts.
