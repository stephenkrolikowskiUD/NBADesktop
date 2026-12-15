import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from workload_policy import assess
from role_history import attach, retain, read_history


class RoleBaselineTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 15, tzinfo=timezone.utc)
        self.history = [dict(date=f'2026-11-{d:02}', minutes=30, opportunities=15,
                             team='BOS', role='STARTER', pp_unit='1', absences='["Star"]',
                             context_verified=True) for d in range(1, 14)]
        self.context = dict(team='BOS', role='STARTER', pp_unit='1', date='2026-11-30',
                            source='test', checked_at=self.now.isoformat(), verified=True,
                            require_teammate_history=True, teammate_absences='["Star"]')

    def check(self, sport='NBA'):
        return assess(self.history, self.context, '2026-11-30', self.now, sport)

    def test_long_term_absence_in_comparable_games_is_not_automatic_veto(self):
        for sport in ('NBA', 'NHL'):
            role = self.check(sport)
            self.assertEqual(role['WORKLOAD_STATUS'], 'STABLE')
            self.assertEqual(role['WORKLOAD_BASELINE_SINCE'], '2026-11-01')

    def test_timestamp_history_returns_iso_cutoff_for_engine_filter(self):
        import pandas as pd
        for row in self.history:
            row['date'] = pd.Timestamp(row['date'])
        self.assertEqual(self.check()['WORKLOAD_BASELINE_SINCE'], '2026-11-01')

    def test_new_absence_uncertainty_and_return_block(self):
        self.context['teammate_absences'] = '["Star", "New injury"]'
        self.assertNotEqual(self.check()['WORKLOAD_STATUS'], 'STABLE')
        self.setUp()
        self.context['teammate_uncertain'] = True
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')
        self.setUp()
        self.context['teammate_absences'] = '[]'
        self.assertNotEqual(self.check()['WORKLOAD_STATUS'], 'STABLE')

    def test_eight_recent_same_role_games_replace_old_baseline_not_cherry_picked(self):
        for row in self.history[:5]:
            row.update(role='BENCH', minutes=15, absences='[]')
        role = self.check()
        self.assertEqual(role['WORKLOAD_STATUS'], 'STABLE')
        self.assertEqual(role['WORKLOAD_HISTORY_N'], 8)
        self.assertEqual(role['WORKLOAD_BASELINE_SINCE'], '2026-11-06')
        self.history[-4]['absences'] = '[]'
        self.assertNotEqual(self.check()['WORKLOAD_STATUS'], 'STABLE')

    def test_missing_history_and_actual_workload_change_stay_blocked(self):
        self.history[-1].pop('context_verified')
        self.assertNotEqual(self.check()['WORKLOAD_STATUS'], 'STABLE')
        self.setUp()
        for row in self.history[-3:]:
            row['minutes'] = 38
        self.assertEqual(self.check()['WORKLOAD_STATUS'], 'CHANGING')

    def observation(self):
        return dict(PLAYER_NAME='Player', TEAM='BOS', ROLE_DATE='2026-11-30',
                    ROLE='STARTER', ABSENCES='[]', CONTEXT_VERIFIED=True,
                    OBSERVED_AT=self.now.isoformat(), GAME_START='2026-11-30T23:00:00+00:00',
                    EVIDENCE_KIND='PREGAME_OBSERVATION', ROLE_VERIFIED=True)

    def test_late_future_and_ambiguous_observations_do_not_replace_pregame(self):
        row = self.observation()
        later = {**row, 'OBSERVED_AT':'2026-12-01T00:00:00+00:00', 'ROLE':'BENCH'}
        self.assertEqual(retain([row], [later], self.now+timedelta(days=1)), [row])
        self.assertEqual(retain([], [{**row,'OBSERVED_AT':'2026-11-30T16:00:00+00:00'}], self.now), [])
        roster, _ = attach([dict(PLAYER_NAME='Player', CURRENT_TEAM='BOS')], [],
                           [row, row], '2026-11-30', 'NBA')
        self.assertNotIn('LINEUP_VERIFIED', roster[0])

    def test_identity_and_dates_are_required_for_history_attachment(self):
        row = self.observation()
        source = [dict(PLAYER_NAME='Player', TEAM_ABBREVIATION='NYK', GAME_DATE='2026-11-30'),
                  dict(PLAYER_NAME='Player', TEAM_ABBREVIATION='BOS', GAME_DATE='2026-11-29')]
        _, logs = attach([], source, [row], '2026-11-30', 'NBA')
        self.assertEqual(logs, source)
        source[0]['TEAM_ABBREVIATION'] = 'BOS'
        _, logs = attach([], source, [row], '2026-11-30', 'NBA')
        self.assertEqual(logs[0]['STARTER_STATUS'], 'STARTER')

    def test_failed_history_read_is_not_empty_history(self):
        class Book:
            def worksheet(self, name):
                raise RuntimeError('no access')
        self.assertIsNone(read_history(Book()))

    def test_final_evidence_preserves_original_observation_and_corrects_history(self):
        row = self.observation()
        row.update(ROLE_DATE='2026-11-29', OBSERVED_AT='2026-11-29T20:00:00+00:00',
                   GAME_START='2026-11-29T23:00:00+00:00', ROLE='BENCH')
        final = {**row, 'ROLE':'STARTER', 'EVIDENCE_KIND':'FINAL_LINEUP', 'OBSERVED_AT':self.now.isoformat()}
        kept = retain([row], [final], self.now)
        self.assertEqual(len(kept), 2)
        _, logs = attach([], [dict(PLAYER_NAME='Player', TEAM_ABBREVIATION='BOS', GAME_DATE='2026-11-29')],
                         kept, '2026-11-30', 'NBA')
        self.assertEqual(logs[0]['STARTER_STATUS'], 'STARTER')

    def test_expired_pregame_observation_is_not_verified_historical_context(self):
        row = self.observation()
        row['VALID_UNTIL'] = '2026-11-30T21:00:00+00:00'
        log = dict(PLAYER_NAME='Player', TEAM_ABBREVIATION='BOS', GAME_DATE='2026-11-30')
        _, logs = attach([], [log], [row], '2026-11-30', 'NBA')
        self.assertFalse(logs[0]['ROLE_CONTEXT_VERIFIED'])

