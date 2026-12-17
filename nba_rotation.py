"""NBA rotation context. Uses only evidence available at selection time."""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from role_history import instant, names, norm
from workload_policy import flag, number

POLICY = 'nba-rotation-v3'
SELECTION_POLICY = 'qualified-ev-workload-gated-v3'


def team_profiles(logs, roster, day, season):
    """Unknown players are never presumed to be low-impact reserves."""
    by_player = defaultdict(list)
    dates = defaultdict(set)
    for row in logs:
        date = str(row.get('GAME_DATE', ''))[:10]
        team = row.get('TEAM_ABBREVIATION')
        if not team or row.get('SEASON') != season or not date or date >= day:
            continue
        dates[team].add(date)
        by_player[team, norm(row.get('PLAYER_NAME'))].append(row)

    profiles = {}
    for team, days in dates.items():
        profiles[team] = dict(recent=sorted(days, reverse=True)[:3], starters=set(), fringe={})
    for player in roster:
        team = player.get('CURRENT_TEAM')
        key = norm(player.get('PLAYER_NAME'))
        if not key or team not in profiles:
            continue
        profile = profiles[team]
        if player.get('STARTER_STATUS') == 'STARTER':
            profile['starters'].add(key)
            continue
        sample = sorted(by_player[team, key], key=lambda r: str(r['GAME_DATE']), reverse=True)[:10]
        if (len(sample) < 5 or len({str(r['GAME_DATE'])[:10] for r in sample}) != len(sample)
                or len({str(r.get('PLAYER_ID')) for r in sample}) != 1
                or not all(r.get('STARTER_STATUS') == 'BENCH' and flag(r.get('ROLE_CONTEXT_VERIFIED'))
                           for r in sample)):
            continue
        minutes = [number(r.get('MIN')) for r in sample]
        if (all(m is not None and 0 < m < 18 for m in minutes)
                and max(mean(minutes), mean(minutes[:3])) < 12):
            profile['fringe'][key] = max(mean(minutes), mean(minutes[:3]))
    return profiles


def reconcile(history, context, player, report, profile):
    """Reconcile official outs with incomplete projected inactive lists.

    Apply the same reserve exclusions to today and every historical game.
    Never treat an unresolved rotation player's status as a known absence.
    """
    team, subject = context['team'], norm(player.get('PLAYER_NAME'))
    absent = names(player.get('TEAMMATE_ABSENCES'))
    confidence = player.get('LINEUP_CONFIDENCE')
    starters = profile.get('starters', set())
    verified = (context['verified'] and flag(player.get('ROLE_HISTORY_REQUIRED'))
                and flag(player.get('TEAMMATE_CONTEXT_VERIFIED')) and absent is not None
                and player.get('STATUS') == 'AVAILABLE'
                and context['role'] in ('STARTER', 'BENCH')
                and confidence in ('CONFIRMED', 'PROJECTED')
                and instant(player.get('LINEUP_VALID_UNTIL')) is not None)
    outs = set(absent or [])
    uncertain = set()
    seen = set()
    for row in report.get('players', []):
        if row.get('team') != team:
            continue
        key, status = norm(row.get('player')), str(row.get('status', '')).upper()
        if not key or key in seen:
            verified = False
        seen.add(key)
        if key == subject:
            verified = verified and status == 'AVAILABLE'
        elif status == 'OUT':
            if key in starters or (confidence == 'CONFIRMED' and key not in outs):
                verified = False
            outs.add(key)
        elif status != 'AVAILABLE' or flag(row.get('minutes_restricted')):
            uncertain.add(key)
        elif key in outs:
            verified = False

    # Several small absences together can still move a rotation materially.
    fringe = profile.get('fringe', {})
    ignored = set(fringe) - starters - {subject}
    def material(missing):
        minor = ignored.intersection(missing)
        return sorted(set(missing) - minor) if sum(fringe[k] for k in minor) < 15 else sorted(missing)

    affected = outs | uncertain
    material_now = set(material(affected))
    for row in history:
        old = names(row['absences'])
        row['absences'] = material(old) if old is not None else None
    recent = profile.get('recent', [])
    played = {str(r['date'])[:10] for r in history if r['team'] == team}
    if len(recent) < 3 or not played.issuperset(recent):
        verified = False
        context['source_note'] = 'Last three team games not verified as played'
    context.update(verified=verified and subject not in outs, require_teammate_history=True,
                   teammate_absences=sorted(outs & material_now),
                   teammate_uncertain=flag(player.get('TEAMMATE_UNCERTAIN')) or bool(uncertain & material_now))
    return (f'{confidence or "MISSING"} lineup; {len(outs & material_now)} rotation outs; '
            f'{len(uncertain & material_now)} unresolved; {len(affected - material_now)} reserve flags discounted')


def lower_open(row, now, day):
    """Recheck both evidence clocks after model generation and sheet uploads."""
    checked, until = instant(row.get('WORKLOAD_CHECKED_AT')), instant(row.get('WORKLOAD_VALID_UNTIL'))
    try:
        baseline = date.fromisoformat(str(row.get('WORKLOAD_BASELINE_SINCE')))
    except ValueError:
        return False
    return bool(row.get('WORKLOAD_POLICY') == POLICY and row.get('WORKLOAD_STATUS') == 'STABLE'
                and row.get('WORKLOAD_DATE') == day and (number(row.get('WORKLOAD_HISTORY_N')) or 0) >= 8
                and baseline.isoformat() < day
                and checked and until and checked <= now < until and now-checked < timedelta(hours=6))
