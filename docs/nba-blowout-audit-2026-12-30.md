# NBA blowout and minutes audit | December 5-29, 2026

## What the history can tell us

296 Daily_Picks publications over 23 dates yielded 231 first selections by game, player, prop and side. Six DNPs and two unresolved first picks were excluded, not replaced by a later price. All 223 settled picks were overs, across 99 games. Each had a publication ID, pre-tip timestamp and captured odds; the recorded stat agreed with the grade. The 15-point threshold is descriptive. Quarter scores are outcomes, not information available at entry.

| Over cohort | Picks | W-L | Hit | Lost 5+ min | Net units | ROI |
|---|---:|---:|---:|---:|---:|---:|
| All | 223 | 111-112 | 49.8% | 34 | -13.24 | -5.9% |
| Q3 margin under 15 | 158 | 88-70 | 55.7% | 15 | 7.76 | 4.9% |
| Q3 behind by 15+ | 42 | 11-31 | 26.2% | 12 | -20.52 | -48.9% |
| Q3 ahead by 15+ | 23 | 12-11 | 52.2% | 7 | -0.48 | -2.1% |
| Either side 15+ | 65 | 23-42 | 35.4% | 19 | -21.00 | -32.3% |
| Either side 15+, lost 5+ minutes | 19 | 3-16 | 15.8% | 19 | -12.66 | -66.6% |
| Either side 15+, no 5-minute cut | 46 | 20-26 | 43.5% | 0 | -8.34 | -18.1% |
| Team strength gap 10+ | 52 | 37-15 | 71.2% | 7 | 17.43 | 33.5% |
| Team strength gap below 10 | 171 | 74-97 | 43.3% | 27 | -30.67 | -17.9% |

The largest losses were on teams trailing by 15+ after three quarters. Even when those players did not lose five minutes, their overs went 10-20. Lost time cannot explain everything. Several props can describe one player-game. Counting each player-game once, 16/53 lost five minutes in wide games vs 11/133 in the others. A short outing may also reflect injury, fouls, rotations or performance. No causation is assigned.

Minutes lost = (pregame ROLE_RECENT_MIN + ROLE_EARLIER_MIN) / 2 minus final minutes; the inputs cover the last three vs up to ten preceding appearances. One unit risked per selection; winning net +odds/100 at positive odds, 100/abs(odds) at negative odds, losses -1. Splits overlap. Player_Stats totals for both teams matched the completed ESPN score and period sums. Margins use the player's team perspective. No retroactive fills of missing spreads: none of the 296 publications retained one. No claim of a profitable pregame filter.

Recent team strength = difference between average team scoring margins over up to ten prior games (at least five, two-sided team minutes within five of regulation or OT totals). The 10+ gap subset had 13/52 picks in wide games vs 52/171 in the rest. Treat this as descriptive only, not a standalone veto.

## Sabonis rebounds + assists

