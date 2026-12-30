"""Post-publication NBA lineup recovery. No replay feeds live roles or V8."""
from collections import Counter, defaultdict
from datetime import timedelta
import json
from zoneinfo import ZoneInfo

from nba_bench import _nba_id, _projection, project_bench
from nba_readiness import season_for_date
from nba_role_audit import injury_expiry, workload_context
from nba_roles import parse_lineups
from nba_rotation import team_profiles
import nba_workload_v8 as v8
from role_history import attach, instant, names, norm
from workload_policy import flag

DETAIL = 'Lineup_Recovery'
SUMMARY = 'Lineup_Recovery_Summary'
POLICY = 'nba-lineup-recovery-shadow-1'
MISSING = 'LINEUP_OR_CLOCK_UNVERIFIED'
POSITIONS = {'PG', 'SG', 'SF', 'PF', 'C'}
MAX_AGE = timedelta(minutes=90)


def _game_id(value):
    # Sheets may read a zero-padded NBA game number as a number.
    text = str(value or '').strip()
    return str(int(text)) if text.isdigit() else text


def _inspect(team, players):
    """Quarantine only identifiable non-starter slots. Never drop an inactive."""
    records = []
    for p in players:
        if not isinstance(p, dict):
            return [], ['non-object player row'], False
        name = p.get('playerName')
        key = norm(name) if isinstance(name, str) else ''
        records.append((p, key, _nba_id(p.get('personId'))))
    by_name = Counter(k for _, k, _ in records if k)
    by_id = Counter(i for _, _, i in records if i)
    clean, issues, safe = [], [], True
    for pos, (p, key, pid) in enumerate(records, 1):
        problems = []
        if not key or by_name[key] > 1:
            problems.append('duplicate name' if key else 'missing name')
        if not pid or by_id[pid] > 1:
            problems.append('duplicate ID' if pid else 'invalid ID')
        if not problems:
            clean.append(p)
            continue
        issues.append(f"{team} row {pos}: {p.get('playerName')!r} ID={p.get('personId')!r} "
                      f"{p.get('rosterStatus')}/{p.get('position') or '-'}: {', '.join(problems)}")
        # A collision with a starter or inactive flags BOTH records.
        if (p.get('rosterStatus') != 'Active' or p.get('position') != ''
                or str(p.get('lineupStatus')).upper() not in ('EXPECTED', 'CONFIRMED')):
            safe = False
    return clean, issues, safe


def _prior(team, day, start, now, saved, members, report, game, partial):
    candidates = [r for r in saved if r.get('TEAM') == team and r.get('ROLE_DATE') == day
                  and r.get('EVIDENCE_KIND') == 'PREGAME_OBSERVATION']
    if not candidates:
        return [], 'NO_EARLIER_FIVE'
    # Retention is per player. Never stitch five names from different polls.
    stamps = [instant(r.get('OBSERVED_AT')) for r in candidates]
    if not all(stamps):
        return [], 'INVALID_TIME'
    stamp = max(stamps)
    batch = [r for r, t in zip(candidates, stamps) if t == stamp]
    if not timedelta(0) <= now - stamp < MAX_AGE:
        return [], 'STALE_PROJECTION'
    projection, why = _projection(batch, members, report, team, day, now)
    if not projection:
        return [], why
    if projection[2] != start or (game and
            _game_id(game.get('gameId')) != _game_id(batch[0]['GAME_ID'])):
        return [], 'EVENT_MISMATCH'
    expected = {(norm(r['PLAYER_NAME']), _nba_id(r['PLAYER_ID'])) for r in batch}
    # An older projection cannot replace a confirmation, bench, or injury update.
    if any(p.get('rosterStatus') != 'Active' or p.get('position') not in POSITIONS
           or str(p.get('lineupStatus')).upper() != 'EXPECTED'
           or (norm(p.get('playerName')), _nba_id(p.get('personId'))) not in expected
           for p in partial):
        return [], 'NEWER_CONFLICT'
    until = min(stamp + MAX_AGE, projection[3]).isoformat()
    return [dict(r, VALID_UNTIL=until) for r in batch], ''


