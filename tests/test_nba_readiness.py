"""Offline launch regression checks. No credentials, network, or live sheet writes."""
import ast
import math
import json
from types import SimpleNamespace
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch, Mock
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import gspread
from nba_api.stats.endpoints import leaguegamelog, leaguedashteamstats, scoreboardv3, commonallplayers

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import nba_sources
import nba_injuries
from nba_readiness import event_is_on_date, season_for_date, validate_market_picks, replace_sheet_values


class Sheet:
    def __init__(self, rows=None, fail=False):
        self.rows = rows or []
        self.fail = fail
        self.row_count, self.col_count = 1000, 150
        self.clear_calls = []
    def get_all_values(self):
        return self.rows
    def row_values(self, number):
        return self.rows[number - 1] if len(self.rows) >= number else []
    def col_values(self, number):
        return [row[number - 1] for row in self.rows]
    def batch_get(self, ranges):
        assert ranges == ['1:1', 'A:A']
        return self.rows[:1], [[row[0]] for row in self.rows]
    def get_all_records(self):
        return [dict(zip(self.rows[0], row)) for row in self.rows[1:]] if self.rows else []
    def resize(self, rows, cols):
        self.row_count, self.col_count = rows, cols
    def update(self, values, **kwargs):
        if self.fail:
            raise RuntimeError('Simulated write failure')
        self.rows = values
    def batch_clear(self, ranges):
        self.clear_calls.extend(ranges)
    def append_rows(self, rows, **kwargs):
        self.rows.extend(rows)
    def append_row(self, row, **kwargs):
        self.rows.append(row)


class Workbook:
    def __init__(self, seed):
        self.tabs = {'Player_Stats': Sheet([list(seed.columns)] + seed.values.tolist())}
    def worksheets(self):
        for title, sheet in self.tabs.items():
            sheet.title = title
        return list(self.tabs.values())
    def worksheet(self, name):
        if name not in self.tabs:
            raise gspread.exceptions.WorksheetNotFound(name)
        return self.tabs[name]
    def add_worksheet(self, title, rows, cols):
        self.tabs[title] = Sheet()
        return self.tabs[title]


class Response:
    status_code = 200
    headers = {}
    def __init__(self, payload):
        self.payload = payload
    def json(self):
        return self.payload
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError('Fixture HTTP failure')


class FrameResponse:
    def __init__(self, frame):
        self.frame = frame
    def get_data_frames(self):
        return [self.frame.copy()]


def log_row(date, team='BOS', points=10):
    return {'PLAYER_ID':1,'PLAYER_NAME':'Example Player','TEAM_ABBREVIATION':team,
            'GAME_DATE':date,'MATCHUP':f'{team} vs. NYK','WL':'W','MIN':30,
            'PTS':points,'REB':4,'AST':3,'STL':1,'BLK':0,'TOV':2,
            'FG3M':1,'FG3A':3,'FGA':12,'FTA':2,'FGM':4}


