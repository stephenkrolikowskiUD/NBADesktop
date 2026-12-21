"""NBA rotation context. Uses only evidence available at selection time."""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from role_history import instant, names, norm
from workload_policy import flag, number, trade_held

PRIOR_POLICY = 'nba-rotation-v3'
PRIOR_SELECTION_POLICY = 'qualified-ev-workload-gated-v5'
V5_POLICY = 'nba-rotation-v4'
POLICY = 'nba-rotation-v6'
SELECTION_POLICY = 'qualified-ev-workload-gated-v6'
TRADE_FIELDS = ['TRADE_STATUS', 'PREVIOUS_TEAM', 'NEW_TEAM_GAMES', 'NEW_TEAM_MIN', 'NEW_TEAM_SINCE']


def trade_protection(workload, games, team, day, season, now, *, replay_v5=False):
    """Compare the roster to played teams before any prior-season sample substitution."""
    this_season = {}
    previous, identities = [], set()
    ambiguous = False
    complete = True
    for game in games:
        d = str(game.get('GAME_DATE', ''))[:10]
        club = str(game.get('TEAM_ABBREVIATION') or '').strip().upper()
        minutes = number(game.get('MIN'))
        player_id = number(game.get('PLAYER_ID'))
        if not replay_v5 and game.get('SEASON') == season and d < day and minutes != 0:
            try:
                date.fromisoformat(d)
            except ValueError:
                complete = False
            if (not player_id or player_id <= 0 or not player_id.is_integer() or not minutes or minutes < 0
                    or club in ('', 'NAN', 'NONE')):
                complete = False
        if not d or d >= day or not minutes or minutes <= 0 or club in ('', 'NAN', 'NONE'):
            continue
        if player_id:
            identities.add(player_id)
        if game.get('SEASON') != season:
            previous.append((d, club))
            continue
        if d in this_season and this_season[d] != (club, minutes):
            ambiguous = True
        this_season[d] = (club, minutes)

    # A return to a former team starts a new stint. Do not count the first stint.
    stint, old_team = [], ''
    for d in sorted(this_season, reverse=True):
        club, minutes = this_season[d]
        if club != team:
            old_team = club
            break
        stint.append((d, minutes))
    # Protect early-season acquisitions even when the analysis sample is last season.
    in_season_move = bool(old_team)
    if not old_team and previous:
        last_team = max(previous)[1]
        if last_team != team:
            old_team = last_team
    ambiguous = ambiguous or len(identities) > 1
    if not old_team and not ambiguous:
        return dict(workload, TRADE_STATUS='NO_CHANGE')

    n = len(stint)
    if ambiguous:
        stage = 'CONFLICTING_HISTORY'
    elif not replay_v5 and not in_season_move and complete and n >= 20:
        stage = 'ESTABLISHED'
    elif n < 3:
        stage = 'RESEARCH_ONLY'
    elif n < 8:
        stage = 'OBSERVATION_ONLY'
    elif (lower_open(workload, now, day, replay_v5=replay_v5)
          and str(workload['WORKLOAD_BASELINE_SINCE']) >= stint[-1][0]):
        stage = 'CLEARED'
    else:
        stage = 'AWAITING_STABILITY'
    note = ('Conflicting player or game history' if ambiguous else
            f'Team change {old_team} to {team}: {n} games, {stage}')
    result = dict(workload, TRADE_STATUS=stage, PREVIOUS_TEAM=old_team,
                  NEW_TEAM_GAMES=n, NEW_TEAM_SINCE=stint[-1][0] if stint else '',
                  NEW_TEAM_MIN=mean(m for _, m in stint) if stint else '',
                  WORKLOAD_CONTEXT=note + '; ' + workload.get('WORKLOAD_CONTEXT', ''))
    if stage not in ('CLEARED', 'ESTABLISHED'):
        result.update(OVER_RECOMMENDATION_STATUS='RESEARCH_ONLY',
                      WORKLOAD_REASON=note + '; ' + workload.get('WORKLOAD_REASON', ''))
    return result


def team_profiles(logs, roster, day, season, roles=(), *, prior=False):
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
        sample = sorted(by_player.get((team, key), ()), key=lambda r: str(r['GAME_DATE']), reverse=True)[:10]
        if (len(sample) < 5 or len({str(r['GAME_DATE'])[:10] for r in sample}) != len(sample)
                or len({str(r.get('PLAYER_ID')) for r in sample}) != 1
                or not all(r.get('STARTER_STATUS') == 'BENCH' and flag(r.get('ROLE_CONTEXT_VERIFIED'))
                           for r in sample)):
            continue
        minutes = [number(r.get('MIN')) for r in sample]
        if (all(m is not None and 0 < m < 18 for m in minutes)
                and max(mean(minutes), mean(minutes[:3])) < 12):
            profile['fringe'][key] = max(mean(minutes), mean(minutes[:3]))
    if not prior:
        _rotation_evidence(profiles, dates, by_player, roster, roles)
    return profiles