| Date | Entering Q4 | Minutes | Q4 minutes | Line | Actual |
|---|---:|---:|---:|---:|---:|
| [2026-12-16](https://www.espn.com/nba/playbyplay/_/gameId/401910127) | -20 | 21 | 4.2 | 16.5 | 12 |
| [2026-12-20](https://www.espn.com/nba/playbyplay/_/gameId/401910153) | -13 | 36 | unverified | 15.5 | 19 |
| [2026-12-21](https://www.espn.com/nba/playbyplay/_/gameId/401910161) | -35 | 22 | 0 | 15.5 | 11 |
| [2026-12-27](https://www.espn.com/nba/playbyplay/_/gameId/401910200) | -4 | 29 | unverified | 16.5 | 19 |
| [2026-12-29](https://www.espn.com/nba/playbyplay/_/gameId/401910218) | -43 | 20 | 0 | 15.5 | 13 |

Fourth-quarter estimates use recorded starters and substitutions only if reconstructed minutes agree with the final minutes to within one minute. Unverified is not zero. December 29: Sacramento trailed by 43 at the end of the third. The 20 minutes played were 8.95 below the 28.95 pregame baseline. This small sample is not a player blacklist.

## Forward-only challenger

After the feed and receipts have published, the engine appends one row per publication to **Blowout_Captures**. The ranking, recommendations and entry builder never read it. No historical outcomes enter that slate's decision. No new secrets or workflow required.

- Use the same event, tip, teams and two-sided DraftKings spread from the existing game-odds pull, timestamped no more than four hours before observation. Negative is favorite. A missing quote is not a zero spread.
- Estimate production at the frozen minutes baseline, minus five and minus eight, using pooled per-minute output in up to ten prior same-team appearances this season (minimum five). MIN_TO_LINE is an average-rate threshold, not a guarantee. Track changes to the side of the line separately from picks already below it at baseline.
- Simulate PASS only on overs with an absolute spread of at least eight and a minus-five projection at or below the line. KEEP otherwise. TRACK_ONLY for missing evidence and unders; carry their live return unchanged. No automatic unders. The thresholds are experimental, not fitted or validated.
- **Blowout_Results** matches each verified publication to its own price and grade and records minutes, margins and Q4 minutes where available. Period context comes from cached final summaries. Missing context is blank, never a DNP or a zero. The grader preserves earlier observations on reruns.
- **Blowout_Summary** counts first exposures, including initial top-two ranks, pass/keep, player by quarter margin, market and spread groups. Compare ALL and TOP_2 net units, bets, hit rates, ROI and DELTA_NET. A simulated pass returns zero units without risking a stake. Pushes refund, DNPs and unsettled grades do not count. Review missed winners as well as avoided losses before any live change.

## Historical ledger

Source: [published NBA picks](https://docs.google.com/spreadsheets/d/12gBgVx_RCsIytjZHjfZWgLtG-R-zcPbYYE-CVFd4EDw/edit#gid=1743860789), Player_Stats and completed ESPN game scores. Links below identify the individual games. This is the audit sample, not challenger results.

| Date | Player | Match | Over | Odds | Actual | Base min | Min | Q3 margin | Final margin | Net |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| [2026-12-05](https://www.espn.com/nba/game/_/gameId/401909452) | Duncan Robinson | DET vs BOS | AST 1.5 | -162 | 3 | 26.93 | 30 | -7 | -14 | 0.62 |
| [2026-12-05](https://www.espn.com/nba/game/_/gameId/401909453) | Jaylen Wells | MEM vs POR | PTS 9.5 | -105 | 9 | 25.68 | 26 | 14 | 14 | -1.00 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937098) | James Harden | CLE vs ORL | FG3M 2.5 | +137 | 4 | 33.95 | 35 | -6 | -13 | 1.37 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937102) | Domantas Sabonis | SAC vs DEN | REB 11.5 | -112 | 13 | 29.08 | 30 | -12 | -13 | 0.89 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937099) | Trae Young | WAS vs NYK | PRA 25.5 | -120 | 29 | 32.03 | 35 | 4 | 3 | 0.83 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937096) | Alperen Sengun | HOU vs PHX | PA 26.5 | -115 | 43 | 33.27 | 37 | 17 | 11 | 0.87 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937096) | Alperen Sengun | HOU vs PHX | AST 6.5 | -115 | 8 | 33.27 | 37 | 17 | 11 | 0.87 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937101) | Luka Dončić | LAL vs OKC | FG3M 4.5 | -105 | 3 | 36.85 | 37 | -2 | 4 | -1.00 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937099) | Anthony Davis | WAS vs NYK | PRA 33.5 | -117 | 57 | 35.82 | 40 | 4 | 3 | 0.85 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937098) | Franz Wagner | ORL vs CLE | REB 5.5 | -149 | 7 | 35.88 | 37 | 6 | 13 | 0.67 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937099) | Karl-Anthony Towns | NYK vs WAS | FG3M 1.5 | -134 | 1 | 32.90 | 33 | -4 | -3 | -1.00 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937099) | Anthony Davis | WAS vs NYK | REB 9.5 | -107 | 16 | 35.82 | 40 | 4 | 3 | 0.93 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937101) | Luka Dončić | LAL vs OKC | PTS 31.5 | -120 | 27 | 36.85 | 37 | -2 | 4 | -1.00 |
| [2026-12-06](https://www.espn.com/nba/game/_/gameId/401937099) | Anthony Davis | WAS vs NYK | STL 0.5 | -236 | 1 | 35.82 | 40 | 4 | 3 | 0.42 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937106) | Saddiq Bey | NOP vs GSW | AST 2.5 | +144 | 4 | 32.23 | 27 | -4 | -1 | 1.44 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937103) | Davion Mitchell | MIA vs IND | PTS 14.5 | -109 | 11 | 36.80 | 34 | -19 | -28 | -1.00 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937106) | Zion Williamson | NOP vs GSW | PTS 20.5 | -123 | 29 | 33.98 | 32 | -4 | -1 | 0.81 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937104) | Scottie Barnes | TOR vs CHA | PR 31.5 | -108 | 61 | 36.12 | 39 | 0 | 6 | 0.93 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937103) | Bam Adebayo | MIA vs IND | STL 1.5 | +113 | 2 | 34.82 | 34 | -19 | -28 | 1.13 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937106) | Saddiq Bey | NOP vs GSW | RA 6.5 | -105 | 7 | 32.23 | 27 | -4 | -1 | 0.95 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937106) | Yaxel Lendeborg | GSW vs NOP | REB 7.5 | +106 | 9 | 32.75 | 26 | 4 | 1 | 1.06 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937106) | Trey Murphy III | NOP vs GSW | RA 7.5 | -112 | 4 | 33.68 | 30 | -4 | -1 | -1.00 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937104) | Immanuel Quickley | TOR vs CHA | FG3M 2.5 | -116 | 1 | 33.83 | 32 | 0 | 6 | -1.00 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937103) | Tyrese Haliburton | IND vs MIA | RA 10.5 | -105 | 7 | 30.17 | 21 | 19 | 28 | -1.00 |
| [2026-12-07](https://www.espn.com/nba/game/_/gameId/401937103) | Tyrese Haliburton | IND vs MIA | PA 21.5 | -108 | 37 | 30.17 | 21 | 19 | 28 | 0.93 |
| [2026-12-08](https://www.espn.com/nba/game/_/gameId/401937079) | Onyeka Okongwu | ATL vs BOS | RA 9.5 | -109 | 22 | 31.65 | 37 | -6 | -14 | 0.92 |
| [2026-12-08](https://www.espn.com/nba/game/_/gameId/401937079) | Onyeka Okongwu | ATL vs BOS | REB 7.5 | +103 | 14 | 31.65 | 37 | -6 | -14 | 1.03 |
| [2026-12-08](https://www.espn.com/nba/game/_/gameId/401937079) | Nickeil Alexander-Walker | ATL vs BOS | PR 22.5 | -119 | 26 | 31.82 | 36 | -6 | -14 | 0.84 |
| [2026-12-08](https://www.espn.com/nba/game/_/gameId/401937080) | Jaylen Wells | MEM vs SAS | FG3M 1.5 | -118 | 1 | 25.32 | 26 | -18 | -18 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937110) | Zion Williamson | NOP vs BKN | PTS 21.5 | -120 | 31 | 33.80 | 39 | 1 | -5 | 0.83 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937116) | Domantas Sabonis | SAC vs MIN | REB 11.5 | -121 | 13 | 28.72 | 29 | -8 | 3 | 0.83 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401938680) | Tyrese Maxey | PHI vs DET | PA 27.5 | -112 | 23 | 35.45 | 33 | -21 | -17 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937107) | Karl-Anthony Towns | NYK vs CHA | REB 11.5 | -134 | 10 | 33.18 | 38 | -8 | 11 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937112) | Scottie Barnes | TOR vs MIL | PTS 27.5 | -113 | 27 | 37.02 | 38 | 9 | 11 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937109) | Pascal Siakam | IND vs WAS | PA 24.5 | -123 | 23 | 31.12 | 28 | 2 | -1 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937113) | Shai Gilgeous-Alexander | OKC vs PHX | PTS 30.5 | -114 | 25 | 35.63 | 33 | 12 | 19 | -1.00 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401937109) | Trae Young | WAS vs IND | AST 8.5 | +110 | 12 | 32.85 | 33 | -2 | 1 | 1.10 |
| [2026-12-10](https://www.espn.com/nba/game/_/gameId/401938765) | Cooper Flagg | DAL vs POR | RA 13.5 | +103 | 18 | 35.32 | 37 | 24 | 34 | 1.03 |
| [2026-12-11](https://www.espn.com/nba/game/_/gameId/401909456) | Devin Vassell | SAS vs BOS | STL 1.5 | +156 | 0 | 32.25 | 32 | -12 | -10 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910094) | Bam Adebayo | MIA vs NYK | STL 1.5 | +142 | 0 | 32.33 | 31 | 15 | 6 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910094) | Davion Mitchell | MIA vs NYK | PTS 13.5 | -108 | 15 | 33.93 | 38 | 15 | 6 | 0.93 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910094) | Giannis Antetokounmpo | MIA vs NYK | PR 40.5 | -115 | 40 | 31.45 | 33 | 15 | 6 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910092) | Tristan da Silva | ORL vs PHI | FG3M 2.5 | +117 | 5 | 29.73 | 32 | 16 | 18 | 1.17 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910092) | Tyrese Maxey | PHI vs ORL | PTS 23.5 | -105 | 29 | 34.72 | 34 | -16 | -18 | 0.95 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910093) | Yaxel Lendeborg | GSW vs CLE | REB 7.5 | -111 | 7 | 31.30 | 36 | 2 | 10 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910092) | Franz Wagner | ORL vs PHI | AST 6.5 | +109 | 6 | 36.67 | 18 | 16 | 18 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910095) | Jaden McDaniels | MIN vs PHX | REB 5.5 | -140 | 4 | 34.37 | 30 | 18 | 12 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910095) | Devin Booker | PHX vs MIN | AST 4.5 | -151 | 3 | 36.07 | 36 | -18 | -12 | -1.00 |
| [2026-12-12](https://www.espn.com/nba/game/_/gameId/401910094) | Karl-Anthony Towns | NYK vs MIA | PTS 20.5 | -123 | 15 | 33.97 | 31 | -15 | -6 | -1.00 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910103) | Zach LaVine | SAC vs NOP | REB 2.5 | -108 | 8 | 32.25 | 32 | -14 | -12 | 0.93 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910100) | Pascal Siakam | IND vs DET | PTS 19.5 | -119 | 19 | 30.18 | 30 | 12 | 14 | -1.00 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910099) | Scottie Barnes | TOR vs OKC | PR 31.5 | -112 | 38 | 37.37 | 35 | 3 | -6 | 0.89 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910103) | Domantas Sabonis | SAC vs NOP | REB 11.5 | -130 | 7 | 30.13 | 19 | -14 | -12 | -1.00 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910099) | RJ Barrett | TOR vs OKC | PTS 16.5 | -123 | 16 | 33.55 | 29 | 3 | -6 | -1.00 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910101) | Jalen Smith | CHI vs HOU | PRA 20.5 | -121 | 18 | 24.73 | 24 | 1 | 8 | -1.00 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910098) | Julius Randle | BKN vs BOS | PA 24.5 | -114 | 30 | 35.08 | 32 | -14 | -10 | 0.88 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910098) | Julius Randle | BKN vs BOS | PTS 19.5 | -124 | 26 | 35.08 | 32 | -14 | -10 | 0.81 |
| [2026-12-13](https://www.espn.com/nba/game/_/gameId/401910102) | Darius Garland | LAC vs SAS | AST 6.5 | -120 | 7 | 30.88 | 38 | 7 | -5 | 0.83 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910113) | Jaden McDaniels | MIN vs UTA | RA 8.5 | -126 | 20 | 34.62 | 39 | 9 | 4 | 0.79 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910111) | Karl-Anthony Towns | NYK vs HOU | REB 11.5 | -123 | 13 | 34.05 | 28 | 13 | 6 | 0.81 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910108) | Davion Mitchell | MIA vs CHI | PTS 14.5 | -102 | 10 | 34.05 | 35 | 11 | 5 | -1.00 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910106) | Tyrese Maxey | PHI vs ORL | PTS 23.5 | -110 | 15 | 34.83 | 31 | -26 | -32 | -1.00 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910106) | LeBron James | PHI vs ORL | PRA 29.5 | -111 | 21 | 32.98 | 29 | -26 | -32 | -1.00 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910107) | Anthony Davis | WAS vs BOS | RA 12.5 | -120 | 14 | 35.35 | 33 | -28 | -31 | 0.83 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910104) | Naz Reid | CHA vs TOR | FG3M 1.5 | -191 | 0 | 35.30 | 33 | 4 | 11 | -1.00 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910108) | Giannis Antetokounmpo | MIA vs CHI | REB 12.5 | +101 | 13 | 31.67 | 33 | 11 | 5 | 1.01 |
| [2026-12-14](https://www.espn.com/nba/game/_/gameId/401910107) | Trae Young | WAS vs BOS | AST 8.5 | +106 | 6 | 33.30 | 31 | -28 | -31 | -1.00 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | Tobias Harris | SAS vs CLE | PTS 8.5 | +101 | 11 | 32.72 | 22 | 2 | 4 | 1.01 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | Tobias Harris | SAS vs CLE | REB 3.5 | -107 | 6 | 32.72 | 22 | 2 | 4 | 0.93 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | James Harden | CLE vs SAS | FG3M 2.5 | +111 | 3 | 33.43 | 36 | -2 | -4 | 1.11 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | Stephon Castle | SAS vs CLE | FG3M 1.5 | -160 | 3 | 34.80 | 36 | 2 | 4 | 0.63 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | Jarrett Allen | CLE vs SAS | REB 7.5 | -120 | 12 | 28.98 | 32 | -2 | -4 | 0.83 |
| [2026-12-15](https://www.espn.com/nba/game/_/gameId/401910115) | Donovan Mitchell | CLE vs SAS | PA 28.5 | -119 | 30 | 34.52 | 36 | -2 | -4 | 0.84 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910123) | RJ Barrett | TOR vs SAS | PA 18.5 | -108 | 19 | 32.47 | 33 | -14 | -13 | 0.93 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910125) | Davion Mitchell | MIA vs MEM | PA 21.5 | -104 | 26 | 33.97 | 37 | -5 | -7 | 0.96 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910126) | Zion Williamson | NOP vs NYK | PTS 20.5 | -117 | 28 | 34.70 | 36 | 4 | -1 | 0.85 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910125) | Giannis Antetokounmpo | MIA vs MEM | PRA 44.5 | -112 | 35 | 31.50 | 34 | -5 | -7 | -1.00 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910117) | Trae Young | WAS vs BOS | PTS 14.5 | -117 | 17 | 32.13 | 36 | -1 | -5 | 0.85 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910117) | Trae Young | WAS vs BOS | PRA 25.5 | -118 | 31 | 32.13 | 36 | -1 | -5 | 0.85 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910117) | Anthony Davis | WAS vs BOS | PA 22.5 | -126 | 34 | 34.48 | 38 | -1 | -5 | 0.79 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910123) | Scottie Barnes | TOR vs SAS | PR 33.5 | -118 | 19 | 36.47 | 27 | -14 | -13 | -1.00 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910125) | Davion Mitchell | MIA vs MEM | AST 8.5 | +113 | 10 | 33.97 | 37 | -5 | -7 | 1.13 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910127) | Shai Gilgeous-Alexander | OKC vs SAC | FG3M 2.5 | +144 | 2 | 35.83 | 30 | 20 | 11 | -1.00 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910126) | Michael Porter Jr. | NOP vs NYK | FG3M 2.5 | -164 | 3 | 35.42 | 31 | 4 | -1 | 0.61 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910129) | Jaden McDaniels | MIN vs LAL | REB 5.5 | -142 | 5 | 34.95 | 39 | -2 | -3 | -1.00 |
| [2026-12-16](https://www.espn.com/nba/game/_/gameId/401910127) | Domantas Sabonis | SAC vs OKC | RA 16.5 | -120 | 12 | 28.25 | 21 | -20 | -11 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | Tyrese Maxey | PHI vs DAL | REB 3.5 | +129 | 2 | 33.58 | 33 | 3 | 3 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | LeBron James | PHI vs DAL | PRA 28.5 | -117 | 34 | 32.02 | 38 | 3 | 3 | 0.85 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | Tyrese Maxey | PHI vs DAL | PA 28.5 | -105 | 35 | 33.58 | 33 | 3 | 3 | 0.95 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | Tyrese Maxey | PHI vs DAL | PTS 22.5 | -125 | 31 | 33.58 | 33 | 3 | 3 | 0.80 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | Joel Embiid | PHI vs DAL | RA 12.5 | -115 | 4 | 30.82 | 31 | 3 | 3 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | VJ Edgecombe | PHI vs DAL | REB 5.5 | +117 | 5 | 34.50 | 40 | 3 | 3 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910130) | Kelly Oubre Jr. | IND vs POR | PTS 13.5 | -101 | 9 | 29.22 | 24 | -11 | -8 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910130) | Pascal Siakam | IND vs POR | FG3M 1.5 | -115 | 1 | 29.05 | 36 | -11 | -8 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | Cooper Flagg | DAL vs PHI | STL 1.5 | -110 | 1 | 36.88 | 39 | -3 | -3 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910131) | VJ Edgecombe | PHI vs DAL | AST 4.5 | +120 | 4 | 34.50 | 40 | 3 | 3 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910132) | Christian Braun | DEN vs ATL | STL 1.5 | +168 | 1 | 31.42 | 33 | 0 | -7 | -1.00 |
| [2026-12-17](https://www.espn.com/nba/game/_/gameId/401910130) | Kelly Oubre Jr. | IND vs POR | BLK 0.5 | -118 | 0 | 29.22 | 24 | -11 | -8 | -1.00 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910134) | Giannis Antetokounmpo | MIA vs LAC | PR 39.5 | -108 | 44 | 32.47 | 32 | 18 | 11 | 0.93 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910137) | Julius Randle | BKN vs ORL | AST 3.5 | -134 | 3 | 34.55 | 37 | -2 | -4 | -1.00 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910134) | Giannis Antetokounmpo | MIA vs LAC | REB 11.5 | -137 | 14 | 32.47 | 32 | 18 | 11 | 0.73 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910140) | Alperen Sengun | HOU vs MEM | AST 6.5 | -138 | 7 | 31.03 | 34 | 27 | 27 | 0.72 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910144) | Victor Wembanyama | SAS vs CHI | FG3M 1.5 | -160 | 3 | 33.42 | 34 | 6 | -4 | 0.63 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910142) | Jaden McDaniels | MIN vs LAL | REB 5.5 | -127 | 8 | 35.35 | 39 | -5 | -15 | 0.79 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910137) | Julius Randle | BKN vs ORL | PA 25.5 | -113 | 27 | 34.55 | 37 | -2 | -4 | 0.88 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910138) | James Harden | CLE vs DET | FG3M 2.5 | +100 | 3 | 34.92 | 36 | -10 | -9 | 1.00 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910138) | Donovan Mitchell | CLE vs DET | PA 27.5 | -109 | 29 | 35.03 | 35 | -10 | -9 | 0.92 |
| [2026-12-18](https://www.espn.com/nba/game/_/gameId/401910144) | Stephon Castle | SAS vs CHI | FG3M 1.5 | -169 | 2 | 34.23 | 36 | 6 | -4 | 0.59 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910148) | Christian Braun | DEN vs LAL | AST 2.5 | +107 | 4 | 32.02 | 33 | 2 | -8 | 1.07 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910146) | Anthony Black | ORL vs ATL | AST 4.5 | -118 | 4 | 31.13 | 26 | -6 | -8 | -1.00 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910146) | Desmond Bane | ORL vs ATL | FG3M 3.5 | -102 | 5 | 33.00 | 35 | -6 | -8 | 0.98 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910148) | Derrick Jones Jr. | DEN vs LAL | PTS 7.5 | -121 | 12 | 26.48 | 21 | 2 | -8 | 0.83 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910148) | Rui Hachimura | DEN vs LAL | REB 4.5 | -101 | 6 | 28.82 | 33 | 2 | -8 | 0.99 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910148) | Rui Hachimura | DEN vs LAL | PR 16.5 | -102 | 15 | 28.82 | 33 | 2 | -8 | -1.00 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910146) | Anthony Black | ORL vs ATL | RA 9.5 | +105 | 9 | 31.13 | 26 | -6 | -8 | -1.00 |
| [2026-12-19](https://www.espn.com/nba/game/_/gameId/401910145) | Jrue Holiday | POR vs CHA | RA 6.5 | -122 | 15 | 29.87 | 34 | -2 | 11 | 0.82 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910150) | Alperen Sengun | HOU vs TOR | FG3M 0.5 | +110 | 2 | 31.45 | 36 | -3 | -2 | 1.10 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910155) | Zion Williamson | NOP vs SAS | PTS 21.5 | -107 | 17 | 34.87 | 40 | -18 | -13 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Domantas Sabonis | SAC vs MIA | RA 15.5 | -117 | 19 | 27.83 | 36 | -13 | -12 | 0.85 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Giannis Antetokounmpo | MIA vs SAC | PR 40.5 | -118 | 43 | 32.40 | 33 | 13 | 12 | 0.85 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Domantas Sabonis | SAC vs MIA | REB 11.5 | -121 | 15 | 27.83 | 36 | -13 | -12 | 0.83 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Bam Adebayo | MIA vs SAC | STL 1.5 | +134 | 3 | 34.97 | 34 | 13 | 12 | 1.34 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910150) | Alperen Sengun | HOU vs TOR | AST 6.5 | -130 | 7 | 31.45 | 36 | -3 | -2 | 0.77 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910152) | James Harden | CLE vs UTA | FG3M 2.5 | -111 | 2 | 34.85 | 34 | -2 | 4 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910155) | Victor Wembanyama | SAS vs NOP | FG3M 1.5 | -197 | 0 | 32.83 | 35 | 18 | 13 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910155) | Zion Williamson | NOP vs SAS | PA 24.5 | -105 | 20 | 34.87 | 40 | -18 | -13 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Davion Mitchell | MIA vs SAC | AST 8.5 | +102 | 9 | 35.73 | 32 | 13 | 12 | 1.02 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910153) | Giannis Antetokounmpo | MIA vs SAC | REB 11.5 | -139 | 10 | 32.40 | 33 | 13 | 12 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910149) | Anthony Davis | WAS vs BKN | RA 12.5 | -136 | 12 | 34.77 | 35 | -4 | -3 | -1.00 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910158) | Darius Garland | LAC vs IND | AST 6.5 | +104 | 13 | 30.42 | 37 | -7 | -8 | 1.04 |
| [2026-12-20](https://www.espn.com/nba/game/_/gameId/401910158) | Kelly Oubre Jr. | IND vs LAC | PTS 13.5 | -105 | 12 | 27.92 | 26 | 7 | 8 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910161) | Anthony Black | ORL vs SAC | AST 4.5 | +101 | 4 | 30.20 | 28 | 35 | 33 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | VJ Edgecombe | PHI vs CHA | RA 8.5 | -140 | 12 | 36.02 | 37 | -16 | -11 | 0.71 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | Tyrese Maxey | PHI vs CHA | RA 7.5 | -129 | 4 | 33.43 | 36 | -16 | -11 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | LeBron James | PHI vs CHA | PRA 29.5 | -122 | 35 | 32.97 | 34 | -16 | -11 | 0.82 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910164) | Jaden McDaniels | MIN vs PHX | REB 5.5 | -132 | 4 | 36.50 | 32 | -4 | -6 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910167) | Luka Dončić | LAL vs IND | FG3M 4.5 | -116 | 5 | 36.47 | 36 | 3 | 1 | 0.86 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | Tyrese Maxey | PHI vs CHA | PA 30.5 | -106 | 21 | 33.43 | 36 | -16 | -11 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910161) | Domantas Sabonis | SAC vs ORL | RA 15.5 | +100 | 11 | 30.42 | 22 | -35 | -33 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910165) | Zion Williamson | NOP vs MEM | PTS 21.5 | -102 | 8 | 36.32 | 29 | -14 | -12 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910163) | Bam Adebayo | MIA vs CHI | STL 1.5 | +127 | 1 | 35.05 | 36 | 13 | 6 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910161) | Darius Acuff Jr. | SAC vs ORL | RA 9.5 | -129 | 7 | 36.03 | 29 | -35 | -33 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910163) | Davion Mitchell | MIA vs CHI | AST 8.5 | -113 | 9 | 34.98 | 33 | 13 | 6 | 0.88 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | Tyrese Maxey | PHI vs CHA | PTS 25.5 | -106 | 18 | 33.43 | 36 | -16 | -11 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910167) | Austin Reaves | LAL vs IND | PR 27.5 | -120 | 18 | 36.88 | 37 | 3 | 1 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910163) | Giannis Antetokounmpo | MIA vs CHI | PR 40.5 | -113 | 33 | 32.50 | 29 | 13 | 6 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910161) | Darius Acuff Jr. | SAC vs ORL | PA 28.5 | -122 | 23 | 36.03 | 29 | -35 | -33 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910162) | Deni Avdija | POR vs BKN | PA 30.5 | -105 | 18 | 35.28 | 32 | -21 | -17 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910160) | James Harden | CLE vs NYK | REB 4.5 | +116 | 2 | 34.62 | 35 | 9 | 7 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910159) | LeBron James | PHI vs CHA | REB 6.5 | +117 | 5 | 32.97 | 34 | -16 | -11 | -1.00 |
| [2026-12-21](https://www.espn.com/nba/game/_/gameId/401910163) | Giannis Antetokounmpo | MIA vs CHI | REB 12.5 | -103 | 9 | 32.50 | 29 | 13 | 6 | -1.00 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910171) | Brandin Podziemski | GSW vs DAL | PTS 14.5 | -128 | 29 | 34.20 | 33 | -13 | -10 | 0.78 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910169) | Trae Young | WAS vs TOR | AST 8.5 | +108 | 11 | 33.82 | 34 | -5 | 7 | 1.08 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910171) | Yaxel Lendeborg | GSW vs DAL | REB 6.5 | -144 | 4 | 31.73 | 33 | -13 | -10 | -1.00 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910169) | Trae Young | WAS vs TOR | RA 10.5 | -110 | 15 | 33.82 | 34 | -5 | 7 | 0.91 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910169) | Anthony Davis | WAS vs TOR | PA 25.5 | -109 | 16 | 35.32 | 33 | -5 | 7 | -1.00 |
| [2026-12-22](https://www.espn.com/nba/game/_/gameId/401910169) | Alex Sarr | WAS vs TOR | AST 1.5 | -102 | 1 | 25.25 | 27 | -5 | 7 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910177) | Bam Adebayo | MIA vs CHI | STL 1.5 | +148 | 2 | 34.77 | 28 | -16 | -33 | 1.48 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910177) | Davion Mitchell | MIA vs CHI | AST 8.5 | +110 | 9 | 34.60 | 32 | -16 | -33 | 1.10 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910177) | Giannis Antetokounmpo | MIA vs CHI | PR 40.5 | -119 | 37 | 31.92 | 25 | -16 | -33 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910179) | Alperen Sengun | HOU vs PHI | AST 6.5 | -142 | 7 | 32.10 | 32 | 30 | 27 | 0.70 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910184) | Luka Dončić | LAL vs DEN | FG3M 4.5 | -114 | 4 | 36.55 | 24 | -25 | -22 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910184) | Nikola Jokić | DEN vs LAL | AST 8.5 | -107 | 10 | 35.30 | 30 | 25 | 22 | 0.93 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910177) | Davion Mitchell | MIA vs CHI | PTS 13.5 | -104 | 12 | 34.60 | 32 | -16 | -33 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910176) | Julius Randle | BKN vs SAS | PA 23.5 | -114 | 24 | 33.77 | 39 | -6 | -4 | 0.88 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910173) | Desmond Bane | ORL vs CHA | FG3M 3.5 | -106 | 4 | 33.00 | 39 | -14 | -15 | 0.94 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910176) | Stephon Castle | SAS vs BKN | FG3M 1.5 | -145 | 3 | 33.65 | 33 | 6 | 4 | 0.69 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910179) | Alperen Sengun | HOU vs PHI | FG3M 0.5 | -140 | 1 | 32.10 | 32 | 30 | 27 | 0.71 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910174) | Trae Young | WAS vs CLE | AST 8.5 | -103 | 6 | 33.53 | 33 | -7 | -13 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910186) | Darius Garland | LAC vs GSW | AST 6.5 | -133 | 2 | 30.40 | 8 | 17 | 5 | -1.00 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910176) | Victor Wembanyama | SAS vs BKN | RA 14.5 | -122 | 16 | 33.40 | 34 | 6 | 4 | 0.82 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910186) | Brandin Podziemski | GSW vs LAC | FG3M 2.5 | +115 | 5 | 34.48 | 37 | -17 | -5 | 1.15 |
| [2026-12-23](https://www.espn.com/nba/game/_/gameId/401910186) | Yaxel Lendeborg | GSW vs LAC | REB 6.5 | -133 | 10 | 32.20 | 34 | -17 | -5 | 0.75 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909098) | Davion Mitchell | MIA vs BOS | PA 20.5 | -118 | 6 | 33.92 | 20 | -34 | -46 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909098) | Davion Mitchell | MIA vs BOS | AST 7.5 | -124 | 2 | 33.92 | 20 | -34 | -46 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909098) | Bam Adebayo | MIA vs BOS | STL 1.5 | +136 | 1 | 33.48 | 22 | -34 | -46 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909098) | Giannis Antetokounmpo | MIA vs BOS | PR 38.5 | -119 | 28 | 30.75 | 28 | -34 | -46 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909098) | Giannis Antetokounmpo | MIA vs BOS | PTS 26.5 | -108 | 21 | 30.75 | 28 | -34 | -46 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909097) | Karl-Anthony Towns | NYK vs SAS | PA 22.5 | -125 | 17 | 34.18 | 35 | -7 | -2 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909097) | Karl-Anthony Towns | NYK vs SAS | PTS 19.5 | -104 | 15 | 34.18 | 35 | -7 | -2 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909097) | Victor Wembanyama | SAS vs NYK | RA 14.5 | -120 | 13 | 34.32 | 35 | 7 | 2 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909097) | Stephon Castle | SAS vs NYK | FG3M 1.5 | -186 | 1 | 33.25 | 35 | 7 | 2 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909097) | Stephon Castle | SAS vs NYK | PTS 15.5 | -119 | 4 | 33.25 | 35 | 7 | 2 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909101) | Brandin Podziemski | GSW vs DEN | FG3M 2.5 | -105 | 3 | 34.43 | 34 | -8 | -8 | 0.95 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909101) | Yaxel Lendeborg | GSW vs DEN | REB 7.5 | +108 | 7 | 32.78 | 36 | -8 | -8 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909101) | Jamal Murray | DEN vs GSW | REB 4.5 | +119 | 3 | 33.73 | 37 | 8 | 8 | -1.00 |
| [2026-12-25](https://www.espn.com/nba/game/_/gameId/401909101) | Jamal Murray | DEN vs GSW | BLK 0.5 | -116 | 1 | 33.73 | 37 | 8 | 8 | 0.86 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910187) | Trae Young | WAS vs POR | AST 7.5 | -109 | 10 | 33.78 | 34 | 11 | 10 | 0.92 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910190) | Zion Williamson | NOP vs BKN | PTS 21.5 | -123 | 29 | 35.35 | 39 | -4 | -3 | 0.81 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910187) | Deni Avdija | POR vs WAS | PA 30.5 | -107 | 13 | 36.13 | 34 | -11 | -10 | -1.00 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910188) | Onyeka Okongwu | ATL vs CHA | REB 7.5 | +105 | 8 | 29.72 | 33 | -3 | -4 | 1.05 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910187) | Jrue Holiday | POR vs WAS | FG3M 1.5 | -166 | 2 | 31.48 | 29 | -11 | -10 | 0.60 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910191) | Desmond Bane | ORL vs TOR | FG3M 3.5 | +101 | 3 | 33.53 | 38 | 5 | 10 | -1.00 |
| [2026-12-26](https://www.espn.com/nba/game/_/gameId/401910191) | Anthony Black | ORL vs TOR | AST 4.5 | +113 | 6 | 29.37 | 37 | 5 | 10 | 1.13 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910204) | Brandin Podziemski | GSW vs MIN | FG3M 2.5 | +113 | 2 | 34.53 | 36 | -4 | 1 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910200) | Zach LaVine | SAC vs UTA | FG3M 2.5 | +115 | 1 | 29.82 | 36 | -4 | -5 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910195) | Alperen Sengun | HOU vs OKC | AST 6.5 | -139 | 4 | 33.70 | 40 | -9 | -17 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910195) | Amen Thompson | HOU vs OKC | PTS 14.5 | -127 | 11 | 31.70 | 32 | -9 | -17 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910200) | Domantas Sabonis | SAC vs UTA | RA 16.5 | -110 | 19 | 29.82 | 29 | -4 | -5 | 0.91 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910196) | James Harden | CLE vs WAS | FG3M 2.5 | -116 | 2 | 34.60 | 36 | 20 | 19 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910201) | Jrue Holiday | POR vs DET | FG3M 1.5 | -150 | 3 | 31.10 | 29 | -22 | -7 | 0.67 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910195) | Kevin Durant | HOU vs OKC | PTS 20.5 | -105 | 18 | 32.22 | 36 | -9 | -17 | -1.00 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910205) | Tyrese Maxey | PHI vs LAC | RA 7.5 | -151 | 13 | 34.03 | 39 | 4 | 2 | 0.66 |
| [2026-12-27](https://www.espn.com/nba/game/_/gameId/401910201) | Deni Avdija | POR vs DET | PA 29.5 | -115 | 18 | 35.33 | 35 | -22 | -7 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910207) | Saddiq Bey | NOP vs TOR | REB 3.5 | +108 | 3 | 26.37 | 23 | -17 | -13 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910207) | Jeremiah Fears | NOP vs TOR | REB 3.5 | -114 | 4 | 33.33 | 29 | -17 | -13 | 0.88 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910209) | Collin Gillespie | PHX vs GSW | STL 1.5 | +162 | 1 | 27.33 | 17 | 11 | 3 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910207) | Zion Williamson | NOP vs TOR | PTS 22.5 | -107 | 12 | 35.80 | 30 | -17 | -13 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910208) | Jarrett Allen | CLE vs BOS | PR 18.5 | -120 | 16 | 29.43 | 27 | -2 | -14 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910210) | Donte DiVincenzo | MIN vs DEN | PTS 9.5 | -108 | 8 | 24.28 | 21 | 13 | 12 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910208) | Donovan Mitchell | CLE vs BOS | PR 26.5 | -111 | 27 | 35.27 | 36 | -2 | -14 | 0.90 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910208) | Evan Mobley | CLE vs BOS | AST 2.5 | -140 | 5 | 32.90 | 34 | -2 | -14 | 0.71 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910209) | Yaxel Lendeborg | GSW vs PHX | REB 6.5 | -146 | 4 | 33.58 | 32 | -11 | -3 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910210) | Jaden McDaniels | MIN vs DEN | STL 1.5 | +173 | 0 | 34.65 | 34 | 13 | 12 | -1.00 |
| [2026-12-28](https://www.espn.com/nba/game/_/gameId/401910208) | James Harden | CLE vs BOS | REB 3.5 | -161 | 5 | 34.78 | 36 | -2 | -14 | 0.62 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910217) | Julius Randle | BKN vs POR | PA 24.5 | -117 | 30 | 35.20 | 35 | -8 | -14 | 0.85 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910218) | Domantas Sabonis | SAC vs PHI | RA 15.5 | -133 | 13 | 28.95 | 20 | -43 | -43 | -1.00 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910219) | Alperen Sengun | HOU vs LAL | AST 6.5 | -128 | 6 | 34.60 | 38 | -11 | -18 | -1.00 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910218) | Tyrese Maxey | PHI vs SAC | REB 3.5 | +121 | 2 | 34.48 | 23 | 43 | 43 | -1.00 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910219) | Alperen Sengun | HOU vs LAL | FG3M 0.5 | -120 | 1 | 34.60 | 38 | -11 | -18 | 0.83 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910219) | Luka Dončić | LAL vs HOU | AST 6.5 | -136 | 10 | 34.67 | 35 | 11 | 18 | 0.74 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910219) | Fred VanVleet | HOU vs LAL | RA 7.5 | -121 | 5 | 29.38 | 30 | -11 | -18 | -1.00 |
| [2026-12-29](https://www.espn.com/nba/game/_/gameId/401910219) | Quentin Grimes | LAL vs HOU | PTS 8.5 | -120 | 21 | 29.90 | 30 | 11 | 18 | 0.83 |
