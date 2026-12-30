"""Pregame minutes sensitivity, never consumed by NBA selection or pricing."""
from collections import Counter, defaultdict
from statistics import mean

from comparison_reporting import clean, instant
from nba_injuries import norm
from nba_minutes_challenger import player_id
from nba_quality_study import _settle
from nba_readiness import performance_eligibility, season_for_date
from workload_policy import number


CAPTURES = 'Blowout_Captures'
RESULTS = 'Blowout_Results'
SUMMARY = 'Blowout_Summary'
POLICY = 'nba-blowout-v1'
MODE = 'OBSERVATION_ONLY'
FIELDS = ('DATE', 'RUN_ID', 'PUBLICATION_ID', 'rank', 'player', 'team', 'opponent',
          'prop_type', 'lean', 'line', 'BOOK', 'ODDS', 'EVENT_ID', 'COMMENCE_TIME',
          'QUOTE_TIME', 'PUBLISHED_AT_UTC')
WIDE = 8
LARGE = 15


def _spread(pick, events, teams, now):
    # The display's SPREAD can be a placeholder zero when only totals arrived.
    offers = []
    for event in events:
        if (event.get('id') != pick['EVENT_ID']
                or instant(event.get('commence_time')) != instant(pick['COMMENCE_TIME'])):
            continue
        home, away = event['home_team'], event['away_team']
        if {teams.get(home), teams.get(away)} != {pick['team'], pick['opponent']}:
            continue
        for book in event.get('bookmakers', []):
            if book.get('key') != 'draftkings':
                continue
            for market in book.get('markets', []):
                if market.get('key') != 'spreads':
                    continue
                stamp = instant(market.get('last_update') or book.get('last_update'))
                if not stamp or not 0 <= (now - stamp).total_seconds() <= 14400:
                    continue
                outcomes = market.get('outcomes', [])
                points = {o['name']: number(o.get('point')) for o in outcomes}
                if (len(outcomes) == 2 and set(points) == {home, away}
                        and None not in points.values() and points[home] == -points[away]):
                    offers.append((points[home if teams[home] == pick['team'] else away],
                                   stamp.isoformat()))
    return offers[0] if len(offers) == 1 else ('', '')


def team_form(logs, day):
    """Recent scoring margin proxy, not a prediction. Exclude incomplete team totals."""
    sides = defaultdict(list)
    for g in logs:
        date = str(g['GAME_DATE'])[:10]
        if g['SEASON'] == season_for_date(day) and date < day:
            sides[date, g['TEAM_ABBREVIATION'], g['GAME_OPP']].append(g)
    totals, margins = {}, defaultdict(list)
    for key, rows in sides.items():
        if (len({player_id(g['PLAYER_ID']) for g in rows}) != len(rows)
                or any(not player_id(g['PLAYER_ID']) or number(g.get('PTS')) is None
                       or number(g.get('MIN')) is None for g in rows)):
            continue
        minutes = sum(float(g['MIN']) for g in rows)
        # Whole-minute box scores have rounding noise. Both clubs must agree on OT.
        for duration in range(240, 366, 25):
            if abs(minutes - duration) <= 5:
                totals[key] = duration, sum(float(g['PTS']) for g in rows)
                break
    for (date, team, opp), (duration, points) in totals.items():
        other = totals.get((date, opp, team))
        if other and duration == other[0] and points != other[1]:
            margins[team].append((date, points - other[1]))
    return {team: mean(m for _, m in sorted(games, reverse=True)[:10])
            for team, games in margins.items() if len(games) >= 5}


