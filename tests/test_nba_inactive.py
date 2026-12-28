import unittest
from nba_inactive import INACTIVE, inactive_source


class InactiveTests(unittest.TestCase):
    def test_requires_reviewed_game_and_player(self):
        for event, (day, player, team, opponent, url) in INACTIVE.items():
            row = dict(EVENT_ID=event, DATE=day, player=player, team=team, opponent=opponent)
            self.assertEqual(inactive_source(row), url)
            self.assertRegex(url, r'^https://(?:statsdmz\.nba\.com/pdfs/\d{8}/\d{8}_[A-Z]+_book\.pdf|'
                                  r'www\.nba\.com/game/[a-z]+-vs-[a-z]+-\d{10}/box-score)$')
            for field in row:
                self.assertIsNone(inactive_source({**row, field: 'other'}))
        self.assertIsNone(inactive_source({}))
