from copy import deepcopy
from datetime import datetime, timezone
from unittest import TestCase

import nba_blowout as b


DAY = '2026-12-29'
NOW = datetime(2026, 12, 29, 15, 5, tzinfo=timezone.utc)
TIP = '2026-12-30T03:10:00Z'
QUOTE = '2026-12-29T15:01:00Z'
PICK = dict(DATE=DAY, player='Test Player', team='SAC', opponent='PHI', prop_type='RA',
            lean='OVER', line=15.5, rank=1, BOOK='draftkings', ODDS=-133, EVENT_ID='event',
            RUN_ID='morning', PUBLICATION_ID='pub', QUOTE_TIME=QUOTE, COMMENCE_TIME=TIP,
            PUBLISHED_AT_UTC='2026-12-29T15:04:00Z', MARKET_VALIDATED=True,
            ROLE_RECENT_MIN=29, ROLE_EARLIER_MIN=29, publication_cohort='VERIFIED_PREGAME_FEED',
            ACTUAL_STAT=13, HIT='NO')
GAME = dict(id='event', home_team='Kings', away_team='Sixers', commence_time=TIP,
            bookmakers=[dict(key='draftkings', last_update=QUOTE, markets=[
                dict(key='spreads', outcomes=[dict(name='Kings', point=9), dict(name='Sixers', point=-9)])])])
LOG = dict(PLAYER_NAME='Test Player', PLAYER_ID=10, SEASON='2026-27', TEAM_ABBREVIATION='SAC',
           MIN=29, GAME_OPP='PHI', RA=17, PTS=12)
LOGS = [dict(LOG, GAME_DATE=f'2026-12-{i}') for i in range(15, 25)]
BOX = dict(LOG, GAME_DATE=DAY, FINAL=True, ESPN_PLAYER_ID='99', ESPN_EVENT_ID='100', MIN=20)


def freeze(pick=PICK, games=(GAME,), logs=LOGS, now=NOW):
    return b.capture(DAY, pick['RUN_ID'], now, [pick], logs, games, {'Kings':'SAC', 'Sixers':'PHI'})


def grade(rows, picks=(PICK,), boxes=(BOX,), previous=(), today='2026-12-30'):
    return b.report(rows, picks, boxes, [], today, previous,
                    lambda g: dict(Q3_MARGIN=-43, FINAL_MARGIN=-43, Q4_MIN=0))


