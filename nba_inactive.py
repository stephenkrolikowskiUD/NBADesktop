"""Manually reviewed NBA final inactive lists, never pregame injury predictions."""

# Odds event ID -> Eastern date, player, team, opponent, official inactive list.
INACTIVE = {
    '77270837bc694d198c10f42937690d75': (
        '2026-10-31', 'Dejounte Murray', 'NOP', 'ATL',
        'https://statsdmz.nba.com/pdfs/20261031/20261031_ATLNOP_book.pdf'),
    '7ea5547b35ef782963e4f384d3414dfa': (
        '2026-11-08', 'Domantas Sabonis', 'SAC', 'MIA',
        'https://statsdmz.nba.com/pdfs/20261108/20261108_MIASAC_book.pdf'),
    '232f705eea406644ff14ad17bcf9aea6': (
        '2026-11-21', 'Karl-Anthony Towns', 'NYK', 'POR',
        'https://statsdmz.nba.com/pdfs/20261121/20261121_PORNYK_book.pdf'),
    '5aeadcadff3284becae4c7279bd252ec': (
        '2026-11-29', 'Zion Williamson', 'NOP', 'POR',
        'https://statsdmz.nba.com/pdfs/20261129/20261129_NOPPOR_book.pdf'),
    'ce2e98943ea5c6540da03670737b9fd1': (
        '2026-12-18', 'Anthony Davis', 'WAS', 'NYK',
        'https://www.nba.com/game/nyk-vs-was-0022600386/box-score'),
}


def inactive_source(pick):
    entry = INACTIVE.get(str(pick.get('EVENT_ID', '')).strip())
    key = tuple(str(pick.get(k, '')).strip() for k in ('DATE', 'player', 'team', 'opponent'))
    if entry and entry[:4] == key:
        return entry[4]
    return None
