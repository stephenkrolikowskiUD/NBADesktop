# NBA minutes challenger (observation only)

Policy: `minutes-shadow-v1`. No changes to Daily_Picks, live qualification,
ranking, publication receipts, or official grades. Study failures log warnings
without aborting normal picks or grading.

## Capture

After normal publication, the engine captures eligible numeric-model candidates,
not just AI-selected picks. Requires timezone-aware quote <= capture < tipoff,
at least five positive-minute games from the same team and analysis season,
and one unambiguous player ID. Same-day and future logs are excluded.

Expected minutes = 50% last-three mean + 50% last-ten mean (up to ten available).
The descriptive low/high band is expected minutes +/- max(3, population standard
deviation); it is not a calibrated confidence interval. This first challenger
does not invent injury-driven minutes or starting assignments. Workload status
and reasons are preserved, including unknown/changing status.

Historical per-minute production is scaled to expected minutes and passed through
the existing market-prior estimator at the captured price/line. Base and shadow
overs use the existing numeric thresholds, without AI proposal or diversity caps.
They are hypothetical candidate portfolios, not a reproduction of the live board.
Baseline and shadow can have different sample sizes, so returns alone do not
establish improvement.

H2H count, game dates, average stat and minutes are captured from available
same-team, analysis-season history. This may be restricted by the upstream stable
role baseline. Role comparability remains unverified. H2H never changes the shadow
probability or selection. Zero meetings remain missing, not zero performance.

## Sheets and results

- `Minutes_Shadow_History`: immutable per-run captures, retained across runs.
- `Minutes_Shadow_Current`: latest nonempty eligible capture; check DATE/RUN_ID.
- `Minutes_Shadow_Results`: earliest valid capture per player/event/market.
- `Minutes_Shadow_Summary`: all tracked, baseline-qualified and shadow-qualified
  overs, hypothetical one-unit return and minutes mean absolute error.

Run the engine to capture; after games, refresh the engine's Player_Stats and run
the grader. Results use available prior-day box scores, matched by ID/date/team/
opponent. They are labeled BOX_SCORE_OBSERVED, not independently verified game
finality. Missing, duplicate, same-day and zero-minute logs stay unresolved rather
than becoming losses or inferred DNPs. Pushes return zero. Multiple markets for
one player/game are correlated. Grader reruns recompute reports, not inputs.

Do not backfill prospective captures. Do not enable live ranking changes based on
a few slates. Compare minute error and over outcomes across workload groups,
markets and dates; test H2H only as a separate supporting feature afterward.