def stress(pick, games, spread):
    # Losing time is a stress scenario, not a forecast of a player's substitutions.
    out = dict(PLAYER_ID='', HISTORY_N=0, BASE_MIN='', RATE='', MIN_TO_LINE='',
               BASE_STAT='', MINUS_5_STAT='', MINUS_8_STAT='', SENSITIVITY='UNKNOWN',
               DECISION='TRACK_ONLY', REASON='MISSING_HISTORY')
    day, metric = pick['DATE'], pick['prop_type']
    rows = [g for g in games if g['TEAM_ABBREVIATION'] == pick['team']
            and g['SEASON'] == season_for_date(day) and str(g['GAME_DATE'])[:10] < day
            and (number(g.get('MIN')) or 0) > 0]
    rows.sort(key=lambda g: str(g['GAME_DATE']), reverse=True)
    ids = {player_id(g['PLAYER_ID']) for g in rows}
    if len(ids) != 1 or '' in ids or len({str(g['GAME_DATE'])[:10] for g in rows}) != len(rows):
        return out
    recent, earlier = number(pick.get('ROLE_RECENT_MIN')), number(pick.get('ROLE_EARLIER_MIN'))
    rows = rows[:10]
    out.update(PLAYER_ID=next(iter(ids)), HISTORY_N=len(rows))
    if recent and earlier and 0 < min(recent, earlier) <= max(recent, earlier) <= 60:
        out['BASE_MIN'] = (recent + earlier) / 2
    if (not out['BASE_MIN'] or len(rows) < 5 or metric in ('DD', 'TD')
            or any(number(g.get(metric)) is None for g in rows)):
        return out
    rate = sum(float(g[metric]) for g in rows) / sum(float(g['MIN']) for g in rows)
    if rate <= 0:
        return out
    line = float(pick['line'])
    out.update(RATE=rate, MIN_TO_LINE=line/rate)
    for k, cut in [('BASE_STAT', 0), ('MINUS_5_STAT', 5), ('MINUS_8_STAT', 8)]:
        out[k] = rate * max(0, out['BASE_MIN'] - cut)
    if pick['lean'] == 'UNDER':
        out['REASON'] = 'UNDER_NO_FLIP'
        return out
    if out['BASE_STAT'] <= line:
        out['SENSITIVITY'] = 'BELOW_AT_BASE'
    elif out['MINUS_5_STAT'] <= line:
        out['SENSITIVITY'] = 'AT_5'
    elif out['MINUS_8_STAT'] <= line:
        out['SENSITIVITY'] = 'AT_8'
    else:
        out['SENSITIVITY'] = 'CLEARS_8'
    if spread == '':
        out['REASON'] = 'MISSING_SPREAD'
    elif abs(spread) >= WIDE and out['SENSITIVITY'] in ('AT_5', 'BELOW_AT_BASE'):
        out.update(DECISION='PASS', REASON='WIDE_' + out['SENSITIVITY'])
    else:
        out.update(DECISION='KEEP', REASON='NO_COMBINED_FLAG')
    return out


def capture(day, run, now, picks, logs, events, teams):
    history = defaultdict(list)
    for g in logs:
        history[norm(g['PLAYER_NAME'])].append(g)
    form = team_form(logs, day)
    output = []
    for pick in picks:
        if (pick.get('DATE') != day or pick.get('RUN_ID') != run or not clean(pick.get('PUBLICATION_ID'))
                or (number(pick.get('rank')) or 0) < 1
                or not performance_eligibility(pick, season_for_date(day))[0]
                or not instant(pick['PUBLISHED_AT_UTC']) <= now < instant(pick['COMMENCE_TIME'])):
            continue
        spread, stamp = _spread(pick, events, teams, now)
        team, opp = pick['team'], pick['opponent']
        gap = form[team] - form[opp] if team in form and opp in form else ''
        output.append(dict(KEY=POLICY + '|' + pick['PUBLICATION_ID'],
                           **{k: pick[k] for k in FIELDS}, CAPTURED_AT=now.isoformat(),
                           TEAM_SPREAD=spread, SPREAD_AT=stamp, FORM_GAP=gap,
                           **stress(pick, history[norm(pick['player'])], spread),
                           POLICY=POLICY, MODE=MODE))
    if len({r['KEY'] for r in output}) != len(output):
        raise ValueError('Duplicate blowout publication')
    return output


