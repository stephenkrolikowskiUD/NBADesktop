"""Public NBA daily lineups; observed projections are not confirmed starters."""
import json
from datetime import timedelta
from zoneinfo import ZoneInfo
import requests
from role_history import instant, norm

BASE = 'https://stats.nba.com/js/data/leaders/00_daily_lineups_'


def parse_lineups(payload, day, now, starts, historical=False):
    if not isinstance(payload, dict) or not isinstance(payload.get('games'), list):
        raise ValueError('NBA lineup schema unavailable')
    output = []
    for game in payload['games']:
        if game.get('gameStatus') != (3 if historical else 1):
            continue
        for side in ('homeTeam', 'awayTeam'):
            team = game.get(side, {})
            abbr = team.get('teamAbbreviation')
            start = instant(starts.get(abbr))
            if not historical and (not start or start <= now):
                continue
            if not historical and start.astimezone(ZoneInfo('America/New_York')).date().isoformat() != day:
                continue
            players = team.get('players', [])
            if len(players) < 5 or len({norm(p.get('playerName')) for p in players}) != len(players):
                continue
            statuses = {str(p.get('lineupStatus', '')).upper() for p in players}
            if not statuses or not statuses.issubset({'CONFIRMED'} if historical else {'CONFIRMED', 'EXPECTED'}):
                continue
            starters = [p for p in players if p.get('position') in {'PG', 'SG', 'SF', 'PF', 'C'}
                        and p.get('rosterStatus') == 'Active']
            if len(starters) != 5:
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
    return output


def fetch_roles(day, now, starts, history_dates=(), get=None):
    """Bounded requests; failures stay unknown. No credentials or paid feed."""
    get = get or requests.get
    records, errors = [], []
    dates = [(day, False)] + [(d, True) for d in sorted(set(history_dates), reverse=True)[:30] if d < day]
    for date, historical in dates:
        try:
            response = get(BASE+date.replace('-', '')+'.json', timeout=12)
            response.raise_for_status()
            records.extend(parse_lineups(response.json(), date, now, starts if not historical else {}, historical))
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            errors.append(date + ': ' + exc.__class__.__name__)
    return records, errors
