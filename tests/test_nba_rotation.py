import unittest
from datetime import datetime, timedelta, timezone

from nba_role_audit import workload_context
from nba_rotation import lower_open, team_profiles


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 15, tzinfo=timezone.utc)
        self.day = '2026-12-17'
        self.season = '2026-27'
        self.player = dict(PLAYER_NAME='Main', CURRENT_TEAM='BOS', STARTER_STATUS='STARTER',
                           STATUS='AVAILABLE', LINEUP_DATE=self.day, LINEUP_VERIFIED=True,
                           LINEUP_CONFIDENCE='PROJECTED', LINEUP_SOURCE='fixture',
                           LINEUP_CHECKED_AT=self.now.isoformat(), ROLE_HISTORY_REQUIRED=True,
                           TEAMMATE_ABSENCES='[]', TEAMMATE_CONTEXT_VERIFIED=True,
                           LINEUP_VALID_UNTIL=(self.now+timedelta(hours=4)).isoformat())
        self.reserve = dict(PLAYER_NAME='Reserve', CURRENT_TEAM='BOS')
        self.logs = [dict(GAME_DATE=f'2026-12-{i:02}', PLAYER_NAME='Main', PLAYER_ID=1,
                          TEAM_ABBREVIATION='BOS', SEASON=self.season, STARTER_STATUS='STARTER',
                          ROLE_CONTEXT_VERIFIED=True, ROLE_ABSENCES='[]', MIN=31, FGA=16, FTA=4, TOV=2)
                     for i in range(1, 11)]
        self.bench = [dict(r, PLAYER_NAME='Reserve', PLAYER_ID=2, STARTER_STATUS='BENCH', MIN=7)
                      for r in self.logs]
        self.report = dict(official=True, source='test', reported_at=self.now.isoformat(),
                           submitted_teams=['BOS'], slate_date=self.day, players=[])

    def evaluate(self):
        profiles = team_profiles(self.logs+self.bench, [self.player,self.reserve], self.day, self.season)
        return workload_context(self.logs, self.player, self.report, self.day, self.now,
                                self.season, rotation=profiles['BOS'])

    def test_fringe_uncertainty_and_historical_churn(self):
        self.report['players'] = [dict(team='BOS', player='Reserve', status='QUESTIONABLE')]
        self.logs[-4]['ROLE_ABSENCES'] = '["Reserve"]'
        role = self.evaluate()
        self.assertTrue(lower_open(role, self.now, self.day))
        self.assertIn('1 reserve flags discounted', role['WORKLOAD_CONTEXT'])
        self.assertFalse(lower_open(role, self.now + timedelta(hours=4), self.day))
        self.bench[-1]['MIN'] = 28
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'CHANGING')
        self.bench[-1]['MIN'] = 7
        self.reserve['STARTER_STATUS'] = 'STARTER'
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'CHANGING')

    def test_projected_list_omits_out_but_eight_games_establish_absence(self):
        star = dict(team='BOS', player='Star', status='OUT')
        self.report['players'] = [star]
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        for r in self.logs[-8:]:
            r['ROLE_ABSENCES'] = '["Star"]'
        current = self.evaluate()
        self.assertTrue(lower_open(current, self.now, self.day))
        self.assertEqual(current['WORKLOAD_HISTORY_N'], 8)
        self.assertEqual(current['WORKLOAD_BASELINE_SINCE'], '2026-12-03')
        self.player['LINEUP_CONFIDENCE'] = 'CONFIRMED'
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.player['LINEUP_CONFIDENCE'] = 'PROJECTED'
        for status in ['QUESTIONABLE', 'AVAILABLE', 'DOUBTFUL']:
            star['status'] = status
            self.assertFalse(lower_open(self.evaluate(), self.now, self.day))

    def test_no_projection_from_future_logs_or_missing_roles(self):
        self.report['players'] = [dict(team='BOS', player='Reserve', status='QUESTIONABLE')]
        self.bench = self.bench[:4]+[dict(self.bench[-1], GAME_DATE=self.day)]
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.report['players'] = []
        self.player['LINEUP_VERIFIED'] = False
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.player['LINEUP_VERIFIED'] = True
        self.logs[-1]['STARTER_STATUS'] = 'BENCH'
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.logs.pop()
        self.bench.append(dict(self.bench[0], GAME_DATE='2026-12-10'))
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))

    def test_unsubmitted_injuries_return_or_opportunity_change_hold(self):
        self.report['unsubmitted_teams'] = ['BOS']
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.report['unsubmitted_teams'] = []
        for key in ['MINUTES_RESTRICTED','RETURNING']:
            self.player[key] = True
            self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
            self.player[key] = False
        for row in self.logs[-3:]:
            row['FGA'] = 24
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'CHANGING')
