"""Shared NBA engine and grader read budget. Never replay writes or cache cell contents."""
from collections import deque
import random
import time

from gspread.exceptions import APIError, WorksheetNotFound
from gspread.http_client import HTTPClient


class GraderHTTPClient(HTTPClient):
    # Leave headroom for other jobs sharing the service account.
    READ_LIMIT = 45
    WINDOW = 61

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._reads = deque()
        self._retries_left = 4  # Bound total extra waiting across all reports.

    def _reserve_read(self):
        while True:
            now = time.monotonic()
            while self._reads and now - self._reads[0] >= self.WINDOW:
                self._reads.popleft()
            if len(self._reads) < self.READ_LIMIT:
                self._reads.append(now)
                return
            time.sleep(self.WINDOW - (now - self._reads[0]))

    def request(self, method, endpoint, *args, **kwargs):
        if method.lower() != 'get':
            return super().request(method, endpoint, *args, **kwargs)
        for attempt in range(3):
            self._reserve_read()
            try:
                return super().request(method, endpoint, *args, **kwargs)
            except APIError as exc:
                if exc.response.status_code != 429 or attempt == 2 or not self._retries_left:
                    raise
                self._retries_left -= 1
                retry_after = exc.response.headers.get('Retry-After', '')
                wait = max(self.WINDOW * (attempt + 1), int(retry_after) if retry_after.isdigit() else 0)
                if wait > 180:
                    raise
                wait += random.uniform(1, 5)
                print(f'Sheets read quota (429): waiting {wait:.1f}s before retry {attempt + 1}/2')
                time.sleep(wait)


class GraderWorkbook:
    """Load worksheet handles once for this single-writer run, not once per tab."""

    def __init__(self, book):
        self._book = book
        self._tabs = {sheet.title: sheet for sheet in book.worksheets()}

    def worksheet(self, title):
        if title not in self._tabs:
            raise WorksheetNotFound(title)
        return self._tabs[title]

    def add_worksheet(self, title, rows, cols):
        sheet = self._book.add_worksheet(title=title, rows=rows, cols=cols)
        self._tabs[title] = sheet
        return sheet
