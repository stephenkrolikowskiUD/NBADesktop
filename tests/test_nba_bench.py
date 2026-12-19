import unittest
from datetime import datetime, timedelta, timezone

from nba_bench import project_bench
from nba_role_audit import workload_context
from nba_roles import parse_lineups
from nba_rotation import lower_open, team_profiles
from role_history import attach


class BenchFallbackTests(unittest.TestCase):
    def setUp(self):
        self.day, self.season = '2026-12-19', '2026-27'
        self.now = datetime(2026, 12, 19, 18, tzinfo=timezone.utc)
        self.start = '2026-12-19T23:00:00Z'
        players = [dict(personId=i+1, playerName=f'Player {i}', lineupStatus='Expected',
                        position=position, rosterStatus='Active')
                   for i, position in enumerate(['PG','SG','SF','PF','C'])]
        payload = {'games':[dict(gameId='g', gameStatus=1,
                                  homeTeam={'teamAbbreviation':'BOS', 'players':players})]}
        self.current = parse_lineups(payload, self.day, self.now, {'BOS':self.start})
        self.roster = [dict(PLAYER_NAME=f'Player {i}', CURRENT_TEAM='BOS', STATUS='AVAILABLE',
                            COMMENCE_TIME=self.start) for i in range(6)]
        self.report = dict(slate_date=self.day, submitted_teams=['BOS'], official=True, source='official',
                           reported_at=(self.now-timedelta(hours=3)).isoformat(), players=[])
        self.logs, self.finals = [], []
        for i in range(8):
            day = f'2026-12-{i+10}'
            self.logs.append(dict(PLAYER_NAME='Player 5', PLAYER_ID=6, TEAM_ABBREVIATION='BOS',
                                  GAME_DATE=day, MIN=20, FGA=7, FTA=2, TOV=1, SEASON=self.season))
            self.finals.append(dict(PLAYER_NAME='Player 5', PLAYER_ID='6', TEAM='BOS', ROLE_DATE=day,
                                    ROLE='BENCH', CONFIDENCE='CONFIRMED', ROLE_VERIFIED=True,
                                    CONTEXT_VERIFIED=True, SOURCE='fixture', ABSENCES='[]',
                                    EVIDENCE_KIND='FINAL_LINEUP'))

    def evaluate(self):
        direct, logs = attach(self.roster,self.logs,self.current+self.finals,self.day,'NBA')
        effective, counts = project_bench(direct,self.current,self.finals,logs,self.report,
                                          self.day,self.now,self.season)
        profile = team_profiles(logs,direct,self.day,self.season,self.finals)['BOS']
        def evaluate(player, prior):
            return workload_context([r for r in logs if r['PLAYER_NAME']=='Player 5'],
                                    player,self.report,self.day,self.now,self.season,rotation=profile,prior=prior)
        self.assertNotIn('STARTER_STATUS',direct[5])
        self.assertEqual(counts['BOS']['fallback'], int('STARTER_STATUS' in effective[5]))
        return effective[5],evaluate(effective[5],False),evaluate(direct[5],True)

    def test_verified_eight_game_reserve_is_current_only_and_expires(self):
        row, evidence, prior = self.evaluate()
        self.assertEqual(row['LINEUP_CONFIDENCE'],'PROJECTED_BENCH')
        self.assertEqual(row['STARTER_STATUS'],'BENCH')
        self.assertTrue(lower_open(evidence,self.now,self.day))
        self.assertFalse(lower_open(evidence,self.now+timedelta(hours=3),self.day))
        self.assertNotEqual(prior['WORKLOAD_STATUS'],'STABLE')
        self.assertEqual(len(self.current),5)
        self.assertTrue(all(r['EVIDENCE_KIND']=='FINAL_LINEUP' for r in self.finals))

    def test_missing_partial_stale_invalid_and_conflicting_inputs(self):
        for change in [
                lambda: self.current.clear(),
                lambda: self.current.pop(),
                lambda: self.current[0].update(ABSENCES='["Player 5"]'),
                lambda: self.current[0].update(PLAYER_ID=6),
                lambda: self.current[0].update(GAME_ID='different'),
                lambda: self.current[0].update(CONTEXT_VERIFIED=False),
                lambda: self.roster[0].update(STATUS='QUESTIONABLE'),
                lambda: self.roster[5].update(STATUS='OUT'),
                lambda: self.roster[5].update(RETURNING=True),
                lambda: self.roster[5].update(MINUTES_RESTRICTED=True),
                lambda: self.roster[5].update(COMMENCE_TIME='2026-12-19T20:30:00Z'),
                lambda: self.report.update(unsubmitted_teams=['BOS']),
                lambda: self.report.update(official=False),
                lambda: self.report.update(reported_at='2026-12-19T11:59:00Z'),
                lambda: self.finals.pop(),
                lambda: self.finals.append(dict(self.finals[-1], ROLE_DATE='2026-12-18',PLAYER_NAME='Player 0')),
                lambda: self.finals.append(self.finals[0]),
                lambda: self.finals[4].update(ROLE='STARTER'),
                lambda: self.finals[4].update(CONTEXT_VERIFIED=False),
                lambda: self.finals[4].update(EVIDENCE_KIND='PREGAME_OBSERVATION'),
                lambda: self.finals[4].update(PLAYER_ID='25'),
                lambda: self.logs[4].update(PLAYER_ID=-6),
                lambda: self.logs[4].update(MIN=0),
                lambda: self.logs[4].update(TEAM_ABBREVIATION='NYK'),
                lambda: self.logs.append(dict(self.logs[-1], GAME_DATE='2026-12-18',PLAYER_NAME='Player 0')),
                lambda: self.logs.append(self.logs[-1])]:
            with self.subTest(line=change.__code__.co_firstlineno):
                self.setUp()
                change()
                row, evidence, _ = self.evaluate()
                self.assertNotIn('STARTER_STATUS',row)
                self.assertFalse(lower_open(evidence,self.now,self.day))

    def test_projection_cannot_override_workload_or_uncertain_teammates(self):
        for status in ('OUT','QUESTIONABLE'):
            self.report['players'] = [dict(team='BOS',player='Star',status=status)]
            row,evidence,_ = self.evaluate()
            self.assertEqual(row['LINEUP_CONFIDENCE'],'PROJECTED_BENCH')
            self.assertFalse(lower_open(evidence,self.now,self.day))
        self.report['players'].clear()
        for game in self.logs[-3:]:
            game['MIN'] = 30
        self.assertEqual(self.evaluate()[1]['WORKLOAD_STATUS'],'CHANGING')

    def test_direct_lineup_wins_and_started_projection_is_unusable(self):
        self.current.append(dict(self.current[0], ROLE='BENCH', PLAYER_NAME='Player 5', PLAYER_ID='6'))
        direct,_ = attach(self.roster,[],self.current,self.day,'NBA')
        effective,counts = project_bench(direct,self.current,self.finals,self.logs,self.report,
                                          self.day,self.now,self.season)
        self.assertIs(effective[5],direct[5])
        self.assertEqual(counts['BOS']['fallback'],0)
        self.current.pop()
        self.now += timedelta(hours=5)
        self.report['reported_at'] = self.now.isoformat()
        self.assertNotIn('STARTER_STATUS',self.evaluate()[0])
