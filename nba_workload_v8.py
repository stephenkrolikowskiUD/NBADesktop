"""Prospective, prop-specific NBA workload comparisons. Never a publication input."""
from collections import Counter, defaultdict
from statistics import mean

import nba_workload_v7 as v7
from nba_minutes_challenger import player_id
from nba_readiness import cap_qualified_picks, season_for_date
from nba_rotation import release_open
from role_history import instant, names, norm
from workload_policy import flag, number

STUDY = 'v8-prop-workload-shadow-1'
BASELINE = 'v7-workload-shadow-2'
CURRENT = 'Workload_V8_Current'
CAPTURES = 'Workload_V8_Captures'
RESULTS = 'Workload_V8_Results'
SUMMARY = 'Workload_V8_Summary'

# Box-score proxies, not tracking data. A combo must pass each component separately.
COMPONENTS = {
    'PTS': ('SHOT',), 'REB': ('REB',), 'AST': ('AST',), 'FG3M': ('FG3A',),
    'PR': ('SHOT', 'REB'), 'PA': ('SHOT', 'AST'), 'RA': ('REB', 'AST'),
    'PRA': ('SHOT', 'REB', 'AST'), 'STL': ('STL',), 'BLK': ('BLK',),
}
BANDS = {'MIN': (3, .15), 'SHOT': (2, .25), 'FG3A': (1.5, .25),
         'REB': (1.5, .25), 'AST': (1, .30), 'STL': (.75, .50), 'BLK': (.75, .50)}
ARMS = ('V6', 'V7', 'V8')
AUDIT = 'ROTATION_AUDIT'
BASE = tuple(k for k in v7.FIELDS if k not in v7.MEASURES) + (
    'V7_POLICY', 'V6_PICK', 'V7_PICK', 'V8_PICK', 'V8_RANK', 'V8_CHECK', 'COMPONENTS')
MEASURES = ('MATCH_N', 'ROTATION_DETAIL', 'RECENT_MIN', 'EARLIER_MIN',
            'RECENT_SHOT', 'EARLIER_SHOT', 'RECENT_TOV', 'EARLIER_TOV',
            'RECENT_PER36', 'EARLIER_PER36')
FIELDS = BASE + MEASURES


def shooting(game):
    fga, fta = number(game.get('FGA')), number(game.get('FTA'))
    if fga is None or fta is None or min(fga, fta) < 0:
        return None
    return fga + .44 * fta


def _rate(rows, field):
    return 36 * sum(r[field] for r in rows) / sum(r['MIN'] for r in rows)


def _shift(a, b, field):
    floor, fraction = BANDS[field]
    return abs(a - b) >= max(floor, fraction * b)


def _changes(a, b, components, label):
    flags = []
    for k in ('MIN', *components):
        if (_shift(mean(r[k] for r in a), mean(r[k] for r in b), k)
                or (k != 'MIN' and _shift(_rate(a, k), _rate(b, k), k))):
            flags.append(f'{label}:{k}')
    return flags


class RotationIndex:
    """Actual team at game time. A missing player row alone never establishes absence."""
    def __init__(self, logs, roles, day):
        self.played = defaultdict(dict)
        self.ids = defaultdict(set)
        self.invalid = set()
        self.minutes = Counter()
        self.bench = set()
        for r in logs:
            d, team = str(r['GAME_DATE'])[:10], r['TEAM_ABBREVIATION']
            if d >= day or r['SEASON'] != season_for_date(day):
                continue
            key, mins = norm(r['PLAYER_NAME']), number(r.get('MIN'))
            if not key or mins is None or mins <= 0:
                continue
            self.ids[key].add(player_id(r.get('PLAYER_ID')))
            if d in self.played[team, key]:
                self.invalid.add(key)
            self.played[team, key][d] = mins
            self.minutes[team, d] += mins
        for r in roles:
            if (r.get('EVIDENCE_KIND') == 'FINAL_LINEUP' and r.get('ROLE') == 'BENCH'
                    and flag(r.get('ROLE_VERIFIED')) and flag(r.get('CONTEXT_VERIFIED'))):
                self.bench.add((r['TEAM'], str(r['ROLE_DATE']), norm(r['PLAYER_NAME'])))

    def state(self, team, key, row):
        d = row['date']
        if key in self.invalid or len(self.ids[key]) != 1 or '' in self.ids[key]:
            return None
        if d in self.played[team, key]:
            return None if key in row['raw_outs'] else True
        if (key in row['raw_outs'] or
                ((team, d, key) in self.bench and self.minutes[team, d] >= 230)):
            return False
        # For a transfer, require a box on the other team on the far side of
        # this date, rather than guessing the transfer date from a missing row.
        local = self.played[team, key]
        if local and (d < min(local) or d > max(local)):
            for (other, name), games in self.played.items():
                if other != team and name == key and games and (
                        min(games) <= d < min(local) or max(local) < d <= max(games)):
                    return False
        return None

    def core(self, team, dates, exclude):
        core = set()
        for (t, name), games in self.played.items():
            if t != team or name in exclude:
                continue
            mins = [games[d] for d in dates if d in games]
            if len(mins) >= 3 and mean(mins) >= 24:
                core.add(name)
        return core


