"""Prospective NBA refresh study. Never read by the live selection pipeline."""
from collections import defaultdict
import json

from comparison_reporting import ET, clean, instant
from nba_injuries import norm
from nba_readiness import performance_eligibility, season_for_date
from nba_rotation import release_open
from nba_strategy_daily import _leg, _score
from workload_policy import flag, number

CAPTURES = 'Morning_Lock_Captures'
DAILY = 'Morning_Lock_Daily'
POLICY = 'nba-morning-lock-v1'
MODE = 'OBSERVATION_ONLY'
MARKETS = {'PTS', 'REB', 'AST', 'PRA', 'PR', 'PA', 'RA', 'FG3M', 'UD_FP', 'STOCKS'}


def slip_reason(pick, person):
    """Mirror getConvictionLegs; distinct players are enforced when forming pairs."""
    prop, line = pick['prop_type'], float(pick['line'])
    if prop not in MARKETS:
        return 'MARKET'
    if flag(person.get('RETURNING')):
        return 'RETURNING'
    if ((pick['lean'] == 'UNDER' and prop in {'STOCKS', 'FG3M'} and line <= 1.5)
            or (prop == 'PTS' and line < 5) or (prop == 'PRA' and line < 10)):
        return 'LINE'
    return ''


def _safety(p, roster, at):
    person = roster.get((norm(p['player']), p['team']))
    if not person or person.get('TONIGHT_OPP') != p['opponent']:
        return 'UNVERIFIED_PLAYER'
    if person.get('AVAILABILITY') == 'OUT':
        return 'OUT'
    if flag(person.get('MINUTES_RESTRICTED')):
        return 'MINUTES_RESTRICTED'
    if person.get('AVAILABILITY') != 'AVAILABLE':
        return 'UNVERIFIED_AVAILABILITY'
    if (not release_open(dict(person, lean=p['lean']), at, p['DATE'])
            or (p['lean'] == 'OVER' and person.get('OVER_RECOMMENDATION_STATUS') == 'RESEARCH_ONLY')):
        return 'WORKLOAD_HOLD' if person.get('WORKLOAD_STATUS') == 'CHANGING' else 'UNVERIFIED_ROLE'
    return ''


def _check(p, roster, markets, at):
    reason = _safety(p, roster, at)
    if reason:
        return reason
    person = roster[norm(p['player']), p['team']]
    if (person.get('WORKLOAD_STATUS') == 'CHANGING' and p['work'] != 'CHANGING'
            and person.get('WORKLOAD_DATE') == p['DATE']):
        return 'WORKLOAD_CHANGE'
    # A missing feed or missing book is not proof that the line was pulled.
    lines = set()
    for market in markets:
        if (market.get('EVENT_ID') != p['EVENT_ID'] or market.get('METRIC') != p['prop_type']
                or norm(market['PLAYER_NAME']) != norm(p['player'])
                or clean(market['BOOK']).lower() != p['BOOK'].lower()):
            continue
        quote = instant(market.get('QUOTE_TIME'))
        price = number(market.get(p['lean'] + '_ODDS'))
        line = number(market.get('LINE'))
        if (quote and 0 <= (at - quote).total_seconds() <= 14400
                and price and abs(price) >= 100 and line is not None):
            lines.add(line)
    if p['line'] in lines:
        return 'KEEP'
    return 'LINE_MOVED' if lines else 'UNVERIFIED_MARKET'


def _pair(board, slips, kept=(), blocked=()):
    if not slips and not kept and not blocked:
        return board[:2]
    pair = list(kept)
    for p in board:
        if len(pair) == 2:
            break
        if slips and (p['slip_exclusion'] or any(norm(q['player']) == norm(p['player']) for q in pair)):
            continue
        if any((p['EVENT_ID'], norm(p['player']), p['prop_type']) ==
               (q['EVENT_ID'], norm(q['player']), q['prop_type']) for q in pair + list(blocked)):
            continue
        pair.append(p)
    return pair


def _freeze(p, person):
    fields = ('PUBLICATION_ID', 'RUN_ID', 'DATE', 'player', 'team', 'opponent', 'prop_type',
              'lean', 'BOOK', 'EVENT_ID', 'QUOTE_TIME', 'COMMENCE_TIME')
    return dict({k: clean(p[k]) for k in fields}, rank=int(p['rank']), line=float(p['line']),
                ODDS=float(p['ODDS']), work=clean(person.get('WORKLOAD_STATUS')),
                slip_exclusion=slip_reason(p, person))


