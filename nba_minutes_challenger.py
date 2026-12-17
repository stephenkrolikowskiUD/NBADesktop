"""Prospective shadow study. Never returns candidates to the live selector."""
from collections import defaultdict
from datetime import datetime
import re
from statistics import mean, pstdev

from nba_readiness import side_estimates
from nba_role_audit import name, number

POLICY = 'minutes-shadow-v1'


def player_id(value):
    # Sheets can read the same ID as 203932, 203932.0 or "203932.0".
    # Negative IDs are ESPN fallbacks; never drop the sign or round a fraction.
    match = re.fullmatch(r'(-?\d+)(?:\.0+)?', str(value).strip())
    return str(int(match[1])) if match and int(match[1]) else ''


def instant(value):
    try:
        result = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return result if result.tzinfo else None
    except ValueError:
        return None


def capture(payload):
    """Freeze both estimates before tipoff; H2H never changes either estimate."""
    stamp = instant(payload.get('captured_at'))
    day = payload['slate_date']
    contexts = {name(r.get('PLAYER_NAME')): r for r in payload['player_context']}
    output = []
    for candidate in payload['candidates']:
        start, quote = instant(candidate.get('commence_time')), instant(candidate.get('quote_time'))
        if not stamp or not start or not quote or not quote <= stamp < start:
            continue
        context = contexts.get(name(candidate['player']), {})
        team = context.get('TEAM_ABBREVIATION')
        opponent = context.get('TONIGHT_OPP')
        metric = candidate['metric']
        history = {}
        for row in candidate['history']:
            date = str(row.get('GAME_DATE', ''))[:10]
            minutes, value = number(row.get('MIN')), number(row.get(metric))
            if (date and date < day and minutes is not None and minutes > 0
                    and value is not None and row.get('TEAM_ABBREVIATION') == team
                    and row.get('SEASON') == context.get('ANALYSIS_SEASON')):
                history.setdefault(date, row)
        rows = [history[k] for k in sorted(history, reverse=True)][:10]
        ids = {player_id(r.get('PLAYER_ID')) for r in rows}
        if len(rows) < 5 or len(ids) != 1 or '' in ids or not team or not opponent:
            continue
        minutes = [float(r['MIN']) for r in rows]
        # Fixed heuristic, not fitted to outcomes or claimed as a calibrated interval.
        expected = .5 * mean(minutes[:3]) + .5 * mean(minutes)
        spread = max(3., pstdev(minutes))
        adjusted = [float(r[metric]) / float(r['MIN']) * expected for r in rows]
        estimates = side_estimates(adjusted, candidate['line'], candidate['over_odds'],
                                   candidate['under_odds'], candidate['reliability'])
        if 'OVER' not in estimates:
            continue
        h2h = [r for r in history.values() if r.get('GAME_OPP') == opponent]
        workload = candidate.get('workload', {})
        base = candidate['estimates']['OVER']
        challenger = estimates['OVER']
        floor = 8 if metric == 'PRA' else 5
        output.append({
            'POLICY': POLICY, 'MODE': 'OBSERVATION_ONLY', 'DATE': day,
            'RUN_ID': payload['run_id'], 'CAPTURED_AT': stamp.isoformat(),
            'QUOTE_TIME': quote.isoformat(), 'COMMENCE_TIME': start.isoformat(),
            'EVENT_ID': candidate.get('event_id', ''), 'PLAYER_ID': next(iter(ids)),
            'PLAYER': candidate['player'], 'TEAM': team, 'OPPONENT': opponent,
            'METRIC': metric, 'LINE': candidate['line'], 'ODDS': candidate['over_odds'],
            'BOOK': candidate['book'], 'HISTORY_N': len(rows),
            'EXPECTED_MIN': expected, 'RECENT_MIN': mean(minutes[:3]),
            'MIN_LOW': max(0, expected-spread), 'MIN_HIGH': expected+spread,
            'WORKLOAD_STATUS': workload.get('WORKLOAD_STATUS', 'UNKNOWN'),
            'WORKLOAD_REASON': workload.get('WORKLOAD_REASON', ''),
            'BASE_PROB': base['probability'], 'BASE_EV': base['ev'],
            'SHADOW_PROB': challenger['probability'], 'SHADOW_EV': challenger['ev'],
            'BASE_ELIGIBLE': base['ev'] >= floor and base['edge'] > 0,
            'SHADOW_ELIGIBLE': challenger['ev'] >= floor and challenger['edge'] > 0,
            'H2H_N': len(h2h), 'H2H_DATES': ','.join(sorted(str(r['GAME_DATE'])[:10] for r in h2h)),
            'H2H_AVG': mean(float(r[metric]) for r in h2h) if h2h else '',
            'H2H_MIN': mean(float(r['MIN']) for r in h2h) if h2h else '',
            'H2H_SCOPE': 'same team and analysis season; role comparability unverified',
        })
    return output


