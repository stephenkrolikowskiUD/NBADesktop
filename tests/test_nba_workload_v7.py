import copy
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import nba_workload_v7 as study
from nba_readiness import qualify_model_picks
from test_nba_readiness import Workbook


class WorkloadFixture:
    def setUp(self):
        self.day = '2026-12-20'
        self.now = datetime(2026, 12, 20, 18, tzinfo=timezone.utc)
        stamp = self.now.isoformat()
        expiry = (self.now+timedelta(hours=2)).isoformat()
        start = (self.now+timedelta(hours=4)).isoformat()
        self.roster = [dict(PLAYER_NAME='A', CURRENT_TEAM='BOS', TONIGHT_OPP='NYK', STATUS='AVAILABLE',
                            COMMENCE_TIME=start, STARTER_STATUS='STARTER', ROLE_HISTORY_REQUIRED=True,
                            TEAMMATE_ABSENCES='[]', TEAMMATE_CONTEXT_VERIFIED=True, LINEUP_VERIFIED=True,
                            LINEUP_DATE=self.day, LINEUP_CONFIDENCE='PROJECTED', LINEUP_SOURCE='fixture',
                            LINEUP_CHECKED_AT=stamp, LINEUP_VALID_UNTIL=expiry)]
        self.w = dict(WORKLOAD_POLICY=study.POLICY, WORKLOAD_DATE=self.day, WORKLOAD_STATUS='UNKNOWN',
                      WORKLOAD_REASON='No matching baseline', WORKLOAD_CHECKED_AT=stamp, WORKLOAD_VALID_UNTIL=expiry,
                      WORKLOAD_HISTORY_N=13, TRADE_STATUS='NO_CHANGE', OVER_RECOMMENDATION_STATUS='ELIGIBLE')
        self.logs = [dict(GAME_DATE=f'2026-12-{19-i:02}', TEAM_ABBREVIATION='BOS', SEASON='2026-27',
                          PLAYER_NAME='A', PLAYER_ID=1, MIN=30, FGA=14, FTA=4, TOV=2, STARTER_STATUS='STARTER',
                          ROLE_ABSENCES='["Other"]' if 4<=i<8 else '[]', ROLE_CONTEXT_VERIFIED=True)
                     for i in range(13)]
        dates = [r['GAME_DATE'] for r in self.logs]
        self.profile = dict(window=dates[:8], recent=dates[:3])
        self.report = dict(official=True, source='fixture', slate_date=self.day, reported_at=stamp,
                           submitted_teams=['BOS'], players=[])
        self.c = dict(player='A', metric='PTS', line=20., under_odds=125, over_odds=-145, book='test',
                      event_id='evt', quote_time=stamp, commence_time=start)
        self.model = {('a','PTS',20.): {side:dict(probability=.55, ev=ev, edge=3, games=13)
                                       for side,ev in [('UNDER',8),('OVER',-9)]}}
        self.p = dict(player='A', prop_type='PTS', line=20., lean='UNDER', ODDS=125, BOOK='test',
                      EVENT_ID='evt', QUOTE_TIME=stamp, COMMENCE_TIME=start)
        self.published = []
        self.game = dict(GAME_DATE=self.day, TEAM_ABBREVIATION='BOS', GAME_OPP='NYK', PLAYER_NAME='A',
                         MIN=29, PTS=19, FGA=14, FTA=4, TOV=1)

    def capture(self, nominate=True):
        qualified = qualify_model_picks([self.p],self.model,str.lower,{'a':self.w})
        before = copy.deepcopy([qualified,self.w,self.logs,self.profile,self.roster])
        rows = study.capture(self.day,'run',self.now,self.roster,{'a': self.w},{'A': self.logs},
                             {'BOS':self.profile},self.report,[self.c],self.model,
                             ([],qualified,[]) if nominate else None,self.published,str.lower,
                             {'evt': {'BOS','NYK'}})
        self.assertEqual(before,[qualified,self.w,self.logs,self.profile,self.roster])
        return rows


