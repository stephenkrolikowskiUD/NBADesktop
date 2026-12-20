import unittest
from datetime import datetime, timedelta, timezone

from nba_role_audit import workload_context
from nba_rotation import lower_open, team_profiles, trade_protection, release_open
from nba_readiness import cap_qualified_picks
from workload_policy import classify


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

    def evaluate(self, *, prior=False, roles=(), extra=()):
        profiles = team_profiles(self.logs+self.bench+list(extra), [self.player,self.reserve],
                                 self.day, self.season, roles, prior=prior)
        return workload_context(self.logs, self.player, self.report, self.day, self.now,
                                self.season, rotation=profiles['BOS'], prior=prior)

    def test_fringe_uncertainty_and_historical_churn(self):
        self.report['players'] = [dict(team='BOS', player='Reserve', status='QUESTIONABLE')]
        self.logs[-4]['ROLE_ABSENCES'] = '["Reserve"]'
        role = self.evaluate()
        self.assertTrue(lower_open(role, self.now, self.day))
        self.assertIn('1 reserve flags discounted', role['WORKLOAD_CONTEXT'])
        self.assertFalse(lower_open(role, self.now + timedelta(hours=4), self.day))
        self.bench[-1]['MIN'] = 28
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'UNKNOWN')
        self.assertEqual(self.evaluate(prior=True)['WORKLOAD_STATUS'], 'CHANGING')
        self.bench[-1]['MIN'] = 7
        self.reserve['STARTER_STATUS'] = 'STARTER'
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'UNKNOWN')

    def test_trade_pending_import_is_not_a_vacated_role(self):
        self.report['players'] = [dict(team='BOS', player='Reserve', status='OUT', detail='Trade Pending')]
        self.bench = [dict(r, TEAM_ABBREVIATION='LAC', MIN=28) for r in self.bench]
        self.assertTrue(lower_open(self.evaluate(), self.now, self.day))
        self.assertIn('1 incoming trade outs excluded', self.evaluate()['WORKLOAD_CONTEXT'])
        self.assertNotEqual(self.evaluate(prior=True)['WORKLOAD_STATUS'], 'STABLE')
        self.assertFalse(lower_open(self.evaluate(prior=True), self.now, self.day))
        departed = dict(self.logs[-1], PLAYER_NAME='Former', PLAYER_ID=3)
        self.assertIn('departure', self.evaluate(extra=[departed])['WORKLOAD_REASON'])
        self.assertFalse(lower_open(self.evaluate(extra=[departed]), self.now, self.day))
        self.report['players'].clear()
        self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'CHANGING')
        self.report['players'] = [dict(team='BOS', player='Reserve', status='OUT', detail='Trade Pending')]
        self.bench[-1]['TEAM_ABBREVIATION'] = 'BOS'
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))
        self.bench = []
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))

    def test_confirmed_nonparticipation_can_bridge_inactive_list_churn(self):
        self.report['players'] = [dict(team='BOS', player='Reserve', status='OUT')]
        self.bench = []
        roles = []
        # Final roster says inactive in seven games and dressed but unused in one.
        for row in self.logs[-8:]:
            row['ROLE_ABSENCES'] = '["Reserve"]'
            roles.append(dict(TEAM='BOS', ROLE_DATE=row['GAME_DATE'], PLAYER_NAME='Main',
                              ROLE='STARTER', ABSENCES='["Reserve"]', ROLE_VERIFIED=True,
                              CONTEXT_VERIFIED=True, EVIDENCE_KIND='FINAL_LINEUP'))
        self.logs[-2]['ROLE_ABSENCES'] = '[]'
        roles[-2].update(PLAYER_NAME='Reserve', ROLE='BENCH', ABSENCES='[]')
        box = [dict(self.logs[-2], PLAYER_NAME=f'Other{i}', PLAYER_ID=i+3, MIN=34) for i in range(6)]
        self.assertFalse(lower_open(self.evaluate(roles=roles), self.now, self.day))
        # The other players are current members, not departures.
        roster = [self.player,self.reserve]+[dict(CURRENT_TEAM='BOS',PLAYER_NAME=r['PLAYER_NAME']) for r in box]
        def evidence():
            profile = team_profiles(self.logs+box, roster, self.day, self.season, roles)['BOS']
            return workload_context(self.logs,self.player,self.report,self.day,self.now,self.season,rotation=profile)
        self.assertTrue(lower_open(evidence(), self.now, self.day))
        self.assertEqual(evidence()['WORKLOAD_HISTORY_N'],8)
        self.assertIn('1 established outs',evidence()['WORKLOAD_CONTEXT'])
        roles[-2]['EVIDENCE_KIND'] = 'PREGAME_OBSERVATION'
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        roles[-2]['EVIDENCE_KIND'] = 'FINAL_LINEUP'
        box.append(dict(self.logs[0], PLAYER_NAME='Reserve', PLAYER_ID=2, MIN=31))
        self.report['players'][0]['status'] = 'AVAILABLE'
        self.assertIn('Potential rotation return',evidence()['WORKLOAD_REASON'])
        self.report['players'][0]['status'] = 'OUT'
        self.assertTrue(lower_open(evidence(), self.now, self.day))
        box.pop()
        box.append(dict(self.logs[-2], PLAYER_NAME='Reserve', PLAYER_ID=2, MIN=7, STARTER_STATUS='BENCH'))
        self.assertIn('1 reserve flags discounted',evidence()['WORKLOAD_CONTEXT'])
        self.assertTrue(lower_open(evidence(), self.now, self.day))
        box.pop()
        box.append(dict(self.logs[-2], PLAYER_NAME='Reserve', PLAYER_ID=2, MIN=25))
        self.assertFalse(lower_open(evidence(), self.now, self.day))

    def test_over_holds_are_directional_and_do_not_affect_prior_replay(self):
        def over(prior=False):
            return classify({'lean':'OVER'},self.evaluate(prior=prior))['RECOMMENDATION_STATUS']
        for field, low, high in [('MIN',22,39),('FGA',8,26)]:
            old = self.logs[-1][field]
            for row in self.logs[-3:]:
                row[field] = low
            self.assertEqual(over(), 'RESEARCH_ONLY')
            self.assertEqual(over(True), 'ELIGIBLE')
            for row in self.logs[-3:]:
                row[field] = high
            self.assertEqual(over(), 'ELIGIBLE')
            self.assertEqual(self.evaluate()['WORKLOAD_STATUS'], 'CHANGING')
            for row in self.logs[-3:]:
                row[field] = old
        self.player['STARTER_STATUS'] = 'BENCH'
        self.assertEqual(over(), 'RESEARCH_ONLY')
        self.player['STARTER_STATUS'] = 'STARTER'
        self.player['MINUTES_RESTRICTED'] = True
        self.assertEqual(over(), 'RESEARCH_ONLY')
        self.player['MINUTES_RESTRICTED'] = False
        self.player['LINEUP_VERIFIED'] = False
        self.assertEqual(over(), 'ELIGIBLE')
        self.assertFalse(lower_open(self.evaluate(), self.now, self.day))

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

    def test_trade_hold_both_sides_only_latest_stint_and_no_future_games(self):
        evidence = self.evaluate()
        prior = dict(self.logs[0], TEAM_ABBREVIATION='NYK', GAME_DATE='2026-11-29', MIN=41)
        ignored = [dict(self.logs[0], GAME_DATE=self.day),
                   dict(self.logs[0], GAME_DATE='2026-12-11', MIN=0),
                   dict(self.logs[0], GAME_DATE='2026-11-28')]
        for n,expected in [(0,'RESEARCH_ONLY'),(2,'RESEARCH_ONLY'),(3,'OBSERVATION_ONLY'),
                           (7,'OBSERVATION_ONLY'),(8,'CLEARED')]:
            games = self.logs[:n] + [prior] + ignored + self.logs[:n]
            role = trade_protection(evidence,games,'BOS',self.day,self.season,self.now)
            self.assertEqual(role['NEW_TEAM_GAMES'],n)
            self.assertEqual(role['NEW_TEAM_MIN'],31 if n else '')
            self.assertEqual(role['TRADE_STATUS'],expected)
            for side in ['OVER','UNDER']:
                status = classify(dict(lean=side),role)['RECOMMENDATION_STATUS']
                self.assertEqual(status,'ELIGIBLE' if n==8 else 'RESEARCH_ONLY')
        for status in ['UNKNOWN','CHANGING']:
            role = trade_protection(dict(evidence,WORKLOAD_STATUS=status),games,'BOS',self.day,self.season,self.now)
            self.assertEqual(role['TRADE_STATUS'],'AWAITING_STABILITY')
        stale = trade_protection(evidence,games,'BOS',self.day,self.season,self.now+timedelta(hours=5))
        self.assertEqual(stale['TRADE_STATUS'],'AWAITING_STABILITY')
        for replay in (False, True):
            gate = dict(evidence, WORKLOAD_POLICY='nba-rotation-v4') if replay else evidence
            role = trade_protection(gate,games,'BOS',self.day,self.season,self.now,replay_v5=replay)
            for side in ('OVER','UNDER'):
                pick = classify(dict(lean=side),role)
                self.assertTrue(release_open(pick,self.now,self.day,replay_v5=replay))
                self.assertFalse(release_open(pick,self.now+timedelta(hours=5),self.day,replay_v5=replay))
        conflict = trade_protection(evidence,games+[dict(self.logs[0],TEAM_ABBREVIATION='DAL')],
                                    'BOS',self.day,self.season,self.now)
        self.assertEqual(conflict['TRADE_STATUS'],'CONFLICTING_HISTORY')
        namesake = dict(self.logs[0], PLAYER_ID=123, GAME_DATE='2026-11-01')
        self.assertEqual(trade_protection(evidence, self.logs+[namesake], 'BOS', self.day, self.season,
                                          self.now)['TRADE_STATUS'], 'CONFLICTING_HISTORY')

    def test_graduation_requires_twenty_distinct_single_team_games_not_just_time(self):
        games = [dict(self.logs[0], GAME_DATE=f'2026-11-{i:02}') for i in range(1,21)]
        old = dict(self.logs[0], GAME_DATE='2026-04-01', SEASON='2025-26', TEAM_ABBREVIATION='NYK')
        self.player['LINEUP_VERIFIED'] = False
        def apply(rows, replay=False):
            evidence = self.evaluate()
            if replay:
                evidence['WORKLOAD_POLICY'] = 'nba-rotation-v4'
            return trade_protection(evidence, [old]+rows, 'BOS', self.day, self.season, self.now,
                                    replay_v5=replay)
        almost = games[:-1] + [games[0], dict(games[-1], MIN=0), dict(games[-1], GAME_DATE=self.day)]
        self.assertEqual(apply(almost)['TRADE_STATUS'], 'AWAITING_STABILITY')
        self.assertEqual(apply(games, True)['TRADE_STATUS'], 'AWAITING_STABILITY')
        for extra in [dict(old, SEASON=self.season, GAME_DATE='2026-10-28'),
                      dict(games[0], PLAYER_ID=23), dict(games[0], PLAYER_ID=None)]:
            self.assertNotEqual(apply(games+[extra])['TRADE_STATUS'], 'ESTABLISHED')
        role = apply(games)
        self.assertEqual(role['TRADE_STATUS'], 'ESTABLISHED')
        self.assertEqual(classify(dict(lean='OVER'), role)['RECOMMENDATION_STATUS'], 'ELIGIBLE')
        for side in ('UNDER', 'FADE'):
            pick = classify(dict(lean=side),role)
            self.assertEqual(pick['RECOMMENDATION_STATUS'], 'RESEARCH_ONLY')
            self.assertFalse(release_open(pick, self.now, self.day))
        for row in self.logs[-3:]:
            row['MIN'] = 18
        self.assertEqual(classify(dict(lean='OVER'),apply(games))['RECOMMENDATION_STATUS'], 'RESEARCH_ONLY')

    def test_dressed_unused_is_not_a_return_but_new_evidence_is(self):
        reserve = dict(self.bench[0], MIN=30)
        roles = [dict(TEAM='BOS', ROLE_DATE=r['GAME_DATE'], PLAYER_NAME='Reserve', ROLE='BENCH',
                      ABSENCES='[]', ROLE_VERIFIED=True, CONTEXT_VERIFIED=True, EVIDENCE_KIND='FINAL_LINEUP')
                 for r in self.logs[-8:]]
        box = [dict(r, PLAYER_NAME=f'Other{i}', PLAYER_ID=i+3, MIN=34)
               for r in self.logs[-8:] for i in range(6)]
        roster = [self.player,self.reserve]+[dict(CURRENT_TEAM='BOS',PLAYER_NAME=f'Other{i}') for i in range(6)]
        def evidence(replay=False):
            profile = team_profiles(self.logs+box+[reserve],roster,self.day,self.season,roles)['BOS']
            return workload_context(self.logs,self.player,self.report,self.day,self.now,self.season,
                                    rotation=profile,replay_v5=replay)
        self.assertIn('Potential rotation return',evidence(True)['WORKLOAD_REASON'])
        self.assertTrue(lower_open(evidence(), self.now, self.day))
        self.report['players'] = [dict(team='BOS',player='Reserve',status='AVAILABLE')]
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        self.report['players'] = []
        self.reserve['STARTER_STATUS'] = 'STARTER'
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        self.reserve.clear()
        self.reserve.update(PLAYER_NAME='Reserve', CURRENT_TEAM='BOS')
        roles[-1].update(PLAYER_NAME='Main', ROLE='STARTER', ABSENCES='["Reserve"]')
        self.logs[-1]['ROLE_ABSENCES'] = '["Reserve"]'
        self.assertFalse(lower_open(evidence(), self.now, self.day))

    def test_light_bench_history_only_with_complete_window_and_no_new_absence(self):
        self.bench = [dict(self.bench[0], MIN=27)] + self.bench[-3:]
        roles = []
        for i,r in enumerate(self.logs[-8:]):
            if i < 5:
                r['ROLE_ABSENCES'] = '["Reserve"]'
            roles.append(dict(TEAM='BOS', ROLE_DATE=r['GAME_DATE'], PLAYER_NAME='Main' if i<5 else 'Reserve',
                              ROLE='STARTER' if i<5 else 'BENCH', ABSENCES=r['ROLE_ABSENCES'],
                              ROLE_VERIFIED=True, CONTEXT_VERIFIED=True, EVIDENCE_KIND='FINAL_LINEUP'))
        # Complete the boxes for dressed games without adding a rotation departure.
        extras = [dict(r, PLAYER_NAME=f'Other{i}', PLAYER_ID=i+3, MIN=33)
                  for r in self.logs[-3:] for i in range(6)]
        roster = [self.player,self.reserve]+[dict(CURRENT_TEAM='BOS',PLAYER_NAME=f'Other{i}') for i in range(6)]
        def evidence(replay=False):
            profile = team_profiles(self.logs+self.bench+extras,roster,self.day,self.season,roles)['BOS']
            return workload_context(self.logs,self.player,self.report,self.day,self.now,self.season,
                                    rotation=profile,replay_v5=replay)
        self.assertFalse(lower_open(evidence(True), self.now, self.day, replay_v5=True))
        self.assertTrue(lower_open(evidence(), self.now, self.day))
        self.assertEqual(evidence()['WORKLOAD_HISTORY_N'], 8)
        self.report['players'] = [dict(team='BOS', player='Reserve', status='QUESTIONABLE')]
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        self.report['players'] = []
        self.bench[-1]['MIN'] = 12
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        self.bench[-1]['MIN'] = 7
        reserve = self.bench.pop(-3)
        for r in extras:
            r['MIN'] = 34
        self.assertFalse(lower_open(evidence(), self.now, self.day))
        self.bench.append(reserve)
        roles.pop()
        self.assertFalse(lower_open(evidence(), self.now, self.day))

    def test_trade_candidate_does_not_spend_diversity_slot(self):
        previous = self.evaluate()
        held = trade_protection(previous,self.logs,'NYK',self.day,self.season,self.now)
        picks = [dict(player=str(i), prop_type='PTS', lean='OVER', MODEL_EV_PCT=30-i)
                 for i in range(4)]
        before = [classify(p,previous) for p in picks]
        after = [classify(p,held if i==0 else previous) for i,p in enumerate(picks)]
        self.assertEqual([p['player'] for p in cap_qualified_picks(before,str)],['0','1','2'])
        self.assertEqual([p['player'] for p in cap_qualified_picks(after,str)],['1','2','3'])
