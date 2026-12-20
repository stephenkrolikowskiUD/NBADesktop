"""Conservative workload eligibility, not a fitted probability adjustment."""
import math
from datetime import date, datetime, timedelta
from role_history import names

POLICY = 'workload-stability-v2'
FIELDS = ['WORKLOAD_POLICY', 'WORKLOAD_STATUS', 'WORKLOAD_REASON',
          'WORKLOAD_RECENT_MIN', 'WORKLOAD_EARLIER_MIN', 'WORKLOAD_HISTORY_N',
          'WORKLOAD_CHECKED_AT', 'WORKLOAD_DATE', 'WORKLOAD_VALID_UNTIL',
          'WORKLOAD_BASELINE_SINCE', 'WORKLOAD_CONTEXT']


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def flag(value):
    return str(value).strip().upper() in {'TRUE', '1', 'YES'}


def assess(history, context, day, now, sport):
    """Three recent vs up to ten earlier games; current context must be sourced.

    Canonical history: date, minutes, team, role, pp_unit, opportunities.
    Context is not inferred from output stats. Missing verification fails closed.
    Thresholds are conservative review flags, not fitted winning-pick rules.
    """
    unknown, changed, over_holds = [], [], []
    rotation = context.get('rotation_v4') and sport == 'NBA'
    by_day = {}
    duplicate = False
    for row in history:
        d = str(row.get('date', ''))[:10]
        try:
            date.fromisoformat(d)
        except ValueError:
            continue
        if d >= day:
            continue
        if d in by_day and row != by_day[d]:
            duplicate = True
        by_day.setdefault(d, row)
    rows = [by_day[d] for d in sorted(by_day, reverse=True)][:13]
    # Only a contiguous recent stretch can establish a new baseline. Never
    # cherry-pick older matching games across intervening role changes.
    baseline_since, context_note = '', ''
    absences = names(context.get('teammate_absences', []))
    if flag(context.get('require_teammate_history')):
        comparable = []
        for row in rows:
            same = (row.get('team') == context.get('team')
                    and str(row.get('role') or '').upper() == str(context.get('role') or '').upper()
                    and flag(row.get('context_verified'))
                    and absences is not None and names(row.get('absences')) == absences)
            if sport == 'NHL' and not flag(context.get('goalie')):
                same = same and str(row.get('pp_unit') or '') == str(context.get('pp_unit') or '')
            if not same:
                break
            comparable.append(row)
        if len(comparable) >= 8:
            rows = comparable
            baseline_since = str(rows[-1]['date'])[:10]
            context_note = 'Same role and teammate availability across the comparison games'
        else:
            unknown.append('Need eight consecutive games with sourced comparable role and teammate context')
    if duplicate:
        unknown.append('Conflicting duplicate game history')
    minutes = [number(r.get('minutes')) for r in rows]
    enough = len(rows) >= 8 and all(v is not None and v > 0 for v in minutes)
    recent = sum(minutes[:3])/3 if enough else None
    earlier = sum(minutes[3:])/len(minutes[3:]) if enough else None
    if not enough:
        unknown.append('Need three recent and five earlier measured workload games')
    elif abs(recent-earlier) >= max(3 if sport == 'NBA' else 2, .15*earlier):
        changed.append('Recent minutes differ materially from the earlier role')
        if recent < earlier:
            over_holds.append('Reduced minutes')
    team = str(context.get('team') or '').strip()
    if not team or any(not r.get('team') for r in rows):
        unknown.append('Team identity incomplete')
    elif any(r['team'] != team for r in rows):
        changed.append('Team change in comparison history')
    if rotation and context.get('rotation_change'):
        changed.append(context['rotation_change'])
    if context.get('teammate_absences') and absences != [] and not baseline_since:
        if not rotation:
            changed.append('Teammate absence or uncertainty may redistribute workload')
        elif rows and flag(rows[0].get('context_verified')) and names(rows[0].get('absences')) is not None:
            if set(absences) - set(names(rows[0]['absences'])):
                changed.append('New teammate absence relative to last appearance')
    if flag(context.get('teammate_uncertain')):
        (unknown if rotation else changed).append('Teammate availability remains uncertain')
    if flag(context.get('returning')) or flag(context.get('restricted')):
        changed.append('Returning player or restricted workload')
        over_holds.append('Return or restriction')
    try:
        stamp = datetime.fromisoformat(str(context.get('checked_at', '')).replace('Z', '+00:00'))
        fresh = stamp.tzinfo is not None and now.tzinfo is not None and 0 <= (now-stamp).total_seconds() <= 6*3600
    except (ValueError, TypeError):
        fresh = False
    if not (fresh and context.get('date') == day and context.get('source')
            and flag(context.get('verified'))):
        unknown.append('Current lineup and teammate context not verified')
    valid_until = stamp+timedelta(hours=6) if fresh else None
    if context.get('valid_until'):
        try:
            expiry = datetime.fromisoformat(str(context['valid_until']).replace('Z', '+00:00'))
            if expiry.tzinfo is None or expiry <= now:
                raise ValueError('Expired context')
            valid_until = min(valid_until, expiry) if valid_until else None
        except (TypeError, ValueError):
            unknown.append('Teammate context expired')
            valid_until = None
    role = str(context.get('role') or '').strip().upper()
    if not role or role in {'UNKNOWN', 'TBD', 'ROSTER'} or any(not r.get('role') for r in rows):
        unknown.append('Current and historical starting role or line assignment unavailable')
    elif any(str(r['role']).upper() != role for r in rows):
        changed.append('Starting role or line assignment changed')
    if (rotation and role == 'BENCH' and flag(context.get('verified')) and len(rows) >= 3
            and all(r.get('role') == 'STARTER' and flag(r.get('context_verified')) for r in rows[:3])):
        over_holds.append('Moved to bench')
    if sport == 'NHL' and not flag(context.get('goalie')):
        unit = str(context.get('pp_unit') or '').strip().upper()
        if not unit or unit in {'UNKNOWN', 'TBD'} or any(not r.get('pp_unit') for r in rows):
            unknown.append('Power-play assignment history unavailable')
        elif any(str(r['pp_unit']).upper() != unit for r in rows):
            changed.append('Power-play assignment changed')
    if sport == 'NBA':
        opportunity = [number(r.get('opportunities')) for r in rows]
        if not enough or any(v is None or v < 0 for v in opportunity):
            unknown.append('Usage evidence incomplete')
        else:
            new, old = sum(opportunity[:3])/3, sum(opportunity[3:])/len(opportunity[3:])
            if abs(new-old) >= max(2, .25*old):
                changed.append('Recent opportunities differ materially from the earlier role')
                if new < old:
                    over_holds.append('Reduced opportunities')
    status = 'CHANGING' if changed else 'UNKNOWN' if unknown else 'STABLE'
    if status != 'STABLE' and context.get('source_note'):
        unknown.append(str(context['source_note']))
    if rotation and over_holds:
        changed.append('Over held: ' + ', '.join(over_holds))
    result = dict(zip(FIELDS, [POLICY, status, '; '.join(changed+unknown) or 'Comparable workload and verified context',
                            recent, earlier, len(rows), now.isoformat(), day,
                            valid_until.isoformat() if valid_until else '',
                            baseline_since, context_note]))
    if rotation:
        result['OVER_RECOMMENDATION_STATUS'] = 'RESEARCH_ONLY' if over_holds else 'ELIGIBLE'
    return result


def trade_held(workload):
    if workload.get('TRADE_STATUS') == 'ESTABLISHED':
        return not (workload.get('WORKLOAD_POLICY') == 'nba-rotation-v6'
                    and (number(workload.get('NEW_TEAM_GAMES')) or 0) >= 20)
    return workload.get('TRADE_STATUS', 'NO_CHANGE') not in ('NO_CHANGE', 'CLEARED')


def classify(row, workload):
    side = str(row.get('lean', '')).upper()
    blocked = side in {'UNDER', 'FADE'} and workload.get('WORKLOAD_STATUS') != 'STABLE'
    if side == 'OVER' and workload.get('OVER_RECOMMENDATION_STATUS') == 'RESEARCH_ONLY':
        blocked = True
    return {**row, **workload, 'RECOMMENDATION_STATUS': 'RESEARCH_ONLY' if blocked or trade_held(workload) else 'ELIGIBLE'}
