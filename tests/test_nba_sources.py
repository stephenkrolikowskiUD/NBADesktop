"""Checks for the NHL-style NBA refresh/final-box path and availability gates."""
import contextlib
from datetime import datetime,timedelta,timezone
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
import gspread
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import nba_sources
import nba_injuries
from nba_readiness import box_metrics,non_push_rate,finite_odds_probability,selection_key,select_analysis_history,is_actionable_player
from test_nba_readiness import Sheet


def box_fixture():
    blocks=[]
    for team in ('BOS','DET'):
        players=[]
        for n in range(5):
            players.append({'athlete':{'id':str(n+1),'displayName':f'{team} Player {n}'},'stats':['30','7-15','2-5','4-4','8','10','1','0','2','20'],'didNotPlay':False})
        blocks.append({'team':{'abbreviation':team},'statistics':[{'labels':['MIN','FG','3PT','FT','REB','AST','STL','BLK','TO','PTS'],'athletes':players}]})
    return {'header':{'competitions':[{'id':'FINAL-1','status':{'type':{'completed':True}}}]},'boxscore':{'players':blocks}}


class SourcesTests(unittest.TestCase):
    def test_identity_bridge_requires_shared_game_and_team(self):
        old={'PLAYER_NAME':'Hugo González','PLAYER_ID':-999,'GAME_DATE':'2026-10-21','TEAM_ABBREVIATION':'BOS','PTS':10}
        new={**old,'PLAYER_NAME':'Hugo Gonzalez','PLAYER_ID':123,'PTS':12}
        result=nba_sources.reconcile_history(pd.DataFrame([old,new]))
        self.assertEqual(len(result),1)
        self.assertEqual(result.iloc[0]['PLAYER_ID'],123)
        self.assertEqual(result.iloc[0]['PTS'],12)
        for change in [{'GAME_DATE':'2026-10-22'},{'TEAM_ABBREVIATION':'DET'},{'PLAYER_ID':456}]:
            rows=[old,{**new,**change}] if 'PLAYER_ID' not in change else [new,{**new,**change}]
            with self.assertRaises(ValueError):nba_sources.reconcile_history(pd.DataFrame(rows))

    def test_partial_box_retains_verified_players_with_warning(self):
        payload=box_fixture()
        payload['boxscore']['players'][0]['statistics'][0]['athletes'][0]['stats']=[]
        game={'gameStatus':3,'ESPN_EVENT_ID':'FINAL-1','homeTeam':{'teamTricode':'BOS'},'awayTeam':{'teamTricode':'DET'}}
        issues=[]
        with patch.object(nba_sources,'schedule',return_value=[game]),patch.object(nba_sources,'_get',return_value=payload):
            rows=nba_sources.final_boxes('2026-04-10',on_error=issues.append)
        self.assertEqual(len(rows),9)
        self.assertEqual(len(issues),1)
        self.assertNotIn('BOS Player 0',[row['PLAYER_NAME'] for row in rows])

    def test_existing_mixed_seed_recovers_before_refresh(self):
        row={'PLAYER_NAME':'Example','PLAYER_ID':-999,'GAME_DATE':'2026-10-21','TEAM_ABBREVIATION':'BOS'}
        with patch.object(nba_sources,'final_boxes',return_value=[]):
            result=nba_sources.refresh_seed(pd.DataFrame([row,{**row,'PLAYER_ID':123}]),'2026-10-23','2026-27')
        self.assertEqual(len(result),1)
        self.assertEqual(result.iloc[0]['PLAYER_ID'],123)
    def test_ai_eligibility_requires_verified_pregame_clearance(self):
        now=datetime.now(timezone.utc)
        row={'STATUS':'AVAILABLE','COMMENCE_TIME':(now+timedelta(hours=1)).isoformat()}
        self.assertTrue(is_actionable_player(row,now))
        for change in [{'STATUS':''},{'STATUS':'OUT'},{'MINUTES_RESTRICTED':True},{'COMMENCE_TIME':''},{'COMMENCE_TIME':(now-timedelta(seconds=1)).isoformat()}]:
            self.assertFalse(is_actionable_player({**row,**change},now),change)
        self.assertFalse(is_actionable_player({'PLAYER_NAME':'Props Fallback'},now))
    def test_complete_final_box(self):
        game={'gameStatus':3,'ESPN_EVENT_ID':'FINAL-1','homeTeam':{'teamTricode':'BOS'},'awayTeam':{'teamTricode':'DET'}}
        with patch.object(nba_sources,'schedule',return_value=[game]),patch.object(nba_sources,'_get',return_value=box_fixture()):
            rows=nba_sources.final_boxes('2026-04-10')
        self.assertEqual(len(rows),10);self.assertEqual(rows[0]['PTS'],20);self.assertTrue(rows[0]['FINAL'])
        self.assertEqual(rows[0]['MATCHUP'],'BOS vs. DET');self.assertEqual(rows[-1]['MATCHUP'],'DET @ BOS')
    def test_partial_box_fails_closed(self):
        payload=box_fixture();payload['boxscore']['players'][0]['statistics'][0]['athletes'][0]['stats']=[]
        game={'gameStatus':3,'ESPN_EVENT_ID':'FINAL-1','homeTeam':{'teamTricode':'BOS'},'awayTeam':{'teamTricode':'DET'}}
        with patch.object(nba_sources,'schedule',return_value=[game]),patch.object(nba_sources,'_get',return_value=payload):
            with self.assertRaises(ValueError):nba_sources.final_boxes('2026-04-10')
    def test_live_game_never_grades(self):
        with patch.object(nba_sources,'schedule',return_value=[{'gameStatus':2}]),patch.object(nba_sources,'_get') as request:
            self.assertEqual(nba_sources.final_boxes('2026-04-10'),[]);request.assert_not_called()
    def test_explicit_dnp_retained(self):
        payload=box_fixture();p=payload['boxscore']['players'][0]['statistics'][0]['athletes'][0];p['didNotPlay']=True;p['stats']=[]
        game={'gameStatus':3,'ESPN_EVENT_ID':'FINAL-1','homeTeam':{'teamTricode':'BOS'},'awayTeam':{'teamTricode':'DET'}}
        with patch.object(nba_sources,'schedule',return_value=[game]),patch.object(nba_sources,'_get',return_value=payload):rows=nba_sources.final_boxes('2026-04-10')
        self.assertTrue(rows[0]['DNP'])
    def test_push_and_nonfinite_rules(self):
        self.assertIsNone(non_push_rate([20]*5,20));self.assertEqual(non_push_rate([20,21,19],20),.5)
        for v in [None,0,float('nan'),float('inf'),99]:self.assertIsNone(finite_odds_probability(v))
    def test_triple_double_included(self):
        row=box_metrics({'PTS':20,'REB':10,'AST':10,'STL':1,'BLK':1,'TOV':2,'FG3M':2})
        self.assertEqual(row['DK_FP'],20+12.5+15+2+2-1+1+1.5+3)
    def test_selection_identity_preserves_book_and_line(self):
        row={'DATE':'2026-10-20','player':'A','prop_type':'PTS','lean':'OVER','line':20.5,'BOOK':'draftkings'}
        self.assertNotEqual(selection_key(row,str.lower),selection_key({**row,'BOOK':'fanduel'},str.lower))
        self.assertNotEqual(selection_key(row,str.lower),selection_key({**row,'line':21.5},str.lower))
    def test_rookie_and_prior_baseline_scope(self):
        rows=pd.DataFrame([{'PLAYER_NAME':'Veteran','SEASON':'2025-26','PTS':10}])
        data,meta=select_analysis_history(rows,'2026-27')
        self.assertEqual(data.iloc[0]['SEASON'],'2025-26');self.assertEqual(meta.iloc[0]['CURRENT_GAMES'],0)
        self.assertNotIn('Rookie',list(meta['PLAYER_NAME']))
    def test_current_scope_never_mixes_prior(self):
        rows=pd.DataFrame([{'PLAYER_NAME':'A','SEASON':'2025-26','PTS':99}]+[{'PLAYER_NAME':'A','SEASON':'2026-27','PTS':10}]*5)
        data,meta=select_analysis_history(rows,'2026-27');self.assertEqual(list(data.PTS),[10]*5)
    def test_availability_unknown_and_stale_reports(self):
        now=datetime.now(timezone.utc);day=now.date().isoformat();people=[{'PLAYER_NAME':'A','CURRENT_TEAM':'BOS'}]
        self.assertEqual(nba_injuries.apply_availability(people,{},day,now)[0]['AVAILABILITY'],'UNKNOWN')
        report={'reported_at':(now-timedelta(hours=7)).isoformat(),'source':'fixture','slate_date':day,'official':True,'submitted_teams':['BOS']}
        self.assertEqual(nba_injuries.apply_availability(people,report,day,now)[0]['AVAILABILITY'],'UNKNOWN')
    def test_submitted_report_clears_absent_player(self):
        now=datetime.now(timezone.utc);day=now.date().isoformat();people=[{'PLAYER_NAME':'A','CURRENT_TEAM':'BOS'}]
        report={'reported_at':now.isoformat(),'source':'NBA fixture','slate_date':day,'official':True,'submitted_teams':['BOS']}
        self.assertEqual(nba_injuries.apply_availability(people,report,day,now)[0]['AVAILABILITY'],'AVAILABLE')
    def test_unmatched_report_name_disables_absence_clearance(self):
        now=datetime.now(timezone.utc);day=now.date().isoformat()
        people=[{'PLAYER_NAME':'Known Player','CURRENT_TEAM':'BOS'}]
        report={'reported_at':now.isoformat(),'source':'NBA fixture','slate_date':day,'official':True,'submitted_teams':['BOS'],
                'players':[{'player':'Unrecognized Player','team':'BOS','status':'OUT'}]}
        self.assertEqual(nba_injuries.apply_availability(people,report,day,now)[0]['AVAILABILITY'],'UNKNOWN')
    def test_roster_name_join_preserves_accented_history(self):
        roster=pd.DataFrame([{'DISPLAY_FIRST_LAST':'Hugo Gonzalez','TEAM_ABBREVIATION':'BOS'}])
        history=pd.DataFrame([{'PLAYER_NAME':'Hugo González','PLAYER_ID':123}])
        self.assertEqual(nba_sources.align_roster_names(roster,history).iloc[0]['DISPLAY_FIRST_LAST'],'Hugo González')
    def test_seed_refresh_keeps_nba_identity_across_name_variants(self):
        existing=pd.DataFrame([{'PLAYER_NAME':'Hugo González Jr.','PLAYER_ID':123,'GAME_DATE':'2026-10-21','TEAM_ABBREVIATION':'BOS'}])
        fresh={'PLAYER_NAME':'Hugo Gonzalez','ESPN_PLAYER_ID':'999','GAME_DATE':'2026-10-22','TEAM_ABBREVIATION':'BOS','DNP':False}
        with patch.object(nba_sources,'final_boxes',return_value=[fresh]):
            rows=nba_sources.refresh_seed(existing,'2026-10-23','2026-27')
        latest=rows.iloc[-1];self.assertEqual(latest['PLAYER_ID'],123);self.assertEqual(latest['PLAYER_NAME'],'Hugo González Jr.')