def merge_history(existing, incoming):
    """Keep first capture immutable, including on a repeated run."""
    def key(row):
        return tuple(player_id(row.get(k)) if k == 'PLAYER_ID' else str(row.get(k, '')) for k in
                     ('POLICY', 'DATE', 'EVENT_ID', 'RUN_ID', 'PLAYER_ID', 'METRIC', 'BOOK'))

    # Older snapshots may share a restamped RUN_ID. Never collapse saved rows.
    result = list(existing)
    seen = {key(row) for row in existing}
    for row in incoming:
        identity = key(row)
        if identity not in seen:
            result.append(row)
            seen.add(identity)
    return result


def append_history(ws, incoming, season, clean):
    """Append only new observations; snapshot writers restamp the entire sheet."""
    values = ws.get_all_values()
    headers = list(values[0]) if values else []
    if values and (not {'DATE', 'RUN_ID', 'PLAYER_ID', 'METRIC'} <= set(headers)
                   or len(set(headers)) != len(headers)):
        raise ValueError('Unexpected minutes history header')
    existing = [dict(zip(headers, row)) for row in values[1:]]
    new = merge_history(existing, incoming)[len(existing):]
    if not new:
        return
    rows = [dict(row, SLATE_DATE=row['DATE'], SEASON=season) for row in new]
    columns = headers + [k for k in rows[0] if k not in headers]
    if columns != headers:
        if len(columns) > ws.col_count:
            ws.add_cols(len(columns) - ws.col_count)
        ws.update(range_name='A1', values=[columns], value_input_option='RAW')
    ws.append_rows([[clean(row.get(k, '')) for k in columns] for row in rows],
                   value_input_option='RAW')


def report(history, logs, today):
    """One earliest eligible snapshot per player/event/market, not per refresh."""
    selected = {}
    for row in sorted(history, key=lambda r: str(r.get('CAPTURED_AT', ''))):
        stamp, start, quote = (instant(row.get(k)) for k in ('CAPTURED_AT', 'COMMENCE_TIME', 'QUOTE_TIME'))
        if row.get('POLICY') != POLICY or not stamp or not start or not quote or not quote <= stamp < start:
            continue
        identity = player_id(row.get('PLAYER_ID'))
        key = (row['DATE'], identity or ('unknown', row.get('PLAYER')), row['METRIC'], row.get('EVENT_ID', ''))
        selected.setdefault(key, row)
    index = defaultdict(list)
    for log in logs:
        identity = player_id(log.get('PLAYER_ID'))
        if identity:
            index[(identity, str(log.get('GAME_DATE'))[:10], log.get('TEAM_ABBREVIATION'))].append(log)
    results = []
    for original in selected.values():
        row = dict(original, STATUS='PENDING_OR_MISSING', ACTUAL_MIN='', ACTUAL_STAT='', NET_UNITS='', MIN_ERROR='')
        matches = [log for log in index[(player_id(row['PLAYER_ID']), row['DATE'], row['TEAM'])]
                   if log.get('GAME_OPP') == row['OPPONENT']]
        if row['DATE'] < today and len(matches) == 1:
            log = matches[0]
            minutes, actual = number(log.get('MIN')), number(log.get(row['METRIC']))
            if minutes is not None and minutes > 0 and actual is not None:
                odds, line = float(row['ODDS']), float(row['LINE'])
                if odds == 0:
                    continue
                net = (100/abs(odds) if odds < 0 else odds/100) if actual > line else (-1 if actual < line else 0)
                row.update(STATUS='BOX_SCORE_OBSERVED', ACTUAL_MIN=minutes, ACTUAL_STAT=actual,
                           NET_UNITS=net, MIN_ERROR=minutes-float(row['EXPECTED_MIN']))
        results.append(row)
    summary = []
    for label, field in [('ALL_TRACKED', None), ('BASE_OVER', 'BASE_ELIGIBLE'), ('SHADOW_OVER', 'SHADOW_ELIGIBLE')]:
        group = [r for r in results if field is None or str(r.get(field)).lower() == 'true']
        settled = [r for r in group if r['STATUS'] == 'BOX_SCORE_OBSERVED']
        n = len(settled)
        summary.append({'POLICY': POLICY, 'MODE': 'OBSERVATION_ONLY', 'GROUP': label,
                        'TRACKED': len(group), 'OBSERVED': n, 'PENDING_OR_MISSING': len(group)-n,
                        'NET_UNITS': sum(r['NET_UNITS'] for r in settled),
                        'ROI_PCT': 100*sum(r['NET_UNITS'] for r in settled)/n if n else '',
                        'MIN_MAE': mean(abs(r['MIN_ERROR']) for r in settled) if n else '',
                        'NOTE': 'Hypothetical overs; correlated props; missing box scores are not DNPs. H2H descriptive only.'})
    return results, summary
