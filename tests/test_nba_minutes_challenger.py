import copy
import unittest

from unittest.mock import Mock
from nba_minutes_challenger import append_history, capture, merge_history, report


class MinutesStudyTests(unittest.TestCase):
    def payload(self):
        history = [dict(PLAYER_ID='1', GAME_DATE=f'2026-11-{d:02}', MIN=30,
                        PTS=20, TEAM_ABBREVIATION='BOS', SEASON='2026-27', GAME_OPP='NYK')
                   for d in range(1, 11)]
        return dict(slate_date='2026-12-06', run_id='one', captured_at='2026-12-06T15:00:00Z',
                    player_context=[dict(PLAYER_NAME='Test Player', TEAM_ABBREVIATION='BOS',
                                         TONIGHT_OPP='NYK', ANALYSIS_SEASON='2026-27')],
                    candidates=[dict(player='Test Player', metric='PTS', line=19.5,
                                     over_odds=-110, under_odds=-110, reliability=1,
                                     commence_time='2026-12-07T00:00:00Z', quote_time='2026-12-06T14:59:00Z',
                                     event_id='game', book='test', history=history,
                                     estimates={'OVER': dict(probability=.6, ev=10, edge=5)}, workload={})])

    def test_capture_is_pure_and_h2h_descriptive(self):
        payload = self.payload(); before = copy.deepcopy(payload)
        row = capture(payload)[0]
        self.assertEqual(payload, before)
        self.assertEqual(row['EXPECTED_MIN'], 30)
        self.assertEqual(row['H2H_N'], 10)
        payload['player_context'][0]['TONIGHT_OPP'] = 'LAL'
        other = capture(payload)[0]
        self.assertEqual(other['SHADOW_PROB'], row['SHADOW_PROB'])
        self.assertEqual(other['H2H_N'], 0)

    def test_late_future_quote_and_naive_rejected(self):
        for stamp in ['2026-12-07T00:00:00Z', '2026-12-06T14:00:00Z', '2026-12-06T15:00:00']:
            p = self.payload(); p['captured_at'] = stamp
            self.assertEqual(capture(p), [])

    def test_future_history_excluded_and_sparse_skipped(self):
        p = self.payload()
        p['candidates'][0]['history'] = p['candidates'][0]['history'][:4]
        p['candidates'][0]['history'].append(dict(p['candidates'][0]['history'][0], GAME_DATE='2026-12-06'))
        self.assertEqual(capture(p), [])

    def test_append_never_restamps_or_collapses_history(self):
        ws = Mock(col_count=50)
        values = []
        ws.get_all_values.return_value = values
        ws.update.side_effect = lambda **kw: values.extend(kw['values'])
        ws.append_rows.side_effect = lambda rows, **kw: values.extend(rows)
        row = capture(self.payload())[0]
        refresh = dict(row, RUN_ID='two', EXPECTED_MIN=33)
        for observation in [row, refresh, dict(refresh, EXPECTED_MIN=99)]:
            append_history(ws, [observation], '2026-27', lambda v: v)
        saved = [dict(zip(values[0], data)) for data in values[1:]]
        self.assertEqual([(r['RUN_ID'], r['EXPECTED_MIN']) for r in saved], [('one', 30), ('two', 33)])
        ws.update.assert_called_once()
        legacy = [row, dict(row, CAPTURED_AT='2026-12-06T16:00:00Z')]
        self.assertEqual(len(merge_history(legacy, [dict(row, DATE='2026-12-07')])), 3)
        ws.get_all_values.side_effect = RuntimeError('unavailable')
        with self.assertRaises(RuntimeError):
            append_history(ws, [row], '2026-27', str)
        self.assertEqual(ws.append_rows.call_count, 2)

    def test_decimal_ids_join_deduplicate_and_preserve_identity_guards(self):
        row = dict(capture(self.payload())[0], PLAYER_ID='203932.0')
        refresh = dict(row, PLAYER_ID=203932, CAPTURED_AT='2026-12-06T16:00:00Z')
        self.assertEqual(merge_history([row], [refresh]), [row])
        log = dict(PLAYER_ID=203932, GAME_DATE=row['DATE'], TEAM_ABBREVIATION='BOS',
                   GAME_OPP='NYK', MIN=28, PTS=18)
        results, summary = report([refresh, row], [log], '2026-12-07')
        self.assertEqual(summary[0]['OBSERVED'], 1)
        self.assertEqual(results[0]['MIN_ERROR'], -2)
        self.assertEqual(results[0]['NET_UNITS'], -1)
        self.assertEqual(results[0]['CAPTURED_AT'], row['CAPTURED_AT'])
        for changes in [dict(PLAYER_ID=-203932), dict(PLAYER_ID=203932.5),
                        dict(GAME_OPP='LAL'), dict(TEAM_ABBREVIATION='LAL'), dict(MIN=0)]:
            result, _ = report([row], [dict(log, **changes)], '2026-12-07')
            self.assertEqual(result[0]['STATUS'], 'PENDING_OR_MISSING')
        result, _ = report([dict(row, PLAYER_ID='')], [dict(log, PLAYER_ID='')], '2026-12-07')
        self.assertEqual(result[0]['NET_UNITS'], '')

    def test_immutable_deduplicated_and_graded(self):
        row = capture(self.payload())[0]
        changed = dict(row, EXPECTED_MIN=99)
        self.assertEqual(merge_history([row], [changed]), [row])
        refresh = dict(row, RUN_ID='two', CAPTURED_AT='2026-12-06T16:00:00+00:00')
        logs = [dict(PLAYER_ID='1', GAME_DATE='2026-12-06', TEAM_ABBREVIATION='BOS', GAME_OPP='NYK', MIN=35, PTS=22)]
        results, summary = report([refresh, row], logs, '2026-12-07')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['RUN_ID'], 'one')
        self.assertEqual(results[0]['MIN_ERROR'], 5)
        self.assertAlmostEqual(summary[0]['NET_UNITS'], 100/110)
        self.assertEqual(report([row], logs, '2026-12-06')[0][0]['STATUS'], 'PENDING_OR_MISSING')
        self.assertEqual(report([row], [], '2026-12-07')[0][0]['STATUS'], 'PENDING_OR_MISSING')
        self.assertEqual(report([row], logs+logs, '2026-12-07')[0][0]['STATUS'], 'PENDING_OR_MISSING')


if __name__ == '__main__':
    unittest.main()
