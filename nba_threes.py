"""Pregame FG3M shadow study. No decisions are inputs to ranking or Slips."""
from collections import Counter, defaultdict
import math
from statistics import mean

from comparison_reporting import ET, clean, instant
from nba_injuries import norm
from nba_minutes_challenger import player_id
from nba_quality_study import _settle
from nba_readiness import finite_odds_probability, is_actionable_player, performance_eligibility, season_for_date
from nba_rotation import release_open
from workload_policy import flag, number, trade_held

POLICY = 'nba-threes-v1'
MODE = 'OBSERVATION_ONLY'
CAPTURES = 'Threes_Captures'
RESULTS = 'Threes_Results'
SUMMARY = 'Threes_Summary'
SIDES = ('OVER', 'UNDER')
MODEL_FIELDS = ('HISTORY_N', 'ROLE_N', 'L5_3PA', 'PROJECTED_MIN', 'PROJECTED_3PA',
                'L5_3P_PCT', 'SUSTAINABLE_3P_PCT', 'PROJECTED_3PM', 'OVER_PROB',
                'UNDER_PROB', 'PUSH_PROB', 'OVER_EV_PCT', 'UNDER_EV_PCT')


def _shots(game):
    made, attempted = number(game.get('FG3M')), number(game.get('FG3A'))
    return (made is not None and attempted is not None and made.is_integer()
            and attempted.is_integer() and 0 <= made <= attempted)


def projection(history, team, day, since=''):
    """Current-team appearances only. Never use season rollups computed after tip."""
    games = {}
    season = season_for_date(day)
    for r in history:
        stamp = str(r.get('GAME_DATE', ''))[:10]
        if (not stamp or stamp >= day or r.get('SEASON') != season
                or r.get('TEAM_ABBREVIATION') != team or flag(r.get('DNP'))):
            continue
        if number(r.get('MIN')) == 0:
            continue
        if stamp in games:
            return {}
        games[stamp] = r
    dates = sorted(games, reverse=True)[:30]
    rows = [games[d] for d in dates]
    ids = {player_id(r.get('PLAYER_ID')) for r in rows}
    role = [games[d] for d in dates if d >= since][:15]
    if (len(ids) != 1 or '' in ids or len(role) < 5
            or any(not _shots(r) or (number(r.get('MIN')) or 0) <= 0 for r in rows)):
        return {}

    def total(sample, field):
        return sum(float(r[field]) for r in sample)

    recent = role[:5]
    mins = .5 * mean(float(r['MIN']) for r in role[:3]) + .5 * mean(float(r['MIN']) for r in role[:10])
    rate = mean(total(g, 'FG3A') / total(g, 'MIN') for g in [recent, role])
    attempts = mins * rate
    # A fixed neutral prior of 40 attempts at 36% limits short-streak extrapolation.
    pct = (total(rows, 'FG3M') + 40 * .36) / (total(rows, 'FG3A') + 40)
    recent_attempts = total(recent, 'FG3A')
    return dict(PLAYER_ID=next(iter(ids)), HISTORY_N=len(rows), ROLE_N=len(role),
                L5_3PA=recent_attempts / 5, PROJECTED_MIN=mins, PROJECTED_3PA=attempts,
                L5_3P_PCT=100 * total(recent, 'FG3M') / recent_attempts if recent_attempts else '',
                SUSTAINABLE_3P_PCT=100 * pct, PROJECTED_3PM=attempts * pct)


