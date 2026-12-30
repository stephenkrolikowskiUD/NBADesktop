import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import nba_threes as t
from nba_lineup_recovery import append_observations
from nba_rotation import POLICY as WORKLOAD_POLICY

DAY = '2026-12-20'
NEXT = '2026-12-21'
NOW = datetime(2026, 12, 20, 15, 5, tzinfo=timezone.utc)
TIP = '2026-12-21T00:00:00Z'
NAME = 'Test Player Jr.'
PERSON = dict(PLAYER_NAME=NAME, CURRENT_TEAM='PHI', TONIGHT_OPP='BOS', STATUS='AVAILABLE',
              COMMENCE_TIME=TIP, WORKLOAD_STATUS='STABLE', WORKLOAD_POLICY=WORKLOAD_POLICY,
              WORKLOAD_HISTORY_N=10, WORKLOAD_DATE=DAY, WORKLOAD_BASELINE_SINCE='2026-12-01',
              WORKLOAD_CHECKED_AT='2026-12-20T15:00:00Z', WORKLOAD_VALID_UNTIL='2026-12-20T19:00:00Z')
QUOTE = dict(PLAYER_NAME='Test Player', EVENT_ID='event', METRIC='FG3M', BOOK='draftkings',
             QUOTE_TIME='2026-12-20T15:00:00Z', COMMENCE_TIME=TIP, DK_LINE=2.5,
             OVER_ODDS=-110, UNDER_ODDS=-110)
PICK = dict(player=NAME, DATE=DAY, team='PHI', opponent='BOS', RUN_ID='first', PUBLICATION_ID='pub',
            prop_type='FG3M', rank=1, line=2.5, lean='OVER', ODDS=-110, HIT='NO', ACTUAL_STAT=2,
            publication_cohort='VERIFIED_PREGAME_FEED', PUBLISHED_AT_UTC='2026-12-20T15:03:00Z',
            **{k: QUOTE[k] for k in ('EVENT_ID', 'BOOK', 'QUOTE_TIME', 'COMMENCE_TIME')})
FINAL = dict(PLAYER_ID=10, PLAYER_NAME=NAME, TEAM_ABBREVIATION='PHI', GAME_OPP='BOS',
             GAME_DATE=DAY, FG3M=2, FG3A=7, MIN=32, FINAL=True)


def logs(attempts=10, made=4):
    return [dict(FINAL, SEASON='2026-27', GAME_DATE=f'2026-12-{d}', FG3A=attempts, FG3M=made,
                 MIN=30) for d in range(10, 20)]


def capture(history=None, pick=None, quote=QUOTE, person=PERSON, now=NOW):
    return t.capture(DAY, pick['RUN_ID'] if pick else 'first', now, [quote], [person],
                     {NAME: logs() if history is None else history}, [pick] if pick else [],
                     {'event': {'PHI', 'BOS'}}, t.norm)


def groups(rows):
    return {g['GROUP']: g for g in t.summarize(rows) if g['DECISION'] == 'ALL'}


