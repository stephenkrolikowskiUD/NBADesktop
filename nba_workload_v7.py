"""Forward-only NBA workload study. No decisions from this module feed live selection."""
from collections import Counter, defaultdict
from datetime import date
from statistics import mean

from nba_minutes_challenger import player_id
from nba_quality_study import _settle
from nba_readiness import (cap_qualified_picks, is_actionable_player, performance_eligibility,
                           qualify_model_picks, replace_sheet_values, season_for_date, selection_key)
from nba_role_audit import injury_expiry
from nba_rotation import POLICY, SELECTION_POLICY, lower_open, reconcile, release_open
from role_history import instant, names, norm
from workload_policy import flag, number, trade_held

CURRENT = 'Workload_V7_Current'
CAPTURES = 'Workload_V7_Captures'
RESULTS = 'Workload_V7_Results'
SUMMARY = 'Workload_V7_Summary'
LEGACY_STUDY = 'v7-workload-shadow-1'
STUDY = 'v7-workload-shadow-2'
MEASURES = ('RECENT_MIN', 'EARLIER_MIN', 'RECENT_OPP', 'EARLIER_OPP', 'RECENT_PER36',
            'EARLIER_PER36', 'MIN_SWINGS', 'OPP_SWINGS', 'MATCH_N', 'MATCH_MIN', 'OTHER_MIN',
            'MATCH_OPP', 'OTHER_OPP')
FIELDS = ('KEY', 'DATE', 'SCOPE', 'player', 'team', 'opponent', 'prop_type', 'lean', 'line',
          'ODDS', 'BOOK', 'DECISION', 'V6_RANK', 'V7_RANK', 'V6_WORKLOAD', 'TRADE_STATUS',
          'V7_LOWER_CHECK', 'MODEL_EV_PCT', 'RUN_ID', 'EVENT_ID', 'QUOTE_TIME', 'CAPTURED_AT',
          'COMMENCE_TIME', 'PUBLICATION_ID', 'POLICY', 'MODE') + MEASURES


def _volume(row):
    parts = [number(row.get(k)) for k in ('FGA', 'FTA', 'TOV')]
    if any(x is None or x < 0 for x in parts):
        return None
    return parts[0] + .44 * parts[1] + parts[2]


def _means(rows):
    minutes = mean(r['min'] for r in rows)
    volume = mean(r['opp'] for r in rows)
    return minutes, volume, 36 * volume / minutes


def _shift(a, b):
    return (abs(a[0]-b[0]) >= max(3, .15*b[0]) or
            abs(a[1]-b[1]) >= max(2, .25*b[1]) or
            abs(a[2]-b[2]) >= max(2, .25*b[2]))


def _trends(rows):
    """Measure the player even when today's teammates cannot be resolved."""
    recent, base = _means(rows[:3]), _means(rows[3:])
    window = rows[:8]
    mins = sum(abs(r['min']-base[0]) >= max(3, .15*base[0]) for r in window)
    opps = sum(abs(r['opp']-base[1]) >= max(2, .25*base[1]) for r in window)
    metrics = dict(RECENT_MIN=recent[0], EARLIER_MIN=base[0], RECENT_OPP=recent[1],
                   EARLIER_OPP=base[1], RECENT_PER36=recent[2], EARLIER_PER36=base[2],
                   MIN_SWINGS=mins, OPP_SWINGS=opps)
    reasons = []
    if _shift(recent, base):
        reasons.append('LONG_SHIFT')
    if _shift(recent, _means(rows[3:8])):
        reasons.append('SHORT_SHIFT')
    if mins > 2 or opps > 2:
        reasons.append('VOLATILE')
    return reasons, metrics