def evaluate(row, person, now):
    if row['PROJECTED_3PM'] == '':
        return 'PASS', 'INSUFFICIENT_HISTORY'
    # Poisson made threes, with a separate refund probability for integer lines.
    line = float(row['line'])
    mass = math.exp(-row['PROJECTED_3PM'])
    under = 0.
    for k in range(math.ceil(line)):
        under += mass
        mass *= row['PROJECTED_3PM'] / (k + 1)
    push = mass if line.is_integer() else 0.
    implied = {s: finite_odds_probability(row[s + '_ODDS']) for s in SIDES}
    fair_under = implied['UNDER'] / sum(implied.values())
    # Blend with the two-sided, margin-removed market. Not calibrated probabilities.
    under = .5 * under + .5 * (1 - push) * fair_under
    row.update(UNDER_PROB=under, OVER_PROB=1 - push - under, PUSH_PROB=push)
    for side in SIDES:
        row[side + '_EV_PCT'] = 100 * (row[side + '_PROB'] / implied[side] + push - 1)
    best = max(SIDES, key=lambda s: row[s + '_EV_PCT'])
    if row[best + '_EV_PCT'] < 5:
        return 'PASS', 'PRICE'
    if flag(person.get('RETURNING')) or trade_held(person):
        return 'PASS', 'ROLE_HOLD'
    if (not release_open(dict(person, lean=best), now, row['DATE']) or
            (best == 'OVER' and person.get('OVER_RECOMMENDATION_STATUS') == 'RESEARCH_ONLY')):
        return 'PASS', 'WORKLOAD_HOLD'
    return best, 'MODEL_AT_PRICE'


def _key(r):
    # Preserve each ranked board, but don't repeatedly append the unranked pool.
    return '|'.join([POLICY, r['DATE'], r['EVENT_ID'], norm(r['player']),
                     r['RUN_ID'] if r['PUBLICATION_ID'] else 'SCREEN'])


def _valid(row):
    rank = number(row.get('LIVE_RANK'))
    if row.get('PUBLICATION_ID'):
        if not rank or rank < 1 or not rank.is_integer() or row.get('LIVE_SIDE') not in SIDES:
            return False
    elif clean(row.get('LIVE_RANK')) or clean(row.get('LIVE_SIDE')):
        return False
    return (0 < (number(row.get('line')) or 0) <= 30
            and all(performance_eligibility(dict(row, lean=s, ODDS=row[s + '_ODDS'],
                    MARKET_VALIDATED=True, PUBLISHED_AT_UTC=row['CAPTURED_AT']),
                    season_for_date(row['DATE']))[0] for s in SIDES))


def _matches(row, pick):
    side = row['LIVE_SIDE']
    return (side in SIDES and pick.get('lean') == side and pick.get('prop_type') == 'FG3M'
            and norm(pick.get('player')) == norm(row['player'])
            and all(pick.get(k) == row[k] for k in ('DATE', 'team', 'opponent', 'RUN_ID',
                                                    'EVENT_ID', 'BOOK', 'PUBLICATION_ID'))
            and all(instant(pick.get(k)) == instant(row[k]) for k in ('QUOTE_TIME', 'COMMENCE_TIME'))
            and number(pick.get('line')) == number(row['line'])
            and number(pick.get('rank')) == number(row['LIVE_RANK'])
            and number(pick.get('ODDS')) == number(row[side + '_ODDS']))


