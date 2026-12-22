"""Public NBA daily lineups; observed projections are not confirmed starters."""
import json
from datetime import timedelta
from zoneinfo import ZoneInfo
import requests
from role_history import instant, norm

BASE = 'https://stats.nba.com/js/data/leaders/00_daily_lineups_'


def parse_lineups(payload, day, now, starts, historical=False, warnings=None):
    if not isinstance(payload, dict) or not isinstance(payload.get('games'), list):
        raise ValueError('NBA lineup schema unavailable')
    output = []
    rejected = {}
    expected = {team for team, value in starts.items() if instant(value) and instant(value) > now
                and instant(value).astimezone(ZoneInfo('America/New_York')).date().isoformat() == day}
    for game in payload['games']:
        for side in ('homeTeam', 'awayTeam'):
            team = game.get(side, {})
            abbr = team.get('teamAbbreviation')
            if not abbr:
                continue
            if game.get('gameStatus') != (3 if historical else 1):
                rejected[abbr] = 'game status ' + str(game.get('gameStatus'))
                continue
            start = instant(starts.get(abbr))
            if not historical and (not start or start <= now):
                continue
            if not historical and start.astimezone(ZoneInfo('America/New_York')).date().isoformat() != day:
                continue
            players = team.get('players', [])
            if not isinstance(players, list) or len(players) < 5:
                rejected[abbr] = 'fewer than five players'
                continue
            if (any(not isinstance(p, dict) or not p.get('playerName') or not p.get('personId') for p in players)
                    or len({norm(p['playerName']) for p in players}) != len(players)
                    or len({str(p['personId']) for p in players}) != len(players)):
                rejected[abbr] = 'missing or duplicate identity'
                continue
            statuses = {str(p.get('lineupStatus', '')).upper() for p in players}
            if not statuses or not statuses.issubset({'CONFIRMED'} if historical else {'CONFIRMED', 'EXPECTED'}):
                rejected[abbr] = 'unsupported lineup status: ' + ','.join(sorted(statuses))
                continue
            starters = [p for p in players if p.get('position') in {'PG', 'SG', 'SF', 'PF', 'C'}
                        and p.get('rosterStatus') == 'Active']
            if len(starters) != 5:
                rejected[abbr] = f'{len(starters)} active starters'
                continue
            complete = all(p.get('rosterStatus') in {'Active', 'Inactive'} for p in players)
            absent = [p['playerName'] for p in players if p.get('rosterStatus') == 'Inactive']
            for p in players:
                if p.get('rosterStatus') != 'Active' or not p.get('personId') or not p.get('playerName'):
                    continue
                output.append({
                    'PLAYER_NAME': p['playerName'], 'PLAYER_ID': str(p['personId']), 'TEAM': abbr,
                    'ROLE_DATE': day, 'ROLE': 'STARTER' if p in starters else 'BENCH',
                    'PP_UNIT': '', 'ABSENCES': json.dumps(absent), 'UNCERTAIN': False,
                    'ROLE_VERIFIED': True, 'CONTEXT_VERIFIED': complete,
                    'SOURCE': BASE + day.replace('-', '') + '.json',
                    'CONFIDENCE': 'CONFIRMED' if statuses == {'CONFIRMED'} else 'PROJECTED',
                    'OBSERVED_AT': now.isoformat(), 'SOURCE_UPDATED_AT': p.get('timestamp', ''),
                    'VALID_UNTIL': min(now+timedelta(hours=6), start).isoformat() if start else '',
                    'GAME_START': start.isoformat() if start else '', 'GAME_ID': game.get('gameId', ''),
                    'EVIDENCE_KIND': 'FINAL_LINEUP' if historical else 'PREGAME_OBSERVATION'})
    if not historical and warnings is not None:
        for team in sorted(expected - {r['TEAM'] for r in output}):
            warnings.append(f"{team}: {rejected.get(team, 'team missing from feed')}")
    return output


def fetch_roles(day, now, starts, history_dates=(), get=None, *, snapshot=None):
    """Bounded requests; failures stay unknown. No credentials or paid feed."""
    get = get or requests.get
    records, errors = [], []
    dates = [(day, False)] + [(d, True) for d in sorted(set(history_dates), reverse=True)[:30] if d < day]
    for date, historical in dates:
        try:
            response = get(BASE+date.replace('-', '')+'.json', timeout=12)
            response.raise_for_status()
            payload = response.json()
            if not historical and snapshot is not None:
                snapshot['payload'] = payload
            records.extend(parse_lineups(payload, date, now, starts if not historical else {}, historical,
                                         warnings=errors))
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            errors.append(date + ': ' + exc.__class__.__name__)
    return records, errors