def fourth_minutes(payload, pid, minutes, periods):
    """Reconstruct stints only when substitutions reconcile with full-game minutes."""
    athletes = [a for side in payload['boxscore']['players']
                for a in side['statistics'][0]['athletes'] if str(a['athlete']['id']) == pid]
    if len(athletes) != 1 or not isinstance(athletes[0].get('starter'), bool):
        return ''
    entered = 0 if athletes[0]['starter'] else None
    end = 2880 + (periods - 4) * 300
    stints = []
    for play in payload.get('plays', []):
        if play.get('type', {}).get('text') != 'Substitution':
            continue
        ids = [str(a['athlete']['id']) for a in play['participants']]
        if len(ids) != 2:
            return ''
        if pid not in ids:
            continue
        period = int(play['period']['number'])
        m, s = map(float, play['clock']['displayValue'].split(':'))
        tick = min(4, period)*720 + max(0, period-4)*300 - m*60 - s
        if not 0 <= tick <= end or (stints and tick < stints[-1][1]):
            return ''
        if ids[0] == pid and entered is None:
            entered = tick
        elif ids[1] == pid and entered is not None and tick >= entered:
            stints.append((entered, tick))
            entered = None
        else:
            return ''
    if entered is not None:
        stints.append((entered, end))
    if not stints or abs(sum(b-a for a, b in stints)/60 - minutes) > 1:
        return ''
    return sum(max(0, min(2880, b) - max(2160, a)) for a, b in stints)/60


def context(payload, box, abbr):
    game = payload['header']['competitions'][0]
    if str(game['id']) != str(box['ESPN_EVENT_ID']) or not game['status']['type']['completed']:
        raise ValueError('Wrong or unfinished game')
    sides = {abbr(c['team']['abbreviation']): c for c in game['competitors']}
    team, opp = box['TEAM_ABBREVIATION'], box['GAME_OPP']
    if set(sides) != {team, opp}:
        raise ValueError('Wrong matchup')
    scores = []
    for side in (sides[team], sides[opp]):
        parts = [int(x.get('displayValue', x.get('value'))) for x in side['linescores']]
        if len(parts) < 4 or sum(parts) != int(side['score']):
            raise ValueError('Incomplete period totals')
        scores.append(parts)
    a, b = scores
    if len(a) != len(b):
        raise ValueError('Inconsistent period totals')
    try:
        q4 = fourth_minutes(payload, str(box['ESPN_PLAYER_ID']), float(box['MIN']), len(a))
    except (KeyError, IndexError, ValueError, TypeError):
        q4 = ''
    return dict(Q3_MARGIN=sum(a[:3])-sum(b[:3]), FINAL_MARGIN=sum(a)-sum(b), Q4_MIN=q4)


def _matches(r, p):
    if p.get('publication_cohort') != 'VERIFIED_PREGAME_FEED':
        return False
    for k in FIELDS:
        if k in ('rank', 'line', 'ODDS'):
            if number(r[k]) != number(p.get(k)):
                return False
        elif k in ('QUOTE_TIME', 'COMMENCE_TIME', 'PUBLISHED_AT_UTC'):
            if instant(r[k]) != instant(p.get(k)):
                return False
        elif clean(r[k]) != clean(p.get(k)):
            return False
    return True


