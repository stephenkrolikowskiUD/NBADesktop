import copy
import unittest
from datetime import datetime, timezone
from nba_roles import parse_lineups, fetch_roles


class NBALineupsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 15, tzinfo=timezone.utc)
        self.team = {'teamAbbreviation':'BOS', 'players':[
            dict(personId=i+1, playerName=f'Player {i}', lineupStatus='Expected',
                 position=p, rosterStatus='Active')
            for i, p in enumerate(['PG','SG','SF','PF','C',''])]}
        self.team['players'].append(dict(personId=9, playerName='Star', lineupStatus='Expected',
                                         position='', rosterStatus='Inactive'))
        self.payload = {'games':[dict(gameId='test', gameStatus=1, homeTeam=self.team, awayTeam={})]}
        self.starts = {'BOS':'2026-11-30T23:00:00Z'}

    def parse(self):
        return parse_lineups(self.payload, '2026-11-30', self.now, self.starts)

    def test_explicit_starters_bench_inactive_and_projection_label(self):
        rows = self.parse()
        self.assertEqual(len(rows), 6)
        self.assertEqual([r['ROLE'] for r in rows].count('STARTER'), 5)
        self.assertEqual(rows[-1]['ROLE'], 'BENCH')
        self.assertEqual(rows[0]['CONFIDENCE'], 'PROJECTED')
        self.assertEqual(rows[0]['ABSENCES'], '["Star"]')

    def test_started_missing_start_partial_and_duplicate_fail_closed(self):
        self.payload['games'][0]['gameStatus'] = 2
        self.assertEqual(self.parse(), [])
        self.setUp()
        self.starts = {}
        self.assertEqual(self.parse(), [])
        self.setUp()
        self.team['players'][0]['position'] = ''
        self.assertEqual(self.parse(), [])
        self.setUp()
        self.team['players'].append(self.team['players'][0])
        self.assertEqual(self.parse(), [])

    def test_historical_projection_is_not_actual_starter_evidence(self):
        self.payload['games'][0]['gameStatus'] = 3
        self.assertEqual(parse_lineups(self.payload, '2026-11-29', self.now, {}, True), [])
        for p in self.team['players']:
            p['lineupStatus'] = 'Confirmed'
        rows = parse_lineups(self.payload, '2026-11-29', self.now, {}, True)
        self.assertEqual(rows[0]['EVIDENCE_KIND'], 'FINAL_LINEUP')

    def test_current_rejections_are_visible_per_team(self):
        warnings = []
        self.starts['NYK'] = self.starts['BOS']
        self.team['players'][0]['position'] = ''
        rows = parse_lineups(self.payload, '2026-11-30', self.now, self.starts, warnings=warnings)
        self.assertEqual(rows, [])
        self.assertIn('BOS: 4 active starters', warnings)
        self.assertIn('NYK: team missing from feed', warnings)
        self.team['players'][0]['personId'] = self.team['players'][1]['personId']
        self.assertEqual(self.parse(), [])

    def test_network_failure_schema_and_request_limit(self):
        calls = []
        def get(url, **kwargs):
            calls.append(url)
            raise ValueError('bad JSON')
        rows, errors = fetch_roles('2026-11-30', self.now, self.starts,
                                  [f'2026-10-{i:02}' for i in range(1,32)], get)
        self.assertEqual(rows, [])
        self.assertEqual(len(calls), 31)
        self.assertEqual(len(errors), 31)

    def test_feed_through_adapter_long_absence_can_be_stable(self):
        from role_history import attach, retain
        from nba_role_audit import workload_context
        current = self.parse()
        historical = []
        self.payload['games'][0]['gameStatus'] = 3
        for p in self.team['players']:
            p['lineupStatus'] = 'Confirmed'
        logs = []
        for d in range(1, 14):
            day = f'2026-11-{d:02}'
            historical += parse_lineups(self.payload, day, self.now, {}, True)
            logs.append(dict(PLAYER_NAME='Player 0', TEAM_ABBREVIATION='BOS', GAME_DATE=day,
                             SEASON='2026-27', MIN=30, FGA=15, FTA=2, TOV=2))
        records = retain([], historical+current, self.now)
        roster, history = attach([dict(PLAYER_NAME='Player 0', CURRENT_TEAM='BOS')], logs,
                                 records, '2026-11-30', 'NBA')
        report = dict(official=True, source='test', reported_at=self.now.isoformat(),
                      slate_date='2026-11-30', submitted_teams=['BOS'],
                      players=[dict(player='Star', team='BOS', status='OUT')])
        role = workload_context(history, roster[0], report, '2026-11-30', self.now, '2026-27')
        self.assertEqual(role['WORKLOAD_STATUS'], 'STABLE')
        report['players'].append(dict(player='New Star', team='BOS', status='OUT'))
        role = workload_context(history, roster[0], report, '2026-11-30', self.now, '2026-27')
        self.assertEqual(role['WORKLOAD_STATUS'], 'CHANGING')
