"""Logging regression tests.

v1.3.1 pre-formatted health messages before handing them to handlers that
apply their own '[timestamp] LEVEL:' prefix, producing doubled prefixes in
health.log / athan.log / stdout.  v1.3.2 passes the raw message through.
These tests assert every emitted line carries EXACTLY ONE timestamp prefix.
"""

import os
import re
import uuid

import athan_controller as athan

TS = r'\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:,\d+)?\]'
PREFIXED_LINE = re.compile(rf'^{TS} (DEBUG|INFO|WARNING|ERROR|CRITICAL): ')


def _last_line(path):
    with open(path, 'r', errors='replace') as fh:
        lines = [line for line in fh.read().splitlines() if line.strip()]
    assert lines, f'{path} is empty'
    return lines[-1]


class TestSinglePrefixRegression:
    def test_health_log_line_has_one_prefix(self):
        msg = 'single-prefix-health-' + uuid.uuid4().hex[:8]
        athan.log_health_message(msg)
        line = _last_line(os.path.join(athan.LOGS_DIR, 'health.log'))
        assert msg in line
        assert PREFIXED_LINE.match(line), line
        # Exactly one timestamp bracket, one opening bracket overall.
        assert len(re.findall(TS, line)) == 1
        assert line.count('[') == 1
        # The message body itself appears exactly once (no re-prefixing).
        assert line.count(msg) == 1

    def test_health_log_warning_level(self):
        msg = 'single-prefix-warning-' + uuid.uuid4().hex[:8]
        athan.log_health_message(msg, 'WARNING')
        line = _last_line(os.path.join(athan.LOGS_DIR, 'health.log'))
        assert PREFIXED_LINE.match(line), line
        assert '] WARNING: ' + msg in line
        assert len(re.findall(TS, line)) == 1

    def test_operational_log_line_has_one_prefix(self):
        msg = 'single-prefix-op-' + uuid.uuid4().hex[:8]
        athan.log_health_message(msg)
        line = _last_line(os.path.join(athan.LOGS_DIR, 'athan.log'))
        assert msg in line
        assert PREFIXED_LINE.match(line), line
        assert len(re.findall(TS, line)) == 1
        assert line.count(msg) == 1

    def test_log_levels_map_correctly(self):
        for level in ('info', 'warning', 'error'):
            msg = f'level-check-{level}-{uuid.uuid4().hex[:6]}'
            athan._log(level, msg)
            line = _last_line(os.path.join(athan.LOGS_DIR, 'athan.log'))
            expected = level.upper()
            assert PREFIXED_LINE.match(line), line
            assert f'] {expected}: {msg}' in line, line

    def test_unknown_level_does_not_raise(self):
        # _log swallows errors for unknown levels - must not crash callers.
        athan._log('not_a_level', 'should-not-raise')


class TestRotatingHandlers:
    def test_handlers_are_rotating_with_expected_config(self):
        from logging.handlers import RotatingFileHandler
        assert isinstance(athan.health_handler, RotatingFileHandler)
        assert isinstance(athan.operational_handler, RotatingFileHandler)
        for handler in (athan.health_handler, athan.operational_handler):
            assert handler.maxBytes == 10 * 1024 * 1024
            assert handler.backupCount == 5

    def test_startup_messages_have_single_prefix(self):
        # The import-time startup banner must not contain doubled prefixes
        # either (it went through the same handlers).
        path = os.path.join(athan.LOGS_DIR, 'health.log')
        with open(path, 'r', errors='replace') as fh:
            startup_lines = [line for line in fh
                             if 'Athan System starting up' in line]
        assert startup_lines, 'startup banner missing from health.log'
        for line in startup_lines:
            assert len(re.findall(TS, line)) == 1, line