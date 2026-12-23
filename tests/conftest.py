"""Shared pytest fixtures for the Athan System test suite.

app/athan_controller.py does real work at *import time*: it creates the
data directories, opens RotatingFileHandlers, loads settings, registers
APScheduler jobs, runs the initial prayer scheduling pass and starts a
BackgroundScheduler.  To make the module importable in tests WITHOUT
starting prayer scheduling, Chromecast discovery or any network activity,
this conftest:

  1. points ``ATHAN_DATA_DIR`` at a fresh isolated temp directory BEFORE
     the first import of the controller (the module reads it at import
     time and auto-creates settings/, audio/ and logs/ underneath it),
  2. replaces ``apscheduler.schedulers.background.BackgroundScheduler``
     with a recording fake so the import-time ``scheduler.start()`` never
     spawns scheduler threads and ``add_job()`` only records - while still
     rejecting duplicate job ids the way APScheduler does, so de-dup
     logic is genuinely exercised,
  3. replaces ``pychromecast.get_chromecasts`` with a no-discovery stub
     so no test can trigger real mDNS/SSDP discovery.

Every test module then imports the very same cached module object
(``import athan_controller``), so the import happens exactly once per
pytest session.
"""

import copy
import os
import shutil
import sys
import tempfile

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(REPO_ROOT, 'app')

# --------------------------------------------------------------------------
# Isolation: MUST happen before the controller is imported.
# --------------------------------------------------------------------------
TEST_DATA_DIR = tempfile.mkdtemp(prefix='athan-test-data-')
os.environ['ATHAN_DATA_DIR'] = TEST_DATA_DIR
os.environ.setdefault('LOG_LEVEL', 'INFO')
os.environ.setdefault('LOG_TO_FILE', 'true')


class DuplicateJobError(Exception):
    """Raised when a job id is reused (mirrors APScheduler's ConflictingIdError)."""


class FakeJob:
    def __init__(self, func, trigger, args=(), kwargs=None, job_id=None,
                 run_date=None):
        self.func = func
        self.trigger = trigger
        self.args = args
        self.kwargs = kwargs or {}
        self.id = job_id if job_id is not None else 'auto-%d' % id(self)
        self.run_date = run_date


class FakeScheduler:
    """Drop-in replacement for BackgroundScheduler that never runs anything."""

    def __init__(self, *args, **kwargs):
        self.init_kwargs = kwargs
        self.jobs = []
        self.running = False
        self.start_calls = 0

    def start(self):
        self.running = True
        self.start_calls += 1

    def shutdown(self, wait=True):
        self.running = False

    def add_job(self, func, trigger, *args, **kwargs):
        job = FakeJob(
            func,
            trigger,
            args,
            kwargs,
            job_id=kwargs.pop('id', None),
            run_date=kwargs.pop('run_date', None),
        )
        if any(existing.id == job.id for existing in self.jobs):
            raise DuplicateJobError("job id '%s' already exists" % job.id)
        self.jobs.append(job)
        return job

    def get_jobs(self):
        return list(self.jobs)

    def get_job(self, job_id):
        return next((j for j in self.jobs if j.id == job_id), None)

    def remove_job(self, job_id):
        self.jobs = [j for j in self.jobs if j.id != job_id]


# Patch APScheduler BEFORE importing the controller so that the module-level
# ``scheduler.start()`` never spawns real scheduler threads.
try:
    import apscheduler.schedulers.background as _aps_background
    _aps_background.BackgroundScheduler = FakeScheduler
except ImportError:  # pragma: no cover - controller has its own stub
    pass

# Make sure no code path can trigger real Chromecast/mDNS discovery.
try:
    import pychromecast as _pychromecast

    def _no_discovery(timeout=10):
        return ([], None)

    _pychromecast.get_chromecasts = _no_discovery
except ImportError:  # pragma: no cover - controller has its own stub
    pass

if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# Single import for the whole session; ATHAN_DATA_DIR is already isolated.
import athan_controller as athan  # noqa: E402


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------
@pytest.fixture(scope='session')
def data_dir():
    """The isolated session-wide ATHAN_DATA_DIR."""
    return TEST_DATA_DIR


@pytest.fixture()
def client():
    """Flask test client (skipped if Flask itself is unavailable)."""
    app = athan.app
    if type(app).__name__ == 'DummyApp':
        pytest.skip('Flask is not installed; HTTP endpoint tests require it')
    return app.test_client()


@pytest.fixture()
def clean_settings():
    """Snapshot the module-level settings dict, calculator and settings file,
    then restore them after the test so mutations do not leak."""
    saved_settings = copy.deepcopy(athan.settings)
    saved_calculator = athan.calculator
    settings_file = athan.SETTINGS_FILE
    saved_bytes = None
    if os.path.exists(settings_file):
        with open(settings_file, 'rb') as fh:
            saved_bytes = fh.read()

    yield athan.settings

    athan.settings.clear()
    athan.settings.update(saved_settings)
    athan.calculator = saved_calculator
    if saved_bytes is None:
        try:
            os.remove(settings_file)
        except OSError:
            pass
    else:
        with open(settings_file, 'wb') as fh:
            fh.write(saved_bytes)