"""Paired returns for unresolved lineup holds. No output enters the selector."""
from collections import Counter, defaultdict

import nba_held_lowers as original
import nba_lineup_recovery as recovery
import nba_minutes_challenger as minutes
import nba_workload_v7 as v7
import nba_workload_v8 as v8
from nba_quality_study import _settle
from nba_readiness import box_metrics, finite_odds_probability
from role_history import instant, norm
from workload_policy import number

POLICY = 'nba-held-sides-v1'
CAPTURES = 'Held_Sides_Captures'
RESULTS = 'Held_Sides_Results'
SUMMARY = 'Held_Sides_Summary'
FIELDS = ('KEY', 'DATE', 'player', 'team', 'opponent', 'prop_type', 'line', 'BOOK',
          'ODDS', 'OVER_ODDS', 'PAIR_STATUS', 'EVENT_ID', 'QUOTE_TIME', 'CAPTURED_AT',
          'COMMENCE_TIME', 'RUN_ID', 'lean', 'SCOPE', 'POLICY', 'MODE')


def pair(row, odds):
    odds = [number(o) for o in odds]
    valid = len(odds) == 1 and finite_odds_probability(odds[0]) is not None
    return dict(row, OVER_ODDS=odds[0] if valid else '',
                PAIR_STATUS='PAIRED' if valid else 'AMBIGUOUS' if len(odds) > 1 else 'MISSING')


def capture(checks, current, candidates, normalize):
    """Use only this engine run's two-sided market; no new odds request."""
    pool = defaultdict(list)
    for c in candidates:
        key = (normalize(c['player']), c['metric'], number(c['line']), c['book'], c['event_id'],
               instant(c['quote_time']), instant(c['commence_time']), number(c['under_odds']))
        pool[key].append(c.get('over_odds'))
    held = {r['KEY']: r for r in checks
            if r['POLICY'] == recovery.POLICY and r['MODE'] == original.MODE
            and r['SCOPE'] == 'SCREEN' and r['SIDE'] == 'UNDER'
            and recovery.MISSING in r['REPLAY_CHECK'].split('; ')
            and not r['RECOVERED'] and not r['PASSED_V8']}
    output = {}
    for r in current:
        check = held.get(r['RUN_ID'] + '|' + r['KEY'])
        if not check or r['SCOPE'] != 'SCREEN' or r['lean'] != 'UNDER':
            continue
        if any(r[k] != 'NO' for k in ('V6_PICK', 'V7_PICK', 'V8_PICK')):
            continue
        if (r['MODE'] != original.MODE or r['POLICY'] != v8.STUDY or not v7._market_ok(r)
                or r['KEY'] != v7._key(r) or recovery.MISSING not in r['V8_CHECK'].split('; ')
                or any(check[k] != r[k] for k in ('RUN_ID','DATE','BOOK','ODDS','QUOTE_TIME','CAPTURED_AT'))
                or check['LINE'] != r['line'] or check['TEAM'] != r['team']):
            raise ValueError('Inconsistent lineup hold')
        key = (normalize(r['player']), r['prop_type'], number(r['line']), r['BOOK'], r['EVENT_ID'],
               instant(r['QUOTE_TIME']), instant(r['COMMENCE_TIME']), number(r['ODDS']))
        item = pair(dict(r, POLICY=POLICY), pool[key])
        item['KEY'] = v7._key(item)
        if item['KEY'] in output:
            raise ValueError('Duplicate held market in one snapshot')
        output[item['KEY']] = {k: item[k] for k in FIELDS}
    return list(output.values())