class Blowout(TestCase):
    def test_pregame_only_signed_spread_and_no_mutation(self):
        before = deepcopy((PICK, LOGS, GAME))
        r, = freeze(logs=LOGS + [dict(LOG, GAME_DATE=DAY, RA=0),
                                 dict(LOG, TEAM_ABBREVIATION='BOS', GAME_DATE='2026-12-28', RA=0)])
        self.assertEqual((r['TEAM_SPREAD'], r['DECISION'], r['SENSITIVITY']), (9, 'PASS', 'AT_5'))
        self.assertAlmostEqual(r['MINUS_5_STAT'], 17*24/29)
        self.assertEqual(before, (PICK, LOGS, GAME))
        self.assertFalse(freeze(now=datetime.fromisoformat(TIP.replace('Z', '+00:00'))))
        self.assertFalse(freeze(dict(PICK, MARKET_VALIDATED=False)))
        self.assertFalse(freeze(dict(PICK, QUOTE_TIME='2026-12-28T12:00:00Z')))

    def test_unknown_is_not_pickem_or_a_flip(self):
        stale = deepcopy(GAME)
        stale['bookmakers'][0]['last_update'] = '2026-12-29T10:00:00Z'
        for games in [[], [stale], [dict(GAME, id='other')], [GAME, GAME]]:
            r, = freeze(games=games)
            self.assertEqual((r['TEAM_SPREAD'], r['DECISION']), ('', 'TRACK_ONLY'))
            self.assertEqual(grade([r])[0]['DELTA_NET'], 0)
        self.assertEqual(freeze(dict(PICK, lean='UNDER'))[0]['REASON'], 'UNDER_NO_FLIP')
        self.assertEqual(freeze(logs=LOGS[:4])[0]['REASON'], 'MISSING_HISTORY')
        self.assertEqual(freeze(logs=LOGS + [LOGS[0]])[0]['HISTORY_N'], 0)
        self.assertEqual(freeze(dict(PICK, line=10.5))[0]['DECISION'], 'KEEP')
        tight = deepcopy(GAME)
        for o in tight['bookmakers'][0]['markets'][0]['outcomes']:
            o['point'] = 0
        self.assertEqual(freeze(games=[tight])[0]['DECISION'], 'KEEP')

    def test_paired_returns_and_first_exposure_not_best_refresh(self):
        late = dict(PICK, RUN_ID='later', PUBLICATION_ID='pub2', ACTUAL_STAT=13, line=12.5,
                    HIT='YES', ODDS=150, PUBLISHED_AT_UTC='2026-12-29T15:04:30Z')
        rows = grade(freeze(late) + freeze(), [late, PICK])
        self.assertEqual(rows[0]['LIVE_NET'], 1.5)
        summary = b.summarize(rows)
        self.assertIn('SAC Test Player Q3_BEHIND_15+', [r['GROUP'] for r in summary])
        totals = summary[0]
        self.assertEqual((totals['TRACKED'], totals['LIVE_NET'], totals['SHADOW_NET']), (1, -1, 0))
        self.assertEqual((totals['LOST_5_PLUS'], totals['Q4_N'], totals['WIDE_Q3']), (1, 1, 1))
        self.assertEqual(totals['SHADOW_ROI_PCT'], '')
        self.assertEqual(grade(freeze(), boxes=[], previous=rows[1:])[0]['Q4_MIN'], 0)
        with self.assertRaises(ValueError):
            grade([], previous=rows)

    def test_publication_and_settlement_integrity(self):
        for change in [dict(ODDS=-140), dict(rank=2), dict(team='PHI'), dict(line=14),
                       dict(publication_cohort='UNVERIFIED_CAPTURE')]:
            self.assertEqual(grade(freeze(), [dict(PICK, **change)])[0]['STATUS'], 'UNVERIFIED')
        self.assertEqual(grade(freeze(), today=DAY)[0]['STATUS'], 'PENDING')
        self.assertEqual(grade(freeze(), [dict(PICK, HIT='DNP')])[0]['LIVE_NET'], '')
        self.assertEqual(grade(freeze(), [dict(PICK, HIT='YES')])[0]['STATUS'], 'GRADE_MISMATCH')
        push = dict(PICK, line=13, HIT='PUSH')
        self.assertEqual(grade(freeze(push), [push])[0]['LIVE_NET'], 0)
        self.assertEqual(grade(freeze(), boxes=[dict(BOX, GAME_OPP='DEN')])[0]['MIN_LOST'], '')
        with self.assertRaises(ValueError):
            grade(freeze() * 2)

    def test_quarter_substitutions_must_reconcile_with_minutes(self):
        def sub(period, time, incoming, outgoing):
            return dict(type=dict(text='Substitution'), clock=dict(displayValue=time),
                        period=dict(number=period), participants=[
                            dict(athlete=dict(id=i)) for i in [incoming, outgoing]])
        sides = [dict(team=dict(abbreviation=team), score=sum(parts),
                      linescores=[dict(displayValue=str(n)) for n in parts])
                 for team, parts in [('SAC', [11,21,25,28]), ('PHI', [33,29,38,28])]]
        payload = dict(header=dict(competitions=[dict(id='100', competitors=sides,
                       status=dict(type=dict(completed=True)))]),
                       boxscore=dict(players=[dict(statistics=[dict(athletes=[
                           dict(athlete=dict(id='99'), starter=True)])])]),
                       plays=[sub(2, '4:00', '75', '99')])
        self.assertEqual(b.context(payload, BOX, str),
                         dict(Q3_MARGIN=-43, FINAL_MARGIN=-43, Q4_MIN=0))
        payload['plays'].append(sub(4, '5:00', '99', '75'))
        self.assertEqual(b.context(payload, BOX, str)['Q4_MIN'], '')
        self.assertEqual(b.context(payload, dict(BOX, MIN=25), str)['Q4_MIN'], 5)
        sides[0]['score'] = 100
        with self.assertRaises(ValueError):
            b.context(payload, BOX, str)

    def test_form_uses_only_completed_two_sided_games(self):
        logs = [dict(LOG, PLAYER_ID=i+1, GAME_DATE=f'2026-12-{d}', MIN=30, PTS=points,
                     TEAM_ABBREVIATION=t, GAME_OPP=o)
                for d in range(20, 25) for i in range(8)
                for t, o, points in [('SAC','PHI',10), ('PHI','SAC',12)]]
        self.assertEqual(b.team_form(logs, DAY), {'SAC': -16, 'PHI': 16})
        self.assertEqual(b.team_form(logs[:-1], DAY), {})
        self.assertEqual(b.team_form(logs, '2026-12-24'), {})