class SafetyTests(unittest.TestCase):
    def test_history_read_failure_is_not_a_first_run(self):
        tree = ast.parse((ROOT / 'NBAEnginev5-4.py').read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'load_existing_player_logs')
        book = Mock()
        namespace = dict(sh=book, gspread=gspread, pd=pd)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), 'player-history', 'exec'), namespace)
        read = namespace['load_existing_player_logs']
        book.worksheet.return_value.get_all_records.side_effect = RuntimeError('read failed')
        with self.assertRaises(RuntimeError):
            read('Player_Stats', ['PLAYER_ID'], [])
        book.worksheet.side_effect = gspread.exceptions.WorksheetNotFound('Player_Stats')
        self.assertTrue(read('Player_Stats', ['PLAYER_ID'], []).empty)

    def test_quota_abort_marks_publication_failed_and_exits_nonzero(self):
        tree=ast.parse((ROOT/'NBAEnginev5-4.py').read_text())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='check_quota_or_abort')
        logger=Mock()
        publish=Mock()
        warnings=[]
        namespace={'sys':sys,'runlog':logger,'publish_status':publish,
                   'PUBLICATION_WARNINGS':warnings,'QUOTA_FLOOR_THIS_SPORT':100,'SPORT_LABEL':'NBA'}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),'quota-test','exec'),namespace)
        with self.assertRaises(SystemExit) as caught:
            namespace['check_quota_or_abort'](SimpleNamespace(headers={'x-requests-remaining':'10'}),'fixture')
        self.assertEqual(caught.exception.code,2)
        publish.assert_called_once_with('FAILED')
        logger.fail.assert_called_once()
        self.assertIn('credit guard',warnings[0])
    def test_season_boundaries(self):
        self.assertEqual(season_for_date('2026-10-20'), '2026-27')
        self.assertEqual(season_for_date('2026-04-20'), '2025-26')
    def test_eastern_event_date(self):
        self.assertTrue(event_is_on_date({'commence_time':'2026-10-21T02:00:00Z'}, '2026-10-20'))
        self.assertFalse(event_is_on_date({'commence_time':'2026-10-21T02:00:00Z'}, '2026-10-21'))
        self.assertFalse(event_is_on_date({'commence_time':'2026-10-20T20:00:00'}, '2026-10-20'))
        self.assertFalse(event_is_on_date({}, '2026-10-20'))
    def test_only_real_lines_and_priced_sides(self):
        market = {'PLAYER_NAME':'Player','METRIC':'PTS','DK_LINE':20.5,'OVER_ODDS':-110,'UNDER_ODDS':None}
        good = {'player':'Player','prop_type':'PTS','line':20.5,'lean':'OVER'}
        picks = [good, {**good,'line':21.5}, {**good,'line':None}, {**good,'lean':'UNDER'}, {**good,'player':'Invented'}]
        market.update(BOOK='dk', EVENT_ID='event', COMMENCE_TIME='2026-11-03T23:00:00Z')
        def valid(quote):
            return validate_market_picks(picks,[dict(market, QUOTE_TIME=quote)],str.lower,
                                         now=datetime.fromisoformat('2026-11-03T20:00:00+00:00'),
                                         slate_date='2026-11-03')
        self.assertEqual(len(valid('2026-11-03T16:00:00Z')),1)
        for quote in ('2026-11-03T14:00:00Z', '2026-11-03T20:00:01Z', '', '2026-11-03T19:00:00'):
            self.assertFalse(valid(quote))
    def test_failed_write_preserves_old_rows(self):
        ws=Sheet([['old'],['keep']],fail=True)
        with self.assertRaises(RuntimeError): replace_sheet_values(ws,[['new']])
        self.assertEqual(ws.rows,[['old'],['keep']])
        self.assertEqual(ws.clear_calls,[])
    def test_success_clears_obsolete_tails(self):
        ws=Sheet([['a','b'],['c','d'],['e','f']])
        replace_sheet_values(ws,[['a']])
        self.assertEqual(ws.clear_calls,['A2:B3','B1:B1'])


class GraderTests(unittest.TestCase):
    def test_matchup_repairs_only_touch_confirmed_labels(self):
        from nba_readiness import matchup_repairs
        from publication_ledger import snapshot
        pick = dict(DATE='2026-12-02', player='Example', team='LAL', opponent='ORL',
                    game='ORL @ DAL', matchup='ORL @ DAL', prop_type='PTS', ACTUAL_STAT='22',
                    HIT='YES', rank=1, ODDS=-110, EVENT_ID='event')
        log = dict(GAME_DATE=pick['DATE'], PLAYER_NAME='Example', TEAM_ABBREVIATION='LAL',
                   GAME_OPP='NOP', MATCHUP='LAL @ NOP', PTS=22, MIN=30)
        def repair(rows, logs):
            return list(matchup_repairs(rows, logs, '2026-12-03', str.lower))
        expected = dict(opponent='NOP', game='LAL @ NOP', matchup='LAL @ NOP')
        self.assertEqual(repair([dict(pick, HIT=''), pick], [log]), [(1, expected)])
        fixed = dict(pick, **expected)
        self.assertEqual(snapshot(fixed), snapshot(pick))
        self.assertEqual(repair([fixed], [log]), [])
        home = dict(log, MATCHUP='LAL vs. NOP')
        self.assertEqual(repair([fixed], [home]), [(0, dict(game='NOP @ LAL', matchup='NOP @ LAL'))])
        for logs in [[log, log], [dict(log, PTS=21)], [dict(log, TEAM_ABBREVIATION='BOS')],
                     [dict(log, GAME_OPP='DAL')], [dict(log, GAME_DATE='2026-12-01')]]:
            self.assertEqual(repair([pick], logs), [])

    def test_valid_and_invalid_pick_grading(self):
        tree=ast.parse((ROOT/'NBAGrader5-4.py').read_text())
        funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {'safe_float','grade_pick'}]
        namespace={'math':math}
        exec(compile(ast.Module(body=funcs,type_ignores=[]),'<grader-helpers>','exec'),namespace)
        grade=namespace['grade_pick']
        self.assertEqual(grade(21,20.5,'OVER'),('YES','HIT'))
        self.assertEqual(grade(20,20.5,'UNDER'),('YES','HIT'))
        self.assertEqual(grade(20,20,'OVER'),('PUSH','PUSH'))
        self.assertEqual(grade(20,20.5,'garbage'),('',''))
        self.assertEqual(grade(float('nan'),20.5,'OVER'),('',''))