def _starter_history(team, key, pid, history, day, now):
    previous = [r for r in history if r.get('TEAM') == team and norm(r.get('PLAYER_NAME')) == key
                and r.get('EVIDENCE_KIND') == 'FINAL_LINEUP' and str(r.get('ROLE_DATE')) < day
                and str(r['ROLE_DATE']) >= season_for_date(day)[:4] + '-09-01'
                and instant(r.get('OBSERVED_AT')) and instant(r['OBSERVED_AT']) <= now
                and r.get('SOURCE') and flag(r.get('ROLE_VERIFIED'))
                and flag(r.get('CONTEXT_VERIFIED')) and r.get('CONFIDENCE') == 'CONFIRMED']
    recent = sorted(previous, key=lambda r: r['ROLE_DATE'], reverse=True)[:3]
    return (len({r['ROLE_DATE'] for r in recent}) == 3
            and all(_nba_id(r.get('PLAYER_ID')) == pid for r in recent)
            and sum(r.get('ROLE') == 'STARTER' for r in recent) >= 2)


def recover(day, observed, now, starts, payload, roster, fetched, retained, rotation_logs, report):
    """Return detached roster copies, per-player provenance and rejection diagnostics."""
    season = season_for_date(day)
    members, games = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for p in roster:
        members[p['CURRENT_TEAM']][norm(p['PLAYER_NAME'])].append(p)
    direct = {r['TEAM'] for r in fetched if r.get('ROLE_DATE') == day}
    for game in (payload or {}).get('games', []):
        for side in ('homeTeam', 'awayTeam'):
            club = game.get(side) or {}
            if club.get('teamAbbreviation'):
                games[club['teamAbbreviation']].append((game, club.get('players')))
    known = defaultdict(set)
    for r in rotation_logs:
        if r.get('SEASON') == season and str(r['GAME_DATE'])[:10] < day:
            pid = _nba_id(r.get('PLAYER_ID'))
            if pid:
                known[r['TEAM_ABBREVIATION'], norm(r['PLAYER_NAME'])].add(pid)
    recovered, projected, sources, diagnostics = [], [], {}, {}
    unavailable = {(r.get('team'), norm(r.get('player'))) for r in report.get('players', [])
                   if str(r.get('status')).upper() != 'AVAILABLE' or flag(r.get('minutes_restricted'))}
    for team in sorted(set(members) - direct):
        start = instant(starts.get(team))
        if not start or not observed <= now < start or start.astimezone(
                ZoneInfo('America/New_York')).date().isoformat() != day:
            diagnostics[team] = 'INVALID_START'
            continue
        if len(games[team]) > 1:
            diagnostics[team] = 'AMBIGUOUS_GAME'
            continue
        game, players = games[team][0] if games[team] else (None, [])
        if (game and (game.get('gameStatus') != 1 or not game.get('gameId'))) or not isinstance(players, list):
            diagnostics[team] = 'INVALID_GAME_OR_ROSTER'
            continue
        clean, issues, safe = _inspect(team, players)
        diagnostics[team] = '; '.join(issues) or 'NO_CURRENT_FIVE'
        if not safe:
            diagnostics[team] += '; UNSAFE_IDENTITY'
            continue
        if not injury_expiry(report, team, day, now):
            diagnostics[team] += '; NO_FRESH_REPORT'
            continue
        rows = []
        if issues and game:
            trial = dict(gameId=game['gameId'], gameStatus=1,
                         homeTeam=dict(teamAbbreviation=team, players=clean))
            rows = parse_lineups({'games':[trial]}, day, observed, starts)
        if rows:
            source = 'CLEAN_CURRENT'
        elif not issues:
            rows, why = _prior(team, day, start, now, retained, members[team], report, game, clean)
            if not rows:
                diagnostics[team] += '; ' + why
                continue
            source = 'EARLIER_FIVE'
        else:
            continue

        starters = [r for r in rows if r['ROLE'] == 'STARTER']
        def eligible(row):
            key, pid = norm(row['PLAYER_NAME']), _nba_id(row['PLAYER_ID'])
            matches = members[team][key]
            if len(matches) != 1 or not pid or (known[team, key] and known[team, key] != {pid}):
                return False
            p = matches[0]
            return ((team, key) not in unavailable and p.get('STATUS') == 'AVAILABLE'
                    and not flag(p.get('MINUTES_RESTRICTED'))
                    and instant(p.get('COMMENCE_TIME')) == start
                    and flag(row.get('CONTEXT_VERIFIED')) and now < instant(row['VALID_UNTIL'])
                    and key not in (names(row.get('ABSENCES')) or []))
        if len(starters) != 5 or not all(eligible(r) for r in starters):
            diagnostics[team] += '; STARTER_ROSTER_OR_HEALTH_CONFLICT'
            continue
        trusted_five = True
        accepted = []
        for r in rows:
            key = norm(r['PLAYER_NAME'])
            if not eligible(r):
                continue
            if flag(members[team][key][0].get('RETURNING')):
                diagnostics[team] += '; RETURNING:' + key
                if r['ROLE'] == 'STARTER':
                    trusted_five = False
                continue
            if source == 'EARLIER_FIVE' and not _starter_history(
                    team, key, _nba_id(r['PLAYER_ID']), retained, day, now):
                diagnostics[team] += '; STARTER_HISTORY:' + key
                trusted_five = False
                continue
            sources[team, key] = source
            accepted.append(r)
        # Identifying a teammate's role does not resolve the whole rotation.
        recovered.extend(accepted if trusted_five else [dict(r, UNCERTAIN=True) for r in accepted])
        # Never infer a bench from a roster with quarantined or omitted rows.
        if source == 'EARLIER_FIVE' and trusted_five:
            projected.extend(rows)

    attached, _ = attach(roster, [], recovered, day, 'NBA')
    replay, _ = project_bench(attached, projected, retained, rotation_logs, report, day, now, season)
    for i, (original, p) in enumerate(zip(roster, replay)):
        k = p['CURRENT_TEAM'], norm(p['PLAYER_NAME'])
        if not original.get('STARTER_STATUS') and p.get('LINEUP_CONFIDENCE') == 'PROJECTED_BENCH':
            if k in unavailable:
                replay[i] = original
                continue
            sources[k] = 'EARLIER_BENCH'
    return replay, sources, diagnostics