def historical(results, history):
    """The original 15 predate the paired writer. Minutes history stored OVER odds."""
    frozen = [dict(r, KEY=r['RUN_ID']+'|'+r['KEY'], TEAM=r['team'], LINE=r['line']) for r in results]
    if len(results) != 15 or original.fingerprint(frozen) != original.FINGERPRINT:
        raise ValueError('Original held market fingerprint changed')
    pool = defaultdict(list)
    for q in history:
        if (q.get('RUN_ID') != original.RUN or q.get('DATE') != original.DAY
                or q.get('POLICY') != minutes.POLICY or q.get('MODE') != original.MODE):
            continue
        stamp, quote, start = (instant(q[k]) for k in ('CAPTURED_AT','QUOTE_TIME','COMMENCE_TIME'))
        if stamp and quote and start and quote <= stamp < start:
            key = (q['EVENT_ID'], norm(q['PLAYER']), q['TEAM'], q['OPPONENT'], q['METRIC'],
                   number(q['LINE']), q['BOOK'], quote, start)
            pool[key].append(q['ODDS'])
    rows = []
    for r in results:
        if (r['KEY'] != v7._key(r) or r['lean'] != 'UNDER' or r['MODE'] != original.MODE
                or r['RUN_ID'] != original.RUN or not v7._market_ok(r)):
            raise ValueError('Invalid original held result')
        key = (r['EVENT_ID'], norm(r['player']), r['team'], r['opponent'], r['prop_type'],
               number(r['line']), r['BOOK'], instant(r['QUOTE_TIME']), instant(r['COMMENCE_TIME']))
        rows.append(paired_result(pair(r, pool[key]), 'ORIGINAL_15'))
    return rows


def paired_result(r, cohort):
    row = {k: r[k] for k in FIELDS}
    row.update(COHORT=cohort, SOURCE=r['SOURCE'], ACTUAL_STAT=r['ACTUAL_STAT'], ACTUAL_MIN=r['ACTUAL_MIN'],
               PRIOR_L5_MIN=r['PRIOR_L5_MIN'], MIN_CHANGE=r['MIN_CHANGE'], UNDER_ODDS=r['ODDS'],
               OVER_HIT=r['HIT'], UNDER_HIT=r['HIT'], OVER_NET_UNITS='', UNDER_NET_UNITS='')
    if r['HIT'] in ('PENDING', 'DNP'):
        return row
    actual = number(r['ACTUAL_STAT'])
    if actual is None or r['SOURCE'] != 'FINAL_BOX' or (number(r['ACTUAL_MIN']) or 0) <= 0:
        raise ValueError('Missing final held result')
    hit, net = _settle(r, actual)
    if hit != r['HIT']:
        raise ValueError('Held grade conflicts with box')
    if r['PAIR_STATUS'] == 'PAIRED':
        if finite_odds_probability(r['OVER_ODDS']) is None:
            raise ValueError('Invalid captured over price')
        row['OVER_HIT'], row['OVER_NET_UNITS'] = _settle(dict(r, lean='OVER', ODDS=r['OVER_ODDS']), actual)
        row['UNDER_NET_UNITS'] = net
    else:
        row['OVER_HIT'] = {'YES':'NO', 'NO':'YES', 'PUSH':'PUSH'}[hit]
    return row


def summarize(results):
    groups = defaultdict(list)
    for row in results:
        groups[row['COHORT'], 'ALL'].append(row)
        if row['COHORT'] == 'FORWARD':
            groups['FORWARD', row['DATE']].append(row)
    output = []
    for (cohort, day), rows in groups.items():
        priced = [r for r in rows if r['PAIR_STATUS'] == 'PAIRED']
        for side in ('OVER', 'UNDER'):
            counts = Counter(r[side+'_HIT'] for r in priced)
            decided = counts['YES'] + counts['NO']
            n = decided + counts['PUSH']
            net = sum(r[side+'_NET_UNITS'] for r in priced if r[side+'_NET_UNITS'] != '')
            output.append(dict(COHORT=cohort, DATE=day, SIDE=side, MARKETS=len(rows), PAIRED=len(priced),
                               UNPAIRED=len(rows)-len(priced), SLATES=len({r['DATE'] for r in priced}),
                               PLAYER_GAMES=len({(r['EVENT_ID'], r['team'], r['player']) for r in priced}),
                               WINS=counts['YES'], LOSSES=counts['NO'], PUSHES=counts['PUSH'],
                               DNP=counts['DNP'], PENDING=counts['PENDING'], SETTLED=n,
                               HIT_PCT=100*counts['YES']/decided if decided else '',
                               NET_UNITS=net if n else '', ROI_PCT=100*net/n if n else '',
                               POLICY=POLICY, MODE=original.MODE,
                               NOTE='Alternative sides, not additive. One unit per paired market. Holding = 0.'))
    return output


