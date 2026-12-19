# NBA ranks 4-7: pre-v5 audit

Snapshot: Dec 19, 2026, graded through Dec 18. Reconciled all 697 rows in
Comparison_Selections to Daily_Picks by SOURCE_ROW, checking game, date,
player, market, side, line, book and odds. Use publication rank on the first
pregame selection for each game/player/market/side. Exclude 14 DNP and four
pending, leaving 679 decisions and no pushes. One unit risked per recorded
price; profit on wins is odds/100 for positive odds or 100/abs(odds) otherwise.
Total: 346-333, -22.52 units. Not a record of placed wagers.

| Group | Ranks 1-3 ROI | Ranks 4-7 W-L | 4-7 units | 4-7 ROI | Ranks 8+ ROI |
|---|---:|---:|---:|---:|---:|
| All | +6.41% | 127-160 | -46.39 | -16.16% | +5.65% |
| Reconstructed | -8.51% | 59-93 | -39.50 | -25.99% | +5.32% |
| Direct receipts | +23.30% | 68-67 | -6.88 | -5.10% | +6.10% |
| EV-ranked subset of direct | +24.48% | 53-52 | -5.24 | -4.99% | +10.88% |

EV-ranked means a recorded selection policy (v1-v4, Nov 20 onward).
Restricting to its 31 runs with settled selections in both rank bands,
ranks 1-3 were 52-27 (+27.16%) and 4-7 were 53-51 (-4.08%).

## Where the middle lost units

- All 287: overs 123-157 (-46.88 units), lowers 4-3 (+0.50). Points
  (-13.95), points + assists (-7.83) and rebounds (-6.88) led losses.
- EV-ranked 105: 101 overs and four lowers. Points overs went 5-11
  (-6.63 units); everything else went 48-41 (+1.39). Negative prices went
  42-43 (-8.06), positive prices 11-9 (+2.82).
- Maxey went 3-8 (-5.32) in this subset, including five points picks.
  Removing him leaves +0.08 units. Player, market and price splits overlap.
- Workload status was missing for 46 of the 105. Of the remainder 56 were
  CHANGING (27-29) and three UNKNOWN (3-0); no stable control group.
  Only one settled post-move pick was identifiable from same-season team
  changes in the full selection sample, ranked 11, not 4-7.

These are exploratory, correlated slices across policy changes. Neither the
points sample nor individual players justify a blacklist or reranking.
Track the same predeclared rank bands prospectively by version. Quality
captures use first price per comparison group, so keep them separate from
this first-selection audit.
