"""Forward-only audit of the NBA selection gate; never supplies live picks."""
from collections import Counter, defaultdict

from nba_readiness import is_actionable_player, performance_eligibility, season_for_date, selection_key
from nba_rotation import PRIOR_SELECTION_POLICY, SELECTION_POLICY
from role_history import instant, norm
from workload_policy import number, trade_held

CAPTURES, RESULTS, SUMMARY = 'Quality_Captures', 'Quality_Results', 'Quality_Summary'
GROUPS = ('ACCEPTED', 'REJECTED', 'PRIOR_RULES')
COMPARISONS = {
    SELECTION_POLICY: ('V6|', 'V6 vs V5'),
    PRIOR_SELECTION_POLICY: ('V5|', 'V5 vs V4'),
    'qualified-ev-workload-gated-v4': ('V4|', 'V4 vs V3'),
    'qualified-ev-workload-gated-v3': ('', 'V3 vs V2'),
}
FIELDS = ('KEY', 'GROUP', 'REASON', 'DATE', 'RUN_ID', 'CAPTURED_AT', 'EVENT_ID', 'COMMENCE_TIME',
          'player', 'team', 'opponent', 'prop_type', 'lean', 'line', 'BOOK', 'ODDS', 'QUOTE_TIME',
          'BOARD_RANK', 'PUBLICATION_ID', 'MODEL_EV_PCT', 'WORKLOAD_POLICY', 'WORKLOAD_STATUS',
          'WORKLOAD_REASON', 'WORKLOAD_CONTEXT', 'WORKLOAD_BASELINE_SINCE', 'PRIOR_WORKLOAD',
          'LINEUP_CONFIDENCE', 'SELECTION_POLICY')


def sample_key(row):
    # One first quote per group, not another observation after every refresh.
    prefix = COMPARISONS[row['SELECTION_POLICY']][0]
    return prefix + '|'.join([row['GROUP'], row['DATE'], str(row['EVENT_ID']), norm(row['player']),
                     row['prop_type'], row['lean']])


def valid(row):
    proposed = dict(row, MARKET_VALIDATED=True, PUBLISHED_AT_UTC=row['CAPTURED_AT'])
    return (row['GROUP'] in GROUPS and row['SELECTION_POLICY'] in COMPARISONS
            and row['KEY'] == sample_key(row) and row['RUN_ID']
            and row['team'] and row['opponent'] and row['team'] != row['opponent']
            and norm(row['player']) and row['prop_type']
            and performance_eligibility(proposed, season_for_date(row['DATE']))[0])


def snapshots(qualified, selected, published, prior, previous_workloads, roster, day, run_id, now, normalize):
    """Freeze actual board and prior-gate replay on the same market-validated nominations."""
    players = defaultdict(list)
    for player in roster:
        players[normalize(player['PLAYER_NAME'])].append(player)
    def quote(p):
        return (selection_key(dict(p, DATE=day), normalize), number(p['ODDS']), p['QUOTE_TIME'])
    selected_keys = {quote(p) for p in selected}
    prior_keys = {quote(p) for p in prior}
    published_keys = {quote(p) for p in published}
    not_published = selected_keys - published_keys
    inputs = []
    for pick in published:
        if not pick.get('PUBLICATION_ID') or pick['RUN_ID'] != run_id or pick['DATE'] != day:
            raise ValueError('Quality publication identity mismatch')
        inputs.append(('ACCEPTED', 'BOTH' if quote(pick) in prior_keys else 'V6_ONLY', pick, pick['rank']))
    for pick in qualified:
        if quote(pick) in selected_keys:
            # A failed or expired publication is not a workload rejection.
            continue
        reason = 'WORKLOAD' if pick['RECOMMENDATION_STATUS'] == 'RESEARCH_ONLY' else 'DIVERSITY_CAP'
        if trade_held(pick):
            reason = 'TRADE_HOLD'
        inputs.append(('REJECTED', reason, pick, ''))
    for rank, pick in enumerate(prior, 1):
        if quote(pick) in not_published:
            continue  # A failed publication is not a policy difference.
        inputs.append(('PRIOR_RULES', 'BOTH' if quote(pick) in published_keys else 'V5_ONLY', pick, rank))

    rows = []
    for group, reason, pick, rank in inputs:
        name = normalize(pick['player'])
        if len(players[name]) != 1:
            raise ValueError('Ambiguous quality roster identity')
        player = players[name][0]
        if not is_actionable_player(player, now):
            continue
        confidence = player.get('LINEUP_CONFIDENCE', '')
        row = {key: pick.get(key, '') for key in FIELDS}
        row.update(GROUP=group, REASON=reason, DATE=day, RUN_ID=run_id, CAPTURED_AT=now.isoformat(),
                   team=player['CURRENT_TEAM'], opponent=player['TONIGHT_OPP'], BOARD_RANK=rank,
                   PUBLICATION_ID=pick['PUBLICATION_ID'] if group == 'ACCEPTED' else '',
                   PRIOR_WORKLOAD=previous_workloads.get(name, {}).get('WORKLOAD_STATUS', 'UNKNOWN'),
                   LINEUP_CONFIDENCE=confidence, SELECTION_POLICY=SELECTION_POLICY)
        row['KEY'] = sample_key(row)
        if valid(row):
            rows.append(row)
    return rows


