import copy
import unittest
from unittest.mock import Mock, patch

import nba_held_lowers as held


class HeldLowersTests(unittest.TestCase):
    def setUp(self):
        self.day = held.DAY
        self.tomorrow = '2026-12-23'
        event = next(iter(held.GAMES))
        self.rows, self.boxes = [], []
        for n in range(5):
            name = f'Player {n}'
            self.boxes.append(dict(PLAYER_NAME=name, TEAM_ABBREVIATION='WAS', GAME_OPP='TOR',
                                   GAME_DATE=self.day, FINAL=True, MIN=29, PTS=8, REB=6, AST=3,
                                   FG3M=0, STL=0, TOV=2, BLK=1))
            for prop, line, odds in [('PTS', 9.5, -125), ('PRA', 16.5, -105), ('AST', 3, 105)]:
                key = f'{held.RUN}|v8-prop-workload-shadow-1|SCREEN|{self.day}|{event}|player{n}|{prop}|UNDER'
                self.rows.append(dict(KEY=key, PLAYER=name, DATE=self.day, RUN_ID=held.RUN, TEAM='WAS',
                                      MARKET=prop, SIDE='UNDER', LINE=line, ODDS=odds, BOOK='draftkings',
                                      QUOTE_TIME=self.day+'T21:01:00Z', CAPTURED_AT=self.day+'T21:04:00Z',
                                      POLICY=held.POLICY, MODE=held.MODE, SCOPE='SCREEN', BASE_CHECK=held.MISSING,
                                      REPLAY_CHECK=held.MISSING, PASSED_V8=False, RECOVERED=False))
        fp = patch.object(held, 'FINGERPRINT', held.fingerprint(self.rows))
        fp.start()
        self.addCleanup(fp.stop)
        self.fetch = Mock()
        self.sheets = {held.DETAIL: self.rows}
        self.book = Mock()
        self.book.worksheet.side_effect = lambda tab: Mock(
            get_all_records=Mock(return_value=self.sheets.get(tab, [])))

    def run_study(self, fetched, logs=(), today=None):
        return held.run(self.book, logs, fetched, today or self.tomorrow, self.fetch, Mock())

    def test_frozen_quotes_ignore_refresh_and_reject_changes(self):
        self.assertEqual(len(held.cohort([dict(self.rows[0], RUN_ID='refresh')] + self.rows[::-1])), 15)
        for rows in (self.rows[:-1], self.rows[:-1]+[self.rows[0]]):
            with self.assertRaises(ValueError):
                held.cohort(rows)
        for change in (dict(ODDS=115), dict(LINE=7), dict(PASSED_V8='TRUE'), dict(MARKET='REB'),
                       dict(MODE='LIVE'), dict(TEAM='DET')):
            with patch.dict(self.rows[0], change):
                with self.assertRaises(ValueError):
                    held.cohort(self.rows)

    def test_grades_and_prior_minutes_are_player_level(self):
        logs = [dict(self.boxes[0], GAME_DATE=f'2026-12-{d}', SEASON='2026-27', MIN=d+5)
                for d in range(16, 24)]
        logs.append(dict(logs[1], TEAM_ABBREVIATION='DET', MIN=50))
        original = copy.deepcopy([self.boxes, self.rows, logs])
        output = self.run_study({self.day:self.boxes}, logs)
        self.assertEqual(original, [self.boxes, self.rows, logs])
        self.assertEqual(set(output), {held.RESULTS, held.SUMMARY})
        total, first, *rest = output[held.SUMMARY]
        self.assertEqual((total['PLAYERS'], total['MARKETS'], total['SETTLED']), (5, 15, 15))
        self.assertEqual((first['PRIOR_L5_MIN'], first['ACTUAL_MIN'], first['MIN_CHANGE']), (24, 29, 5))
        self.assertEqual(rest[0]['MIN_CHANGE'], '')
        self.assertEqual((first['WINS'], first['LOSSES'], first['PUSHES']), (1, 1, 1))
        self.assertAlmostEqual(total['NET_UNITS'], -1)
        self.assertAlmostEqual(total['HOLD_DELTA_UNITS'], 1)
        self.assertAlmostEqual(total['ROI_PCT'], -100/15)
        self.assertEqual(total['HIT_PCT'], 50)
        self.assertEqual(output[held.RESULTS][1]['ACTUAL_STAT'], 17)
        self.assertTrue(all(r['MODE'] == 'OBSERVATION_ONLY' for r in output[held.RESULTS]))
        self.sheets.update(output)
        self.assertEqual(self.run_study({}), {})
        del self.sheets[held.SUMMARY]
        self.assertEqual(self.run_study({})[held.SUMMARY], output[held.SUMMARY])
        self.fetch.assert_not_called()

    def test_pending_dnp_and_ambiguous_matches(self):
        a, b, c, d, e = self.boxes
        final = [dict(a, DNP=True, MIN=0), dict(b, FINAL=False), dict(c, GAME_OPP='DET'),
                 d, d, dict(e, MIN=0)]
        output = self.run_study({self.day:final}, self.boxes)
        total = output[held.SUMMARY][0]
        self.assertEqual((total['DNP'], total['PENDING'], total['SETTLED']), (3, 12, 0))
        self.assertEqual((total['NET_UNITS'], total['ROI_PCT'], total['HOLD_DELTA_UNITS']), ('', '', ''))
        self.assertTrue(all(r['ACTUAL_MIN'] == '' for r in output[held.RESULTS]))
        self.fetch.assert_not_called()

    def test_retry_only_when_needed_keep_earlier_finals(self):
        early = self.run_study({}, today=self.day)
        self.assertEqual(early[held.SUMMARY][0]['PENDING'], 15)
        self.sheets.update(self.run_study({self.day:self.boxes[:2]}))
        self.fetch.assert_not_called()
        self.fetch.return_value = self.boxes[2:]
        output = self.run_study({})
        self.fetch.assert_called_once()
        self.assertEqual(self.fetch.call_args.args, (self.day,))
        self.assertEqual(output[held.SUMMARY][0]['SETTLED'], 15)
        self.assertEqual(self.sheets[held.RESULTS][:6], output[held.RESULTS][:6])
        self.sheets.update(output)
        corrected = self.run_study({self.day:[dict(self.boxes[0], PTS=15, MIN=35)]})
        self.assertEqual(corrected[held.RESULTS][0]['HIT'], 'NO')
        self.assertEqual(corrected[held.SUMMARY][1]['ACTUAL_MIN'], 35)
        self.assertEqual(corrected[held.SUMMARY][0]['SETTLED'], 15)