def _json(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False)


def _ordered(rows):
    return sorted((r for r in rows if r.get('LOCK_POLICY') == POLICY and r.get('MODE') == MODE),
                  key=lambda r: instant(r['CAPTURED_AT']))


def capture(day, run, now, starts, picks, people, markets, history):
    """One immutable snapshot per verified run, including short or empty boards."""
    at = now.astimezone(ET)
    if at.date().isoformat() != day or at.hour < 10:
        return None
    previous = _ordered([r for r in history if r['GAME_DATE'] == day])
    if any(r['RUN_ID'] == run for r in previous):
        return None
    tips = [instant(t) for t in starts] + [instant(p['COMMENCE_TIME']) for p in picks]
    tips.extend(instant(r['FIRST_TIP']) for r in previous)
    if not tips or not all(tips) or any(t.astimezone(ET).date().isoformat() != day for t in tips):
        raise ValueError('Missing or mismatched slate schedule')
    if at >= min(tips):
        return None
    if previous and at <= instant(previous[-1]['CAPTURED_AT']):
        raise ValueError('Out-of-order capture')
    roster = {}
    for person in people:
        key = norm(person['PLAYER_NAME']), person['CURRENT_TEAM']
        roster[key] = None if key in roster else person
    board = []
    for rank, p in enumerate(sorted(picks, key=lambda x: float(x['rank'])), 1):
        if (p['RUN_ID'] != run or p['DATE'] != day or number(p['rank']) != rank
                or p.get('RECOMMENDATION_STATUS') != 'ELIGIBLE' or not p.get('PUBLICATION_ID')
                or not performance_eligibility(dict(p, PUBLISHED_AT_UTC=at.isoformat()), season_for_date(day))[0]
                or _safety(p, roster, at)):
            raise ValueError('Unverified board at rank ' + str(rank))
        board.append(_freeze(p, roster[norm(p['player']), p['team']]))
    checks = {}
    if previous and previous[0]['WINDOW'] == 'MORNING':
        anchor = json.loads(previous[0]['BOARD'])
        for p in _pair(anchor, False) + _pair(anchor, True):
            person = roster.get((norm(p['player']), p['team']))
            checks[p['PUBLICATION_ID']] = dict(reason=_check(p, roster, markets, at),
                                              returning=bool(person and flag(person.get('RETURNING'))))
    window = 'MORNING' if not previous and at.hour == 10 else 'REFRESH'
    return dict(RUN_ID=run, GAME_DATE=day, CAPTURED_AT=at.isoformat(), FIRST_TIP=min(tips).isoformat(),
                WINDOW=window, BOARD=_json(board), CHECKS=_json(checks), LOCK_POLICY=POLICY, MODE=MODE)


def read(book):
    import gspread
    try:
        return book.worksheet(CAPTURES).get_all_records()
    except gspread.exceptions.WorksheetNotFound:
        return []


def save(book, day, run, now, starts, picks, people, markets):
    from nba_lineup_recovery import append_observations
    row = capture(day, run, now, starts, picks, people, markets, read(book))
    return append_observations(book, CAPTURES, [row] if row else [])


def _guard(anchor, latest, slips, checks):
    if len(anchor) < 2:
        return [], 'SHORT_MORNING'
    kept, removed, reasons = [], [], []
    held_players = set()
    for p in anchor:
        check = checks.get(p['PUBLICATION_ID'], {})
        reason = check.get('reason', 'UNVERIFIED_CHECK')
        if slips and check.get('returning'):
            reason = 'RETURNING'
        if reason == 'KEEP':
            kept.append(p)
        elif reason in {'OUT', 'MINUTES_RESTRICTED', 'WORKLOAD_HOLD', 'WORKLOAD_CHANGE',
                        'LINE_MOVED', 'RETURNING'}:
            removed.append(p)
            if reason != 'LINE_MOVED':
                held_players.add(norm(p['player']))
            reasons.append(p['player'] + ': ' + reason)
        else:
            return [], p['player'] + ': ' + reason
    candidates = [p for p in latest if norm(p['player']) not in held_players]
    return _pair(candidates, slips, kept, removed), '; '.join(reasons) or 'KEEP_BOTH'


