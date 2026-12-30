import copy
from datetime import datetime
import json
import unittest

import nba_morning_lock as lock


DAY = '2026-12-22'
TIP = '2026-12-23T00:00:00Z'


def run(hour, names='ABCD', history=(), *, out='', returning='', prices=None,
        missing='', moved='', markets=None, day=DAY, tip=TIP, run_id=None):
    at = datetime.fromisoformat(day + f'T{hour:02d}:05:00-05:00')
    key = run_id or str(hour)
    picks, roster, quotes = [], [], []
    for name in 'ABCDE':
        roster.append(dict(PLAYER_NAME=name, CURRENT_TEAM='ABC', TONIGHT_OPP='DEF',
                           RETURNING=name == returning, AVAILABILITY='OUT' if name == out else 'AVAILABLE'))
        if name != missing:
            quotes.append(dict(PLAYER_NAME=name, METRIC='PTS', EVENT_ID=name, BOOK='book',
                               LINE=9 if name == moved else 10, OVER_ODDS=-130, QUOTE_TIME=at.isoformat()))
    for i, name in enumerate(names):
        picks.append(dict(DATE=day, RUN_ID=key, PUBLICATION_ID=f'{key}:{i}', rank=i+1, player=name,
                          team='ABC', opponent='DEF', prop_type=(markets or {}).get(i,'PTS'),
                          lean='OVER', line=10, BOOK='book', ODDS=(prices or {}).get(i,100),
                          EVENT_ID=name, QUOTE_TIME=at.isoformat(), PUBLISHED_AT_UTC=at.isoformat(),
                          COMMENCE_TIME=tip, MARKET_VALIDATED=True, RECOMMENDATION_STATUS='ELIGIBLE',
                          publication_cohort='VERIFIED_PREGAME_FEED'))
    capture = lock.capture(day,key,at,[tip],picks,roster,quotes,history)
    return capture, picks


def grade(rows):
    for p in rows:
        won = p['player'] in 'AD'
        p.update(HIT='YES' if won else 'NO', ACTUAL_STAT=12 if won else 7)
    return rows


def players(row,key):
    return [x['player'] for x in json.loads(row[key + '_LEGS'])]


