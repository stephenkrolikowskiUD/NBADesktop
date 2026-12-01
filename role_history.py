"""Persist sourced role observations without treating retrieval as publication proof."""
import json
import re
import unicodedata
from datetime import datetime, timedelta


def norm(value):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode().lower())


def instant(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return parsed if parsed.tzinfo else None
    except (TypeError, ValueError):
        return None


def names(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        return None
    return sorted(set(norm(v) for v in value if norm(v)))


def retain(existing, incoming, now):
    """Latest observation per player/team/game date, never a post-start overwrite."""
    kept = {}
    cutoff = (now.date()-timedelta(days=90)).isoformat()
    horizon = (now.date()+timedelta(days=7)).isoformat()
    for row in existing + incoming:
        day = str(row.get('ROLE_DATE', ''))
        stamp, start = instant(row.get('OBSERVED_AT')), instant(row.get('GAME_START'))
        actual = row.get('EVIDENCE_KIND') == 'FINAL_LINEUP'
        if not cutoff <= day <= horizon or not stamp or stamp > now:
            continue
        if not actual and (not start or stamp >= start):
            continue
        if actual and day >= now.date().isoformat():
            continue
        key = (day, str(row.get('TEAM', '')), norm(row.get('PLAYER_NAME')),
               'FINAL_LINEUP' if actual else 'PREGAME_OBSERVATION')
        old = kept.get(key)
        if not old or stamp > instant(old['OBSERVED_AT']):
            kept[key] = dict(row)
    return [kept[k] for k in sorted(kept)]


def attach(roster, logs, records, day, sport):
    """Match exact normalized name + team + date; ambiguity fails closed."""
    grouped = {}
    for row in records:
        key = (str(row.get('ROLE_DATE')), row.get('TEAM'), norm(row.get('PLAYER_NAME')))
        grouped.setdefault(key, []).append(row)
    def identity(row, current=False):
        if sport == 'NBA':
            return (day if current else str(row.get('GAME_DATE', ''))[:10],
                    row.get('CURRENT_TEAM') or row.get('TEAM_ABBREVIATION'), norm(row.get('PLAYER_NAME')))
        return (day if current else str(row.get('game_date', ''))[:10],
                row.get('team_abbr'), norm(row.get('player_name')))
    def enrich(row, current):
        out = dict(row)
        matches = grouped.get(identity(row, current), [])
        finals = [r for r in matches if r.get('EVIDENCE_KIND') == 'FINAL_LINEUP']
        matches = ([r for r in matches if r.get('EVIDENCE_KIND') != 'FINAL_LINEUP'] if current
                   else finals or matches)
        if len(matches) != 1:
            return out
        r = matches[0]
        verified = all(str(r.get(k)).upper() in {'TRUE', '1'} for k in ('CONTEXT_VERIFIED', 'ROLE_VERIFIED'))
        if not current and r.get('EVIDENCE_KIND') != 'FINAL_LINEUP':
            expiry, start = instant(r.get('VALID_UNTIL')), instant(r.get('GAME_START'))
            verified = verified and bool(expiry and start and expiry >= start)
        out.update(STARTER_STATUS=r.get('ROLE', ''), LINE=r.get('ROLE', ''),
                   PP_UNIT=r.get('PP_UNIT', ''), ROLE_ABSENCES=r.get('ABSENCES', ''),
                   ROLE_CONTEXT_VERIFIED=verified)
        if current:
            out.update(LINEUP_DATE=day, LINEUP_CHECKED_AT=r.get('OBSERVED_AT', ''),
                       LINEUP_SOURCE=r.get('SOURCE', ''), LINEUP_VERIFIED=r.get('ROLE_VERIFIED', False),
                       LINEUP_CONFIDENCE=r.get('CONFIDENCE', ''), LINEUP_VALID_UNTIL=r.get('VALID_UNTIL', ''),
                       TEAMMATE_CONTEXT_VERIFIED=r.get('CONTEXT_VERIFIED', False),
                       TEAMMATE_ABSENCES=r.get('ABSENCES', ''),
                       TEAMMATE_UNCERTAIN=r.get('UNCERTAIN', False),
                       ROLE_HISTORY_REQUIRED=True)
        return out
    return [enrich(r, True) for r in roster], [enrich(r, False) for r in logs]


def read_history(book):
    try:
        return book.worksheet('Role_History').get_all_records()
    except Exception as exc:
        if exc.__class__.__name__ == 'WorksheetNotFound':
            return []
        # A failed read must not cause an overwrite of retained observations.
        print('Role history unavailable: ' + exc.__class__.__name__)
        return None