def forward(captures, previous, logs, fetched, today, fetch, warn):
    """Reuse verified finals and retry a bounded number of otherwise ungraded dates."""
    frozen = {r['KEY']: r for r in captures}
    saved = {}
    for row in previous:
        if row['COHORT'] != 'FORWARD':
            continue
        item = frozen.get(row['KEY'])
        if not item or any(row[k] != item[k] for k in FIELDS):
            raise ValueError('Missing or changed paired capture')
        if row['SOURCE'] == 'FINAL_BOX' and row['UNDER_HIT'] in ('YES','NO','PUSH','DNP'):
            saved[row['KEY']] = dict(row, HIT=row['UNDER_HIT'])
    dates = {r['DATE'] for r in captures if r['DATE'] < today}
    missing = {r['DATE'] for r in captures if r['DATE'] in dates and r['KEY'] not in saved}
    boxes = [box_metrics(b) for day in dates for b in fetched.get(day, [])]
    for day in sorted(missing - fetched.keys(), reverse=True)[:3]:
        try:
            issues = []
            boxes.extend(box_metrics(b) for b in fetch(day, on_error=issues.append))
            if issues:
                warn(f'Held sides: {len(issues)} incomplete final records on {day}')
        except Exception as error:
            warn(f'Held sides pending {day}: {type(error).__name__}')
    graded = v7.grade_quotes(captures, (), boxes, (), today, saved.values(), FIELDS,
                              lambda r: r['POLICY'] == POLICY and r['lean'] == 'UNDER'
                              and r['PAIR_STATUS'] in ('PAIRED','MISSING','AMBIGUOUS'),
                              lambda r: False, actuals=lambda game: {}, scopes=('SCREEN',))
    baselines = {r['KEY']: r['PRIOR_L5_MIN'] for r in previous if r['COHORT'] == 'FORWARD'}
    by_date = defaultdict(list)
    for row in graded:
        if number(baselines.get(row['KEY'])) is None:
            by_date[row['DATE']].append(row)
    for day, group in by_date.items():
        prior = original.prior_minutes(logs, group, day)
        for r in group:
            baselines[r['KEY']] = prior.get((r['team'], norm(r['player'])), '')
    for row in graded:
        row['PRIOR_L5_MIN'] = baselines[row['KEY']]
        actual, recent = number(row['ACTUAL_MIN']), number(row['PRIOR_L5_MIN'])
        row['MIN_CHANGE'] = round(actual-recent, 2) if actual is not None and recent is not None else ''
    return [paired_result(r, 'FORWARD') for r in graded]


def run(book, history, logs, fetched, today, fetch, warn):
    import gspread

    def read(tab):
        try:
            return book.worksheet(tab).get_all_records(value_render_option='UNFORMATTED_VALUE')
        except gspread.exceptions.WorksheetNotFound:
            return []

    previous = read(RESULTS)
    rows = forward(read(CAPTURES), previous, logs, fetched, today, fetch, warn)
    try:
        seed = historical(read(original.RESULTS), history)
        if any(r['PAIR_STATUS'] != 'PAIRED' for r in seed):
            raise ValueError('Missing historical pair')
        prices = {r['KEY']: r['OVER_ODDS'] for r in seed}
        if any(prices.get(r['KEY']) != r['OVER_ODDS'] for r in previous if r['COHORT'] == 'ORIGINAL_15'):
            raise ValueError('Changed historical over price')
    except (KeyError, TypeError, ValueError) as error:
        warn(f'Held sides: original study not refreshed: {error}')
        seed = [r for r in previous if r['COHORT'] == 'ORIGINAL_15']
    rows = seed + rows
    return {RESULTS: rows, SUMMARY: summarize(rows)} if rows else {}