def study(day, run_id, observed, starts, payload, roster, fetched, retained, rotation_logs,
          report, baseline, current, workloads, logs, normalize):
    if any(r['RUN_ID'] != run_id or r['DATE'] != day or r['POLICY'] != v8.STUDY for r in current):
        raise ValueError('Mismatched V8 run')
    now = instant(current[0]['CAPTURED_AT']) if current else observed
    replay, sources, diagnostics = recover(day, observed, now, starts, payload, roster, fetched,
                                           retained, rotation_logs, report)
    season = season_for_date(day)
    profiles = team_profiles(rotation_logs, replay, day, season, retained)
    evidence = dict(workloads)
    candidates = {(r['team'], norm(r['player'])) for r in current}
    players = {}
    for p in replay:
        team, name = p['CURRENT_TEAM'], p['PLAYER_NAME']
        key = team, norm(name)
        players[key] = p
        if key not in sources or key not in candidates:
            continue
        old = workloads[normalize(name)]
        updated = workload_context(logs.get(name, []), p, report, day, now, season,
                                   rotation=profiles.get(team, {}))
        # Preserve trade status and existing over restrictions even if the new role looks stable.
        if old.get('OVER_RECOMMENDATION_STATUS') == 'RESEARCH_ONLY':
            updated['OVER_RECOMMENDATION_STATUS'] = 'RESEARCH_ONLY'
        evidence[normalize(name)] = dict(old, **updated)
    revised = v8.capture(baseline, replay, evidence, logs, profiles, report, rotation_logs, retained, normalize)
    by_key = {r['KEY']: r for r in revised}
    if len(by_key) != len(current) or by_key.keys() != {r['KEY'] for r in current}:
        raise ValueError('Missing or duplicate comparison quote')
    details = []
    for row in current:
        if MISSING not in row['V8_CHECK'].split('; '):
            continue
        team = row['team']
        k = team, norm(row['player'])
        player = players[k]
        check = by_key[row['KEY']]
        if any(check[field] != row[field] for field in
               ('RUN_ID','CAPTURED_AT','QUOTE_TIME','ODDS','line','BOOK','EVENT_ID')):
            raise ValueError('Changed comparison quote')
        source = sources.get(k, '')
        recovered = bool(source and MISSING not in check['V8_CHECK'])
        target = row['SCOPE'] == 'SCREEN' and row['lean'] == 'OVER' and row['V6_PICK'] == 'YES'
        details.append(dict(KEY=run_id+'|'+row['KEY'], RUN_ID=run_id, DATE=day, SCOPE=row['SCOPE'],
                            TARGET_OVER=target, PLAYER=row['player'], TEAM=team, MARKET=row['prop_type'],
                            SIDE=row['lean'], LINE=row['line'], ODDS=row['ODDS'], BOOK=row['BOOK'],
                            BASE_CHECK=row['V8_CHECK'], SOURCE=source or 'NONE', RECOVERED=recovered,
                            ROLE=player.get('STARTER_STATUS','') if source else '',
                            OBSERVED_AT=player.get('LINEUP_CHECKED_AT','') if source else '',
                            EXPIRES=player.get('LINEUP_VALID_UNTIL','') if source else '',
                            REPLAY_CHECK=check['V8_CHECK'], PASSED_V8=recovered and check['V8_PICK']=='YES',
                            DIAGNOSTIC=diagnostics.get(team,'NO_ELIGIBLE_FALLBACK'),
                            QUOTE_TIME=row['QUOTE_TIME'], CAPTURED_AT=row['CAPTURED_AT'],
                            POLICY=POLICY, MODE='OBSERVATION_ONLY'))
    cohort = [r for r in details if r['TARGET_OVER']]
    counts = Counter(r['SOURCE'] for r in cohort if r['RECOVERED'])
    totals = dict(RUN_ID=run_id, DATE=day, CHECKED_AT=now.isoformat(), MISSING=len(cohort),
                  PLAYERS=len({(r['TEAM'],r['PLAYER']) for r in cohort}),
                  RECOVERED=sum(counts.values()), STILL_MISSING=len(cohort)-sum(counts.values()),
                  CLEAN_CURRENT=counts['CLEAN_CURRENT'], EARLIER_FIVE=counts['EARLIER_FIVE'],
                  EARLIER_BENCH=counts['EARLIER_BENCH'], PASSED_V8=sum(r['PASSED_V8'] for r in cohort),
                  TEAM_DIAGNOSTICS=json.dumps(diagnostics, sort_keys=True), POLICY=POLICY,
                  MODE='OBSERVATION_ONLY', COHORT='V6 selected SCREEN overs missing lineup/clock; per run, not cumulative')
    return details, totals