def _grade(p, index):
    matches = index[p['PUBLICATION_ID']]
    if len(matches) != 1:
        return None
    row = matches[0]
    if row.get('publication_cohort') != 'VERIFIED_PREGAME_FEED':
        return None
    for key in ('RUN_ID', 'DATE', 'player', 'team', 'opponent', 'prop_type', 'lean',
                'EVENT_ID', 'BOOK', 'QUOTE_TIME', 'COMMENCE_TIME'):
        if clean(row.get(key)) != p[key]:
            return None
    if any(number(row.get(k)) != p[k] for k in ('rank', 'ODDS', 'line')):
        return None
    leg = _leg(row, p['DATE'])
    if leg:
        leg.update(rank=p['rank'], publication=p['PUBLICATION_ID'])
    return leg


def _metrics(key, picks, index):
    legs = [_grade(p, index) for p in picks]
    status, parlay, singles = _score(legs, 2)
    flags = []
    if len(picks) == 2:
        if picks[0]['EVENT_ID'] == picks[1]['EVENT_ID']:
            flags.append('SAME_GAME')
        if picks[0]['BOOK'].lower() != picks[1]['BOOK'].lower():
            flags.append('MIXED_BOOKS')
    return {key + '_STATUS': status, key + '_SINGLES': singles, key + '_PARLAY': parlay,
            key + '_PRICING': '+'.join(flags) or ('SEPARATE' if len(picks) == 2 else ''),
            key + '_LEGS': _json(legs)}


def report(captures, records):
    """Keep every refresh, but only LAST rows count in daily comparisons."""
    days, index, published = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in _ordered(captures):
        days[row['GAME_DATE']].append(row)
    for row in records:
        day = clean(row.get('DATE'))
        if day in days:
            index[clean(row.get('PUBLICATION_ID'))].append(row)
            if row.get('publication_cohort') == 'VERIFIED_PREGAME_FEED':
                published[day].append(row)
    output = []
    for day, runs in sorted(days.items()):
        tip = min(instant(r['FIRST_TIP']) for r in runs)
        runs = [r for r in runs if instant(r['CAPTURED_AT']) < tip]
        if not runs:
            continue
        ids = {r['RUN_ID'] for r in runs}
        gap = len(ids) != len(runs)
        # Don't promote a later run after an observation upload failure.
        for r in published[day]:
            ts = instant(r.get('PUBLISHED_AT_UTC'))
            if ts and ts.astimezone(ET).hour >= 10 and ts < tip and r['RUN_ID'] not in ids:
                gap = True
        first = runs[0]
        stamp = instant(first['CAPTURED_AT']).astimezone(ET)
        morning = (first['WINDOW'] == 'MORNING' and stamp.hour == 10
                   and stamp.date().isoformat() == day)
        for refresh in runs[1:] or [None]:
            state = ('CAPTURE_GAP' if gap else 'NO_MORNING' if not morning else
                     'NO_REFRESH' if not refresh else 'LAST' if refresh is runs[-1] else 'INTERIM')
            latest = json.loads(refresh['BOARD']) if refresh else []
            checks = json.loads(refresh['CHECKS']) if refresh else {}
            for kind in ('RAW', 'SLIPS'):
                slips = kind == 'SLIPS'
                anchor = _pair(json.loads(first['BOARD']), slips) if morning else []
                fresh = _pair(latest, slips)
                guard, reason = _guard(anchor, latest, slips, checks) if refresh and morning else ([], state)
                row = dict(GAME_DATE=day, GROUP=kind, STAGE=state,
                           MORNING_RUN=first['RUN_ID'] if morning else '',
                           MORNING_AT=first['CAPTURED_AT'] if morning else '',
                           REFRESH_RUN=refresh['RUN_ID'] if refresh else '',
                           REFRESH_AT=refresh['CAPTURED_AT'] if refresh else '',
                           GUARD_REASON=reason, LOCK_POLICY=POLICY, MODE=MODE)
                for key, picks in [('LOCK', anchor), ('REFRESH', fresh), ('GUARD', guard)]:
                    row.update(_metrics(key, picks, index))
                paired = state in ('LAST', 'INTERIM') and row['LOCK_STATUS'] == row['REFRESH_STATUS'] == 'SETTLED'
                row['LOCK_MINUS_REFRESH'] = row['LOCK_SINGLES'] - row['REFRESH_SINGLES'] if paired else ''
                output.append(row)
    return output