class GraderIntegrationTests(unittest.TestCase):
    def grade(self,final_rows,changed=False,missing_column=False,partial=False,extra_tabs=None,pick=None):
        day=(datetime.now().date()-timedelta(days=1)).isoformat()
        headers=['DATE','player','team','prop_type','line','lean','HIT','ACTUAL_STAT','RESULT','RUN_NUMBER','confidence']
        ws=Sheet([headers,[day,'BOS Player 0','BOS','PTS','19.5','OVER','','','','1','LEAN']])
        if pick:
            record = {**dict(zip(*ws.rows)), **pick}
            ws = Sheet([list(record), list(record.values())])
        if missing_column:
            ws.rows[0][7]='WRONG_COLUMN'
        if changed:
            original=[list(row) for row in ws.rows]
            edited=[list(row) for row in ws.rows]
            edited[1][1]='Different Player'
            ws.get_all_values=lambda: original if not hasattr(ws,'read_once') else edited
            original_get=ws.get_all_values
            def read():
                result=original_get();ws.read_once=True;return result
            ws.get_all_values=read
        ws.batch_update=lambda cells:[ws.rows[int(''.join(c for c in cell['range'] if c.isdigit()))-1].__setitem__(ord(cell['range'][0])-65,cell['values'][0][0]) for cell in cells]
        class Book:
            def __init__(self):self.tabs={'Daily_Picks':ws}
            def worksheets(self):
                for title, sheet in self.tabs.items():
                    sheet.title = title
                return list(self.tabs.values())
            def worksheet(self,title):
                if title not in self.tabs:raise gspread.exceptions.WorksheetNotFound(title)
                return self.tabs[title]
            def add_worksheet(self,title,rows,cols):
                self.tabs[title]=Sheet();return self.tabs[title]
        book=Book()
        if extra_tabs:
            book.tabs.update(extra_tabs)
        self.tabs=book.tabs
        client=type('Client',(),{'open_by_key':lambda self,key:book})()
        with tempfile.TemporaryDirectory() as backup, contextlib.ExitStack() as stack:
            stack.enter_context(patch('gspread.authorize',return_value=client));stack.enter_context(patch('google.oauth2.service_account.Credentials.from_service_account_info',return_value=object()))
            stack.enter_context(patch('atexit.register'))
            stack.enter_context(patch('sys.excepthook'))
            def boxes(date,on_error=None):
                if partial:on_error({'event':'broken','reason':'Incomplete stats'})
                return final_rows
            stack.enter_context(patch.object(nba_sources,'final_boxes',side_effect=boxes))
            stack.enter_context(patch.dict(os.environ,{'GOOGLE_SERVICE_ACCOUNT_JSON':'{}','NBA_BACKUP_DIR':backup}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            runpy.run_path(str(ROOT/'NBAGrader5-4.py'))
            log = book.tabs['Run_Log'].rows
            self.assertEqual(len(log), 2)
            self.assertEqual(dict(zip(*log))['kind'], 'grader')
        return dict(zip(ws.rows[0],ws.rows[1]))
    def test_played_final(self):
        row={'PLAYER_NAME':'BOS Player 0','PTS':20,'REB':10,'AST':10,'STL':1,'BLK':1,'TOV':2,'FG3M':2,'MIN':30,'DNP':False}
        result=self.grade([row]);self.assertEqual(result['HIT'],'YES');self.assertEqual(result['ACTUAL_STAT'],'20.0')
    def test_v8_shadow_grade_is_separate_from_live_picks(self):
        import nba_workload_v8 as v8
        day=(datetime.now().date()-timedelta(days=2)).isoformat()
        capture=dict.fromkeys(v8.FIELDS,'')
        capture.update(DATE=day, SCOPE='SCREEN', player='Research Player', team='DET', opponent='BOS',
                       prop_type='RA', lean='UNDER', line=6.5, ODDS=-125, BOOK='test',
                       DECISION='V8_ONLY', V6_PICK='NO', V7_PICK='NO', V8_PICK='YES', V8_CHECK='STABLE',
                       QUOTE_TIME=day+'T18:00:00Z', CAPTURED_AT=day+'T18:05:00Z', COMMENCE_TIME=day+'T22:00:00Z',
                       POLICY=v8.STUDY, V7_POLICY=v8.v7.STUDY, MODE='OBSERVATION_ONLY', RUN_ID='run', EVENT_ID='evt')
        capture['KEY']=v8.v7._key(capture)
        log=dict(PLAYER_NAME='Research Player',TEAM_ABBREVIATION='DET',GAME_OPP='BOS',GAME_DATE=day,
                 RA=6,REB=4,AST=2,MIN=32,FGA=11,FTA=2,TOV=4)
        live=self.grade([],extra_tabs={v8.CAPTURES:Sheet([list(capture),list(capture.values())]),
                                        'Player_Stats':Sheet([list(log),list(log.values())])})
        self.assertEqual(live['HIT'],'')
        self.assertEqual(len(self.tabs['Daily_Picks'].get_all_records()),1)
        result=self.tabs[v8.RESULTS].get_all_records()[0]
        self.assertEqual((result['HIT'],result['NET_UNITS'],result['ACTUAL_TOV']),('YES',.8,4))
        self.assertAlmostEqual(result['ACTUAL_SHOT'],11.88)
        group=next(r for r in self.tabs[v8.SUMMARY].get_all_records() if
                   (r['SCOPE'],r['SIDE'],r['PROP'],r['GROUP'])==('SCREEN','UNDER','RA','V8_ONLY'))
        self.assertEqual(group['ROI_PCT'],80)
    def test_missing_player_stays_pending(self):self.assertEqual(self.grade([])['HIT'],'')
    def test_davis_reviewed_inactive_and_participation_conflict(self):
        pick = dict(DATE='2026-12-18', player='Anthony Davis', team='WAS', opponent='NYK',
                    prop_type='STL', line='0.5', lean='OVER', EVENT_ID='ce2e98943ea5c6540da03670737b9fd1')
        fields = ('ACTUAL_STAT', 'HIT', 'RESULT')
        result = self.grade([], pick=pick)
        self.assertEqual([result[k] for k in fields], ['DNP'] * 3)
        played = dict(PLAYER_NAME='Anthony Davis', TEAM_ABBREVIATION='WAS', MIN=30, PTS=18,
                      REB=10, AST=2, STL=1, BLK=1, TOV=2, FG3M=0, DNP=False)
        conflict = self.grade([played], pick=pick)
        self.assertEqual([conflict[k] for k in fields], [''] * 3)
        self.assertEqual(self.grade([], pick=dict(pick, EVENT_ID='other'))['HIT'], '')
    def test_other_final_game_does_not_imply_dnp(self):
        row={'PLAYER_NAME':'Another Player','PTS':20,'REB':10,'AST':10,'STL':1,'BLK':1,'TOV':2,'FG3M':2,'MIN':30,'DNP':False}
        self.assertEqual(self.grade([row])['HIT'],'')
    def test_suffix_variants_find_box(self):
        row={'PLAYER_NAME':'BOS Player 0 Jr.','PTS':20,'REB':10,'AST':10,'STL':1,'BLK':1,'TOV':2,'FG3M':2,'MIN':30,'DNP':False}
        self.assertEqual(self.grade([row])['HIT'],'YES')
    def test_verified_dnp(self):self.assertEqual(self.grade([{'PLAYER_NAME':'BOS Player 0','DNP':True}])['HIT'],'DNP')
    def test_reordered_sheet_aborts_instead_of_writing_wrong_player(self):
        with self.assertRaisesRegex(RuntimeError,'changed during grading'):
            self.grade([{'PLAYER_NAME':'BOS Player 0','DNP':True}],changed=True)
    def test_missing_columns_fail_nonzero(self):
        with self.assertRaisesRegex(RuntimeError,'Missing ACTUAL_STAT'):
            self.grade([],missing_column=True)
    def test_partial_fetch_still_grades_verified_player(self):
        self.assertEqual(self.grade([{'PLAYER_NAME':'BOS Player 0','DNP':True}],partial=True)['HIT'],'DNP')
    def test_wrong_team_and_ambiguous_name_remain_pending(self):
        self.assertEqual(self.grade([{'PLAYER_NAME':'BOS Player 0','TEAM_ABBREVIATION':'DET','DNP':True}])['HIT'],'')
        self.assertEqual(self.grade([{'PLAYER_NAME':'BOS Player 0','DNP':True},
                                     {'PLAYER_NAME':'BOS Player 0 Jr.','DNP':True}])['HIT'],'')


if __name__=='__main__':unittest.main()