def capture(day, run, now, props, people, logs, published, matchups, normalize):
    roster, board, quotes = defaultdict(list), defaultdict(list), defaultdict(list)
    for p in people:
        roster[normalize(p['PLAYER_NAME'])].append(p)
    for p in published:
        if p.get('prop_type') == 'FG3M':
            board[normalize(p['player'])].append(p)
    for p in props:
        if p.get('METRIC') == 'FG3M':
            quotes[normalize(p['PLAYER_NAME'])].append(p)
    rows = []
    for key, markets in quotes.items():
        if not key or len(markets) != 1 or len(roster[key]) != 1 or len(board[key]) > 1:
            continue
        q, person = markets[0], roster[key][0]
        team, opp = person.get('CURRENT_TEAM'), person.get('TONIGHT_OPP')
        if (not team or not opp or team == opp or matchups.get(q['EVENT_ID']) != {team, opp}
                or not is_actionable_player(person, now)):
            continue
        live = board[key][0] if board[key] else {}
        row = dict(KEY='', DATE=day, player=person['PLAYER_NAME'], team=team, opponent=opp,
                   prop_type='FG3M', line=number(q['DK_LINE']), BOOK=q['BOOK'],
                   OVER_ODDS=number(q.get('OVER_ODDS')), UNDER_ODDS=number(q.get('UNDER_ODDS')),
                   LIVE_RANK=live.get('rank', ''), LIVE_SIDE=live.get('lean', ''),
                   DECISION='', REASON='', WORKLOAD=person.get('WORKLOAD_STATUS') or 'UNKNOWN',
                   PLAYER_ID='', **dict.fromkeys(MODEL_FIELDS, ''),
                   RUN_ID=run, PUBLICATION_ID=live.get('PUBLICATION_ID', ''), EVENT_ID=q['EVENT_ID'],
                   QUOTE_TIME=q['QUOTE_TIME'], COMMENCE_TIME=q['COMMENCE_TIME'],
                   CAPTURED_AT=now.isoformat(), POLICY=POLICY, MODE=MODE)
        if not _valid(row) or (live and (not row['PUBLICATION_ID'] or not _matches(row, live))):
            continue
        since = clean(person.get('WORKLOAD_BASELINE_SINCE')) if row['WORKLOAD'] == 'STABLE' else ''
        row.update(projection(logs.get(person['PLAYER_NAME'], []), team, day, since))
        row['DECISION'], row['REASON'] = evaluate(row, person, now)
        for field in MODEL_FIELDS:
            if row[field] != '':
                row[field] = round(row[field], 8)
        row['KEY'] = _key(row)
        rows.append(row)
    return rows


def _game(r):
    return (str(r.get('GAME_DATE'))[:10], norm(r.get('PLAYER_NAME')),
            r.get('TEAM_ABBREVIATION'), r.get('GAME_OPP'))


def _resolve(row, receipt, games, finals, old):
    key = (row['DATE'], norm(row['player']), row['team'], row['opponent'])
    matches = finals[key] or games[key]
    if len(matches) > 1:
        return 'AMBIGUOUS', None, '', ''
    if receipt and receipt.get('HIT') == 'DNP':
        if matches and not flag(matches[0].get('DNP')):
            return 'CONFLICT', None, '', ''
        return 'DNP', None, '', ''
    if matches:
        game = matches[0]
        if flag(game.get('DNP')) and finals[key]:
            return ('CONFLICT' if receipt else 'DNP'), None, '', ''
        if (not finals[key] and player_id(row['PLAYER_ID'])
                and player_id(game.get('PLAYER_ID')) != player_id(row['PLAYER_ID'])):
            return 'IDENTITY_MISMATCH', None, '', ''
        if not _shots(game) or (number(game.get('MIN')) or 0) <= 0:
            return 'INCOMPLETE', None, '', ''
        return ('FINAL_BOX' if finals[key] else 'PLAYER_STATS',
                number(game['FG3M']), number(game['FG3A']), number(game['MIN']))
    if old and old.get('SOURCE') in ('FINAL_BOX', 'PLAYER_STATS', 'DNP'):
        return old['SOURCE'], number(old['ACTUAL_3PM']), old['ACTUAL_3PA'], old['ACTUAL_MIN']
    if receipt and receipt.get('HIT') in ('YES', 'NO', 'PUSH'):
        return 'DAILY_PICKS', number(receipt.get('ACTUAL_STAT')), '', ''
    return 'PENDING', None, '', ''


