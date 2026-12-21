import copy
import tempfile
import unittest
from unittest.mock import patch

import nba_workload_v8 as v8
from test_nba_readiness import Workbook
from test_nba_workload_v7 import WorkloadFixture


class PropStudyTests(WorkloadFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        for game in self.logs:
            game.update(REB=6, AST=5, FG3A=6, STL=1, BLK=1, ROLE_ABSENCES='[]')
        self.rotation = []
        self.roles = []

    def replay(self, props=('PTS',), source=None):
        if source is None:
            source = [dict(r, prop_type=prop) for r in self.capture() for prop in props]
        before = copy.deepcopy([source, self.roster, self.profile, self.logs])
        rows = v8.capture(source, self.roster, {'a':self.w}, {'A':self.logs},
                          {'BOS':self.profile}, self.report, self.logs+self.rotation, self.roles, str.lower)
        self.assertEqual(before, [source, self.roster, self.profile, self.logs])
        return rows

    def player(self, name, dates, minutes=18, team='BOS'):
        for i in dates:
            self.rotation.append(dict(self.logs[i], PLAYER_NAME=name, PLAYER_ID=2 if name=='Other' else 3,
                                      TEAM_ABBREVIATION=team, MIN=minutes))

    def test_turnovers_never_count_as_shots(self):
        for game in self.logs[:3]:
            game['TOV'] = 10
        board, screen = self.replay()
        for r in board, screen:
            self.assertEqual(r['DECISION'], 'V8_ONLY')
            self.assertEqual((r['RECENT_SHOT'], r['EARLIER_SHOT']), (15.76, 15.76))
            self.assertEqual((r['RECENT_TOV'], r['EARLIER_TOV']), (10, 2))
            self.assertEqual(r['V8_CHECK'], 'STABLE')
        self.assertEqual((board['V8_RANK'],screen['V8_RANK']), (1,''))
        self.assertFalse(board['PUBLICATION_ID'])

    def test_independent_components_do_not_cancel(self):
        for game in self.logs[:3]:
            game.update(REB=9, AST=2)
        rows = self.replay(v8.COMPONENTS)
        held = {r['prop_type'] for r in rows if r['V8_PICK']=='NO'}
        self.assertEqual(held, {'REB','AST','RA','PR','PA','PRA'})
        self.assertIn('LONG_SHIFT:AST', next(r for r in rows if r['prop_type']=='RA')['V8_CHECK'])
        for game in self.logs[:3]:
            game.update(REB=6, AST=5, FGA=23, FG3A=10)
        self.assertEqual({r['prop_type'] for r in self.replay(v8.COMPONENTS)
                          if r['V8_CHECK'] != 'STABLE'}, {'PTS','FG3M','PR','PA','PRA'})

    def test_missing_data_is_not_zero_and_role_gates_apply(self):
        self.logs[0]['AST'] = ''
        rows = self.replay(['RA','REB','OTHER'])
        self.assertEqual([r['V8_CHECK'] for r in rows[:3]], ['MISSING_AST','STABLE','UNSUPPORTED_MARKET'])
        for field,value in [('TEAMMATE_UNCERTAIN', True), ('LINEUP_VERIFIED', False),
                            ('RETURNING', True), ('LINEUP_VALID_UNTIL',self.now.isoformat())]:
            with patch.dict(self.roster[0], {field:value}):
                self.assertEqual(self.replay()[0]['DECISION'],'HELD')
        with patch.dict(self.w, TRADE_STATUS='RESEARCH_ONLY'):
            self.assertEqual(self.replay()[0]['V8_CHECK'],'TRADE_HOLD')
        with patch.dict(self.logs[-1], PLAYER_ID=55):
            self.assertEqual(self.replay()[0]['V8_CHECK'],'IDENTITY_OR_HISTORY_GAP')
        with patch.dict(self.logs[2], STARTER_STATUS='BENCH'):
            self.assertIn('ROLE_CHANGE',self.replay()[0]['V8_CHECK'])
        with patch.dict(self.logs[2], MIN=45):
            self.assertIn('LONG_SHIFT:MIN',self.replay()[0]['V8_CHECK'])

    def test_return_requires_verified_minutes_and_comparable_other_starters(self):
        self.profile.update(returning={'other'},labels={'other':'Other'})
        self.player('Other',range(8,13))
        # Absence of a log is not confirmation of an inactive or unused reserve.
        self.assertIn('ROTATION_THIN', self.replay()[0]['V8_CHECK'])
        for game in self.logs[:8]:
            game['ROLE_ABSENCES']='["Other"]'
        row = self.replay()[0]
        self.assertEqual(row['DECISION'],'V8_ONLY')
        self.assertIn('played=5, out=8', row['ROTATION_DETAIL'])
        for game in self.logs[8:]:
            game['AST']=9
        pts,ra = self.replay(['PTS','RA'])[:2]
        self.assertEqual(pts['V8_CHECK'],'STABLE')
        self.assertIn('ROTATION_SHIFT:other:AST', ra['V8_CHECK'])
        # A different core player never played in the return sample.
        self.player('Guard',range(8),minutes=34)
        self.assertIn('ROTATION_THIN',self.replay()[0]['V8_CHECK'])

    def test_held_rotation_quote_is_diagnostic_not_a_pick_or_a_price_override(self):
        self.profile.update(returning={'other'}, labels={'other':'Other'})
        held = self.replay()
        book = Workbook.__new__(Workbook)
        book.tabs = {}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', NBA_BACKUP_DIR=tmp):
            self.assertEqual(v8.save(book, held), 1)
            self.assertEqual(v8.save(book, held), 0)
            self.profile['returning'].clear()
            self.c['under_odds'] = self.p['ODDS'] = -125
            self.assertEqual(v8.save(book, self.replay()), 2)
        frozen = book.tabs[v8.CAPTURES].get_all_records()
        self.assertEqual([r['SCOPE'] for r in frozen], [v8.AUDIT,'BOARD','SCREEN'])
        results, summary = v8.report(frozen, [self.game], [], [], '2026-12-21')
        self.assertEqual([r['NET_UNITS'] for r in results], [1.25,.8,.8])
        self.assertEqual({r['SCOPE']: r['NET_UNITS'] for r in summary
                          if r['GROUP'] in ('ALL_HELD','V8') and r['PROP']=='ALL' and r['SIDE']=='UNDER'},
                         {v8.AUDIT:1.25, 'BOARD':.8, 'SCREEN':.8})

    def test_new_rotation_does_not_pass_on_one_game_or_a_pending_trade(self):
        self.profile.update(arrivals={'other'},labels={'other':'Other'})
        self.player('Other',[0])
        for game in self.logs[1:]:
            game['ROLE_ABSENCES']='["Other"]'
        self.assertIn('ROTATION_THIN',self.replay()[0]['V8_CHECK'])
        self.player('Other',[1,2])
        for game in self.logs[:3]:
            game['ROLE_ABSENCES']='[]'
        self.assertEqual(self.replay()[0]['DECISION'],'V8_ONLY')
        self.report['players']=[dict(team='BOS',player='Other',status='OUT',detail='Trade pending')]
        self.assertIn('UNRESOLVED_TRADE',self.replay()[0]['V8_CHECK'])

    def test_capped_board_distinct_from_screen_and_actual_overs(self):
        source = self.capture()
        rows = self.replay(['PR','PRA'])
        self.assertEqual([r['V8_CHECK'] for r in rows],['STABLE','BOARD_CAP','STABLE','STABLE'])
        for r in source:
            r.update(lean='OVER', DECISION='BOTH', ODDS=-145)
        self.w['OVER_RECOMMENDATION_STATUS']='RESEARCH_ONLY'
        self.assertEqual(self.replay(source=source)[0]['V8_CHECK'],'OVER_HOLD')
        self.w['OVER_RECOMMENDATION_STATUS']='ELIGIBLE'
        self.assertEqual(self.replay(source=source)[0]['V8_PICK'],'YES')
        source[0]['POLICY']='v7-workload-shadow-1'
        with self.assertRaises(ValueError):
            self.replay(source=source)

    def test_freeze_and_grade_same_quote_with_overlap_and_dnp(self):
        for game in self.logs[:3]:
            game['TOV']=10
        rows=self.replay()
        book=Workbook.__new__(Workbook)
        book.tabs={}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', NBA_BACKUP_DIR=tmp):
            self.assertEqual(v8.save(book,rows),2)
            self.assertEqual(v8.save(book,[dict(r,ODDS=-125,line=21) for r in rows]),0)
            self.assertEqual(book.tabs[v8.CURRENT].get_all_records()[0]['line'],21)
        frozen=book.tabs[v8.CAPTURES].get_all_records()
        self.assertEqual(frozen,rows)
        def grade(box, previous=()):
            return v8.report(frozen,[],[dict(box,FINAL=True)] if box else [],[],'2026-12-21',previous)
        results,summary=grade(self.game)
        self.assertEqual((results[0]['HIT'],results[0]['NET_UNITS']),('YES',1.25))
        self.assertEqual((results[0]['ACTUAL_SHOT'],results[0]['ACTUAL_TOV']),(15.76,1))
        self.assertEqual(grade(None,results)[0],results)
        segments={r['GROUP']:r for r in summary if
                  (r['SCOPE'],r['PROP'],r['SIDE'])==('SCREEN','PTS','UNDER')}
        for group in ['V8','V8_ONLY','V8_NOT_V7','V8_NOT_V6']:
            self.assertEqual(segments[group]['ROI_PCT'],125)
        self.assertEqual(segments['V6']['PICKS'],0)
        self.assertEqual(segments['V7']['PICKS'],0)
        for game,hit in [(dict(self.game,DNP=True),'DNP'),(dict(self.game,PTS=20),'PUSH'),
                         (dict(self.game,PTS=23),'NO'),(dict(self.game,GAME_OPP='DAL'),'PENDING')]:
            self.assertEqual(grade(game)[0][0]['HIT'],hit)
        with self.assertRaises(ValueError):
            v8.report(rows+rows,[],[],[],self.day)
        with self.assertRaises(ValueError):
            v8.report([dict(rows[0],V6_PICK='YES')],[],[],[],self.day)

    def test_live_receipt_required_and_negative_price(self):
        self.w.update(WORKLOAD_STATUS='STABLE', WORKLOAD_BASELINE_SINCE='2026-12-10')
        self.p.update(ODDS=-125)
        self.c.update(under_odds=-125)
        self.published=[dict(self.p, RUN_ID='run', DATE=self.day, team='BOS', opponent='NYK', rank=1,
                             PUBLICATION_ID='pub', SELECTION_POLICY=v8.v7.SELECTION_POLICY,
                             publication_cohort='VERIFIED_PREGAME_FEED')]
        rows=self.replay()
        self.assertEqual(rows[0]['DECISION'],'V6+V7+V8')
        pending,_=v8.report(rows,[self.game],[],[],'2026-12-21')
        self.assertEqual([r['HIT'] for r in pending],['PENDING','YES'])
        results,_=v8.report(rows,[self.game],[],self.published,'2026-12-21')
        self.assertEqual([r['NET_UNITS'] for r in results],[.8,.8])
