import copy
import unittest
from unittest.mock import Mock, patch

import nba_held_sides as sides
from test_nba_readiness import Workbook


class HeldSidesTests(unittest.TestCase):
    def setUp(self):
        self.day = '2026-12-23'
        self.next = '2026-12-24'
        self.row = dict(RUN_ID='first', DATE=self.day, SCOPE='SCREEN', POLICY=sides.v8.STUDY,
                        MODE='OBSERVATION_ONLY', player='Player A', team='BOS', opponent='DET',
                        prop_type='PTS', lean='UNDER', line=11, ODDS=-125, BOOK='testbook',
                        CAPTURED_AT=self.day+'T18:00:00Z', QUOTE_TIME=self.day+'T17:55:00Z',
                        COMMENCE_TIME=self.next+'T01:00:00Z', EVENT_ID='evt',
                        V6_PICK='NO', V7_PICK='NO', V8_PICK='NO', V8_CHECK=sides.recovery.MISSING)
        self.row['KEY'] = sides.v7._key(self.row)
        self.check = dict(self.row, KEY='first|'+self.row['KEY'], POLICY=sides.recovery.POLICY,
                          TEAM='BOS', LINE=11, SIDE='UNDER', RECOVERED=False, PASSED_V8=False,
                          REPLAY_CHECK=sides.recovery.MISSING)
        self.quote = dict(player='Player A', metric='PTS', line=11, under_odds=-125, over_odds=115,
                          book='testbook', event_id='evt', quote_time=self.row['QUOTE_TIME'],
                          commence_time=self.row['COMMENCE_TIME'])
        self.box = dict(PLAYER_NAME='Player A', GAME_DATE=self.day, TEAM_ABBREVIATION='BOS',
                        GAME_OPP='DET', MIN=27, PTS=14, FINAL=True)
        self.fetch = Mock()

    def capture(self, *quotes):
        return sides.capture([self.check], [self.row], quotes or [self.quote], sides.norm)

    def grade(self, box, captures=None, prior=()):
        return sides.forward(captures or self.capture(), prior, [], {self.day:[box]},
                             self.next, self.fetch, self.fail)

    def test_first_hold_only_no_mutation_or_repricing(self):
        book = Workbook.__new__(Workbook)
        book.tabs = {}
        before = copy.deepcopy((self.check,self.row,self.quote))
        captures = self.capture()
        self.assertEqual(before, (self.check,self.row,self.quote))
        append = sides.recovery.append_observations
        self.assertEqual(append(book,sides.CAPTURES,captures),1)
        refreshed = dict(captures[0], RUN_ID='later', OVER_ODDS=-115, line=10)
        self.assertEqual(append(book,sides.CAPTURES,[refreshed]),0)
        self.assertEqual(book.tabs[sides.CAPTURES].get_all_records(),captures)
        with self.assertRaises(ValueError):
            self.grade(self.box,[refreshed],self.grade(self.box))
        for change in [dict(SCOPE='BOARD'),dict(RECOVERED=True),dict(PASSED_V8=True)]:
            with patch.dict(self.check,change):
                self.assertEqual(self.capture(),[])
        with patch.dict(self.row,V6_PICK='YES'):
            self.assertEqual(self.capture(),[])

    def test_exact_prices_only_and_unpaired_excluded_from_both_returns(self):
        for change in [dict(book='elsewhere'),dict(player='B'),dict(line=10),dict(metric='PR'),
                       dict(event_id='evt2'),dict(quote_time=self.day+'T17:56:00Z'),
                       dict(over_odds=0),dict(under_odds=-124),dict(commence_time='')]:
            with self.subTest(change=change):
                rows = self.grade(self.box,self.capture(dict(self.quote,**change)))
                self.assertEqual(rows[0]['PAIR_STATUS'],'MISSING')
                for s in sides.summarize(rows):
                    self.assertEqual((s['UNPAIRED'],s['SETTLED'],s['ROI_PCT']),(1,0,''))
        self.assertEqual(self.capture(self.quote,self.quote)[0]['PAIR_STATUS'],'AMBIGUOUS')

    def test_opposite_odds_and_correction(self):
        logs = [dict(self.box,GAME_DATE=f'2026-12-{n}',SEASON='2026-27',MIN=24) for n in range(18,23)]
        results = sides.forward(self.capture(),[],logs,{self.day:[self.box]},self.next,self.fetch,self.fail)
        self.assertEqual(results[0]['MIN_CHANGE'],3)
        self.assertEqual([r['NET_UNITS'] for r in sides.summarize(results)[:2]],[1.15,-1])
        self.assertEqual(sides.forward(self.capture(),results,[],{},self.next,self.fetch,self.fail),results)
        changed = self.grade(dict(self.box,PTS=8),prior=results)
        self.assertEqual([r['NET_UNITS'] for r in sides.summarize(changed)[:2]],[-1,.8])
        self.fetch.assert_not_called()

    def test_void_push_pending_and_retry(self):
        for changes,hit,net in [({'PTS':11},'PUSH',0),({'DNP':True},'DNP',''),
                                ({'FINAL':False},'PENDING',''),({'GAME_OPP':'NYK'},'PENDING','')]:
            row, = self.grade(dict(self.box,**changes))
            for side in ('OVER','UNDER'):
                self.assertEqual((row[side+'_HIT'],row[side+'_NET_UNITS']),(hit,net))
        pending = sides.forward(self.capture(),[],[],{},self.day,self.fetch,self.fail)
        self.fetch.assert_not_called()
        self.fetch.return_value = [self.box]
        final = sides.forward(self.capture(),pending,[],{},self.next,self.fetch,self.fail)
        self.assertEqual(final[0]['OVER_HIT'],'YES')
        self.fetch.assert_called_once()

    def test_seed_requires_original_run_and_exact_pregame_quote(self):
        rows = []
        for i in range(15):
            row = dict(self.row, DATE=sides.original.DAY, RUN_ID=sides.original.RUN, player=f'Player {i}',
                       ACTUAL_STAT=14, ACTUAL_MIN=27, PRIOR_L5_MIN=25, MIN_CHANGE=2, SOURCE='FINAL_BOX', HIT='NO')
            row.update(QUOTE_TIME=row['DATE']+'T16:00:00Z', CAPTURED_AT=row['DATE']+'T16:05:00Z',
                       COMMENCE_TIME=self.day+'T01:00:00Z')
            row['KEY'] = sides.v7._key(row)
            rows.append(row)
        q = dict(DATE=row['DATE'], RUN_ID=row['RUN_ID'], PLAYER='Player 0', TEAM='BOS', OPPONENT='DET',
                 METRIC='PTS', ODDS=-110, EVENT_ID='evt', LINE=11, BOOK='testbook', MODE=row['MODE'],
                 POLICY=sides.minutes.POLICY, CAPTURED_AT=row['CAPTURED_AT'], COMMENCE_TIME=row['COMMENCE_TIME'],
                 QUOTE_TIME=row['QUOTE_TIME'].replace('Z','+00:00'))
        with patch.object(sides.original,'fingerprint',return_value=sides.original.FINGERPRINT):
            result = sides.historical(rows,[q,dict(q, RUN_ID='later'),dict(q, CAPTURED_AT=q['COMMENCE_TIME'])])
        self.assertAlmostEqual(result[0]['OVER_NET_UNITS'],100/110)
        self.assertEqual(result[1]['PAIR_STATUS'],'MISSING')
        self.assertEqual(sides.summarize(result)[0]['PAIRED'],1)