def report(captures, published, logs, boxes, today, previous=()):
    receipts, games, finals = defaultdict(list), defaultdict(list), defaultdict(list)
    first = {}
    for p in published:
        if p.get('publication_cohort') != 'VERIFIED_PREGAME_FEED':
            continue
        at = instant(p.get('PUBLISHED_AT_UTC'))
        if not at or not clean(p.get('PUBLICATION_ID')):
            continue
        receipts[p['PUBLICATION_ID']].append(p)
        if p['DATE'] not in first or at < first[p['DATE']][0]:
            first[p['DATE']] = at, p['RUN_ID']
    for g in logs:
        games[_game(g)].append(g)
    for g in boxes:
        if g.get('FINAL') is True:
            finals[_game(g)].append(g)
    saved = {r['KEY']: r for r in previous}
    seen, output = set(), []
    for r in captures:
        key = r['KEY']
        if (r.get('MODE') != MODE or r.get('POLICY') != POLICY or r.get('prop_type') != 'FG3M'
                or r['DECISION'] not in (*SIDES, 'PASS') or not r['RUN_ID'] or key in seen
                or key != _key(r) or not _valid(r) or not r['team'] or not r['opponent']
                or r['team'] == r['opponent']):
            raise ValueError('Invalid or duplicate three-point capture')
        seen.add(key)
        old = saved.get(key)
        if old and any(old.get(k) != r[k] for k in r):
            raise ValueError('Changed three-point capture')
        item = dict(r, BOARD='SCREEN', SOURCE='PENDING', STATUS='PENDING', ACTUAL_3PM='',
                    ACTUAL_3PA='', ACTUAL_MIN='', ACTUAL_3P_PCT='', ATTEMPT_ERROR='',
                    VOLUME_3PM_DELTA='', SHOOTING_3PM_DELTA='', OVER_HIT='', UNDER_HIT='',
                    OVER_NET='', UNDER_NET='', LIVE_NET='', CHALLENGER_NET='', DELTA_NET='')
        output.append(item)
        receipt = None
        if r['PUBLICATION_ID']:
            hits = receipts[r['PUBLICATION_ID']]
            if (len(hits) != 1 or not _matches(r, hits[0])
                    or not instant(r['QUOTE_TIME']) <= instant(hits[0]['PUBLISHED_AT_UTC']) <= instant(r['CAPTURED_AT'])):
                item.update(BOARD='UNVERIFIED', SOURCE='UNVERIFIED_PUBLICATION')
                continue
            receipt = hits[0]
            at, run = first[r['DATE']]
            local = at.astimezone(ET)
            morning = local.hour == 10 and local.date().isoformat() == r['DATE']
            item['BOARD'] = ('REFRESH' if run != r['RUN_ID'] else '10AM' if morning else 'FIRST_OTHER')
        if r['DATE'] >= today:
            continue
        source, actual, attempts, minutes = _resolve(r, receipt, games, finals, old)
        item['SOURCE'] = source
        if source == 'DNP':
            item['STATUS'] = 'DNP'
            continue
        if actual is None or actual < 0 or not actual.is_integer():
            continue
        for side in SIDES:
            item[side + '_HIT'], item[side + '_NET'] = _settle(
                dict(r, lean=side, ODDS=r[side + '_ODDS']), actual)
        if receipt:
            side = r['LIVE_SIDE']
            if (receipt.get('HIT') != item[side + '_HIT']
                    or number(receipt.get('ACTUAL_STAT')) != actual):
                item.update(SOURCE='GRADE_MISMATCH', OVER_HIT='', UNDER_HIT='', OVER_NET='', UNDER_NET='')
                continue
            item['LIVE_NET'] = item[side + '_NET']
        item.update(STATUS='SETTLED', ACTUAL_3PM=actual, ACTUAL_3PA=attempts, ACTUAL_MIN=minutes,
                    CHALLENGER_NET=0 if r['DECISION'] == 'PASS' else item[r['DECISION'] + '_NET'])
        if receipt:
            item['DELTA_NET'] = item['CHALLENGER_NET'] - item['LIVE_NET']
        if number(attempts) is not None:
            if float(attempts) > 0:
                item['ACTUAL_3P_PCT'] = 100 * actual / float(attempts)
            if number(r['PROJECTED_3PA']) is not None:
                # Change volume first, keeping the forecast percentage fixed.
                expected = float(attempts) * float(r['SUSTAINABLE_3P_PCT']) / 100
                item['ATTEMPT_ERROR'] = float(attempts) - float(r['PROJECTED_3PA'])
                item['VOLUME_3PM_DELTA'] = expected - float(r['PROJECTED_3PM'])
                item['SHOOTING_3PM_DELTA'] = actual - expected
    if saved.keys() - seen:
        raise ValueError('Missing historical three-point captures')
    return output