def append_observations(book, tab, rows):
    """First column is the immutable observation key."""
    import gspread
    if not rows:
        return 0
    fields = list(rows[0])
    try:
        ws = book.worksheet(tab)
    except gspread.exceptions.WorksheetNotFound:
        ws = book.add_worksheet(title=tab, rows=max(100, len(rows)+1), cols=len(fields))
        header, seen = [], set()
    else:
        headers, keys = ws.batch_get(['1:1', 'A:A'])
        header = headers[0] if headers else []
        seen = {row[0] for row in keys if row}
        if (header or seen) and header != fields:
            raise ValueError(f'Unexpected {tab} columns')
    new = []
    for row in rows:
        key = row[fields[0]]
        if key not in seen:
            new.append([row[k] for k in fields])
            seen.add(key)
    if new:
        if header:
            ws.append_rows(new, value_input_option='RAW')
        else:
            ws.update(range_name='A1', values=[fields, *new], value_input_option='RAW')
        # A throttled readback must retry only the GET, never the append.
        if not {r[0] for r in new}.issubset(ws.col_values(1)):
            raise RuntimeError(f'{tab} readback failed')
    return len(new)


def save(book, details, totals):
    """Idempotent per-run history. A refresh never rewrites earlier observations."""
    return {DETAIL: append_observations(book, DETAIL, details),
            SUMMARY: append_observations(book, SUMMARY, [totals])}