def _rotation(rows, data, components, index, profile):
    events = data['events']
    if not events:
        return [], ''
    if events.get('Unresolved trade'):
        return ['UNRESOLVED_TRADE'], ', '.join(sorted(events['Unresolved trade']))
    departures = events.get('Recent rotation departure', set())
    arrivals = events.get('New arrival', set())
    returns = events.get('Potential rotation return', set())
    changed = departures | arrivals | returns
    if (not changed or arrivals & departures or returns & profile.get('new_starters', set())
            or changed & data['absent']):
        return ['UNRESOLVED_ROTATION'], ', '.join(sorted(changed))
    team, subject = rows[0]['team'], norm(data['games'][0]['PLAYER_NAME'])
    core = index.core(team, [r['date'] for r in rows], changed | {subject})
    # Match the other high-minute players against today's in/out configuration.
    # This prevents crediting one reserve for an unrelated starter absence.
    matched = [r for r in rows if all(index.state(team, k, r) is (k not in data['official_outs'])
                                     for k in core)]
    flags, detail = [], []
    joint = set(r['date'] for r in matched)
    for key in sorted(changed):
        active = [r for r in matched if index.state(team, key, r) is True]
        out = [r for r in matched if index.state(team, key, r) is False]
        target, other = (out, active) if key in departures else (active, out)
        joint.intersection_update(r['date'] for r in target)
        label = 'departure' if key in departures else 'arrival' if key in arrivals else 'return'
        note = f'{label} {key}: played={len(active)}, out={len(out)}'
        if min(len(target), len(other)) < 3:
            flags.append('ROTATION_THIN:' + key)
        else:
            flags.extend(_changes(target, other, components, 'ROTATION_SHIFT:' + key))
            note += ' (played/out: ' + ', '.join(
                f'{k} {mean(r[k] for r in active):.1f}/{mean(r[k] for r in out):.1f}'
                for k in ('MIN', *components)) + ')'
        detail.append(note)
    if len(joint) < 3:
        flags.append('ROTATION_JOINT_THIN')
    return flags, '; '.join(detail)


def assess(prop, evidence, index, profile):
    reason, data = evidence
    components = COMPONENTS.get(prop)
    if not components:
        return 'UNSUPPORTED_MARKET', {}
    if reason:
        return reason, {}
    rows = []
    for history, game in zip(data['history'], data['games']):
        row = dict(history, MIN=history['min'], SHOT=shooting(game), TOV=number(game.get('TOV')),
                   raw_outs=set(names(game['ROLE_ABSENCES'])))
        for k in components:
            if k != 'SHOT':
                row[k] = number(game.get(k))
            if row[k] is None or row[k] < 0:
                return 'MISSING_' + k, {}
        rows.append(row)

    recent, earlier = rows[:3], rows[3:]
    metrics = {}
    for prefix, block in [('RECENT', recent), ('EARLIER', earlier)]:
        for k in ('MIN', 'SHOT', 'TOV'):
            metrics[prefix + '_' + k] = mean(r[k] for r in block)
        metrics[prefix + '_PER36'] = '; '.join(f'{k}={_rate(block, k):.2f}' for k in components)
    flags = [h for h in data['holds'] if h != 'ROTATION_CHANGE']
    flags.extend(_changes(recent, earlier, components, 'LONG_SHIFT'))
    flags.extend(_changes(recent, earlier[:5], components, 'SHORT_SHIFT'))
    base = metrics['EARLIER_MIN']
    if sum(_shift(r['MIN'], base, 'MIN') for r in rows[:8]) > 2:
        flags.append('MIN_VOLATILE')
    if 'ROTATION_CHANGE' in data['holds']:
        if not data['events']:
            flags.append('UNRESOLVED_ROTATION')
        else:
            rotation, metrics['ROTATION_DETAIL'] = _rotation(rows, data, components, index, profile)
            flags.extend(rotation)
    if 'UNRESOLVED_CONTEXT' not in flags and 'TEAMMATE_UNCERTAIN' not in flags:
        # Changed teammates have their own stricter played-vs-out comparison.
        changed = set().union(*data['events'].values())
        window, absent = rows[:8], data['absent'] - changed
        same = [r for r in window if r['outs'] - changed == absent]
        other = [r for r in window if r['outs'] - changed != absent]
        metrics['MATCH_N'] = len(same)
        if len(same) < 3:
            flags.append('FEW_MATCHES')
        elif len(other) >= 2:
            flags.extend(_changes(same, other, components, 'CONTEXT_SHIFT'))
        for key in sorted(set.union(absent, *(r['outs'] for r in window)) - changed):
            out = [r for r in window if key in r['outs']]
            available = [r for r in window if key not in r['outs']]
            if min(len(out), len(available)) >= 2:
                flags.extend(_changes(out, available, components, 'TEAMMATE_SHIFT:' + key))
    return '; '.join(flags) or 'STABLE', metrics


