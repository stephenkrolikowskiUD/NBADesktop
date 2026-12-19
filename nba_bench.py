"""Current-only bench projections. Never append these to sourced role history."""
import json
from collections import Counter, defaultdict
from datetime import timedelta

from nba_role_audit import injury_expiry
from role_history import instant, names, norm
from workload_policy import flag, number


def _nba_id(value):
    value = number(value)
    # Negative ESPN fallback IDs are not NBA identities.
    return int(value) if value and value > 0 and value.is_integer() else None


def _bench_id(key, team, days, games, finals):
    if len(days) != 8:
        return None
    ids = set()
    for day in days:
        played, roles = games[team, key, day], finals[team, key, day]
        if len(played) != 1 or len(roles) != 1:
            return None
        game, role = played[0], roles[0]
        absent = names(role.get('ABSENCES'))
        if ((number(game.get('MIN')) or 0) <= 0 or role.get('ROLE') != 'BENCH'
                or role.get('CONFIDENCE') != 'CONFIRMED' or not role.get('SOURCE')
                or not flag(role.get('ROLE_VERIFIED')) or not flag(role.get('CONTEXT_VERIFIED'))
                or absent is None or key in absent):
            return None
        ids.update((_nba_id(game.get('PLAYER_ID')), _nba_id(role.get('PLAYER_ID'))))
    return ids.pop() if len(ids) == 1 else None


def _projection(rows, members, report, team, day, now):
    # Only the starter-only projection shape is eligible. An omitted player
    # on an explicit bench/inactive list is not evidence they are active.
    if len(rows) != 5 or any(r['ROLE'] != 'STARTER' for r in rows):
        return None, 'no starter-only five'
    if any(r['CONFIDENCE'] != 'PROJECTED' or not flag(r['CONTEXT_VERIFIED'])
           or not flag(r['ROLE_VERIFIED']) or flag(r['UNCERTAIN']) or names(r['ABSENCES']) != []
           for r in rows):
        return None, 'not a clean projection'
    keys = {norm(r['PLAYER_NAME']) for r in rows}
    ids = {_nba_id(r['PLAYER_ID']) for r in rows}
    if len(keys) != 5 or len(ids) != 5 or None in ids or any(len(members[k]) != 1 for k in keys):
        return None, 'ambiguous starting five'
    expiry = injury_expiry(report, team, day, now)
    if not expiry or expiry <= now:
        return None, 'no fresh submitted report'
    if any(members[k][0].get('STATUS') != 'AVAILABLE' or
           flag(members[k][0].get('MINUTES_RESTRICTED')) for k in keys):
        return None, 'starter availability unresolved'
    if any(len({r.get(k) for r in rows}) != 1 or not rows[0].get(k)
           for k in ('GAME_ID','GAME_START','OBSERVED_AT','VALID_UNTIL','SOURCE')):
        return None, 'inconsistent projection'
    observed, start, until = (instant(rows[0][k]) for k in ('OBSERVED_AT','GAME_START','VALID_UNTIL'))
    if not observed or not start or not until or not observed <= now < min(start, until, observed+timedelta(hours=6)):
        return None, 'expired projection'
    return (keys, ids, start, min(start, until, observed+timedelta(hours=6), expiry)), ''


def project_bench(roster, current, retained, logs, report, day, now, season):
    """Require agreement of fresh starters, current roster, official health and eight final games."""
    by_team, games, finals = defaultdict(list), defaultdict(list), defaultdict(list)
    dates, members = defaultdict(set), defaultdict(lambda: defaultdict(list))
    for player in roster:
        members[player['CURRENT_TEAM']][norm(player['PLAYER_NAME'])].append(player)
    for row in current:
        if row['ROLE_DATE'] == day and row['EVIDENCE_KIND'] == 'PREGAME_OBSERVATION':
            by_team[row['TEAM']].append(row)
    for row in logs:
        d, team = str(row['GAME_DATE'])[:10], row['TEAM_ABBREVIATION']
        if row['SEASON'] == season and d < day and team in members:
            games[team, norm(row['PLAYER_NAME']), d].append(row)
            dates[team].add(d)
    for row in retained:
        team, d = row.get('TEAM'), str(row.get('ROLE_DATE', ''))
        if row.get('EVIDENCE_KIND') == 'FINAL_LINEUP' and team in members and d < day:
            # Also count team games whose entire stat box is missing.
            dates[team].add(d)
            finals[team, norm(row['PLAYER_NAME']), d].append(row)

    derived, coverage = {}, {}
    for team, players in members.items():
        rows = by_team[team]
        counts = Counter(r['ROLE'] for r in rows)
        info = coverage[team] = dict(starters=counts['STARTER'], bench=counts['BENCH'], fallback=0)
        projection, reason = _projection(rows, players, report, team, day, now)
        if not projection:
            info['skip'] = reason
            continue
        keys, ids, start, until = projection
        days = sorted(dates[team], reverse=True)[:8]
        # Use the official report, not the five-player projection, for outs.
        # reconcile() still resolves uncertainty and discounts verified reserves.
        absent = json.dumps([p['player'] for p in report.get('players', [])
                             if p.get('team') == team and str(p.get('status')).upper() == 'OUT'])
        for key, matches in players.items():
            if not key or key in keys or len(matches) != 1:
                continue
            player = matches[0]
            if (player.get('STARTER_STATUS') or player.get('STATUS') != 'AVAILABLE'
                    or flag(player.get('RETURNING')) or flag(player.get('MINUTES_RESTRICTED'))
                    or instant(player.get('COMMENCE_TIME')) != start):
                continue
            pid = _bench_id(key, team, days, games, finals)
            if not pid or pid in ids:
                info['history_or_identity_hold'] = info.get('history_or_identity_hold', 0) + 1
                continue
            derived[team, key] = dict(player, STARTER_STATUS='BENCH', LINE='BENCH',
                LINEUP_CONFIDENCE='PROJECTED_BENCH', LINEUP_DATE=day,
                LINEUP_SOURCE=rows[0]['SOURCE'],
                LINEUP_CHECKED_AT=rows[0]['OBSERVED_AT'], LINEUP_VALID_UNTIL=until.isoformat(),
                LINEUP_VERIFIED=True, ROLE_HISTORY_REQUIRED=True, TEAMMATE_CONTEXT_VERIFIED=True,
                TEAMMATE_ABSENCES=absent, TEAMMATE_UNCERTAIN=False)
            info['fallback'] += 1
    return [derived.get((r['CURRENT_TEAM'], norm(r['PLAYER_NAME'])), r) for r in roster], coverage