def _groups(results):
    # Select trials before inspecting outcomes. A promotion is not another bet.
    seen, live, featured = set(), set(), set()
    for r in sorted(results, key=lambda x: instant(x['CAPTURED_AT'])):
        key = r['EVENT_ID'], norm(r['player'])
        if key not in seen:
            seen.add(key)
            yield 'ALL_MARKETS', r
        if not r['PUBLICATION_ID']:
            continue
        top = number(r['LIVE_RANK']) in (1, 2)
        if top and key not in featured:
            featured.add(key)
            if r['BOARD'] != 'UNVERIFIED':
                yield 'TOP_2_ANYTIME', r
                if key in live:
                    yield 'TOP_2_PROMOTED', r
        if key in live:
            continue
        live.add(key)
        yield 'PUBLISHED', r
        if r['BOARD'] == 'UNVERIFIED':
            continue
        yield 'TOP_2' if top else 'RANK_3_PLUS', r
        if top:
            yield 'TOP_2_LIVE_' + r['LIVE_SIDE'], r
            yield 'RANK_' + str(int(number(r['LIVE_RANK']))), r
            if r['BOARD'] == 'REFRESH':
                yield 'TOP_2_REFRESH_DEBUT', r
            else:
                yield 'TOP_2_FIRST_BOARD', r
                if r['BOARD'] == '10AM':
                    yield 'TOP_2_10AM', r
        if number(r['line']) == 2.5:
            yield 'PUBLISHED_2.5', r
            if top:
                yield 'TOP_2_2.5', r
            avg = number(r['L5_3PA'])
            if avg is not None:
                yield 'PUBLISHED_2.5_L5_LT7' if avg < 7 else 'PUBLISHED_2.5_L5_GE7', r


def summarize(results):
    groups = defaultdict(list)
    for group, r in _groups(results):
        groups[group, 'ALL'].append(r)
        groups[group, r['DECISION']].append(r)
    out = []
    for (group, decision), rows in groups.items():
        settled = [r for r in rows if r['STATUS'] == 'SETTLED']
        bets = [r for r in settled if r['DECISION'] != 'PASS']
        counts = Counter(r[r['DECISION'] + '_HIT'] for r in bets)
        errors = [abs(r['ATTEMPT_ERROR']) for r in settled if r['ATTEMPT_ERROR'] != '']
        net = sum(r['CHALLENGER_NET'] for r in settled)
        live = sum(r['LIVE_NET'] for r in settled) if settled and group != 'ALL_MARKETS' else ''
        out.append(dict(GROUP=group, DECISION=decision, TRACKED=len(rows),
                        SLATES=len({r['DATE'] for r in rows}), SETTLED=len(settled),
                        PENDING=sum(r['STATUS'] == 'PENDING' for r in rows),
                        DNP=sum(r['STATUS'] == 'DNP' for r in rows),
                        BETS=len(bets), PASSES=len(settled)-len(bets), WINS=counts['YES'],
                        LOSSES=counts['NO'], PUSHES=counts['PUSH'],
                        CHALLENGER_NET=net if settled else '', ROI_PCT=100*net/len(bets) if bets else '',
                        LIVE_NET=live, LIVE_ROI_PCT=100*live/len(settled) if live != '' else '',
                        DELTA_NET=net-live if live != '' else '',
                        ALWAYS_OVER_NET=sum(r['OVER_NET'] for r in settled) if settled else '',
                        ALWAYS_UNDER_NET=sum(r['UNDER_NET'] for r in settled) if settled else '',
                        ATTEMPT_N=len(errors), ATTEMPT_MAE=mean(errors) if errors else '',
                        POLICY=POLICY, MODE=MODE))
    return out


def run(book, published, logs, boxes, today):
    from gspread.exceptions import WorksheetNotFound

    def read(tab):
        try:
            return book.worksheet(tab).get_all_records(value_render_option='UNFORMATTED_VALUE')
        except WorksheetNotFound:
            return []

    results = report(read(CAPTURES), published, logs, boxes, today, read(RESULTS))
    return {RESULTS: results, SUMMARY: summarize(results)} if results else {}
