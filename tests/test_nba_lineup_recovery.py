"""Observation-only lineup recovery, using only information available before tip."""
import copy
import unittest
from datetime import timedelta
from unittest.mock import Mock, patch

import nba_lineup_recovery as recovery
import nba_roles
import nba_workload_v8 as v8
from test_nba_readiness import Workbook
from test_nba_workload_v7 import WorkloadFixture


class RecoveryTests(WorkloadFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.starts = {'BOS':self.roster[0]['COMMENCE_TIME']}
        self.observed = self.now - timedelta(minutes=3)
        self.names = list('ABCDEF')
        self.raw = [dict(playerName=n, personId=i+1, position=pos, lineupStatus='Expected',
                         rosterStatus='Active')
                    for i,(n,pos) in enumerate(zip(self.names, ['PG','SG','SF','PF','C','']))]
        self.game = dict(gameId='000123', gameStatus=1, homeTeam=dict(teamAbbreviation='BOS',players=self.raw))
        self.payload = dict(games=[self.game])
        earlier = copy.deepcopy(self.payload)
        earlier['games'][0]['homeTeam']['players'].pop()
        self.history = nba_roles.parse_lineups(earlier, self.day, self.now-timedelta(minutes=50), self.starts)
        self.history = [dict(r,GAME_ID=123) for r in self.history]
        self.roster = [dict(PLAYER_NAME=name, CURRENT_TEAM='BOS', STATUS='AVAILABLE',
                            TONIGHT_OPP='NYK', COMMENCE_TIME=self.starts['BOS']) for name in self.names]
        self.rotation = []
        for i,n in enumerate(self.names):
            for r in self.logs:
                self.rotation.append(dict(r, PLAYER_ID=i+1, PLAYER_NAME=n))
                self.history.append(dict(PLAYER_NAME=n, TEAM='BOS', PLAYER_ID=i+1, ROLE_DATE=r['GAME_DATE'],
                                         EVIDENCE_KIND='FINAL_LINEUP', OBSERVED_AT=self.observed.isoformat(),
                                         ROLE='BENCH' if n=='F' else 'STARTER', CONFIDENCE='CONFIRMED',
                                         CONTEXT_VERIFIED=True, ROLE_VERIFIED=True, SOURCE='test', ABSENCES='[]'))

    def recover(self, raw=None, direct=()):
        before = copy.deepcopy([self.roster,self.history,self.rotation,raw])
        result = recovery.recover(self.day,self.observed,self.now,self.starts,raw,self.roster,direct,
                                  self.history,self.rotation,self.report)
        self.assertEqual(before,[self.roster,self.history,self.rotation,raw])
        return result

    def test_quarantine_bad_reserve_only_after_strict_parse(self):
        self.raw[-1]['personId']=None
        get=Mock()
        get.return_value.json.return_value=self.payload
        snapshot={}
        rows,errors=nba_roles.fetch_roles(self.day,self.observed,self.starts,get=get,snapshot=snapshot)
        self.assertEqual(rows,[])
        self.assertIn('missing or duplicate identity',errors[0])
        get.assert_called_once()
        roster, sources, issues=self.recover(snapshot['payload'])
        self.assertEqual(len(sources),5)
        self.assertEqual(sources['BOS','a'],'CLEAN_CURRENT')
        self.assertIn("row 6: 'F'",issues['BOS'])
        self.assertIn('invalid ID',issues['BOS'])
        self.assertNotIn('STARTER_STATUS',roster[5])
        self.assertEqual(roster[0]['LINEUP_CONFIDENCE'],'PROJECTED')

    def test_duplicate_reserve_but_never_a_starter_or_inactive(self):
        self.raw.append(dict(self.raw[-1]))
        self.assertEqual(len(self.recover(self.payload)[1]),5)
        self.raw[-1]['personId']=1
        self.assertFalse(self.recover(self.payload)[1])
        self.raw[-1].update(personId=None, rosterStatus='Inactive')
        self.assertFalse(self.recover(self.payload)[1])
        self.raw.pop()
        self.raw[0]['personId']=None
        self.assertFalse(self.recover(self.payload)[1])

    def test_earlier_five_and_verified_bench_do_not_refresh_timestamp(self):
        roster,sources,_=self.recover()
        self.assertEqual(sources['BOS','f'],'EARLIER_BENCH')
        self.assertEqual(sources['BOS','a'],'EARLIER_FIVE')
        self.assertEqual(roster[-1]['LINEUP_CONFIDENCE'],'PROJECTED_BENCH')
        self.assertEqual(roster[-1]['LINEUP_CHECKED_AT'],self.history[0]['OBSERVED_AT'])
        self.assertEqual(roster[0]['LINEUP_VALID_UNTIL'],(self.now+timedelta(minutes=40)).isoformat())
        self.history[-13]['ROLE']='STARTER'
        self.assertNotIn(('BOS','f'),self.recover()[1])

    def test_no_mixed_future_stale_started_or_conflicting_projections(self):
        for change in [
                lambda: self.history[0].update(OBSERVED_AT=self.now.isoformat()),
                lambda: self.history[0].update(GAME_ID='other'),
                lambda: self.history[1].update(ROLE='BENCH'),
                lambda: self.history[0].update(PLAYER_ID=777),
                lambda: self.history[1].update(UNCERTAIN=True),
                lambda: self.history[1].update(VALID_UNTIL=self.now.isoformat()),
                lambda: self.history[1].update(OBSERVED_AT=(self.now+timedelta(minutes=5)).isoformat()),
                lambda: self.history.pop(1),
                lambda: self.starts.update(BOS=self.now.isoformat()),
                lambda: self.report.update(official=False),
                lambda: self.report.update(players=[dict(team='BOS',player='A',status='OUT')]),
                lambda: self.roster[2].update(STATUS='QUESTIONABLE'),
                lambda: self.roster[3].update(MINUTES_RESTRICTED=True),
                lambda: self.roster.append(self.roster[0])]:
            self.setUp()
            change()
            self.assertFalse(self.recover()[1])
        self.setUp()
        for r in self.history[:5]:
            r['OBSERVED_AT']=(self.now-timedelta(minutes=91)).isoformat()
        self.assertFalse(self.recover()[1])

    def test_newer_information_wins(self):
        direct = nba_roles.parse_lineups(self.payload,self.day,self.observed,self.starts)
        self.assertFalse(self.recover(self.payload,direct)[1])
        self.raw[:]=self.raw[:3]
        self.assertEqual(len(self.recover(self.payload)[1]),6)
        self.raw[0].update(playerName='G',personId=7)
        self.assertFalse(self.recover(self.payload)[1])
        self.raw.clear()
        self.game['gameId']='different'
        self.assertFalse(self.recover(self.payload)[1])
        self.game.update(gameStatus=2,gameId='000123')
        self.assertFalse(self.recover(self.payload)[1])

    def test_reject_sudden_bench_to_starter_projected_change(self):
        for r in self.history[5:8]:
            r['ROLE']='BENCH'
        replay,sources,_=self.recover()
        self.assertNotIn(('BOS','a'),sources)
        self.assertNotIn(('BOS','f'),sources)
        self.assertTrue(replay[1]['TEAMMATE_UNCERTAIN'])
        self.assertEqual(len(sources),4)

    def test_denominator_is_live_eligible_screen_overs_not_board_or_lowers(self):
        self.p.update(lean='OVER',ODDS=-145)
        self.model['a','PTS',20.]['OVER']['ev']=8
        self.model['a','PTS',20.]['UNDER']['ev']=-8
        self.w['WORKLOAD_VALID_UNTIL']=''
        baseline=self.capture()
        common=({'a':self.w},{'A':self.logs})
        current=v8.capture(baseline,self.roster,*common,{'BOS':self.profile},self.report,
                           self.rotation,self.history,str.lower)
        before=copy.deepcopy([baseline,current,self.w])
        def run():
            return recovery.study(self.day,'run',self.observed,self.starts,None,self.roster,[],
                                  self.history,self.rotation,self.report,baseline,current,*common,str.lower)
        details,totals=run()
        self.assertEqual(before,[baseline,current,self.w])
        self.assertEqual(len(details),2)
        self.assertEqual([totals[k] for k in ['MISSING','RECOVERED','PASSED_V8']],[1,1,1])
        book=Workbook.__new__(Workbook)
        book.tabs={}
        recovery.save(book,details,totals)
        self.assertEqual(sum(recovery.save(book,details,totals).values()),0)
        self.assertEqual(set(book.tabs),{recovery.DETAIL,recovery.SUMMARY})
        self.roster[1]['RETURNING']=True
        details,totals=run()
        self.assertEqual([totals[k] for k in ['MISSING','RECOVERED','PASSED_V8']],[1,1,0])
        self.assertIn('TEAMMATE_UNCERTAIN',details[0]['REPLAY_CHECK'])
        with patch.dict(current[0], ODDS=201):
            with self.assertRaises(ValueError):
                run()