class Threes(unittest.TestCase):
    def test_projection_no_leakage_or_short_streak_chasing(self):
        history = logs(8, 2)
        for g in history[-5:]:
            g.update(FG3M=6)
        row, = capture(history + [dict(FINAL, SEASON='2026-27', FG3M=7),
                                  dict(history[0], TEAM_ABBREVIATION='NYK')])
        self.assertEqual((row['PROJECTED_MIN'], row['PROJECTED_3PA']), (30, 8))
        self.assertEqual(row['L5_3P_PCT'], 75)
        self.assertAlmostEqual(row['SUSTAINABLE_3P_PCT'], 100 * (40 + 14.4) / 120)
        self.assertEqual(row['DECISION'], 'OVER')
        self.assertEqual(capture(history[:4])[0]['REASON'], 'INSUFFICIENT_HISTORY')
        self.assertEqual(capture(history + [history[-1]])[0]['DECISION'], 'PASS')
        self.assertEqual(capture(history, person=dict(PERSON, WORKLOAD_BASELINE_SINCE='2026-12-18'))[0]['DECISION'], 'PASS')

    def test_sides_prices_and_safety(self):
        self.assertEqual(capture(logs(3, 1))[0]['DECISION'], 'UNDER')
        self.assertEqual(capture(logs(7, 3))[0]['REASON'], 'PRICE')
        self.assertEqual(capture(logs(7, 3), quote=dict(QUOTE, OVER_ODDS=175, UNDER_ODDS=-205))[0]['DECISION'], 'OVER')
        for changes in [dict(WORKLOAD_STATUS='UNKNOWN'), dict(WORKLOAD_VALID_UNTIL=NOW.isoformat()),
                        dict(RETURNING=True), dict(TRADE_STATUS='HOLD')]:
            self.assertEqual(capture(logs(3, 1), person=dict(PERSON, **changes))[0]['DECISION'], 'PASS')
        self.assertEqual(capture(person=dict(PERSON, OVER_RECOMMENDATION_STATUS='RESEARCH_ONLY'))[0]['DECISION'], 'PASS')

    def test_only_matched_pregame_pairs(self):
        for changes in [dict(UNDER_ODDS=None), dict(OVER_ODDS=float('nan')), dict(EVENT_ID='other'),
                        dict(QUOTE_TIME='2026-12-20T10:00:00Z'), dict(QUOTE_TIME=TIP)]:
            self.assertFalse(capture(quote=dict(QUOTE, **changes)))
        self.assertFalse(capture(now=NOW + timedelta(hours=10)))
        self.assertFalse(capture(person=dict(PERSON, MINUTES_RESTRICTED=True)))
        for changes in [dict(BOOK='different'), dict(ODDS=110), dict(line=3), dict(rank=0)]:
            self.assertFalse(capture(pick=dict(PICK, **changes)))

    def test_top_two_returns_and_regrading(self):
        rows = capture(logs(3, 1), PICK, quote=dict(QUOTE, UNDER_ODDS=105))
        first = t.report(rows, [PICK], [], [FINAL], DAY)
        self.assertEqual(first[0]['STATUS'], 'PENDING')
        results = t.report(rows, [PICK], [], [FINAL], NEXT, first)
        r = results[0]
        self.assertEqual((r['ACTUAL_3PA'], r['ACTUAL_MIN'], r['ATTEMPT_ERROR']), (7, 32, 4))
        self.assertAlmostEqual(r['ACTUAL_3P_PCT'], 200/7)
        self.assertGreater(r['VOLUME_3PM_DELTA'], 0)
        self.assertLess(r['SHOOTING_3PM_DELTA'], 0)
        self.assertAlmostEqual(r['VOLUME_3PM_DELTA'] + r['SHOOTING_3PM_DELTA'], 2 - r['PROJECTED_3PM'])
        self.assertEqual((r['OVER_NET'], r['UNDER_NET'], r['LIVE_NET']), (-1, 1.05, -1))
        summary = groups(results)['TOP_2_10AM']
        self.assertEqual(groups(results)['TOP_2_LIVE_OVER']['ATTEMPT_N'], 1)
        self.assertEqual((summary['WINS'], summary['ROI_PCT'], summary['LIVE_ROI_PCT']), (1, 105, -100))
        self.assertAlmostEqual(summary['DELTA_NET'], 2.05)
        self.assertEqual(t.report(rows, [PICK], [], [], NEXT, results), results)
        with self.assertRaises(ValueError):
            t.report([dict(rows[0], UNDER_ODDS=-120)], [PICK], [], [], NEXT, results)

    def test_pass_separate_from_two_counterfactuals(self):
        rows = capture(logs(7, 3), PICK)
        g = groups(t.report(rows, [PICK], [], [], NEXT))['TOP_2']
        self.assertEqual((g['BETS'], g['PASSES'], g['CHALLENGER_NET'], g['ROI_PCT']), (0, 1, 0, ''))
        self.assertEqual(g['ALWAYS_OVER_NET'], -1)
        self.assertAlmostEqual(g['ALWAYS_UNDER_NET'], 100/110)
        self.assertEqual(g['DELTA_NET'], 1)

    def test_promotions_use_refresh_price_without_double_counting(self):
        p = dict(PICK, rank=5)
        later = dict(PICK, RUN_ID='next', PUBLICATION_ID='new', rank=2, ODDS=125,
                     PUBLISHED_AT_UTC='2026-12-20T17:02:00Z', ACTUAL_STAT=3, HIT='YES')
        p.update(ACTUAL_STAT=3, HIT='YES')
        rows = capture(pick=later, quote=dict(QUOTE, OVER_ODDS=125), now=NOW+timedelta(hours=2))
        rows += capture(pick=p)
        g = groups(t.report(rows, [p, later], [], [], NEXT))
        self.assertEqual(g['PUBLISHED']['TRACKED'], 1)
        self.assertNotIn('TOP_2', g)
        self.assertAlmostEqual(g['RANK_3_PLUS']['LIVE_NET'], 100/110)
        self.assertEqual(g['TOP_2_PROMOTED']['LIVE_NET'], 1.25)
        self.assertEqual(g['TOP_2_ANYTIME']['TRACKED'], 1)

    def test_push_dnp_and_unverified(self):
        rows = capture(quote=dict(QUOTE, DK_LINE=2))
        self.assertGreater(rows[0]['PUSH_PROB'], 0)
        r, = t.report(rows, [], [FINAL], [], NEXT)
        self.assertEqual((r['OVER_NET'], r['UNDER_NET'], r['OVER_HIT']), (0, 0, 'PUSH'))
        dnp, = t.report(rows, [], [], [dict(FINAL, DNP=True)], NEXT)
        self.assertEqual((dnp['STATUS'], dnp['CHALLENGER_NET']), ('DNP', ''))
        for p in (dict(PICK, rank=3), dict(PICK, publication_cohort='UNVERIFIED'), dict(PICK, HIT='YES')):
            r, = t.report(capture(pick=PICK), [p], [], [FINAL], NEXT)
            self.assertEqual((r['STATUS'], r['LIVE_NET']), ('PENDING', ''))
        for game in (dict(FINAL, PLAYER_ID=11), dict(FINAL, GAME_OPP='MIA')):
            self.assertEqual(t.report(rows, [], [game], [], NEXT)[0]['STATUS'], 'PENDING')

    def test_zero_attempts_and_lower_receipt(self):
        pick = dict(PICK, lean='UNDER', ODDS=120, ACTUAL_STAT=0, HIT='YES')
        rows = capture(logs(3, 1), pick, quote=dict(QUOTE, UNDER_ODDS=120))
        box = dict(FINAL, FG3A=0, FG3M=0)
        results = t.report(rows, [pick], [], [box], NEXT)
        r, = results
        self.assertEqual(r['ACTUAL_3P_PCT'], '')
        self.assertEqual(r['SHOOTING_3PM_DELTA'], 0)
        self.assertEqual(r['VOLUME_3PM_DELTA'], -r['PROJECTED_3PM'])
        self.assertEqual(groups(results)['TOP_2_LIVE_UNDER']['LIVE_NET'], 1.2)

    def test_sheet_roundtrip(self):
        book, sheet = Mock(), Mock()
        sheets = {t.CAPTURES: sheet, t.RESULTS: Mock()}
        book.worksheet.side_effect = sheets.__getitem__
        sheets[t.RESULTS].get_all_records.return_value = []
        values = []
        sheet.batch_get.side_effect = lambda ranges: (values[:1], [[r[0]] for r in values])
        sheet.col_values.side_effect = lambda n: [r[0] for r in values]
        sheet.update.side_effect = lambda **kw: values.extend(kw['values'])
        sheet.append_rows.side_effect = lambda rows, **kw: values.extend(rows)
        sheet.get_all_records.side_effect = lambda **kw: [dict(zip(values[0], r)) for r in values[1:]]
        self.assertEqual(append_observations(book, t.CAPTURES, capture()), 1)
        self.assertEqual(append_observations(book, t.CAPTURES, capture(quote=dict(QUOTE, DK_LINE=3.5))), 0)
        self.assertEqual(append_observations(book, t.CAPTURES, capture(pick=PICK)), 1)
        reports = t.run(book, [PICK], [FINAL], [], NEXT)
        self.assertEqual(len(reports[t.RESULTS]), 2)
        self.assertEqual(groups(reports[t.RESULTS])['ALL_MARKETS']['TRACKED'], 1)
        self.assertTrue(reports[t.SUMMARY])