def append(book, rows):
    import gspread
    try:
        sheet = book.worksheet(CAPTURES)
    except gspread.exceptions.WorksheetNotFound:
        sheet = book.add_worksheet(title=CAPTURES, rows=100, cols=len(FIELDS))
        sheet.update(range_name='A1', values=[list(FIELDS)], value_input_option='RAW')
    if sheet.row_values(1) != list(FIELDS):
        raise ValueError('Unexpected quality capture headers')
    existing = set(sheet.col_values(1))
    new = []
    for row in rows:
        if row['KEY'] not in existing:
            new.append([row[k] for k in FIELDS])
            existing.add(row['KEY'])
    if new:
        sheet.append_rows(new, value_input_option='RAW')
        if not {row[0] for row in new}.issubset(sheet.col_values(1)):
            raise RuntimeError('Quality capture readback failed')
    return len(new)


def _settle(row, actual):
    line, odds = float(row['line']), float(row['ODDS'])
    if actual == line:
        return 'PUSH', 0.
    if (actual > line) == (row['lean'] == 'OVER'):
        return 'YES', 100 / abs(odds) if odds < 0 else odds / 100
    return 'NO', -1.


def previous_results(book):
    import gspread
    try:
        return book.worksheet(RESULTS).get_all_records()
    except gspread.exceptions.WorksheetNotFound:
        return []