def _rotation_evidence(profiles, dates, by_player, roster, roles):
    """Use played team, never current roster team, to attribute historical minutes."""
    members, teams, ids = defaultdict(set), defaultdict(set), defaultdict(set)
    labels = {}
    totals, appearances = defaultdict(dict), defaultdict(set)
    inactive, dressed = defaultdict(set), defaultdict(set)
    invalid = set()
    for row in roster:
        members[row.get('CURRENT_TEAM')].add(norm(row.get('PLAYER_NAME')))
    for (team, key), games in by_player.items():
        labels[key] = str(games[0].get('PLAYER_NAME') or key)
        for game in games:
            d = str(game['GAME_DATE'])[:10]
            minutes = number(game.get('MIN'))
            if minutes is None or minutes < 0 or d in appearances[team, key]:
                invalid.add(key)
            if not minutes or minutes <= 0:
                continue
            teams[key].add(team)
            ids[key].add(str(game.get('PLAYER_ID') or ''))
            appearances[team, key].add(d)
            totals[team, d][key] = minutes
    for row in roles:
        team, d = row.get('TEAM'), str(row.get('ROLE_DATE'))
        if (row.get('EVIDENCE_KIND') != 'FINAL_LINEUP' or d not in dates.get(team, ())
                or not flag(row.get('CONTEXT_VERIFIED')) or not flag(row.get('ROLE_VERIFIED'))):
            continue
        inactive[team, d].update(names(row.get('ABSENCES')) or [])
        if row.get('ROLE') == 'BENCH':
            dressed[team, d].add(norm(row.get('PLAYER_NAME')))

    for team, profile in profiles.items():
        if not members[team]:
            continue
        window = sorted(dates[team], reverse=True)[:8]
        departures, arrivals, off_rotation = set(), set(), set()
        profile.update(window=window, departures=departures, arrivals=arrivals, labels=labels,
                       unused_bench=set(), light_bench={}, idle_reserves=set(), new_starters=set(),
                       off_rotation=off_rotation, incoming=set(), spot={}, returning=set())
        for key in members[team] | {k for d in window for k in totals[team, d]}:
            unique = len(ids[key]) == 1 and not ids[key].intersection({'', 'nan'}) and key not in invalid
            games = [r for r in by_player.get((team, key), [])
                     if str(r['GAME_DATE'])[:10] in window and (number(r.get('MIN')) or 0) > 0]
            if key in members[team] and unique and team not in teams[key] and not by_player.get((team, key)):
                profile['incoming'].add(key)
            if games:
                minutes = [float(r['MIN']) for r in games]
                rotation = (max(minutes) >= 18 or mean(minutes) >= 12
                            or any(r.get('STARTER_STATUS') == 'STARTER' for r in games))
                if rotation and key not in members[team]:
                    departures.add(key)
                if (rotation and teams[key] - {team} and
                        any(str(r['GAME_DATE'])[:10] >= window[-1] for other in teams[key] - {team}
                            for r in by_player[other, key])):
                    arrivals.add(key)
            # A missing stat line alone is not evidence of a DNP. Require a
            # sourced inactive or a final bench listing and a complete team box.
            if (len(window) == 8 and key in profile['starters'] and key in members[team]
                    and not games and by_player.get((team, key))):
                profile['new_starters'].add(key)
            if (len(window) != 8 or key in profile['starters'] or key not in members[team]
                    or key in invalid or len(ids[key]) > 1):
                continue
            if not all((key in inactive[team, d] and key not in totals[team, d] and key not in dressed[team, d]) or
                       (key not in inactive[team, d] and key in dressed[team, d]
                        and sum(totals[team, d].values()) >= 230)
                       for d in window):
                continue
            if not games:
                off_rotation.add(key)
                if unique and all(key in dressed[team, d] for d in window):
                    profile['unused_bench'].add(key)
                if any(r.get('STARTER_STATUS') == 'STARTER' or (number(r.get('MIN')) or 0) >= 18
                       for r in by_player.get((team, key), [])):
                    profile['returning'].add(key)
                elif unique and teams[key] == {team}:
                    profile['idle_reserves'].add(key)
            elif (unique and len(games) < 5 and max(minutes) < 12
                  and not any(r.get('STARTER_STATUS') == 'STARTER' or (number(r.get('MIN')) or 0) >= 18
                              for r in by_player[team, key])
                  and all(r.get('STARTER_STATUS') == 'BENCH' and flag(r.get('ROLE_CONTEXT_VERIFIED'))
                          for r in games)):
                profile['spot'][key] = max(minutes)
            elif (unique and max(minutes) < 12 and appearances[team, key].issuperset(window[:3]) and all(
                    r.get('STARTER_STATUS') == 'BENCH' and flag(r.get('ROLE_CONTEXT_VERIFIED'))
                    for r in games)):
                profile['light_bench'][key] = max(minutes)