class WorkloadStudyTests(WorkloadFixture, unittest.TestCase):
    def test_observation_and_uncapped_opportunity_are_separate(self):
        board, screen = self.capture()
        self.assertEqual([board['SCOPE'],screen['SCOPE']],['BOARD','SCREEN'])
        self.assertEqual([board['DECISION'],screen['DECISION']],['V7_ONLY','V7_ONLY'])
        self.assertEqual((board['MATCH_N'],board['V7_RANK'],board['PUBLICATION_ID']),(4,1,''))
        self.assertEqual(self.capture(False),[screen])
        self.model['a','PTS',20.]['UNDER']['ev']=4
        self.assertEqual(self.capture(),[])

    def test_v6_classification_and_reason_are_not_shadow_inputs(self):
        for status in ('CHANGING', 'UNKNOWN'):
            with patch.dict(self.w, WORKLOAD_STATUS=status, WORKLOAD_REASON='Unrelated live message'):
                board, screen = self.capture()
                for row in (board,screen):
                    self.assertEqual(row['V6_WORKLOAD'], status)
                    self.assertEqual(row['V7_LOWER_CHECK'], 'STABLE')
                    self.assertEqual(row['DECISION'], 'V7_ONLY')
                    self.assertEqual(row['MATCH_N'], 4)
                with patch.dict(self.logs[0], MIN=49):
                    changed = self.capture()[0]
                    self.assertIn('LONG_SHIFT', changed['V7_LOWER_CHECK'])
                    self.assertEqual(changed['DECISION'], 'HELD')

    def test_changing_player_with_known_absence_can_be_measured(self):
        # A new absence relative to the last game, but four earlier comparable games.
        self.w.update(WORKLOAD_STATUS='CHANGING', WORKLOAD_REASON='New teammate absence relative to last appearance')
        self.report['players'] = [dict(team='BOS',player='Other',status='OUT')]
        self.assertEqual(self.capture()[0]['DECISION'], 'V7_ONLY')
        self.report['players'][0]['status'] = 'QUESTIONABLE'
        row = self.capture()[0]
        self.assertEqual(row['DECISION'], 'HELD')
        self.assertEqual(row['V7_LOWER_CHECK'], 'TEAMMATE_UNCERTAIN')
        self.assertEqual(row['RECENT_MIN'], 30)
        self.assertEqual(row['MATCH_N'], '')
        self.report['players'].clear()
        self.profile.update(departures={'other'}, labels={'other':'Other'})
        row = self.capture()[0]
        self.assertEqual((row['V7_LOWER_CHECK'],row['DECISION']), ('ROTATION_CHANGE','HELD'))

    def test_safeguards_and_short_window(self):
        for column,value in [('TRADE_STATUS','OBSERVATION_ONLY'),('TRADE_STATUS',''),
                             ('TRADE_STATUS','CLEARED'),('TRADE_STATUS','CONFLICTING_HISTORY'),
                             ('WORKLOAD_VALID_UNTIL',self.now.isoformat())]:
            with patch.dict(self.w,{column:value}):
                self.assertTrue(all(r['DECISION']=='HELD' for r in self.capture()))
        for column,value in [('PLAYER_ID',2),('PLAYER_NAME','Other'),('GAME_DATE',self.day),('ROLE_CONTEXT_VERIFIED',False),
                             ('STARTER_STATUS','BENCH'),('FTA',None),('TEAM_ABBREVIATION','LAL')]:
            with patch.dict(self.logs[3],{column:value}):
                self.assertEqual(self.capture()[0]['DECISION'],'HELD')
        with patch.dict(self.report,players=[dict(team='BOS',player='Star',status='QUESTIONABLE')]):
            self.assertEqual(self.capture()[0]['DECISION'],'HELD')
        with patch.dict(self.report,official=False):
            self.assertEqual(self.capture()[0]['DECISION'],'HELD')
        for field,value in [('RETURNING', True), ('LINEUP_VERIFIED', False), ('TEAMMATE_CONTEXT_VERIFIED', False),
                            ('LINEUP_VALID_UNTIL', self.now.isoformat()), ('TEAMMATE_UNCERTAIN', True)]:
            with patch.dict(self.roster[0], {field:value}):
                self.assertEqual(self.capture()[0]['DECISION'],'HELD')
        with patch.dict(self.roster[0], MINUTES_RESTRICTED=True):
            self.assertFalse(self.capture())
        with patch.dict(self.logs[7],GAME_DATE='2026-12-01'):
            self.assertEqual(self.capture()[0]['V7_LOWER_CHECK'],'INCOMPLETE_HISTORY')
        with patch.dict(self.roster[0],STATUS='OUT'):
            self.assertFalse(self.capture())
        with patch.dict(self.roster[0],TONIGHT_OPP='MIA'):
            self.assertFalse(self.capture())
        for r in self.logs[3:8]:
            r['MIN']=24
        self.assertIn('SHORT_SHIFT',self.capture()[0]['V7_LOWER_CHECK'])
        self.assertIn('CONTEXT_SHIFT',self.capture()[0]['V7_LOWER_CHECK'])

    def test_stale_and_started_quotes_excluded(self):
        self.now += timedelta(hours=5)
        self.assertFalse(self.capture())
        self.now -= timedelta(hours=5)
        stale = (self.now-timedelta(hours=5)).isoformat()
        self.c['quote_time'] = self.p['QUOTE_TIME'] = stale
        self.assertFalse(self.capture())

    def test_live_receipts_over_parity_and_volatile_lower(self):
        self.w.update(WORKLOAD_STATUS='STABLE', WORKLOAD_BASELINE_SINCE='2026-12-10')
        self.published = [dict(self.p, RUN_ID='run', DATE=self.day, team='BOS', opponent='NYK', rank=1,
                               PUBLICATION_ID='pub', SELECTION_POLICY=study.SELECTION_POLICY,
                               publication_cohort='VERIFIED_PREGAME_FEED')]
        self.assertEqual(self.capture()[0]['DECISION'],'BOTH')
        for r,m in zip(self.logs,[20,30,40,20,30,40]):
            r['MIN']=m
        board,screen = self.capture()
        self.assertEqual(board['DECISION'],'V6_ONLY')
        self.assertIn('VOLATILE',screen['V7_LOWER_CHECK'])
        results,_ = study.report([board],[self.game],[],[],'2026-12-21')
        self.assertEqual(results[0]['SOURCE'],'UNVERIFIED_PUBLICATION')
        results,_ = study.report([board],[self.game],[],self.published,'2026-12-21')
        self.assertEqual(results[0]['HIT'],'YES')
        self.p.update(lean='OVER', ODDS=-145)
        self.published[0].update(self.p)
        self.model['a','PTS',20.]['OVER']['ev']=8
        self.model['a','PTS',20.]['UNDER']['ev']=-8
        self.assertEqual([r['DECISION'] for r in self.capture()],['BOTH','BOTH'])

    def test_first_paired_quote_immutable_and_only_current_has_double_holds(self):
        book=Workbook.__new__(Workbook)
        book.tabs={}
        rows=self.capture()
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', NBA_BACKUP_DIR=directory):
            self.assertEqual(study.save(book,[dict(r,DECISION='HELD') for r in rows]),0)
            self.assertEqual(study.save(book,rows),2)
            self.assertEqual(study.save(book,[dict(r,ODDS=155,line=21,RUN_ID='next') for r in rows]),0)
            self.assertEqual(book.worksheet(study.CAPTURES).get_all_records(),rows)
            self.assertEqual(book.worksheet(study.CURRENT).get_all_records()[0]['ODDS'],155)
            self.assertEqual(study.save(book,[]),0)
            self.assertEqual(book.worksheet(study.CURRENT).get_all_records(),[])

    def test_legacy_captures_still_grade_without_pooling_versions(self):
        current = self.capture()[0]
        legacy = dict(current, POLICY=study.LEGACY_STUDY, ODDS=-125)
        legacy['KEY'] = study._key(legacy)
        self.assertTrue(legacy['KEY'].startswith('v7-workload-shadow-1|'))
        self.assertNotEqual(current['KEY'],legacy['KEY'])
        results,summary = study.report([legacy,current],[self.game],[],[],'2026-12-21')
        self.assertEqual(len(results),2)
        groups = {r['POLICY']:(r['PICKS'],r['NET_UNITS']) for r in summary
                  if (r['SCOPE'],r['SIDE'],r['GROUP']) == ('BOARD','UNDER','V7_ONLY')}
        self.assertEqual(groups,{study.STUDY:(1,1.25),study.LEGACY_STUDY:(1,.8)})

    def test_grading_is_paired_price_correct_and_never_assumes_missing_is_loss(self):
        rows=self.capture()
        tomorrow='2026-12-21'
        def grade(logs, boxes=(), today=tomorrow, previous=()):
            return study.report(rows,logs,boxes,[],today,previous)
        for logs in [[],[self.game,self.game],[dict(self.game,GAME_OPP='ATL')],[dict(self.game,MIN=0)]]:
            self.assertEqual(grade(logs)[0][0]['HIT'],'PENDING')
        self.assertEqual(grade([self.game],today=self.day)[0][0]['HIT'],'PENDING')
        for actual,hit,net in [(19,'YES',1.25),(20,'PUSH',0),(21,'NO',-1)]:
            results,summary=grade([dict(self.game,PTS=actual)])
            self.assertEqual((results[0]['HIT'],results[0]['NET_UNITS']),(hit,net))
            board=next(r for r in summary if r['SIDE']=='UNDER' and r['SCOPE']=='BOARD' and r['GROUP']=='V7_ONLY')
            self.assertEqual((board['PICKS'],board['ROI_PCT']),(1,100*net))
        dnp,_=grade([self.game],[dict(self.game,FINAL=True,DNP=True)])
        self.assertEqual(grade([self.game],previous=dnp)[0][0]['HIT'],'DNP')
        saved,_=grade([],[dict(self.game,FINAL=True)])
        self.assertEqual(grade([],previous=saved)[0][0]['NET_UNITS'],1.25)
        with self.assertRaises(ValueError):
            study.report(rows+rows,[],[],[],tomorrow)