def measure(rows, absent, holds=()):
    """Thirteen verified appearances, newest first. Never infer a match from unknown outs."""
    reasons, metrics = _trends(rows)
    if holds:
        return '; '.join([*holds, *reasons]), metrics
    window = rows[:8]
    same = [r for r in window if r['outs'] == absent]
    other = [r for r in window if r['outs'] != absent]
    a = _means(same) if same else ('', '', '')
    b = _means(other) if other else ('', '', '')
    metrics.update(MATCH_N=len(same), MATCH_MIN=a[0], OTHER_MIN=b[0], MATCH_OPP=a[1], OTHER_OPP=b[1])
    if len(same) < 3:
        reasons.append('FEW_MATCHES')
    elif len(other) >= 2 and _shift(a, b):
        reasons.append('CONTEXT_SHIFT')
    # Offsetting lineup changes can mask a single teammate's impact.
    for teammate in sorted(set.union(absent, *(r['outs'] for r in window))):
        out = [r for r in window if teammate in r['outs']]
        active = [r for r in window if teammate not in r['outs']]
        if min(len(out), len(active)) >= 2 and _shift(_means(out), _means(active)):
            reasons.append('TEAMMATE_SHIFT:' + teammate)
    return '; '.join(reasons) or 'STABLE', metrics


def assess(player, workload, logs, profile, report, day, now):
    """Judge raw evidence, not the live classifier's status or explanation."""
    reason, data = workload_evidence(player, workload, logs, profile, report, day, now)
    if reason:
        return reason, {}
    return measure(data['history'], data['absent'], data['holds'])


def workload_evidence(player, workload, logs, profile, report, day, now):
    """Shared pregame safety gates and reconciled copies for the shadow studies."""
    if (not workload.get('TRADE_STATUS') or trade_held(workload)
            or (workload['TRADE_STATUS'] == 'CLEARED' and not lower_open(workload, now, day))):
        return 'TRADE_HOLD', {}
    team, role = player['CURRENT_TEAM'], player.get('STARTER_STATUS')
    if flag(player.get('RETURNING')) or flag(player.get('MINUTES_RESTRICTED')):
        return 'RETURN_OR_RESTRICTION', {}
    if not is_actionable_player(player, now) or not injury_expiry(report, team, day, now):
        return 'AVAILABILITY_UNVERIFIED', {}
    checked = instant(workload.get('WORKLOAD_CHECKED_AT'))
    expiry = instant(workload.get('WORKLOAD_VALID_UNTIL'))
    lineup = instant(player.get('LINEUP_CHECKED_AT'))
    until = instant(player.get('LINEUP_VALID_UNTIL'))
    if not (workload.get('WORKLOAD_POLICY') == POLICY and workload.get('WORKLOAD_DATE') == day
            and checked and expiry and checked <= now < expiry and (now-checked).total_seconds() < 21600
            and lineup and until and lineup <= now < until and (now-lineup).total_seconds() < 21600
            and player.get('LINEUP_DATE') == day and flag(player.get('LINEUP_VERIFIED'))
            and player.get('LINEUP_SOURCE') and role in ('STARTER', 'BENCH')):
        return 'LINEUP_OR_CLOCK_UNVERIFIED', {}
    games = sorted((r for r in logs if r.get('SEASON') == season_for_date(day)
                    and str(r.get('GAME_DATE', ''))[:10] < day),
                   key=lambda r: str(r['GAME_DATE']), reverse=True)[:13]
    ids = {player_id(r.get('PLAYER_ID')) for r in games}
    dates = [str(r['GAME_DATE'])[:10] for r in games]
    if len(set(dates)) != 13 or dates[:8] != profile.get('window'):
        return 'INCOMPLETE_HISTORY', {}
    try:
        valid_dates = all(date.fromisoformat(d).isoformat() == d and season_for_date(d) == season_for_date(day)
                          for d in dates)
    except ValueError:
        valid_dates = False
    if not valid_dates or len(ids) != 1 or '' in ids or any(
            norm(r.get('PLAYER_NAME')) != norm(player['PLAYER_NAME']) or r.get('TEAM_ABBREVIATION') != team
            for r in games):
        return 'IDENTITY_OR_HISTORY_GAP', {}
    history = []
    holds = []
    for d, r in zip(dates, games):
        minutes, volume = number(r.get('MIN')), _volume(r)
        if not minutes or minutes < 0 or volume is None:
            return 'MISSING_WORKLOAD', {}
        if (not flag(r.get('ROLE_CONTEXT_VERIFIED')) or names(r.get('ROLE_ABSENCES')) is None
                or r.get('STARTER_STATUS') not in ('STARTER', 'BENCH')):
            return 'UNVERIFIED_ROLE_HISTORY', {}
        if r['STARTER_STATUS'] != role and not holds:
            holds.append('ROLE_CHANGE')
        history.append(dict(date=d, team=team, min=minutes, opp=volume,
                            absences=r['ROLE_ABSENCES'], context_verified=True))
    ctx = dict(verified=True, role=role, team=team)
    events = {}
    reconcile(history, ctx, player, report, profile, rotation_events=events)
    if not ctx['verified'] or not all(r['context_verified'] for r in history[:8]):
        holds.append('UNRESOLVED_CONTEXT')
    if ctx['teammate_uncertain']:
        holds.append('TEAMMATE_UNCERTAIN')
    if ctx.get('rotation_change'):
        holds.append('ROTATION_CHANGE')
    for r in history:
        r['outs'] = set(names(r['absences']))
    return '', dict(history=history, games=games, absent=set(ctx['teammate_absences']),
                    holds=holds, events=events)