def _decision(row):
    selected = [arm for arm in ARMS if row[arm + '_PICK'] == 'YES']
    if len(selected) == 1:
        return selected[0] + '_ONLY'
    return '+'.join(selected) or 'HELD'


def capture(source, roster, workloads, logs, profiles, report, rotation_logs, roles, normalize):
    """Replay the exact in-memory V7 snapshot, including candidates no arm selected."""
    if not source:
        return []
    first = source[0]
    day, now = first['DATE'], instant(first['CAPTURED_AT'])
    players = {normalize(p['PLAYER_NAME']): p for p in roster}
    index = RotationIndex(rotation_logs, roles, day)
    evidence, checks, rows, board = {}, {}, [], []
    for original in source:
        if (original['POLICY'] != BASELINE or original['MODE'] != 'OBSERVATION_ONLY'
                or any(original[k] != first[k] for k in ('DATE', 'RUN_ID', 'CAPTURED_AT'))):
            raise ValueError('Mixed or unsupported V7 source snapshot')
        name, prop = original['player'], original['prop_type']
        key = normalize(name)
        player, workload = players[key], workloads[key]
        team = original['team']
        profile = profiles.get(team, {})
        if key not in evidence:
            reason, data = v7.workload_evidence(player, workload, logs.get(name, []), profile,
                                                report, day, now)
            if not reason:
                data['official_outs'] = set(names(player.get('TEAMMATE_ABSENCES')) or [])
                data['official_outs'].update(norm(p.get('player')) for p in report.get('players', [])
                                             if p.get('team') == team and str(p.get('status')).upper() == 'OUT')
            evidence[key] = reason, data
        if (key, prop) not in checks:
            checks[key, prop] = assess(prop, evidence[key], index, profile)
        check, metrics = checks[key, prop]
        if original['lean'] == 'OVER' and (workload.get('OVER_RECOMMENDATION_STATUS') != 'ELIGIBLE'
                or not release_open(dict(workload, lean='OVER'), now, day)):
            check = 'OVER_HOLD' if check == 'STABLE' else check + '; OVER_HOLD'
        row = {k: original[k] for k in v7.FIELDS if k not in v7.MEASURES}
        row.update({k: metrics.get(k, '') for k in MEASURES})
        row.update(POLICY=STUDY, V7_POLICY=original['POLICY'], V8_CHECK=check, V8_RANK='',
                   COMPONENTS='+'.join(COMPONENTS.get(prop, ())),
                   V6_PICK='YES' if original['DECISION'] in ('BOTH', 'V6_ONLY') else 'NO',
                   V7_PICK='YES' if original['DECISION'] in ('BOTH', 'V7_ONLY') else 'NO',
                   V8_PICK='YES' if check == 'STABLE' else 'NO')
        row['KEY'] = v7._key(row)
        rows.append(row)
        if row['SCOPE'] == 'BOARD' and check == 'STABLE':
            board.append(dict(row, WORKLOAD_STATUS='STABLE', RECOMMENDATION_STATUS='ELIGIBLE'))
    ranks = {v7._quote(r): i for i, r in enumerate(cap_qualified_picks(board, normalize), 1)}
    for row in rows:
        if row['SCOPE'] == 'BOARD' and row['V8_PICK'] == 'YES':
            row['V8_RANK'] = ranks.get(v7._quote(row), '')
            if not row['V8_RANK']:
                row.update(V8_PICK='NO', V8_CHECK='BOARD_CAP')
        row['DECISION'] = _decision(row)
    return rows


