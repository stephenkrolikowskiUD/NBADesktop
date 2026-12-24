"""Observation only: grade the fixed Dec 22 lineup holds, never the live board."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from statistics import mean

from nba_lineup_recovery import DETAIL, MISSING, POLICY
from nba_readiness import box_metrics, season_for_date
from nba_workload_v7 import grade_quotes
from role_history import norm
from workload_policy import number

DAY = '2026-12-22'
RUN = 'd1a212036cac49139192cbac09e38437'
RESULTS = 'Held_Lowers_Results'
SUMMARY = 'Held_Lowers_Summary'
MODE = 'OBSERVATION_ONLY'
# Matching V8 snapshot: Lineup_Recovery stores the event in KEY but not the start or opponent.
GAMES = {
    'd21907eacb8c50d2d52ce084bc76c9e6': (('WAS', 'TOR'), '2026-12-23T00:10:00Z'),
    'e7cb4b3b5396a6dc9d3a7a3507fde0c9': (('OKC', 'DET'), '2026-12-23T01:10:00Z'),
}
FINGERPRINT = 'da378785766ef93085634b5f9e495d14fbad9a016c3d1d5cd57cf154ac739706'
FIELDS = ('player', 'team', 'opponent', 'prop_type', 'lean', 'line', 'ODDS', 'BOOK',
          'DATE', 'RUN_ID', 'EVENT_ID', 'QUOTE_TIME', 'CAPTURED_AT', 'COMMENCE_TIME',
          'BASE_CHECK', 'REPLAY_CHECK', 'SCOPE', 'POLICY', 'MODE', 'KEY')


def fingerprint(rows):
    quotes = sorted((r['KEY'], r['TEAM'], r['BOOK'], float(r['LINE']), float(r['ODDS']),
                     r['QUOTE_TIME'], r['CAPTURED_AT']) for r in rows)
    return sha256(json.dumps(quotes).encode()).hexdigest()


def cohort(history):
    rows = [r for r in history if r['RUN_ID'] == RUN and r['SCOPE'] == 'SCREEN' and r['SIDE'] == 'UNDER']
    if len(rows) != 15 or fingerprint(rows) != FINGERPRINT:
        raise ValueError('Original 15 lineup holds missing or changed; retaining previous results')
    captures = []
    for r in rows:
        run, policy, scope, day, event, player, prop, side = r['KEY'].split('|')
        if ((run, policy, scope, day, player, prop, side) !=
                (RUN, 'v8-prop-workload-shadow-1', 'SCREEN', DAY, norm(r['PLAYER']), r['MARKET'], 'UNDER')
                or r['DATE'] != DAY or r['MODE'] != MODE or r['POLICY'] != POLICY
                or r['BASE_CHECK'] != MISSING or r['REPLAY_CHECK'] != MISSING
                or any(str(r[k]).upper() != 'FALSE' for k in ('RECOVERED', 'PASSED_V8'))):
            raise ValueError('Inconsistent held quote')
        teams, start = GAMES[event]
        opponent, = set(teams) - {r['TEAM']}
        captures.append(dict(r, KEY=r['KEY'].split('|', 1)[1], POLICY=policy,
                             player=r['PLAYER'], team=r['TEAM'], opponent=opponent,
                             prop_type=prop, lean=side, line=float(r['LINE']), ODDS=float(r['ODDS']),
                             COMMENCE_TIME=start, EVENT_ID=event))
    return captures


def prior_minutes(logs, captures, slate=DAY):
    """Last five same-team appearances before the slate, not a projected role."""
    targets = {(r['team'], norm(r['player'])) for r in captures}
    games = defaultdict(dict)
    season = season_for_date(slate)
    for row in logs:
        key = row.get('TEAM_ABBREVIATION'), norm(row.get('PLAYER_NAME'))
        day = str(row.get('GAME_DATE', ''))[:10]
        if key not in targets or not day or day >= slate or row.get('SEASON') != season:
            continue
        minutes = number(row.get('MIN'))
        if minutes and minutes > 0:
            games[key][day] = minutes if day not in games[key] else None
    baseline = {}
    for key, dates in games.items():
        sample = [dates[d] for d in sorted(dates, reverse=True)[:5]]
        if len(sample) == 5 and None not in sample:
            baseline[key] = round(mean(sample), 2)
    return baseline


def report(captures, logs, boxes, today, previous=()):
    # A log is useful for historical minutes, not proof that the target game is final.
    saved = [r for r in previous if r['HIT'] == 'DNP' or
             (r['HIT'] in ('YES', 'NO', 'PUSH') and (number(r['ACTUAL_MIN']) or 0) > 0
              and number(r['ACTUAL_STAT']) is not None)]
    results = grade_quotes(captures, (), boxes, (), today, saved, FIELDS,
                           lambda r: r['RUN_ID'] == RUN, lambda r: False,
                           actuals=lambda game: {}, scopes=('SCREEN',))
    baseline = prior_minutes(logs, captures)
    prior = {r['KEY']: r for r in previous if r['RUN_ID'] == RUN}
    players = defaultdict(list)
    for row in results:
        key = row['team'], norm(row['player'])
        recent = number(prior.get(row['KEY'], {}).get('PRIOR_L5_MIN'))
        if recent is None:
            recent = baseline.get(key)
        minutes = number(row['ACTUAL_MIN'])
        row['PRIOR_L5_MIN'] = recent if recent is not None else ''
        row['MIN_CHANGE'] = round(minutes - recent, 2) if minutes is not None and recent is not None else ''
        row['HOLD_DELTA_UNITS'] = -row['NET_UNITS'] if row['NET_UNITS'] != '' else ''
        players[key].append(row)
    return results, [summary(results, True)] + [summary(group) for group in players.values()]


def summary(rows, total=False):
    first = rows[0]
    counts = Counter(r['HIT'] for r in rows)
    decided = counts['YES'] + counts['NO']
    settled = decided + counts['PUSH']
    net = sum(r['NET_UNITS'] for r in rows if r['NET_UNITS'] != '')
    return dict(PLAYER='ALL' if total else first['player'], TEAM='' if total else first['team'],
                PLAYERS=len({(r['team'], r['player']) for r in rows}), MARKETS=len(rows),
                PRIOR_L5_MIN='' if total else first['PRIOR_L5_MIN'],
                ACTUAL_MIN='' if total else first['ACTUAL_MIN'], MIN_CHANGE='' if total else first['MIN_CHANGE'],
                WINS=counts['YES'], LOSSES=counts['NO'], PUSHES=counts['PUSH'], DNP=counts['DNP'],
                PENDING=counts['PENDING'], SETTLED=settled, HIT_PCT=round(100*counts['YES']/decided, 8) if decided else '',
                NET_UNITS=round(net, 8) if settled else '', ROI_PCT=round(100*net/settled, 8) if settled else '',
                HOLD_DELTA_UNITS=round(-net, 8) if settled else '', DATE=DAY, RUN_ID=RUN, MODE=MODE,
                NOTE='Hypothetical lowers, 1 unit each. Positive hold delta = losses avoided. Props overlap.')


def run(book, logs, fetched, today, fetch, warn):
    """Reuse the grader's date fetch. Retry independently when live grading moves on."""
    import gspread

    def read(tab):
        try:
            return book.worksheet(tab).get_all_records(value_render_option='UNFORMATTED_VALUE')
        except gspread.exceptions.WorksheetNotFound:
            return []

    previous = read(RESULTS)
    complete = len(previous) == 15 and len({r['KEY'] for r in previous}) == 15 and all(
            r['RUN_ID'] == RUN and r['SOURCE'] == 'FINAL_BOX' and r['HIT'] in ('YES','NO','PUSH','DNP')
            for r in previous)
    if DAY not in fetched and complete:
        totals = read(SUMMARY)
        if len(totals) == 6 and totals[0] == summary(previous, True):
            return {}

    captures = cohort(read(DETAIL))
    boxes = fetched.get(DAY, [])
    if DAY < today and DAY not in fetched and not complete:
        issues = []
        boxes = fetch(DAY, on_error=issues.append)
        if issues:
            warn(f'Held lowers: {len(issues)} incomplete final box records')
    results, totals = report(captures, logs, [box_metrics(b) for b in boxes], today, previous)
    return {RESULTS: results, SUMMARY: totals}