def report(captures, published, boxes, logs, today, previous, lookup):
    receipts, finals, stats = defaultdict(list), defaultdict(list), defaultdict(list)
    for p in published:
        if clean(p.get('PUBLICATION_ID')):
            receipts[p['PUBLICATION_ID']].append(p)
    for group, rows in [(finals, boxes), (stats, logs)]:
        for g in rows:
            group[str(g['GAME_DATE'])[:10], norm(g['PLAYER_NAME']), g['TEAM_ABBREVIATION'],
                  g['GAME_OPP']].append(g)
    old = {r['KEY']: r for r in previous}
    output, seen = [], set()
    for r in captures:
        key = r['KEY']
        if (r['POLICY'] != POLICY or r['MODE'] != MODE or key != POLICY + '|' + r['PUBLICATION_ID']
                or key in seen or r['DECISION'] not in ('PASS', 'KEEP', 'TRACK_ONLY')
                or not performance_eligibility(dict(r, MARKET_VALIDATED=True), season_for_date(r['DATE']))[0]
                or not instant(r['PUBLISHED_AT_UTC']) <= instant(r['CAPTURED_AT']) < instant(r['COMMENCE_TIME'])):
            raise ValueError('Invalid blowout capture')
        seen.add(key)
        item = dict(r, STATUS='PENDING', HIT='', ACTUAL_STAT='', ACTUAL_MIN='', MIN_LOST='',
                    Q3_MARGIN='', FINAL_MARGIN='', Q4_MIN='', LIVE_NET='', SHADOW_NET='', DELTA_NET='')
        output.append(item)
        matches = receipts[r['PUBLICATION_ID']]
        if len(matches) != 1 or not _matches(r, matches[0]):
            item['STATUS'] = 'UNVERIFIED'
            continue
        p = matches[0]
        if r['DATE'] >= today:
            continue
        if p.get('HIT') == 'DNP':
            item['STATUS'] = 'DNP'
            continue
        actual = number(p.get('ACTUAL_STAT'))
        if actual is None or p.get('HIT') not in ('YES', 'NO', 'PUSH'):
            continue
        hit, net = _settle(r, actual)
        if hit != p['HIT']:
            item['STATUS'] = 'GRADE_MISMATCH'
            continue
        # Missing context is a no-change observation, never a manufactured saving.
        shadow = 0 if r['DECISION'] == 'PASS' else net
        item.update(STATUS='SETTLED', HIT=hit, ACTUAL_STAT=actual, LIVE_NET=net,
                    SHADOW_NET=shadow, DELTA_NET=shadow-net)
        prev = old.get(key, {})
        if prev.get('STATUS') == 'SETTLED' and _matches(prev, p):
            for field in ('ACTUAL_MIN', 'Q3_MARGIN', 'FINAL_MARGIN', 'Q4_MIN'):
                item[field] = prev.get(field, '')
        ident = r['DATE'], norm(r['player']), r['team'], r['opponent']
        games = finals[ident]
        if len(games) == 1 and games[0].get('FINAL') and not games[0].get('DNP'):
            box = games[0]
            if (number(box.get('MIN')) or 0) > 0:
                item['ACTUAL_MIN'] = float(box['MIN'])
                item.update(lookup(box))
        elif not games and len(stats[ident]) == 1:
            g = stats[ident][0]
            if (player_id(r['PLAYER_ID']) and player_id(g.get('PLAYER_ID')) == player_id(r['PLAYER_ID'])
                    and (number(g.get('MIN')) or 0) > 0 and item['ACTUAL_MIN'] == ''):
                item['ACTUAL_MIN'] = float(g['MIN'])
        if number(item['ACTUAL_MIN']) is not None and number(r['BASE_MIN']) is not None:
            item['MIN_LOST'] = float(r['BASE_MIN']) - float(item['ACTUAL_MIN'])
    if old.keys() - seen:
        raise ValueError('Missing historical blowout captures')
    return output