def _quote(p):
    return (selection_key(p, norm), number(p['ODDS']), instant(p['QUOTE_TIME']))


def _key(row):
    # Do not let a line move or refresh create another trial.
    return '|'.join([row['POLICY'], row['SCOPE'], str(row['DATE']), str(row['EVENT_ID']),
                     norm(row['player']), row['prop_type'], row['lean']])


def _market_ok(row):
    return performance_eligibility(dict(row, MARKET_VALIDATED=True, PUBLISHED_AT_UTC=row['CAPTURED_AT']),
                                   season_for_date(row['DATE']))[0]


def capture(day, run_id, now, roster, workloads, logs, profiles, report, candidates,
            model_evidence, quality_pool, published, normalize, matchups):
    """Paired, same-quote comparison: published board vs replay, plus a separate uncapped screen."""
    players = defaultdict(list)
    for p in roster:
        players[normalize(p['PLAYER_NAME'])].append(p)
    screen = []
    for c in candidates:
        for side in ('UNDER', 'OVER'):
            screen.append(dict(player=c['player'], prop_type=c['metric'], line=c['line'], lean=side,
                               BOOK=c['book'], ODDS=c[side.lower()+'_odds'], EVENT_ID=c['event_id'],
                               QUOTE_TIME=c['quote_time'], COMMENCE_TIME=c['commence_time']))
    screened = qualify_model_picks(screen, model_evidence, normalize, workloads)
    board = quality_pool[1] if quality_pool is not None else []
    receipts = {_quote(p): p for p in published if p.get('RUN_ID') == run_id
                and p.get('PUBLICATION_ID') and p.get('SELECTION_POLICY') == SELECTION_POLICY}
    checks, current = {}, []
    for scope, pool in [('BOARD', board), ('SCREEN', screened)]:
        eligible, records = [], {}
        for pick in pool:
            key = normalize(pick['player'])
            if len(players[key]) != 1 or key not in workloads:
                continue
            p, w = players[key][0], workloads[key]
            if (not is_actionable_player(p, now) or not p.get('TONIGHT_OPP')
                    or matchups.get(pick.get('EVENT_ID')) != {p['CURRENT_TEAM'], p['TONIGHT_OPP']}
                    or p['TONIGHT_OPP'] == p['CURRENT_TEAM'] or not _market_ok(dict(
                        pick, CAPTURED_AT=now.isoformat(), DATE=day))):
                continue
            # Canonical roster spelling also allows the grader to match suffixes
            # consistently between the screen and the published board.
            pick = dict(pick, player=p['PLAYER_NAME'], DATE=day)
            q = _quote(pick)
            if q in records:
                continue
            if key not in checks:
                checks[key] = assess(p, w, logs.get(p['PLAYER_NAME'], []),
                                     profiles.get(p['CURRENT_TEAM'], {}), report, day, now)
            reason, metrics = checks[key]
            live = receipts.get(q) if scope == 'BOARD' else None
            allowed = pick['RECOMMENDATION_STATUS'] == 'ELIGIBLE' and release_open(pick, now, day)
            v6 = bool(live) if scope == 'BOARD' else allowed
            v7 = reason == 'STABLE' if pick['lean'] == 'UNDER' else allowed
            if v7:
                # Only this detached copy enters the challenger cap.
                eligible.append(dict(pick, RECOMMENDATION_STATUS='ELIGIBLE',
                                     WORKLOAD_STATUS='STABLE' if pick['lean']=='UNDER' else w['WORKLOAD_STATUS']))
            row = {k: pick.get(k, '') for k in FIELDS}
            row.update(metrics)
            row.update(DATE=day, RUN_ID=run_id, SCOPE=scope, CAPTURED_AT=now.isoformat(),
                       POLICY=STUDY, MODE='OBSERVATION_ONLY', team=p['CURRENT_TEAM'], opponent=p['TONIGHT_OPP'],
                       V6_RANK=live['rank'] if live else '', PUBLICATION_ID=live['PUBLICATION_ID'] if live else '',
                       V6_WORKLOAD=w['WORKLOAD_STATUS'], V7_LOWER_CHECK=reason,
                       TRADE_STATUS=w['TRADE_STATUS'])
            row['KEY'] = _key(row)
            records[q] = (row, v6)
        replay = cap_qualified_picks(eligible, normalize) if scope == 'BOARD' else eligible
        ranks = {_quote(p): i for i,p in enumerate(replay, 1)}
        for q, (row, v6) in records.items():
            if scope == 'BOARD':
                row['V7_RANK'] = ranks.get(q, '')
            row['DECISION'] = ('BOTH' if v6 else 'V7_ONLY') if q in ranks else ('V6_ONLY' if v6 else 'HELD')
            current.append(row)
    return current


