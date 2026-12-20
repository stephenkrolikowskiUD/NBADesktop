import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

import nba_quality_study as quality
from nba_rotation import POLICY


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 15, tzinfo=timezone.utc)
        self.day = '2026-12-17'
        self.tomorrow = '2026-12-18'
        self.pick = dict(player='Player', prop_type='PTS', lean='UNDER', line=20.5, ODDS=125,
                         BOOK='test', QUOTE_TIME='2026-12-17T14:55:00Z', COMMENCE_TIME='2026-12-18T01:00:00Z',
                         EVENT_ID='event', WORKLOAD_STATUS='STABLE', WORKLOAD_POLICY=POLICY,
                         RECOMMENDATION_STATUS='ELIGIBLE', MODEL_EV_PCT=9)
        self.hold = dict(self.pick, prop_type='REB', line=5, ODDS=-110, WORKLOAD_STATUS='UNKNOWN',
                         RECOMMENDATION_STATUS='RESEARCH_ONLY')
        self.cap = dict(self.pick, prop_type='AST', line=3, lean='OVER', ODDS=-120)
        self.published = dict(self.pick, rank=1, RUN_ID='run', PUBLICATION_ID='receipt', DATE=self.day,
                              team='BOS', opponent='NYK', HIT='YES', ACTUAL_STAT=19,
                              publication_cohort='VERIFIED_PREGAME_FEED')
        self.roster = [dict(PLAYER_NAME='Player', CURRENT_TEAM='BOS', TONIGHT_OPP='NYK', STATUS='AVAILABLE',
                            COMMENCE_TIME=self.pick['COMMENCE_TIME'])]
        self.box = dict(GAME_DATE=self.day, TEAM_ABBREVIATION='BOS', GAME_OPP='NYK',
                        PLAYER_NAME='Player', MIN=30, PTS=19, AST=3, REB=6)

    def captures(self):
        return quality.snapshots([self.pick,self.hold,self.cap], [self.pick], [self.published],
                                 [self.cap], {'player': {'WORKLOAD_STATUS':'CHANGING'}},
                                 self.roster, self.day, 'run', self.now, str.lower)

    def test_correct_side_prices_push_and_arms(self):
        rows = self.captures()
        results, summary = quality.report(rows, [self.box], [self.published], self.tomorrow)
        self.assertEqual([r['REASON'] for r in results], ['V6_ONLY','WORKLOAD','DIVERSITY_CAP','V5_ONLY'])
        self.assertEqual([r['NET_UNITS'] for r in results], [1.25,-1,0,0])
        self.assertEqual([r['ROI_PCT'] for r in summary if r['DIMENSION']=='ALL'], [125,-50,0])
        self.assertEqual(next(r['WINS'] for r in summary if r['SEGMENT']=='REOPENED'), 1)
        self.box['REB'] = 4
        self.assertAlmostEqual(quality.report(rows, [self.box], [], self.tomorrow)[0][1]['NET_UNITS'], 100/110)

    def test_pending_missing_unverified_and_ambiguous_do_not_lose(self):
        rows = self.captures()
        for day,logs in [(self.day,[self.box]),(self.tomorrow,[]),(self.tomorrow,[self.box,self.box]),
                         (self.tomorrow,[dict(self.box,GAME_OPP='MIL')])]:
            results, summary = quality.report(rows, logs, [], day)
            self.assertTrue(all(r['HIT']=='PENDING' and r['NET_UNITS']=='' for r in results))
            self.assertTrue(all(r['ROI_PCT']=='' for r in summary))
        dnp = dict(self.box, FINAL=True, DNP=True)
        results,_ = quality.report(rows, [], [dict(self.published,HIT='DNP')], self.tomorrow, [dnp])
        self.assertTrue(all(r['HIT']=='DNP' for r in results))
        refreshed,_ = quality.report(rows, [], [], self.tomorrow, previous=results)
        self.assertEqual([r['HIT'] for r in refreshed], ['PENDING','DNP','DNP','DNP'])
        changed = [dict(r,ODDS=140) for r in rows]
        self.assertTrue(all(r['HIT']=='PENDING' for r in quality.report(
            changed, [], [], self.tomorrow, previous=results)[0]))

    def test_v5_replay_preserves_bench_projection(self):
        self.roster[0]['LINEUP_CONFIDENCE'] = 'PROJECTED_BENCH'
        rows = self.captures()
        self.assertEqual(rows[0]['LINEUP_CONFIDENCE'], 'PROJECTED_BENCH')
        self.assertEqual(rows[-1]['LINEUP_CONFIDENCE'], 'PROJECTED_BENCH')

    def test_mixed_versions_same_slate_keep_separate_keys_and_side_reports(self):
        rows = self.captures()
        old = [dict(row, SELECTION_POLICY='qualified-ev-workload-gated-v3',
                    WORKLOAD_POLICY='nba-rotation-v3') for row in rows]
        for row in old:
            row['KEY'] = quality.sample_key(row)
        old[0]['REASON'] = 'PUBLISHED'
        old[-1]['REASON'] = 'V2_REPLAY'
        self.assertTrue(old[0]['KEY'].startswith('ACCEPTED|'))
        v4 = [dict(row, SELECTION_POLICY='qualified-ev-workload-gated-v4') for row in rows]
        for row in v4:
            row['KEY'] = quality.sample_key(row)
        self.assertTrue(v4[0]['KEY'].startswith('V4|'))
        v5 = [dict(row, SELECTION_POLICY=quality.PRIOR_SELECTION_POLICY) for row in rows]
        for row in v5:
            row['KEY'] = quality.sample_key(row)
        v5[0]['REASON'],v5[-1]['REASON'] = 'V5_ONLY','V4_ONLY'
        self.assertTrue(v5[0]['KEY'].startswith('V5|'))
        self.assertTrue(rows[0]['KEY'].startswith('V6|'))
        results, summary = quality.report(old+v4+v5+rows, [self.box], [self.published], self.tomorrow)
        self.assertEqual(len({r['KEY'] for r in results}),16)
        current = {(r['GROUP'], r['DIMENSION'], r['SEGMENT']): r for r in summary
                   if r['COMPARISON'] == 'V6 vs V5'}
        self.assertEqual(current['ACCEPTED','UNDER','V6_ONLY']['ROI_PCT'],125)
        self.assertEqual(current['PRIOR_RULES','OVER','V5_ONLY']['PUSHES'],1)
        self.assertEqual(current['ACCEPTED','BOARD_RANK','1-3']['WINS'],1)
        self.assertEqual(current['REJECTED','UNDER','WORKLOAD']['LOSSES'],1)
        self.assertEqual(current['ACCEPTED','lean','OVER']['PICKS'],0)
        self.assertEqual(current['ACCEPTED','ALL','ALL']['PICKS'],1)
        self.assertEqual({r['COMPARISON'] for r in summary}, {'V6 vs V5','V5 vs V4','V4 vs V3','V3 vs V2'})

    def test_both_policies_same_quote_and_unpublished_not_a_rule_difference(self):
        def capture(published):
            return quality.snapshots([self.pick], [self.pick], published, [self.pick],
                                     {'player':{'WORKLOAD_STATUS':'STABLE'}}, self.roster,
                                     self.day,'run',self.now,str.lower)
        self.assertEqual([r['REASON'] for r in capture([self.published])],['BOTH','BOTH'])
        self.assertEqual(capture([]),[])

    def test_over_reduction_tracks_workload_rejection_and_old_board_at_same_price(self):
        held = dict(self.cap, WORKLOAD_STATUS='CHANGING', RECOMMENDATION_STATUS='RESEARCH_ONLY')
        rows = quality.snapshots([held], [], [], [self.cap], {}, self.roster,
                                 self.day,'run',self.now,str.lower)
        self.assertEqual([(r['GROUP'],r['REASON']) for r in rows],
                         [('REJECTED','WORKLOAD'),('PRIOR_RULES','V5_ONLY')])
        results,summary = quality.report(rows,[dict(self.box,AST=5)],[],self.tomorrow)
        for row in results:
            self.assertAlmostEqual(row['NET_UNITS'],100/120)
        self.assertEqual(next(r['WINS'] for r in summary
                              if r['DIMENSION']=='OVER' and r['SEGMENT']=='V5_ONLY'),1)

    def test_refresh_does_not_overwrite_original_and_bad_evidence_rejected(self):
        rows = self.captures()
        values = [list(quality.FIELDS)]
        sheet = Mock()
        sheet.row_values.return_value = values[0]
        sheet.col_values.side_effect = lambda i: [r[i-1] for r in values]
        sheet.append_rows.side_effect = lambda new,**kwargs: values.extend(new)
        book = Mock()
        book.worksheet.return_value = sheet
        self.assertEqual(quality.append(book,rows),4)
        self.assertEqual(quality.append(book,[dict(x,ODDS=165,RUN_ID='refresh') for x in rows]),0)
        self.assertEqual(values[1][quality.FIELDS.index('ODDS')],125)
        with self.assertRaises(ValueError):
            quality.report(rows,[],[dict(self.published, ODDS=165)],self.tomorrow)
        self.hold['QUOTE_TIME'] = '2026-12-17T09:00:00Z'
        self.assertNotIn('WORKLOAD', [r['REASON'] for r in self.captures()])
        self.roster[0]['STATUS'] = 'OUT'
        self.assertEqual(self.captures(), [])
