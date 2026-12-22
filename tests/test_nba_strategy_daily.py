import copy
import json
import unittest

from nba_strategy_daily import daily_report


def board():
    return [dict(DATE='2026-12-18', RUN_ID='first', rank=str(i), player=f'Player {i}',
                 prop_type='PTS', lean='OVER', line=10, BOOK='book', ODDS=120 if i == 1 else -125,
                 EVENT_ID=f'event{i}', QUOTE_TIME='2026-12-18T14:50:00Z',
                 PUBLISHED_AT_UTC='2026-12-18T15:00:00Z', COMMENCE_TIME='2026-12-19T01:00:00Z',
                 MARKET_VALIDATED=True, publication_cohort='VERIFIED_PREGAME_FEED',
                 ACTUAL_STAT=11 if i < 3 else 8, HIT='YES' if i < 3 else 'NO') for i in range(1, 8)]


class StrategyTests(unittest.TestCase):
    def test_equal_budget_order_and_no_mutation(self):
        rows = board()[::-1]
        before = copy.deepcopy(rows)
        result, = daily_report(rows)
        self.assertEqual(rows, before)
        self.assertEqual(result['MODE'], 'OBSERVATION_ONLY')
        self.assertEqual(result['PRICING'], 'SEPARATE')
        self.assertAlmostEqual(result['PARLAY_2'], 2.96)
        self.assertAlmostEqual(result['SINGLES_2'], 1)
        self.assertEqual(result['PARLAY_3'], -1)
        self.assertAlmostEqual(result['SINGLES_3'], 1/3)
        self.assertEqual([leg['net'] for leg in json.loads(result['LEGS'])], [1.2,.8,-1,-1,-1,-1,-1])

    def test_no_backfill_from_refresh_or_rank_four(self):
        later = [dict(r, RUN_ID='later', PUBLISHED_AT_UTC='2026-12-18T16:00:00Z') for r in board()]
        r, = daily_report(later + board()[:2])
        self.assertEqual((r['RUN_ID'], r['STATUS_2'], r['STATUS_3']), ('first','SETTLED','SHORT'))
        self.assertEqual(r['PARLAY_3'], '')
        for bad in (board()[:2]+board()[3:], board()+board()[2:3]):
            self.assertEqual(daily_report(bad)[0]['STATUS_3'], 'INVALID')

    def test_pending_and_voids(self):
        rows = board()
        rows[0].update(HIT='PUSH', ACTUAL_STAT=10)
        rows[1].update(HIT='DNP', ACTUAL_STAT='')
        rows[2].update(HIT='', ACTUAL_STAT='')
        r, = daily_report(rows)
        self.assertEqual((r['PARLAY_2'], r['SINGLES_2']), (0,0))
        self.assertEqual((r['STATUS_3'],r['SINGLES_3']), ('PENDING',''))
        rows[2].update(HIT='YES', lean='UNDER', ACTUAL_STAT=8)
        r, = daily_report(rows)
        self.assertAlmostEqual(r['PARLAY_3'], .8)
        self.assertAlmostEqual(r['SINGLES_3'], .8/3)

    def test_do_not_mix_invalid_records_or_evidence(self):
        for change in [dict(ODDS=''), dict(HIT='YES'), dict(MARKET_VALIDATED=False),
                       dict(publication_cohort='UNVERIFIED_CAPTURE'), dict(RUN_ID='conflict'),
                       dict(COMMENCE_TIME='2026-12-18T14:00:00Z'), dict(QUOTE_TIME='2026-12-18T16:00:00Z')]:
            with self.subTest(change=change):
                rows = board()
                rows[2].update(change)
                r, = daily_report(rows)
                self.assertEqual((r['STATUS_3'],r['PARLAY_3']), ('INVALID',''))
        rows = board()
        rows[1].update(BOOK='another', EVENT_ID='event1', publication_cohort='RECONSTRUCTED_PREGAME_FEED')
        r, = daily_report(rows)
        self.assertEqual((r['PRICING'],r['EVIDENCE']), ('SAME_GAME+MIXED_BOOKS','RECONSTRUCTED'))