def save(book, rows):
    # A hold can precede a real qualification on a later refresh. Never let
    # its earlier price or key consume the first actionable comparison.
    diagnostics = []
    for row in rows:
        if row['SCOPE'] == 'SCREEN' and row['DECISION'] == 'HELD' and row['ROTATION_DETAIL']:
            held = dict(row, SCOPE=AUDIT, DECISION='ALL_HELD')
            held['KEY'] = v7._key(held)
            diagnostics.append(held)
    return v7.save_study(book, rows, CAPTURES, CURRENT, FIELDS, diagnostics=diagnostics)


def _valid(row):
    if row['SCOPE'] == AUDIT:
        decision_ok = (row['DECISION'] == 'ALL_HELD' and _decision(row) == 'HELD'
                       and row.get('ROTATION_DETAIL') and not row['PUBLICATION_ID'])
    else:
        decision_ok = row['DECISION'] == _decision(row) != 'HELD'
    return (row['POLICY'] == STUDY and row['V7_POLICY'] == BASELINE
            and all(row[k + '_PICK'] in ('YES', 'NO') for k in ARMS)
            and decision_ok
            and (row['V8_PICK'] == 'YES') == (row['V8_CHECK'] == 'STABLE')
            and (row['SCOPE'] != 'BOARD' or
                 (bool(row['PUBLICATION_ID']) == (row['V6_PICK'] == 'YES') and
                  all(bool(row[k + '_RANK']) == (row[k + '_PICK'] == 'YES') for k in ARMS))))


def _actuals(game):
    shot, tov = shooting(game), number(game.get('TOV'))
    return {'ACTUAL_SHOT': shot if shot is not None else '',
            'ACTUAL_TOV': tov if tov is not None and tov >= 0 else ''}


def report(captures, logs, boxes, published, today, previous=()):
    results = v7.grade_quotes(captures, logs, boxes, published, today, previous, BASE, _valid,
                              lambda r: r['V6_PICK'] == 'YES', _actuals, scopes=('BOARD','SCREEN',AUDIT))
    return results, summarize(results)


def summarize(results):
    groups = {'V6': ('V6',), 'V7': ('V7',), 'V8': ('V8',),
              'V8_NOT_V6': ('V8', 'V6'), 'V6_NOT_V8': ('V6', 'V8'),
              'V8_NOT_V7': ('V8', 'V7'), 'V7_NOT_V8': ('V7', 'V8'),
              'V8_ONLY': ('V8', 'V6', 'V7')}
    buckets = defaultdict(list)
    for r in results:
        if r['SCOPE'] == AUDIT:
            for prop in ('ALL', r['prop_type']):
                for side in ('ALL', r['lean']):
                    buckets[AUDIT, side, prop, 'ALL_HELD'].append(r)
            continue
        for label, (arm, *exclude) in groups.items():
            if r[arm + '_PICK'] == 'YES' and all(r[other + '_PICK'] == 'NO' for other in exclude):
                for prop in ('ALL', r['prop_type']):
                    for side in ('ALL', r['lean']):
                        buckets[r['SCOPE'], side, prop, label].append(r)
    summary = []
    for scope in ('BOARD', 'SCREEN', AUDIT):
        markets = sorted({r['prop_type'] for r in results if r['SCOPE'] == scope})
        for prop in ['ALL', *markets]:
            for side in ('UNDER', 'OVER', 'ALL'):
                for label in (('ALL_HELD',) if scope == AUDIT else groups):
                    rows = buckets[scope, side, prop, label]
                    counts = Counter(r['HIT'] for r in rows)
                    decided = counts['YES'] + counts['NO']
                    settled = decided + counts['PUSH']
                    net = sum(r['NET_UNITS'] for r in rows if r['NET_UNITS'] != '')
                    summary.append(dict(SCOPE=scope, SIDE=side, PROP=prop, GROUP=label,
                                        PICKS=len(rows), SLATES=len({r['DATE'] for r in rows}),
                                        WINS=counts['YES'], LOSSES=counts['NO'], PUSHES=counts['PUSH'],
                                        PENDING=counts['PENDING'], DNP=counts['DNP'], SETTLED=settled,
                                        HIT_PCT=100*counts['YES']/decided if decided else '',
                                        NET_UNITS=net, ROI_PCT=100*net/settled if settled else '',
                                        POLICY=STUDY, MODE='OBSERVATION_ONLY',
                                        NOTE=('Hypothetical return on held quotes. Not picks.' if scope == AUDIT else
                                              'First shared quote. Groups overlap. Only BOARD V6 was published.')))
    return summary
