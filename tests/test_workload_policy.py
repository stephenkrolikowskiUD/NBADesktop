import copy
from datetime import datetime, timedelta, timezone
import unittest
from workload_policy import assess, classify


class WorkloadTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 15, tzinfo=timezone.utc)
        self.day = '2026-11-30'
        self.history = [dict(date=f'2026-11-{d:02}', minutes=30, team='BOS',
                             role='STARTER', pp_unit='1', opportunities=15) for d in range(1, 14)]
        self.context = dict(team='BOS', role='STARTER', pp_unit='1', date=self.day,
                            source='verified-fixture', checked_at=self.now.isoformat(), verified=True)

    def check(self, sport='NBA'):
        return assess(self.history, self.context, self.day, self.now, sport)

    def test_stable_allows_lower_without_changing_over(self):
        role = self.check()
        self.assertEqual(role['WORKLOAD_STATUS'], 'STABLE')
        self.assertEqual(classify({'lean':'UNDER'}, role)['RECOMMENDATION_STATUS'], 'ELIGIBLE')

    def test_missing_context_is_not_stable_and_does_not_flip_side(self):
        self.context = {}
        role = self.check()
        self.assertEqual(role['WORKLOAD_STATUS'], 'UNKNOWN')
        row = classify({'lean':'UNDER'}, role)
        self.assertEqual(row['lean'], 'UNDER')
        self.assertEqual(row['RECOMMENDATION_STATUS'], 'RESEARCH_ONLY')
        self.assertEqual(classify({'lean':'OVER'}, role)['RECOMMENDATION_STATUS'], 'ELIGIBLE')

    def test_recent_minutes_change_both_directions(self):
        for minutes in [38, 20]:
            for r in self.history[-3:]:
                r['minutes'] = minutes
            self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')

    def test_opportunity_change_catches_stable_minutes(self):
        for r in self.history[-3:]:
            r['opportunities'] = 24
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')
        self.assertIn('opportunities', self.check()['WORKLOAD_REASON'])

    def test_bench_promotion_and_missing_assignment(self):
        self.context['role'] = 'BENCH'
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')
        self.context.pop('role')
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_absent_teammate_return_and_team_change(self):
        for key, value in [('teammate_absences',['Star']), ('returning',True), ('restricted',True), ('team','NYK')]:
            context = copy.deepcopy(self.context)
            self.context[key] = value
            self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')
            self.context = context

    def test_stale_future_undated_and_unverified_context(self):
        for stamp in [(self.now-timedelta(hours=7)).isoformat(), (self.now+timedelta(minutes=1)).isoformat(), '', '2026-11-30T15:00:00']:
            self.context['checked_at'] = stamp
            self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')
        self.context['checked_at'] = self.now.isoformat()
        self.context['verified'] = False
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_sparse_missing_and_conflicting_history(self):
        full = copy.deepcopy(self.history)
        self.history = self.history[:7]
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')
        self.history = copy.deepcopy(full)
        self.history[-1]['minutes'] = None
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')
        self.history = copy.deepcopy(full)+[{**full[-1], 'minutes':40}]
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_future_and_same_day_games_excluded_and_input_unchanged(self):
        before = copy.deepcopy(self.history)
        expected = self.check()
        self.history += [{**before[-1], 'date':d, 'minutes':60} for d in [self.day, '2026-12-01']]
        self.assertEqual(expected, self.check())
        self.assertEqual(before, self.history[:13])

    def test_nhl_line_pp_and_goalie_context(self):
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'STABLE')
        self.context['pp_unit'] = '2'
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'CHANGING')
        self.context.pop('pp_unit')
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'UNKNOWN')
        self.context['goalie'] = True
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'STABLE')
        self.context['role'] = 'ROSTER'
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_nhl_ice_time_increase(self):
        for r in self.history:
            r['minutes'] = 18
        for r in self.history[-3:]:
            r['minutes'] = 22
        self.assertEqual(self.check('NHL')['WORKLOAD_STATUS'], 'CHANGING')


if __name__ == '__main__':
    unittest.main()