def summarize(results):
    groups, seen = defaultdict(list), set()
    for r in sorted(results, key=lambda r: instant(r['PUBLISHED_AT_UTC'])):
        key = r['EVENT_ID'], norm(r['player']), r['prop_type'], r['lean']
        if key in seen:
            continue
        seen.add(key)
        labels = ['ALL', r['lean'], r['DECISION'], r['SENSITIVITY'], 'PROP_' + r['prop_type']]
        if number(r['rank']) in (1, 2):
            labels.extend(['TOP_2', 'TOP_2_' + r['DECISION']])
        spread, gap = number(r['TEAM_SPREAD']), number(r['FORM_GAP'])
        if spread is not None:
            labels.append('FAVORITE_8+' if spread <= -WIDE else 'DOG_8+' if spread >= WIDE else 'UNDER_8')
        if gap is not None:
            labels.append('FORM_GAP_10+' if abs(gap) >= 10 else 'FORM_GAP_LT10')
        margin = number(r['Q3_MARGIN'])
        if margin is not None:
            bucket = 'Q3_BEHIND_15+' if margin <= -LARGE else 'Q3_AHEAD_15+' if margin >= LARGE else 'Q3_LT15'
            labels.extend([bucket, f"{r['team']} {r['player']} {bucket}"])
        for label in labels:
            groups[label].append(r)

    output = []
    for label, group in groups.items():
        status = Counter(r['STATUS'] for r in group)
        done = [r for r in group if r['STATUS'] == 'SETTLED']
        kept = [r for r in done if r['DECISION'] != 'PASS']
        mins = [float(r['MIN_LOST']) for r in done if number(r['MIN_LOST']) is not None]
        fourth = [float(r['Q4_MIN']) for r in done if number(r['Q4_MIN']) is not None]
        margins = [float(r['Q3_MARGIN']) for r in done if number(r['Q3_MARGIN']) is not None]
        live, shadow = sum(r['LIVE_NET'] for r in done), sum(r['SHADOW_NET'] for r in done)
        row = dict(GROUP=label, TRACKED=len(group), SETTLED=len(done), PENDING=status['PENDING'],
                   DNP=status['DNP'], UNVERIFIED=status['UNVERIFIED'] + status['GRADE_MISMATCH'],
                   SHADOW_BETS=len(kept), LIVE_NET=live, SHADOW_NET=shadow, DELTA_NET=shadow-live,
                   LIVE_ROI_PCT=100*live/len(done) if done else '',
                   SHADOW_ROI_PCT=100*shadow/len(kept) if kept else '',
                   MIN_N=len(mins), LOST_5_PLUS=sum(round(m, 5) >= 5 for m in mins),
                   Q3_N=len(margins), WIDE_Q3=sum(abs(m) >= LARGE for m in margins),
                   Q4_N=len(fourth), AVG_Q4_MIN=mean(fourth) if fourth else '',
                   POLICY=POLICY, MODE=MODE)
        for arm, picks in [('LIVE', done), ('SHADOW', kept)]:
            counts = Counter(r['HIT'] for r in picks)
            n = counts['YES'] + counts['NO']
            row[arm + '_HIT_PCT'] = 100 * counts['YES'] / n if n else ''
        output.append(row)
    return output


def run(book, published, boxes, logs, today, warn):
    from gspread.exceptions import WorksheetNotFound
    import nba_sources

    def read(tab):
        try:
            return book.worksheet(tab).get_all_records(value_render_option='UNFORMATTED_VALUE')
        except WorksheetNotFound:
            return []

    cache = {}

    def lookup(box):
        event = str(box['ESPN_EVENT_ID'])
        # Reuse the final-box cache already populated in this grader run.
        if event not in cache:
            try:
                cache[event] = nba_sources._get('/summary', {'event': event}, ttl=86400)
            except Exception as exc:
                cache[event] = None
                warn(f'Blowout period data unavailable for {event}: {type(exc).__name__}')
        if cache[event]:
            try:
                return context(cache[event], box, nba_sources._abbr)
            except (KeyError, IndexError, ValueError, TypeError):
                warn(f'Incomplete blowout period totals for {event}')
                cache[event] = None
        return {}

    rows = report(read(CAPTURES), published, boxes, logs, today, read(RESULTS), lookup)
    return {RESULTS: rows, SUMMARY: summarize(rows)} if rows else {}