class MorningLockTests(unittest.TestCase):
    def test_round_trip_through_receipts_and_capture_sheet(self):
        from unittest.mock import MagicMock
        import gspread
        import pandas as pd
        import publication_ledger as ledger

        book = MagicMock()
        sheets = {}
        def create(title, **kwargs):
            sheet = sheets[title] = MagicMock()
            rows = []
            sheet.row_values.side_effect = lambda i: rows[i-1] if rows else []
            sheet.col_values.side_effect = lambda i: [r[i-1] for r in rows]
            sheet.batch_get.side_effect = lambda ranges: (rows[:1], [[r[0]] for r in rows])
            sheet.update.side_effect = lambda values, **kw: rows.extend(values)
            sheet.append_rows.side_effect = lambda values, **kw: rows.extend(values)
            sheet.get_all_records.side_effect = lambda: [dict(zip(rows[0],r)) for r in rows[1:]]
            return sheet

        def get(title):
            if title not in sheets:
                raise gspread.exceptions.WorksheetNotFound(title)
            return sheets[title]

        book.worksheet.side_effect = get
        book.add_worksheet.side_effect = create
        records = []
        create('Daily_Picks').get_all_records.side_effect = lambda: records
        people = [dict(PLAYER_NAME=n,CURRENT_TEAM='ABC',TONIGHT_OPP='DEF',AVAILABILITY='AVAILABLE')
                  for n in 'ABCD']
        for hour in [10,15]:
            _, rows = run(hour)
            rows = ledger.identify(rows,str(hour),'NBA')
            records.extend(rows)
            at = datetime.fromisoformat(rows[0]['PUBLISHED_AT_UTC'])
            ledger.publish_receipts(book,rows,'NBA',at)
            args = book,DAY,str(hour),at,[TIP],rows,people,[]
            self.assertEqual(lock.save(*args),1)
            self.assertEqual(lock.save(*args),0)
        data = ledger.annotate(pd.DataFrame(grade(records)),book,'NBA').to_dict('records')
        history = lock.read(book)
        self.assertEqual(len(history),2)
        raw, slips = lock.report(history,data)
        self.assertEqual(raw['LOCK_MINUS_REFRESH'],0)
        self.assertEqual(slips['REFRESH_STATUS'],'SETTLED')

    def test_workload_hold_does_not_reenter_through_another_prop(self):
        first,a = run(10)
        last,b = run(14,'ABCD',[first],markets={0:'AST'})
        checks = json.loads(last['CHECKS'])
        checks['10:0']['reason'] = 'WORKLOAD_CHANGE'
        last['CHECKS'] = json.dumps(checks)
        for row in lock.report([first,last],grade(a+b)):
            self.assertEqual(players(row,'GUARD'),['B','C'])

    def test_daylight_saving_and_slate_cutoff(self):
        _,rows = run(10,day='2026-12-22')
        for r in rows:
            r.update(DATE='2026-10-22',QUOTE_TIME='2026-10-22T14:00:00Z',
                     PUBLISHED_AT_UTC='2026-10-22T14:00:00Z',COMMENCE_TIME='2026-10-23T00:00:00Z')
        people = [dict(PLAYER_NAME=n,CURRENT_TEAM='ABC',TONIGHT_OPP='DEF',AVAILABILITY='AVAILABLE')
                  for n in 'ABCD']
        at = datetime.fromisoformat('2026-10-22T14:04:00+00:00')
        args = '2026-10-22','10',at
        data = rows,people,[],[]
        self.assertEqual(lock.capture(*args,['2026-10-22T20:00:00Z'],*data)['WINDOW'],'MORNING')
        self.assertIsNone(lock.capture(*args,['2026-10-22T14:04:00Z'],*data))

    def test_price_and_rank_freeze_replay_and_pending(self):
        first, a = run(10, prices={0:120})
        saved = copy.deepcopy(first)
        mid, b = run(14, 'DCAB', [first])
        last, c = run(18, 'ADCB', [first,mid], prices={0:-125})
        history = [last,first,mid]
        self.assertEqual(first,saved)
        self.assertIsNone(run(10,history=history)[0])
        self.assertIsNone(run(19,history=history)[0])
        self.assertIsNone(run(9)[0])
        raw = lock.report(history,a+b+c)[2]
        self.assertEqual((raw['LOCK_STATUS'],raw['LOCK_MINUS_REFRESH']),('PENDING',''))
        data = grade(a+b+c)
        rows = lock.report(history,data)
        self.assertEqual(rows,lock.report(history[::-1],data[::-1]))
        self.assertEqual([r['STAGE'] for r in rows],['INTERIM']*2+['LAST']*2)
        r = rows[2]
        self.assertEqual(players(r,'LOCK'),['A','B'])
        self.assertEqual(players(r,'REFRESH'),['A','D'])
        self.assertEqual(players(r,'GUARD'),['A','B'])
        self.assertAlmostEqual(r['LOCK_SINGLES'],.1)
        self.assertAlmostEqual(r['REFRESH_SINGLES'],.9)
        self.assertAlmostEqual(r['LOCK_MINUS_REFRESH'],-.8)
        self.assertAlmostEqual(r['REFRESH_PARLAY'],2.6)
        self.assertEqual(r['GUARD_SINGLES'],r['LOCK_SINGLES'])
        self.assertEqual(r['MODE'],'OBSERVATION_ONLY')

    def test_distinct_eligible_slips_and_returning(self):
        first,a = run(10,'AABCD',markets={1:'AST',2:'STL'},returning='C')
        last,b = run(15,'BCD',[first])
        raw,slips = lock.report([first,last],grade(a+b))
        self.assertEqual(players(raw,'LOCK'),['A','A'])
        self.assertEqual(players(slips,'LOCK'),['A','D'])
        self.assertEqual(raw['LOCK_PRICING'],'SAME_GAME')
        for prop,line,side in [('FG3M',1.5,'UNDER'),('PTS',4.5,'OVER'),('PRA',9,'OVER'),('STOCKS',1,'UNDER')]:
            self.assertEqual(lock.slip_reason(dict(prop_type=prop,line=line,lean=side),{}),'LINE')

    def test_guarded_replacement_and_missing_evidence(self):
        first,a = run(10)
        for args,reason in [({'out':'A'},'OUT'),({'moved':'A'},'LINE_MOVED'),({'missing':'A'},'UNVERIFIED_MARKET')]:
            last,b = run(14,'BCD',[first],**args)
            row = lock.report([first,last],grade(a+b))[0]
            self.assertIn(reason,row['GUARD_REASON'])
            if 'missing' in args:
                self.assertEqual(row['GUARD_SINGLES'],'')
            else:
                self.assertEqual(players(row,'GUARD'),['B','C'])
            self.assertEqual(players(row,'LOCK'),['A','B'])

    def test_no_promotion_or_fallback(self):
        first,a = run(10,'A')
        last,b = run(15,'BCD',[first])
        self.assertEqual(lock.report([first,last],grade(a+b))[0]['LOCK_STATUS'],'SHORT')
        self.assertEqual(lock.report([last],b)[0]['STAGE'],'NO_MORNING')
        self.assertEqual(lock.report([first],a)[0]['STAGE'],'NO_REFRESH')
        self.assertEqual(lock.report([first],a+b)[0]['STAGE'],'CAPTURE_GAP')
        first,a = run(10)
        short,c = run(17,'',[first,last])
        r = lock.report([first,last,short],grade(a+b+c))[-1]
        self.assertEqual((r['STAGE'],r['REFRESH_STATUS'],r['LOCK_MINUS_REFRESH']),('LAST','SHORT',''))

    def test_void_integrity_and_ambiguous_publications(self):
        first,a = run(10)
        last,b = run(14,'CD',[first])
        rows = grade(a+b)
        a[1].update(HIT='DNP',ACTUAL_STAT='')
        a[0].update(HIT='PUSH',ACTUAL_STAT=10)
        row = lock.report([first,last],rows)[0]
        self.assertEqual((row['LOCK_PARLAY'],row['LOCK_SINGLES']),(0,0))
        for bad in [rows+[a[0]],rows[1:]] + [[dict(rows[0],**delta)]+rows[1:] for delta in
                [dict(ODDS=-110),dict(rank=2),dict(HIT='NO'),dict(publication_cohort='UNVERIFIED_CAPTURE')]]:
            r = lock.report([first,last],bad)[0]
            self.assertEqual((r['LOCK_STATUS'],r['LOCK_MINUS_REFRESH']),('INVALID',''))