def report(captures, logs, published, today, boxes=(), previous=()):
    """Use verified published grades or unique played logs. Missing is never a loss."""
    def player_game(r):
        return (str(r.get('GAME_DATE', ''))[:10], r.get('TEAM_ABBREVIATION'),
                r.get('GAME_OPP'), norm(r.get('PLAYER_NAME')))

    by_game, finals, receipts = defaultdict(list), defaultdict(list), defaultdict(list)
    for log in logs:
        by_game[player_game(log)].append(log)
    for box in boxes:
        if box.get('FINAL'):
            finals[player_game(box)].append(box)
    for pick in published:
        if pick.get('publication_cohort') == 'VERIFIED_PREGAME_FEED':
            receipts[pick.get('PUBLICATION_ID')].append(pick)

    saved = {r['KEY']: r for r in previous if r.get('SOURCE') == 'FINAL_BOX'}
    results, seen = [], set()
    for row in captures:
        if not valid(row) or row['KEY'] in seen:
            raise ValueError('Invalid or duplicate quality capture')
        seen.add(row['KEY'])
        result = dict(row, HIT='PENDING', ACTUAL_STAT='', NET_UNITS='', SOURCE='')
        results.append(result)
        if row['DATE'] >= today:
            continue
        if row['GROUP'] == 'ACCEPTED':
            matches = receipts[row['PUBLICATION_ID']]
            if len(matches) != 1:
                result['SOURCE'] = 'UNVERIFIED_PUBLICATION'
                continue
            pick = matches[0]
            if (selection_key(pick, norm) != selection_key(row, norm)
                    or number(pick['ODDS']) != number(row['ODDS'])
                    or any(pick[k] != row[k] for k in ('RUN_ID', 'team', 'opponent', 'QUOTE_TIME'))):
                raise ValueError('Quality capture does not match publication')
            result['SOURCE'] = 'DAILY_PICKS'
            if pick.get('HIT') == 'DNP':
                result['HIT'] = 'DNP'
                continue
            actual = number(pick.get('ACTUAL_STAT'))
            if actual is None or pick.get('HIT') not in {'YES', 'NO', 'PUSH'}:
                continue
            if _settle(row, actual)[0] != pick['HIT']:
                raise ValueError('Quality outcome conflicts with published grade')
        else:
            key = (row['DATE'], row['team'], row['opponent'], norm(row['player']))
            matches = finals.get(key) or by_game.get(key, [])
            # The grader only refetches recent final boxes. Keep already
            # verified evidence for this exact capture, never a different price.
            old = saved.get(row['KEY'])
            if not matches and old and all(row.get(k) == old.get(k) for k in
                    ('RUN_ID','CAPTURED_AT','team','opponent','line','ODDS','BOOK','QUOTE_TIME')):
                if old['HIT'] == 'DNP':
                    result.update(HIT='DNP', SOURCE='FINAL_BOX')
                elif old['HIT'] in ('YES', 'NO', 'PUSH') and number(old.get('ACTUAL_STAT')) is not None:
                    actual = number(old['ACTUAL_STAT'])
                    hit, net = _settle(row, actual)
                    result.update(HIT=hit, ACTUAL_STAT=actual, NET_UNITS=net, SOURCE='FINAL_BOX')
                continue
            if len(matches) != 1:
                continue
            box = matches[0]
            result['SOURCE'] = 'FINAL_BOX' if key in finals else 'PLAYER_STATS'
            if box.get('DNP') is True:
                result['HIT'] = 'DNP'
                continue
            actual = number(box.get(row['prop_type']))
            if actual is None or (number(box.get('MIN')) or 0) <= 0:
                continue
        result['ACTUAL_STAT'] = actual
        result['HIT'], result['NET_UNITS'] = _settle(row, actual)

    summary = []
    def summarize(group, dimension, label, rows):
        counts = Counter(r['HIT'] for r in rows)
        decisive = counts['YES'] + counts['NO']
        settled = decisive + counts['PUSH']
        net = sum(r['NET_UNITS'] for r in rows if r['NET_UNITS'] != '')
        summary.append(dict(GROUP=group, DIMENSION=dimension, SEGMENT=label, PICKS=len(rows),
                            SLATES=len({r['DATE'] for r in rows}), WINS=counts['YES'], LOSSES=counts['NO'],
                            PUSHES=counts['PUSH'], PENDING=counts['PENDING'], DNP=counts['DNP'],
                            HIT_PCT=100*counts['YES']/decisive if decisive else '',
                            NET_UNITS=net, ROI_PCT=100*net/settled if settled else '',
                            NOTE='First price per group. Groups may overlap. Only ACCEPTED was published.',
                            COMPARISON=comparison))

    def summarize_group(group, rows):
        summarize(group, 'ALL', 'ALL', rows)
        for side in ('OVER', 'UNDER'):
            side_rows = [r for r in rows if r['lean'] == side]
            summarize(group, 'lean', side, side_rows)
            if comparison != 'V3 vs V2':
                for reason in sorted({r['REASON'] for r in side_rows}):
                    summarize(group, side, reason, [r for r in side_rows if r['REASON'] == reason])
        for dimension in ('REASON', 'WORKLOAD_STATUS', 'prop_type'):
            for label in sorted({r[dimension] for r in rows}):
                summarize(group, dimension, label, [r for r in rows if r[dimension] == label])
        if group == 'ACCEPTED':
            for ranks, low, high in [('1-3', 1, 3), ('4-7', 4, 7), ('8+', 8, float('inf'))]:
                summarize(group, 'BOARD_RANK', ranks, [r for r in rows if low <= (number(r['BOARD_RANK']) or 0) <= high])
            summarize(group, 'UNDER', 'REOPENED', [r for r in rows if r['lean'] == 'UNDER'
                                                  and r['PRIOR_WORKLOAD'] != 'STABLE'])
    for policy, (_, comparison) in COMPARISONS.items():
        cohort = [r for r in results if r['SELECTION_POLICY'] == policy]
        if cohort:
            for group in GROUPS:
                summarize_group(group, [r for r in cohort if r['GROUP'] == group])
    return results, summary
