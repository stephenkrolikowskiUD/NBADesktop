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
        self.assertEqual([r['REASON'] for r in results], ['PUBLISHED','WORKLOAD','DIVERSITY_CAP','V2_REPLAY'])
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
