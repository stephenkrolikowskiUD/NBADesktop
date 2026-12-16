from datetime import datetime, timezone
import unittest
from nba_role_audit import workload_context
from nba_readiness import qualify_model_picks, cap_qualified_picks


class DiversityTests(unittest.TestCase):
    def test_blocked_pr_does_not_suppress_pra(self):
        over = dict(player='Example', prop_type='PRA', lean='OVER', MODEL_EV_PCT=9)
        lower = dict(over, prop_type='PR', lean='UNDER', MODEL_EV_PCT=12,
                     RECOMMENDATION_STATUS='RESEARCH_ONLY', WORKLOAD_STATUS='UNKNOWN')
        self.assertEqual(cap_qualified_picks([lower, over], str), [over])
        lower.update(RECOMMENDATION_STATUS='ELIGIBLE', WORKLOAD_STATUS='STABLE')
        self.assertEqual(cap_qualified_picks([lower, over], str), [lower])
        ahead = [dict(lower, player=str(i), MODEL_EV_PCT=15) for i in range(3)]
        self.assertEqual(cap_qualified_picks(ahead + [lower, over], str), ahead + [over])


class NBAWorkloadIntegration(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 15, tzinfo=timezone.utc)
        self.player = dict(PLAYER_NAME='Example', CURRENT_TEAM='BOS', STARTER_STATUS='STARTER',
                           LINEUP_DATE='2026-11-30', LINEUP_CHECKED_AT=self.now.isoformat(),
                           LINEUP_SOURCE='fixture', LINEUP_VERIFIED=True)
        self.report = dict(official=True, source='fixture', reported_at=self.now.isoformat(),
                           slate_date='2026-11-30', submitted_teams=['BOS'], players=[])
        self.logs = [dict(SEASON='2026-27', GAME_DATE=f'2026-11-{d:02}', MIN=30,
                         TEAM_ABBREVIATION='BOS', STARTER_STATUS='STARTER', FGA=15, FTA=2, TOV=2)
                     for d in range(1, 14)]

    def role(self):
        return workload_context(self.logs, self.player, self.report, '2026-11-30', self.now, '2026-27')

    def test_available_does_not_mean_stable_and_no_absence_is_inferred(self):
        self.assertEqual(self.role()['WORKLOAD_STATUS'], 'STABLE')
        self.player.pop('LINEUP_VERIFIED')
        self.player['STATUS'] = 'AVAILABLE'
        self.assertEqual(self.role()['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_teammate_absence_blocks_lower_before_cap(self):
        self.report['players'] = [dict(player='Star', team='BOS', status='OUT')]
        role = self.role()
        self.assertEqual(role['WORKLOAD_STATUS'], 'CHANGING')
        evidence = {('Example', 'PTS', 20.5): {'UNDER': dict(ev=15, probability=.65, games=13, edge=10)}}
        rows = qualify_model_picks([dict(player='Example', prop_type='PTS', line=20.5, lean='UNDER')], evidence, str, {'Example': role})
        self.assertEqual(rows[0]['RECOMMENDATION_STATUS'], 'RESEARCH_ONLY')
        self.assertEqual(cap_qualified_picks(rows, str), [])

    def test_stale_injuries_prior_season_and_missing_history_are_unknown(self):
        self.report['reported_at'] = '2026-11-29T15:00:00+00:00'
        self.assertEqual(self.role()['WORKLOAD_STATUS'], 'UNKNOWN')
        self.setUp()
        for row in self.logs:
            row['SEASON'] = '2025-26'
        self.assertEqual(self.role()['WORKLOAD_STATUS'], 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
