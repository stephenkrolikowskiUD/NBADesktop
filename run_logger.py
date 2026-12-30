"""Run_Log heartbeat writer. One row per engine/grader run, written to Run_Log sheet."""
import os, json, sys
import time
from datetime import datetime
import pytz
import gspread
import traceback as traceback_module
from nba_security import redact, safe_print as print

class RunLogger:
    HEADERS = [
        'run_id', 'sport', 'kind', 'started_at', 'finished_at', 'duration_sec',
        'status', 'trigger', 'rows_written', 'picks_generated', 'picks_graded',
        'hits', 'misses', 'dnp_count', 'not_found_count', 'warnings', 'error', 'git_sha',
        'ODDS_CREDITS_REMAINING',
        'slot_key', 'publication_status', 'publication_run_id',
    ]

    def __init__(self, gspread_client, sheet_id, sport, kind):
        self.gc = gspread_client
        self.sheet_id = sheet_id
        self.sport = sport
        self.kind = kind
        self.eastern = pytz.timezone('US/Eastern')
        self.started_at_dt = datetime.now(self.eastern)
        self.started_at = self.started_at_dt.strftime('%Y-%m-%d %H:%M:%S %Z')
        utc_iso = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        self.run_id = f"{sport}-{kind}-{utc_iso}"
        self.rows_written = {}
        self.warnings = []
        self.picks_generated = 0
        self.picks_graded = 0
        self.hits = 0
        self.misses = 0
        self.dnp_count = 0
        self.not_found_count = 0
        self.odds_credits_remaining = ""
        self.error = ""
        self.status = "OK"
        self.slot_key = ''
        self.publication_status = ''
        self.publication_run_id = ''
        self._append_acknowledged = False

    def install_exception_hook(self, on_failure=None):
        """Record uncaught failures before atexit writes the final heartbeat."""
        def hook(exc_type, exc, traceback):
            self.fail(exc)
            if on_failure:
                try:
                    on_failure()
                except Exception as status_error:
                    print(f"⚠️ Could not publish failed status: {status_error}")
            sys.stderr.write(redact(''.join(traceback_module.format_exception(exc_type, exc, traceback))))
        sys.excepthook = hook

    def record_write(self, sheet_name, row_count):
        try:
            self.rows_written[sheet_name] = int(row_count or 0)
        except (TypeError, ValueError):
            self.rows_written[sheet_name] = 0

    def warn(self, msg):
        self.warnings.append(redact(msg)[:200])

    def fail(self, exc):
        self.status = "CRASH"
        self.error = redact(f"{type(exc).__name__}: {exc}")[:300]

    def _finished_row(self):
        finished_dt = datetime.now(self.eastern)
        finished_at = finished_dt.strftime('%Y-%m-%d %H:%M:%S %Z')
        duration = int((finished_dt - self.started_at_dt).total_seconds())
        if self.status == "OK" and self.warnings:
            self.status = "WARN"
        if self.status == "OK" and self.kind == "engine" and not self.rows_written:
            self.status = "FAIL"
            self.error = self.error or "No sheets written"
        row = [
            self.run_id, self.sport, self.kind,
            self.started_at, finished_at, duration, self.status,
            os.environ.get('GITHUB_EVENT_NAME', 'local'),
            json.dumps(self.rows_written),
            self.picks_generated, self.picks_graded,
            self.hits, self.misses, self.dnp_count, self.not_found_count,
            redact("; ".join(self.warnings))[:500],
            redact(self.error),
            os.environ.get('GITHUB_SHA', 'local')[:7],
            self.odds_credits_remaining,
            self.slot_key, self.publication_status, self.publication_run_id,
        ]
        return dict(zip(self.HEADERS, row))

    def _write(self, sh, values, verify):
        try:
            ws = sh.worksheet('Run_Log')
        except gspread.exceptions.WorksheetNotFound:
            ws = sh.add_worksheet(title='Run_Log', rows=1000, cols=len(self.HEADERS))
        existing = ws.row_values(1)
        if len(set(existing)) != len(existing) or (existing and 'run_id' not in existing):
            raise ValueError('Invalid Run_Log headers')
        headers = existing + [h for h in self.HEADERS if h not in existing]
        if headers != existing:
            if ws.col_count < len(headers):
                ws.resize(cols=len(headers))
            ws.update(values=[headers], range_name='A1', value_input_option='RAW')

        def recorded():
            rows = ws.get_all_values()
            if not rows or rows[0] != headers:
                raise RuntimeError('Run_Log headers changed during update')
            index = headers.index('run_id')
            matches = [dict(zip(headers, row)) for row in rows[1:]
                       if len(row) > index and row[index] == self.run_id]
            if not matches:
                return False
            if len(matches) != 1 or any(str(matches[0].get(k, '')) != str(values[k])
                                        for k in ('status', 'git_sha', 'finished_at', 'picks_graded', 'not_found_count')):
                raise ValueError('Duplicate or conflicting Run_Log entry')
            return True

        # An append can succeed even if the response times out.
        if verify and recorded():
            return
        if not self._append_acknowledged:
            ws.append_row([values.get(h, '') for h in headers], value_input_option='RAW')
            self._append_acknowledged = True
        if verify and not recorded():
            raise RuntimeError('Run_Log entry missing after append')

    def finish_grader(self, sh):
        """Make a verified heartbeat part of successful grading, not shutdown."""
        values = self._finished_row()
        for attempt, delay in enumerate((3, 15, 60, 0), start=1):
            try:
                self._write(sh, values, verify=True)
            except Exception as exc:
                print(f'Run_Log attempt {attempt}: {redact(str(exc))}')
                if not delay or isinstance(exc, ValueError):
                    raise RuntimeError(f'Could not verify Run_Log for {self.run_id}') from exc
                time.sleep(delay)
            else:
                print(f'Run_Log verified: {self.status} - {self.run_id}')
                return

    def finalize_and_write(self, book=None):
        """Best effort for engine shutdown or an uncaught grader failure."""
        try:
            values = self._finished_row()
            if book is None:
                book = self.gc.open_by_key(self.sheet_id)
            self._write(book, values, verify=False)
            print(f"Run_Log: {self.status} ({values['duration_sec']}s) - {self.run_id}")
        except Exception as e:
            print(f"⚠️ Failed to write Run_Log row: {e}")