def save(book, rows):
    """Current explains all holds. Freeze the first actionable pair, never a refresh."""
    return save_study(book, rows, CAPTURES, CURRENT, FIELDS)


def save_study(book, rows, captures, current, fields, *, diagnostics=()):
    import gspread
    def tab(title):
        try:
            return book.worksheet(title)
        except gspread.exceptions.WorksheetNotFound:
            return book.add_worksheet(title=title, rows=100, cols=len(fields))

    def cells(row):
        return [row[k] for k in fields]

    history = tab(captures)
    header = history.row_values(1)
    if not header:
        history.update(range_name='A1', values=[list(fields)], value_input_option='RAW')
    elif header != list(fields):
        raise ValueError(f'Unexpected {captures} headers')
    existing = set(history.col_values(1))
    new = []
    for row in (*rows, *diagnostics):
        if row['DECISION'] != 'HELD' and row['KEY'] not in existing:
            new.append(cells(row))
            existing.add(row['KEY'])
    if new:
        history.append_rows(new, value_input_option='RAW')
        if not {r[0] for r in new}.issubset(history.col_values(1)):
            raise RuntimeError(f'{captures} readback failed')
    replace_sheet_values(tab(current), [list(fields)] + [cells(r) for r in rows])
    return len(new)


def _game(r):
    return (str(r.get('GAME_DATE'))[:10], r.get('TEAM_ABBREVIATION'),
            r.get('GAME_OPP'), norm(r.get('PLAYER_NAME')))


def report(captures, logs, boxes, published, today, previous=()):
    """Settle one outcome per quote, at the frozen price, for both arms."""
    def valid(row):
        return (row['POLICY'] in (STUDY, LEGACY_STUDY) and
                row['DECISION'] in ('BOTH', 'V6_ONLY', 'V7_ONLY'))
    results = grade_quotes(captures, logs, boxes, published, today, previous,
                           [k for k in FIELDS if k not in MEASURES], valid,
                           lambda row: row['DECISION'] != 'V7_ONLY')
    return results, summarize(results)


def _actuals(game):
    volume = _volume(game)
    return {'ACTUAL_OPP': volume if volume is not None else ''}


