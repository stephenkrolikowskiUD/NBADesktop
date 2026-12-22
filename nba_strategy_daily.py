"""Retrospective, equal-budget first-board comparisons. Never a ranking input."""
from collections import defaultdict
import json
from statistics import mean

from comparison_reporting import clean, instant
from nba_readiness import performance_eligibility, season_for_date
from role_history import norm
from workload_policy import number

TAB = 'Strategy_Daily'
POLICY = 'nba-first-board-budget-v1'
EVIDENCE = {'VERIFIED_PREGAME_FEED', 'RECONSTRUCTED_PREGAME_FEED'}


def _leg(row, day):
    evidence = clean(row.get('publication_cohort'))
    if evidence not in EVIDENCE or not performance_eligibility(row, season_for_date(day))[0]:
        return None
    player, prop = clean(row.get('player')), clean(row.get('prop_type'))
    if not norm(player) or not prop or not clean(row.get('RUN_ID')):
        return None
    result = clean(row.get('HIT')).upper() or 'PENDING'
    line, odds = float(row['line']), float(row['ODDS'])
    if result in ('YES', 'NO', 'PUSH'):
        actual = number(row.get('ACTUAL_STAT'))
        if actual is None:
            return None
        expected = 'PUSH' if actual == line else (
            'YES' if (actual > line) == (row['lean'] == 'OVER') else 'NO')
        if result != expected:
            return None
    elif result not in ('DNP', 'PENDING'):
        return None
    win = odds / 100 if odds > 0 else -100 / odds
    return dict(player=player, market=prop, side=row['lean'], line=line, odds=odds,
                book=clean(row['BOOK']).lower(), event=clean(row['EVENT_ID']),
                quote=clean(row['QUOTE_TIME']), evidence=evidence, result=result,
                net={'YES': win, 'NO': -1, 'DNP': 0, 'PUSH': 0}.get(result))


def _score(legs, n):
    group = legs[:n]
    if len(group) < n:
        return 'SHORT', '', ''
    if any(not leg for leg in group):
        return 'INVALID', '', ''
    if any(leg['net'] is None for leg in group):
        return 'PENDING', '', ''
    # A void refunds its singles share and multiplies the ticket by one.
    payout = 1.
    for leg in group:
        payout *= 1 + leg['net']
    return 'SETTLED', payout - 1, mean(leg['net'] for leg in group)


def daily_report(records):
    slates = defaultdict(list)
    for row in records:
        day = clean(row.get('DATE'))
        # Historical spring rows have no priced publication to replay.
        if day and (clean(row.get('PUBLISHED_AT_UTC')) or clean(row.get('ODDS'))):
            slates[day].append(row)
    output = []
    for day, rows in sorted(slates.items()):
        # Choose before looking at ranks, prices or results. Never fill from a refresh.
        stamps = [instant(r.get('PUBLISHED_AT_UTC')) for r in rows]
        if not all(stamps):
            continue
        first = min(stamps)
        board = [r for r, stamp in zip(rows, stamps) if stamp == first]
        run = clean(board[0].get('RUN_ID'))
        ranks = defaultdict(list)
        for r in board:
            rank = number(r.get('rank'))
            if rank and rank.is_integer() and 1 <= rank <= 7:
                ranks[int(rank)].append(r)
        legs, seen = [], set()
        for rank in range(1, max(ranks, default=0) + 1):
            candidates = ranks[rank]
            leg = _leg(candidates[0], day) if len(candidates) == 1 else None
            if leg:
                key = (leg['event'], norm(leg['player']), leg['market'], leg['side'])
                if key in seen:
                    leg = None
                seen.add(key)
            legs.append(leg)
        if (any(clean(r.get('RUN_ID')) != run for r in board)
                or any(clean(r.get('RUN_ID')) == run and stamp != first for r, stamp in zip(rows, stamps))):
            legs = [None] * 3
        status2, p2, s2 = _score(legs, 2)
        status3, p3, s3 = _score(legs, 3)
        top = legs[:3]
        pricing, evidence = '', ''
        if len(top) == 3 and all(top):
            flags = []
            if len({r['event'] for r in top}) < 3:
                flags.append('SAME_GAME')
            if len({r['book'] for r in top}) > 1:
                flags.append('MIXED_BOOKS')
            pricing = '+'.join(flags) or 'SEPARATE'
            evidence = 'VERIFIED' if all(r['evidence'] == 'VERIFIED_PREGAME_FEED' for r in top) else 'RECONSTRUCTED'
        output.append(dict(GAME_DATE=day, RUN_ID=run, FIRST_AT=first.isoformat(),
                           STATUS_2=status2, STATUS_3=status3, PRICING=pricing, EVIDENCE=evidence,
                           PARLAY_2=p2, SINGLES_2=s2, PARLAY_3=p3, SINGLES_3=s3,
                           LEGS=json.dumps(legs, separators=(',', ':')), STRATEGY_POLICY=POLICY,
                           MODE='OBSERVATION_ONLY'))
    return output