def reconcile(history, context, player, report, profile, *, prior=False, replay_v5=False,
              rotation_events=None):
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
                and (confidence in ('CONFIRMED', 'PROJECTED') or
                     (not prior and confidence == 'PROJECTED_BENCH' and context['role'] == 'BENCH'))
                and instant(player.get('LINEUP_VALID_UNTIL')) is not None)
    outs = set(absent or [])
    uncertain = set()
    pending, incoming = set(), set()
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
            if not prior and 'trade pending' in str(row.get('detail', '')).lower():
                if key in profile.get('incoming', set()) and key not in starters:
                    incoming.add(key)
                else:
                    pending.add(key)
        elif status != 'AVAILABLE' or flag(row.get('minutes_restricted')):
            uncertain.add(key)
        elif key in outs:
            verified = False

    # Several small absences together can still move a rotation materially.
    fringe = dict(profile.get('fringe', {}))
    note = ''
    if not prior:
        fringe.update(profile.get('spot', {}))
        # Pending imports who never played here do not vacate local minutes.
        # A departing rotation player or a newly active acquisition still matters.
        outs -= incoming
        departures = profile.get('departures', set())
        arrivals = profile.get('arrivals', set()) | (profile.get('incoming', set()) - outs - incoming)
        returns = profile.get('returning', set()) - outs - uncertain - {subject}
        if not replay_v5:
            # Eight complete boxes with the player dressed but unused are not a return.
            # A new starter assignment, injury update or restriction still matters.
            updates = {norm(r.get('player')) for r in report.get('players', [])
                       if r.get('team') == team}
            unused = profile.get('unused_bench', set()) - updates - starters
            returns |= profile.get('new_starters', set()) - {subject}
            returns -= unused
        changes = []
        for label, keys in [('Recent rotation departure', departures), ('New arrival', arrivals),
                            ('Unresolved trade', pending), ('Potential rotation return', returns)]:
            if keys:
                if rotation_events is not None:
                    rotation_events[label] = set(keys)
                changes.append(label + ': ' + ', '.join(profile['labels'].get(k, k) for k in sorted(keys)))
        if changes:
            context['rotation_change'] = '; '.join(changes)
        idle = (profile.get('off_rotation', set()) & outs) - uncertain - {subject}
        established_outs = len(idle)
        spot = set(profile.get('spot', {})) - {subject}
        historical = {name for row in history for name in (names(row['absences']) or [])}
        if not replay_v5:
            # Reconcile historical-only noise, not new absences or unresolved players.
            # Use peak minutes within the verified window and the shared reserve budget.
            available = historical - outs - uncertain - starters - {subject} - arrivals - updates
            idle |= available & profile.get('idle_reserves', set())
            light = available.intersection(profile.get('light_bench', {})) - set(fringe)
            fringe.update({key: profile['light_bench'][key] for key in light})
            spot |= light
            note = (f'; {len(unused & profile.get("returning", set()))} unused bench returns excluded'
                    f'; {len(idle) - established_outs} inactive history flags'
                    f'; {len(light)} low-minute history flags')
        if idle or spot.intersection(outs | uncertain | historical):
            window = set(profile['window'])
            for row in history:
                if str(row['date'])[:10] not in window:
                    # Do not project eight-game inactivity into older history.
                    row['context_verified'] = False
                elif (old := names(row['absences'])) is not None:
                    row['absences'] = sorted(set(old) - idle)
            outs -= idle
        note += (f'; {established_outs} established outs; {len(incoming)} incoming trade outs excluded; '
                f'{len(departures)} recent departures; {len(arrivals)} arrivals; {len(pending)} unresolved trades')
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
            f'{len(uncertain & material_now)} unresolved; {len(affected - material_now)} reserve flags discounted'
            f'{note}')


def lower_open(row, now, day, *, prior=False, replay_v5=False):
    """Recheck both evidence clocks after model generation and sheet uploads."""
    checked, until = instant(row.get('WORKLOAD_CHECKED_AT')), instant(row.get('WORKLOAD_VALID_UNTIL'))
    try:
        baseline = date.fromisoformat(str(row.get('WORKLOAD_BASELINE_SINCE')))
    except ValueError:
        return False
    policy = PRIOR_POLICY if prior else V5_POLICY if replay_v5 else POLICY
    return bool(row.get('WORKLOAD_POLICY') == policy
                and row.get('WORKLOAD_STATUS') == 'STABLE'
                and row.get('WORKLOAD_DATE') == day and (number(row.get('WORKLOAD_HISTORY_N')) or 0) >= 8
                and baseline.isoformat() < day
                and checked and until and checked <= now < until and now-checked < timedelta(hours=6))


def release_open(row, now, day, *, replay_v5=False):
    if trade_held(row):
        return False
    if row['lean'] in ('UNDER', 'FADE') or row.get('TRADE_STATUS') == 'CLEARED':
        return lower_open(row, now, day, replay_v5=replay_v5)
    return True