def grade_quotes(captures, logs, boxes, published, today, previous, fields, valid, v6_selected,
                 actuals=_actuals, scopes=('SCREEN', 'BOARD')):
    """Settle all arms together. Only a V6 board pick requires a live receipt."""
    played, finals, receipts = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in logs:
        played[_game(r)].append(r)
    for r in boxes:
        if r.get('FINAL') is True:
            finals[_game(r)].append(r)
    for r in published:
        if r.get('publication_cohort') == 'VERIFIED_PREGAME_FEED':
            receipts[r.get('PUBLICATION_ID')].append(r)
    saved = {r['KEY']: r for r in previous if r.get('SOURCE') == 'FINAL_BOX'}
    results, seen = [], set()
    empty_metrics = actuals({})
    for row in captures:
        if (not valid(row) or row['MODE'] != 'OBSERVATION_ONLY' or row['KEY'] != _key(row)
                or row['KEY'] in seen or not row['RUN_ID'] or not _market_ok(row)
                or row['SCOPE'] not in scopes
                or not row['team'] or not row['opponent'] or row['team'] == row['opponent']):
            raise ValueError('Invalid or duplicate workload capture')
        seen.add(row['KEY'])
        result = {k: row[k] for k in fields}
        result.update(HIT='PENDING', ACTUAL_STAT='', ACTUAL_MIN='', **empty_metrics, NET_UNITS='', SOURCE='')
        results.append(result)
        if row['DATE'] >= today:
            continue
        if row['SCOPE'] == 'BOARD' and v6_selected(row):
            matches = receipts[row['PUBLICATION_ID']]
            if (len(matches) != 1 or _quote(matches[0]) != _quote(row)
                    or any(matches[0].get(k) != row[k] for k in ('RUN_ID','team','opponent'))):
                result['SOURCE'] = 'UNVERIFIED_PUBLICATION'
                continue
        key = (row['DATE'], row['team'], row['opponent'], norm(row['player']))
        old = saved.get(row['KEY'])
        # Final boxes may fall outside the grader retry window. Do not replace
        # them with a stale season log or carry a grade to a different quote.
        if not finals[key] and old and _quote(old) == _quote(row) and all(
                old.get(k) == row[k] for k in ('RUN_ID','CAPTURED_AT','team','opponent')):
            result.update(SOURCE='FINAL_BOX', ACTUAL_MIN=old['ACTUAL_MIN'])
            result.update({k: old.get(k, '') for k in empty_metrics})
            if old['HIT'] == 'DNP':
                result['HIT'] = 'DNP'
                continue
            actual = number(old['ACTUAL_STAT'])
        else:
            matches = finals[key] or played[key]
            if len(matches) != 1:
                continue
            game = matches[0]
            result['SOURCE'] = 'FINAL_BOX' if finals[key] else 'PLAYER_STATS'
            if finals[key] and game.get('DNP') is True:
                result['HIT'] = 'DNP'
                continue
            if (number(game.get('MIN')) or 0) <= 0:
                continue
            result.update(ACTUAL_MIN=game['MIN'], **actuals(game))
            actual = number(game.get(row['prop_type']))
        if actual is not None:
            result['ACTUAL_STAT'] = actual
            result['HIT'], result['NET_UNITS'] = _settle(row, actual)
    return results


def summarize(results):
    # Keep first quotes and returns separate across the two shadow experiments.
    return [row for policy in (STUDY, LEGACY_STUDY) if any(r['POLICY'] == policy for r in results)
            for row in _summary([r for r in results if r['POLICY'] == policy], policy)]


def _summary(results, policy):
    summary = []
    for scope in ('BOARD', 'SCREEN'):
        for side in ('UNDER', 'OVER', 'ALL'):
            pool = [r for r in results if r['SCOPE'] == scope and (side == 'ALL' or r['lean'] == side)]
            for group, decisions in [('V6', ('BOTH','V6_ONLY')), ('V7', ('BOTH','V7_ONLY')),
                                     ('V7_ONLY', ('V7_ONLY',)), ('V6_ONLY', ('V6_ONLY',)), ('BOTH', ('BOTH',))]:
                rows = [r for r in pool if r['DECISION'] in decisions]
                counts = Counter(r['HIT'] for r in rows)
                decided = counts['YES'] + counts['NO']
                settled = decided + counts['PUSH']
                net = sum(r['NET_UNITS'] for r in rows if r['NET_UNITS'] != '')
                summary.append(dict(SCOPE=scope, SIDE=side, GROUP=group, PICKS=len(rows),
                                    SLATES=len({r['DATE'] for r in rows}), WINS=counts['YES'], LOSSES=counts['NO'],
                                    PUSHES=counts['PUSH'], PENDING=counts['PENDING'], DNP=counts['DNP'],
                                    HIT_PCT=100*counts['YES']/decided if decided else '',
                                    NET_UNITS=net, ROI_PCT=100*net/settled if settled else '',
                                    POLICY=policy, MODE='OBSERVATION_ONLY',
                                    NOTE='First paired quote. Scopes overlap; do not add. Only BOARD V6 was published.'))
    return summary
