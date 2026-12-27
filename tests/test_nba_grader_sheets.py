import unittest
from unittest.mock import Mock, patch

from gspread.exceptions import APIError, WorksheetNotFound

from nba_grader_sheets import GraderHTTPClient, GraderWorkbook


def response(status, headers=None):
    reply = Mock(status_code=status, ok=status == 200, headers=headers or {})
    reply.json.return_value = {'error': {'code': status, 'message': 'fixture'}}
    return reply


class GraderSheetsTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = GraderHTTPClient(None, session=self.session)

    @patch('nba_grader_sheets.time.sleep')
    def test_quota_waits_a_full_window_then_retries_the_same_read(self, sleep):
        self.session.request.side_effect = [response(429, {'Retry-After': '75'}), response(429), response(200)]
        self.client.values_get('sheet', 'Run_Log!1:1')
        calls = self.session.request.call_args_list
        self.assertEqual(calls, [calls[0]] * 3)
        self.assertGreaterEqual(sleep.call_args_list[0].args[0], 75)
        self.assertGreaterEqual(sleep.call_args_list[1].args[0], 122)

    @patch('nba_grader_sheets.time.sleep')
    def test_bounded_retries_only_for_throttled_reads(self, sleep):
        for method, status, attempts in [('post', 429, 1), ('put', 429, 1), ('get', 403, 1), ('get', 429, 3)]:
            self.session.request.reset_mock()
            self.session.request.return_value = response(status)
            with self.assertRaises(APIError):
                self.client.request(method, 'test')
            self.assertEqual(self.session.request.call_count, attempts)
        self.assertEqual(sleep.call_count, 2)

    @patch('nba_grader_sheets.time.sleep')
    def test_read_burst_is_paced(self, sleep):
        self.session.request.return_value = response(200)
        self.client.READ_LIMIT = 2
        with patch('nba_grader_sheets.time.monotonic', side_effect=[0, 1, 2, 61]):
            for _ in range(3):
                self.client.request('get', 'test')
        sleep.assert_called_once_with(59)

    def test_single_lookup_and_live_readback_including_new_tabs(self):
        book = Mock()
        sheet = Mock(title='Daily_Picks')
        sheet.get_all_values.side_effect = [[['before']], [['after']]]
        book.worksheets.return_value = [sheet]
        grader = GraderWorkbook(book)
        self.assertEqual(grader.worksheet('Daily_Picks').get_all_values(), [['before']])
        self.assertEqual(grader.worksheet('Daily_Picks').get_all_values(), [['after']])
        with self.assertRaises(WorksheetNotFound):
            grader.worksheet('Morning_Lock_Daily')
        added = grader.add_worksheet('Morning_Lock_Daily', 100, 26)
        self.assertIs(grader.worksheet('Morning_Lock_Daily'), added)
        book.worksheets.assert_called_once_with()
        book.worksheet.assert_not_called()