class EngineTests(unittest.TestCase):
    def run_engine(self, *, games=True, current_logs=True, logs_fail=False, ai=False, bad_line=False, slate_offset=0, public_source=False, prop_type="PTS", ai_error=None, thin_history=False, existing_book=None, props_failure=False, empty_props=False, lower=False, traded=False, established=False):
        today=datetime.now(ZoneInfo('America/New_York')).date().isoformat()
        target=(datetime.fromisoformat(today)+timedelta(days=slate_offset)).date().isoformat()
        season=season_for_date(today)
        prior=f'{int(season[:4])-1}-12-01'
        seed=pd.DataFrame([log_row(prior, points=99)])
        if ai and not thin_history:
            seed=pd.DataFrame([log_row((datetime.fromisoformat(prior)-timedelta(days=i)).date().isoformat(),
                                       team='BOS' if traded else 'LAL', points=25) for i in range(20)])
        fresh=pd.DataFrame([log_row(today, points=12)]) if current_logs else seed.iloc[:0].copy()
        if established:
            fresh=pd.DataFrame([log_row((datetime.fromisoformat(today)-timedelta(days=i)).date().isoformat(),
                                        team='LAL', points=25) for i in range(1,21)])
        if lower:
            fresh=pd.DataFrame([log_row((datetime.fromisoformat(today)-timedelta(days=i)).date().isoformat(),
                                        team='LAL', points=6) for i in range(1,14)])
        book=existing_book if existing_book is not None else Workbook(seed)
        roster=pd.DataFrame([{'DISPLAY_FIRST_LAST':'Example Player','TEAM_ABBREVIATION':'LAL'}])
        market_line=2.5 if prop_type=='AST' else 10.5
        tipoff=datetime.fromisoformat(target+'T23:59:59').replace(tzinfo=ZoneInfo('America/New_York')).isoformat()
        event={'id':'today','commence_time':tipoff,'home_team':'Los Angeles Lakers','away_team':'New York Knicks'}
        def get(url, **kwargs):
            if url.startswith('https://stats.nba.com/js/data/leaders/00_daily_lineups_'):
                return Response({'games': []})
            if url.endswith('/events'): return Response(([event,{**event,'id':'failed'}] if props_failure else [event]) if games else [])
            if url.endswith('/odds'):
                if '/events/failed/' in url:
                    import requests
                    raise requests.Timeout('failed request?apiKey=private-fixture-key')
                markets=[{'last_update':datetime.now(ZoneInfo('UTC')).isoformat(),
                          'key':'player_assists' if prop_type=='AST' else 'player_points','outcomes':[
                    {'description':'Example Player','name':'Over','point':market_line,'price':-110},
                    {'description':'Example Player','name':'Under','point':market_line,'price':-110}]}] if ai and not empty_props else []
                return Response([] if '/events/' not in url else {'bookmakers':[{'key':'draftkings','markets':markets}]})
            raise AssertionError(f'Unexpected request {url}')
        nba_requests=[]
        def logs(**kwargs):
            nba_requests.append(kwargs)
            if logs_fail: raise RuntimeError('Simulated NBA timeout')
            return FrameResponse(fresh if kwargs['season_type_all_star']=='Regular Season' else fresh.iloc[:0])
        client=type('Client',(),{'open_by_key':lambda self,key:book})()
        with contextlib.ExitStack() as stack:
            for obj,attr,value in [
                (gspread,'authorize',lambda creds, http_client:client),
                (leaguegamelog,'LeagueGameLog',logs),
                (commonallplayers,'CommonAllPlayers',lambda **kwargs:FrameResponse(roster)),
                (leaguedashteamstats,'LeagueDashTeamStats',lambda **kwargs:(_ for _ in ()).throw(RuntimeError('Team feed unavailable'))),
            ]: stack.enter_context(patch.object(obj,attr,value))
            stack.enter_context(patch('google.oauth2.service_account.Credentials.from_service_account_info',return_value=object()))
            stack.enter_context(patch('requests.get',side_effect=get))
            stack.enter_context(patch.object(nba_injuries,'fetch_official_report',return_value={'slate_date':target,'source':'fixture','reported_at':datetime.now(ZoneInfo('UTC')).isoformat(),'official':True,'submitted_teams':['LAL','NYK'],'players':[]}))
            stack.enter_context(patch.object(nba_sources,'schedule',return_value=[{'homeTeam':{'teamTricode':'LAL'},'awayTeam':{'teamTricode':'NYK'},'gameTimeUTC':tipoff}] if games else []))
            stack.enter_context(patch.object(nba_sources,'refresh_seed',return_value=pd.concat([seed,fresh],ignore_index=True)) if public_source else patch.object(nba_sources,'refresh_seed',side_effect=RuntimeError('Fresh NBA logs unavailable')))
            if ai:
                pick={'rank':1,'player':'Example Player','team':'WRONG','game':'DAL @ ORL',
                      'prop_type':prop_type,'line':99.5 if bad_line else market_line,'lean':'UNDER' if lower else 'OVER',
                      'confidence':'STRONG','rationale':'Fixture only','injury_context':''}
                model=SimpleNamespace(generate_content=Mock(side_effect=ai_error) if ai_error is not None else lambda **kwargs:SimpleNamespace(text=json.dumps([pick])))
                stack.enter_context(patch('google.genai.Client',return_value=SimpleNamespace(models=model)))
            stack.enter_context(patch('time.sleep'))
            stack.enter_context(patch('atexit.register'))
            stack.enter_context(patch('sys.excepthook'))
            stack.enter_context(patch.dict(os.environ,{'NBA_PLAYER_LOG_SOURCE':'espn' if public_source else 'nba','NBA_SLATE_DATE':target,'GOOGLE_SERVICE_ACCOUNT_JSON':'{}','ODDS_API_KEY':'fixture','GITHUB_ACTIONS':'true','GEMINI_API_KEY':'fixture' if ai else '', 'NBA_BACKUP_DIR':'/tmp/nba-test-backups'}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            try:
                runpy.run_path(str(ROOT/'NBAEnginev5-4.py'))
            except SystemExit as exc:
                if exc.code not in (0,None): raise
        if public_source:self.assertEqual(nba_requests,[])
        if ai_error is not None:self.assertEqual(model.generate_content.call_count,0 if empty_props else 1)
        return book, today
    def test_scheduled_refresh_trade_and_season_isolation(self):
        book,today=self.run_engine()
        logs=book.tabs['Player_Stats'].get_all_records()
        self.assertEqual(len(logs),2)
        current=next(r for r in logs if r['GAME_DATE']==today)
        self.assertEqual(current['Seas_PTS'],12)
        tonight=book.tabs['Tonights_Opponent'].get_all_records()[0]
        self.assertEqual(tonight['CURRENT_TEAM'],'LAL')
        self.assertEqual(tonight['TONIGHT_OPP'],'NYK')
        self.assertEqual(tonight['L5_GAMES_PLAYED'],1)
        self.assertTrue(tonight['LIMITED_SAMPLE'])
        self.assertTrue(tonight['COMMENCE_TIME'])
        self.assertEqual(book.tabs['NBA_Status'].get_all_records()[0]['STATUS'],'DEGRADED')
    def test_opening_week_does_not_relabel_prior_stats(self):
        book,_=self.run_engine(current_logs=False)
        rows=book.tabs['Tonights_Opponent'].get_all_records()
        self.assertEqual(rows[0]['BASELINE_TYPE'],'PRIOR_SEASON')
        self.assertEqual(rows[0]['CURRENT_GAMES'],0)
        self.assertNotEqual(rows[0]['ANALYSIS_SEASON'],book.tabs['NBA_Status'].get_all_records()[0]['SEASON'])
    def test_off_day_publishes_empty_snapshot(self):
        book,_=self.run_engine(games=False)
        status=book.tabs['NBA_Status'].get_all_records()[0]
        self.assertIsNotNone(datetime.fromisoformat(status['UPDATED_AT_UTC']).tzinfo)
        self.assertEqual(status['STATUS'],'NO_GAMES')
        self.assertEqual(book.tabs['DK_Player_Props'].get_all_records(),[])
    def test_off_day_skips_unavailable_player_log_api(self):
        book,_=self.run_engine(games=False,logs_fail=True)
        self.assertEqual(book.tabs['NBA_Status'].get_all_records()[0]['STATUS'],'NO_GAMES')
    def test_gemini_credit_failure_stops_after_one_pass_and_publishes_reason(self):
        book,_=self.run_engine(ai=True,ai_error=RuntimeError('402 RESOURCE_EXHAUSTED: Your prepayment credits are depleted'))
        self.assertNotIn('Daily_Picks',book.tabs)
        status=book.tabs['NBA_Status'].get_all_records()[0]
        self.assertEqual(status['STATUS'],'DEGRADED')
        self.assertIn('Gemini prepaid credits depleted',status['WARNINGS'])

    def test_ai_pick_matches_market_and_uses_verified_team(self):
        book,_=self.run_engine(ai=True)
        picks=book.tabs['Daily_Picks'].get_all_records()
        self.assertEqual(len(picks),1)
        self.assertEqual(picks[0]['line'],10.5)
        self.assertEqual(picks[0]['team'],'LAL')
        self.assertEqual(picks[0]['opponent'],'NYK')
        self.assertEqual(picks[0]['game'],'NYK @ LAL')
        self.assertEqual(picks[0]['matchup'],'NYK @ LAL')
        self.assertEqual(picks[0]['SELECTION_POLICY'], 'qualified-ev-workload-gated-v6')
        captures = book.tabs['Quality_Captures'].get_all_records()
        self.assertEqual([row['GROUP'] for row in captures], ['ACCEPTED', 'PRIOR_RULES'])
        self.assertEqual([row['WORKLOAD_POLICY'] for row in captures], ['nba-rotation-v6', 'nba-rotation-v4'])
        self.assertEqual(captures[0]['PUBLICATION_ID'], picks[0]['PUBLICATION_ID'])
        self.assertEqual(picks[0]['BOOK'],'draftkings')
        self.assertEqual(picks[0]['MODEL_POLICY'],'nba-symmetric-market-prior-v1')
        self.assertGreaterEqual(picks[0]['MODEL_EV_PCT'],5)
        self.assertEqual(picks[0]['confidence'],'LEAN')

    def test_new_team_debut_held_under_both_rules(self):
        book,_ = self.run_engine(ai=True, traded=True)
        self.assertNotIn('Daily_Picks',book.tabs)
        market = book.tabs['Prop_EV'].get_all_records()[0]
        self.assertEqual(market['TRADE_STATUS'],'RESEARCH_ONLY')
        self.assertEqual(market['BEST_BET'],'')
        self.assertEqual(market['NEW_TEAM_GAMES'],0)
        rows = book.tabs['Quality_Captures'].get_all_records()
        self.assertEqual([(r['GROUP'],r['REASON']) for r in rows],
                         [('REJECTED','TRADE_HOLD')])

    def test_v7_capture_and_storage_failure_cannot_change_publication(self):
        import nba_workload_v7 as study
        book,_ = self.run_engine(ai=True)
        rows = book.tabs[study.CAPTURES].get_all_records()
        self.assertEqual([(r['SCOPE'],r['DECISION']) for r in rows], [('BOARD','BOTH'),('SCREEN','BOTH')])
        self.assertEqual(rows[0]['PUBLICATION_ID'],book.tabs['Daily_Picks'].get_all_records()[0]['PUBLICATION_ID'])
        with patch.object(study,'save',side_effect=RuntimeError('unavailable')):
            failed,_ = self.run_engine(ai=True)
        def board(book):
            return [[r[k] for k in ('player','prop_type','lean','line','rank','ODDS','MODEL_EV_PCT','SELECTION_POLICY')]
                    for r in book.tabs['Daily_Picks'].get_all_records()]
        self.assertEqual(board(book),board(failed))
        self.assertNotIn(study.CAPTURES,failed.tabs)
        self.assertEqual(len(failed.tabs['Quality_Captures'].get_all_records()),2)
        import nba_workload_v8 as v8
        self.assertIn(v8.CAPTURES, failed.tabs)
        rows = book.tabs[v8.CAPTURES].get_all_records()
        self.assertEqual([(r['SCOPE'], r['V6_PICK'], r['V7_PICK']) for r in rows],
                         [('BOARD', 'YES', 'YES'), ('SCREEN', 'YES', 'YES')])
        self.assertEqual(rows[0]['PUBLICATION_ID'], book.tabs['Daily_Picks'].get_all_records()[0]['PUBLICATION_ID'])
        with patch.object(v8, 'save', side_effect=RuntimeError('unavailable')):
            failed,_ = self.run_engine(ai=True)
        self.assertEqual(board(book),board(failed))
        self.assertIn(study.CAPTURES, failed.tabs)
        self.assertNotIn(v8.CAPTURES, failed.tabs)
        self.assertEqual(len(failed.tabs['Quality_Captures'].get_all_records()),2)

    def test_lineup_replay_storage_failures_are_isolated_from_live_and_v8(self):
        import nba_lineup_recovery as recovery
        book,_ = self.run_engine(ai=True)
        self.assertEqual(book.tabs[recovery.SUMMARY].get_all_records()[0]['MODE'],'OBSERVATION_ONLY')
        with patch.object(recovery,'save',side_effect=RuntimeError('unavailable')):
            failed,_ = self.run_engine(ai=True)
        for tab in ['Daily_Picks','Workload_V8_Current','Workload_V8_Captures']:
            def picks(b):
                return [[r.get(k) for k in ('player','lean','line','ODDS','rank','DECISION','V8_CHECK')]
                        for r in b.tabs[tab].get_all_records()]
            self.assertEqual(picks(book),picks(failed))
        self.assertNotIn(recovery.SUMMARY, failed.tabs)

        with patch('nba_held_sides.capture',side_effect=RuntimeError('unavailable')) as capture:
            failed,_ = self.run_engine(ai=True)
        capture.assert_called_once()
        for tab in ['Daily_Picks','Workload_V8_Current','Workload_V8_Captures']:
            self.assertEqual(picks(book),picks(failed))

    def test_established_player_is_only_published_by_v6(self):
        book,_ = self.run_engine(ai=True, traded=True, established=True)
        row = book.tabs['Prop_EV'].get_all_records()[0]
        self.assertEqual((row['TRADE_STATUS'], row['UNDER_RECOMMENDATION_STATUS']),
                         ('ESTABLISHED', 'RESEARCH_ONLY'))
        captures = book.tabs['Quality_Captures'].get_all_records()
        self.assertEqual([(r['GROUP'], r['REASON']) for r in captures], [('ACCEPTED','V6_ONLY')])
        self.assertIn('ESTABLISHED', captures[0]['WORKLOAD_CONTEXT'])

    def test_v5_and_v6_score_their_own_history_windows(self):
        from nba_role_audit import workload_context
        def different_windows(*args, **kwargs):
            result = workload_context(*args, **kwargs)
            if not kwargs['replay_v5']:
                dates = sorted(str(r['GAME_DATE'])[:10] for r in args[0])
                result.update(WORKLOAD_STATUS='STABLE', WORKLOAD_BASELINE_SINCE=dates[-8])
            return result
        with patch('nba_role_audit.workload_context', side_effect=different_windows):
            book,_ = self.run_engine(ai=True, established=True)
        rows = book.tabs['Quality_Captures'].get_all_records()
        self.assertEqual([r['REASON'] for r in rows], ['BOTH','BOTH'])
        self.assertLess(rows[0]['MODEL_EV_PCT'], rows[1]['MODEL_EV_PCT'])
        self.assertEqual(book.tabs['Daily_Picks'].get_all_records()[0]['MODEL_GAMES'], 8)

    def test_lower_needs_stable_role_to_reach_verified_board(self):
        def roles(day, now, starts, dates, *, snapshot):
            row = dict(PLAYER_NAME='Example Player', PLAYER_ID=1, TEAM='LAL', ROLE='BENCH',
                       ROLE_VERIFIED=True, CONTEXT_VERIFIED=True, SOURCE='fixture', CONFIDENCE='CONFIRMED',
                       OBSERVED_AT=now.isoformat(), ABSENCES='[]', UNCERTAIN=False)
            current = dict(row, ROLE_DATE=day, EVIDENCE_KIND='PREGAME_OBSERVATION',
                           VALID_UNTIL=(now+timedelta(hours=2)).isoformat(), GAME_START=starts['LAL'])
            return [current]+[dict(row, ROLE_DATE=d, EVIDENCE_KIND='FINAL_LINEUP') for d in dates], []
        with patch('nba_roles.fetch_roles', side_effect=roles):
            book,_=self.run_engine(ai=True, lower=True)
        picks=book.tabs['Daily_Picks'].get_all_records()
        self.assertEqual([(r['lean'],r['WORKLOAD_STATUS']) for r in picks], [('UNDER','STABLE')])
        self.assertEqual([r['DECISION'] for r in book.tabs['Workload_V8_Captures'].get_all_records()],
                         ['V6+V7+V8', 'V6+V7+V8'])
        self.assertEqual(book.tabs['Quality_Captures'].get_all_records()[0]['GROUP'], 'ACCEPTED')
        held,_=self.run_engine(ai=True, lower=True)
        self.assertNotIn('Daily_Picks',held.tabs)
        rows=held.tabs['Quality_Captures'].get_all_records()
        self.assertEqual([(r['GROUP'],r['REASON']) for r in rows], [('REJECTED','WORKLOAD')])

    def test_v7_only_lower_never_publishes(self):
        def roles(day, now, starts, dates, *, snapshot):
            common = dict(PLAYER_NAME='Example Player', PLAYER_ID=1, TEAM='LAL', ROLE='STARTER',
                          ROLE_VERIFIED=True, CONTEXT_VERIFIED=True, SOURCE='fixture', CONFIDENCE='CONFIRMED',
                          OBSERVED_AT=now.isoformat(), ABSENCES='[]', UNCERTAIN=False)
            current = dict(common, ROLE_DATE=day, EVIDENCE_KIND='PREGAME_OBSERVATION',
                           ABSENCES=today_outs,
                           VALID_UNTIL=(now+timedelta(hours=2)).isoformat(), GAME_START=starts['LAL'])
            recent = sorted(dates,reverse=True)[:4]
            return [current]+[dict(common,ROLE_DATE=d,EVIDENCE_KIND='FINAL_LINEUP',
                                   ABSENCES='[]' if d in recent else '["Other"]') for d in dates], []
        # Same workload in both contexts. Only the second has a new absence vs last game.
        for status, today_outs in [('UNKNOWN', '[]'), ('CHANGING', '["Other"]')]:
            with self.subTest(status=status), patch('nba_roles.fetch_roles',side_effect=roles):
                book,_ = self.run_engine(ai=True, lower=True)
                self.assertNotIn('Daily_Picks',book.tabs)
                self.assertEqual(book.tabs['Quality_Captures'].get_all_records()[0]['GROUP'],'REJECTED')
                rows = book.tabs['Workload_V7_Captures'].get_all_records()
                self.assertEqual({r['V6_WORKLOAD'] for r in rows}, {status})
                self.assertEqual([(r['SCOPE'],r['lean'],r['DECISION'],r['MATCH_N']) for r in rows],
                                 [('BOARD','UNDER','V7_ONLY',4),('SCREEN','UNDER','V7_ONLY',4)])
                self.assertEqual([r['DECISION'] for r in book.tabs['Workload_V8_Captures'].get_all_records()],
                                 ['V7+V8', 'V7+V8'])

    def test_failed_game_keeps_successful_props_and_marks_degraded(self):
        book,_=self.run_engine(ai=True,props_failure=True)
        self.assertTrue(book.tabs['DK_Player_Props'].get_all_records())
        self.assertTrue(book.tabs['Daily_Picks'].get_all_records())
        status=book.tabs['NBA_Status'].get_all_records()[0]
        self.assertEqual(status['STATUS'],'DEGRADED')
        self.assertIn('Incomplete props coverage',status['WARNINGS'])
        self.assertNotIn('private-fixture-key',status['WARNINGS'])

    def test_no_props_never_calls_gemini(self):
        book,_=self.run_engine(ai=True,empty_props=True,ai_error=AssertionError('Must not call Gemini'))
        self.assertNotIn('Daily_Picks',book.tabs)

    def test_ai_pick_with_thin_history_is_not_published(self):
        book,_=self.run_engine(ai=True,thin_history=True)
        self.assertNotIn('Daily_Picks',book.tabs)

    def test_repeated_pick_is_published_for_latest_run_without_rewriting_history(self):
        book,_=self.run_engine(ai=True)
        original=dict(book.tabs['Daily_Picks'].get_all_records()[0])
        book,_=self.run_engine(ai=True,existing_book=book)
        rows=book.tabs['Daily_Picks'].get_all_records()
        status=book.tabs['NBA_Status'].get_all_records()[0]
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['RUN_ID'],original['RUN_ID'])
        self.assertEqual(rows[0]['PUBLISHED_AT_UTC'],original['PUBLISHED_AT_UTC'])
        self.assertEqual(rows[0]['ODDS'],original['ODDS'])
        self.assertEqual(rows[1]['RUN_ID'],status['RUN_ID'])
        self.assertNotEqual(rows[1]['RUN_ID'],original['RUN_ID'])
        self.assertEqual(rows[1]['RUN_NUMBER'],2)

    def test_invalid_repeat_does_not_reappear_in_latest_publication(self):
        book,_=self.run_engine(ai=True)
        book,_=self.run_engine(ai=True,bad_line=True,existing_book=book)
        status=book.tabs['NBA_Status'].get_all_records()[0]
        self.assertEqual(status['STATUS'],'DEGRADED')
        self.assertFalse(any(row['RUN_ID']==status['RUN_ID']
                             for row in book.tabs['Daily_Picks'].get_all_records()))

    def test_silent_pick_append_failure_cannot_publish_ready(self):
        book,_=self.run_engine(ai=True)
        with patch.object(book.tabs['Daily_Picks'],'append_rows',return_value=None):
            with self.assertRaisesRegex(RuntimeError,'publication verification failed'):
                self.run_engine(ai=True,existing_book=book)
        self.assertEqual(book.tabs['NBA_Status'].get_all_records()[0]['STATUS'],'FAILED')
    def test_assist_pick_publishes_with_valid_market(self):
        book,_=self.run_engine(ai=True,prop_type='AST')
        picks=book.tabs['Daily_Picks'].get_all_records()
        self.assertEqual(len(picks),1)
        self.assertEqual(picks[0]['prop_type'],'AST')
        self.assertEqual(picks[0]['line'],2.5)
        self.assertTrue(picks[0]['MARKET_VALIDATED'])

    def test_assist_pick_still_requires_exact_market(self):
        book,_=self.run_engine(ai=True,prop_type='AST',bad_line=True)
        self.assertNotIn('Daily_Picks',book.tabs)

    def test_future_slate_publishes_picks_for_target_date_with_prior_context(self):
        book,today=self.run_engine(ai=True,current_logs=False,slate_offset=1)
        target=(datetime.fromisoformat(today)+timedelta(days=1)).date().isoformat()
        picks=book.tabs['Daily_Picks'].get_all_records()
        self.assertEqual(len(picks),1);self.assertEqual(picks[0]['DATE'],target)
        self.assertEqual(picks[0]['BASELINE_TYPE'],'PRIOR_SEASON')
        self.assertEqual(book.tabs['NBA_Status'].get_all_records()[0]['SLATE_DATE'],target)
    def test_public_history_refresh_avoids_nba_log_requests(self):
        book,today=self.run_engine(public_source=True,logs_fail=True,slate_offset=1)
        self.assertEqual(len(book.tabs['Player_Stats'].get_all_records()),2)
    def test_ai_invented_line_never_published(self):
        book,_=self.run_engine(ai=True,bad_line=True)
        self.assertNotIn('Daily_Picks',book.tabs)
    def test_log_failure_stops_publication(self):
        with self.assertRaisesRegex(RuntimeError,'Fresh NBA logs unavailable'):
            self.run_engine(logs_fail=True)


if __name__=='__main__': unittest.main()
