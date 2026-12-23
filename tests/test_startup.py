"""Startup / import-time behaviour of app/athan_controller.py.

Covers: isolated DATA_DIR resolution, auto-created settings/audio/logs
directories, the safe (fake) scheduler used during tests, the /api/health
endpoint JSON shape, and the fail-fast SystemExit for unwritable data dirs
(subprocess tests - an unwritable dir cannot be provoked inside pytest
itself without killing the test session).
"""

import os
import subprocess
import sys

import pytest

import athan_controller as athan

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(REPO_ROOT, 'app')


def _run_import(data_dir, timeout=90):
    """Import the controller in a subprocess with ATHAN_DATA_DIR=data_dir.

    NOTE: this runs the REAL apscheduler (the conftest fake only exists in
    the pytest process).  That is safe: import-time scheduling only computes
    prayer times and registers jobs; nothing fires and no network is used.
    """
    env = os.environ.copy()
    env['ATHAN_DATA_DIR'] = str(data_dir)
    env['PYTHONPATH'] = APP_DIR
    env['LOG_TO_FILE'] = 'true'
    return subprocess.run(
        [sys.executable, '-c', 'import athan_controller'],
        capture_output=True, text=True, timeout=timeout, env=env,
        cwd=REPO_ROOT,
    )


class TestDataDirLayout:
    def test_data_dir_comes_from_env(self):
        assert athan.DATA_DIR == os.path.abspath(os.environ['ATHAN_DATA_DIR'])
        # sanity: the session temp location created by conftest
        assert 'athan-test-data-' in athan.DATA_DIR

    def test_required_dirs_auto_created(self):
        for subdir in ('settings', 'audio', 'logs'):
            assert os.path.isdir(os.path.join(athan.DATA_DIR, subdir)), subdir

    def test_path_constants(self):
        assert athan.SETTINGS_DIR == os.path.join(athan.DATA_DIR, 'settings')
        assert athan.SETTINGS_FILE == os.path.join(
            athan.SETTINGS_DIR, 'athan_settings.json')
        assert athan.AUDIO_DIR == os.path.join(athan.DATA_DIR, 'audio')
        assert athan.LOGS_DIR == os.path.join(athan.DATA_DIR, 'logs')

    def test_log_files_created(self):
        for name in ('health.log', 'athan.log'):
            assert os.path.isfile(os.path.join(athan.LOGS_DIR, name)), name


class TestSchedulerIsFake:
    """The test session must never run a real BackgroundScheduler."""

    def test_scheduler_is_the_conftest_fake(self):
        assert type(athan.scheduler).__name__ == 'FakeScheduler'
        assert type(athan.scheduler).__module__ == 'conftest'

    def test_import_time_start_was_recorded_not_executed(self):
        # scheduler.start() ran at import time but only against the fake.
        assert athan.scheduler.start_calls == 1
        assert athan.scheduler.running is True

    def test_maintenance_jobs_registered(self):
        ids = {job.id for job in athan.scheduler.get_jobs()}
        assert {'reschedule', 'cleanup', 'gc', 'health_check'} <= ids

    def test_initial_prayer_scheduling_ran(self):
        # schedule_today_prayers() executes at import time; with the fake
        # scheduler it may only have produced prayer_* jobs (or none, if all
        # of today's prayers already passed).
        prayer_ids = [j.id for j in athan.scheduler.get_jobs()
                      if j.id.startswith('prayer_')]
        assert len(prayer_ids) == len(set(prayer_ids))
        for jid in prayer_ids:
            assert jid in ('prayer_fajr', 'prayer_dhuhr', 'prayer_asr',
                           'prayer_maghrib', 'prayer_isha')


class TestHealthEndpoint:
    def test_health_200_and_json_shape(self, client):
        resp = client.get('/api/health')
        assert resp.status_code == 200
        assert resp.is_json
        data = resp.get_json()
        for key in ('status', 'uptime_hours', 'memory_mb', 'open_files',
                    'cache_connections', 'disk', 'audio_storage', 'limits',
                    'checks'):
            assert key in data, key
        assert data['status'] in ('healthy', 'unhealthy')

    def test_health_limits_report_advertised_caps(self, client):
        data = client.get('/api/health').get_json()
        assert data['limits']['audio_file_mb'] == athan.MAX_AUDIO_FILE_MB
        assert data['limits']['audio_total_mb'] == athan.MAX_AUDIO_TOTAL_MB
        assert isinstance(data['checks'], dict)
        assert all(isinstance(v, bool) for v in data['checks'].values())

    def test_security_headers_on_every_response(self, client):
        resp = client.get('/api/health')
        assert resp.headers['X-Content-Type-Options'] == 'nosniff'
        assert resp.headers['X-Frame-Options'] == 'DENY'
        assert 'Content-Security-Policy' in resp.headers


class TestSubprocessStartup:
    def test_fresh_data_dir_is_created_on_import(self, tmp_path):
        target = tmp_path / 'fresh-data'
        result = _run_import(target)
        assert result.returncode == 0, result.stderr
        for subdir in ('settings', 'audio', 'logs'):
            assert os.path.isdir(target / subdir), subdir

    def test_unwritable_data_dir_exits_with_clear_message(self, tmp_path):
        # A regular file blocks makedirs() even for root, so this reliably
        # provokes the OSError -> SystemExit fail-fast path.
        blocker = tmp_path / 'blocker'
        blocker.write_text('not a directory')
        result = _run_import(blocker / 'child')
        assert result.returncode != 0
        combined = result.stdout + result.stderr
        assert 'Cannot create required directory' in combined
        assert 'ATHAN_DATA_DIR' in combined