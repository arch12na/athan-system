"""Scheduler regression tests - second-precision run times and de-dup.

v1.3.1 truncated prayer times to whole minutes (firing up to 59s early).
v1.3.2 keeps the fractional part as a timedelta.  These tests freeze
``datetime.now`` via a subclass injected into the controller module, run
``schedule_today_prayers()`` against the recording FakeScheduler from
conftest, and assert the computed ``run_date`` carries full second
precision.  Nothing is ever really scheduled or executed.
"""

from datetime import datetime, timedelta, timezone

import pytest

import athan_controller as athan


class FrozenDateTime(datetime):
    """datetime subclass whose .now() returns a fixed instant."""

    frozen = None  # timezone-aware UTC datetime

    @classmethod
    def now(cls, tz=None):
        if tz is not None:
            return cls.frozen.astimezone(tz)
        return cls.frozen.replace(tzinfo=None)


@pytest.fixture()
def freeze(monkeypatch):
    """Patch the controller's `datetime` with a frozen-clock subclass."""
    def _freeze(aware_utc):
        FrozenDateTime.frozen = aware_utc
        monkeypatch.setattr(athan, 'datetime', FrozenDateTime)
        return aware_utc
    yield _freeze
    FrozenDateTime.frozen = None


def _clear_prayer_jobs():
    for job in athan.scheduler.get_jobs():
        if job.id.startswith('prayer_'):
            athan.scheduler.remove_job(job.id)


def _prayer_jobs():
    return {j.id: j for j in athan.scheduler.get_jobs()
            if j.id.startswith('prayer_')}


def _expected_schedule(frozen_utc):
    """Recompute, independently, which prayer jobs the app should create."""
    tz = athan.pytz.timezone(athan.settings['timezone'])
    now_local = frozen_utc.astimezone(tz)
    date_tuple = (now_local.year, now_local.month, now_local.day)
    offset = now_local.utcoffset().total_seconds() / 3600
    times = athan.calculator.calculate_prayer_times(
        date_tuple,
        athan.settings['location']['latitude'],
        athan.settings['location']['longitude'],
        offset,
    )
    expected = {}
    for prayer, decimal in times.items():
        if prayer in ('sunrise', 'sunset'):
            continue
        if not athan.settings['enabled_prayers'].get(prayer.lower(), False):
            continue
        hours = int(decimal)
        fractional_minutes = (decimal - hours) * 60
        run_time = tz.localize(
            datetime(date_tuple[0], date_tuple[1], date_tuple[2], hours)
        ) + timedelta(minutes=fractional_minutes)
        if run_time > now_local:
            expected['prayer_' + prayer.lower()] = run_time
    return expected, now_local


class TestSecondPrecisionRegression:
    def test_run_time_keeps_fractional_minutes(self, freeze,
                                                clean_settings):
        # 2024-06-21 04:00 UTC == 00:00 EDT: every prayer of the day is
        # still in the future, so all five get scheduled.
        frozen_utc = datetime(2024, 6, 21, 4, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()

        athan.schedule_today_prayers()

        expected, now_local = _expected_schedule(frozen_utc)
        actual = _prayer_jobs()
        assert set(actual) == set(expected)
        assert len(expected) == 5  # sanity: all prayers pending at midnight

        for job_id, job in actual.items():
            assert job.run_date == expected[job_id]
            # Regression core: v1.3.1 truncated to whole minutes, which
            # would zero the seconds.  The fractional-minute timedelta must
            # survive into run_date.
            assert job.trigger == 'date'

    def test_seconds_are_not_truncated(self, freeze, clean_settings):
        frozen_utc = datetime(2024, 6, 21, 4, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()

        athan.schedule_today_prayers()
        jobs = list(_prayer_jobs().values())
        assert jobs, 'expected at least one prayer job'

        # At least one run time must carry a non-zero seconds component;
        # minute-truncated scheduling would produce second == 0 for all.
        assert any(j.run_date.second or j.run_date.microsecond
                   for j in jobs)
        # And no run time may be *earlier* than the exact fractional time
        # (truncation bug fired prayers early - up to 59s).
        expected, _ = _expected_schedule(frozen_utc)
        for job_id, job in _prayer_jobs().items():
            assert job.run_date >= expected[job_id] - timedelta(seconds=1)

    def test_elapsed_prayers_are_not_scheduled(self, freeze, clean_settings):
        # 2024-06-21 03:30 UTC == 2024-06-20 23:30 EDT: every prayer of
        # that day has already passed -> zero prayer jobs.
        frozen_utc = datetime(2024, 6, 21, 3, 30, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()

        athan.schedule_today_prayers()
        assert _prayer_jobs() == {}

    def test_only_future_prayers_scheduled(self, freeze, clean_settings):
        # 2024-06-21 01:00 UTC == 21:00 EDT: Fajr..Maghrib passed, Isha
        # (~22:05 EDT) still pending.
        frozen_utc = datetime(2024, 6, 21, 1, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()

        athan.schedule_today_prayers()
        expected, _ = _expected_schedule(frozen_utc)
        assert set(_prayer_jobs()) == set(expected)
        assert 'prayer_isha' in expected
        assert 'prayer_fajr' not in expected


class TestNoDuplicateJobs:
    def test_rescheduling_twice_does_not_duplicate(self, freeze,
                                                    clean_settings):
        frozen_utc = datetime(2024, 6, 21, 4, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()

        athan.schedule_today_prayers()
        first = _prayer_jobs()
        assert first

        # FakeScheduler.add_job raises on duplicate ids (like APScheduler's
        # ConflictingIdError), so this only passes if old prayer jobs are
        # removed before re-adding.
        athan.schedule_today_prayers()
        second = _prayer_jobs()
        assert set(second) == set(first)
        for job_id in first:
            assert second[job_id].run_date == first[job_id].run_date

    def test_disabled_prayers_never_scheduled(self, freeze, clean_settings):
        frozen_utc = datetime(2024, 6, 21, 4, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        athan.settings['enabled_prayers'] = {
            'fajr': False, 'dhuhr': False, 'asr': False,
            'maghrib': False, 'isha': True,
        }
        _clear_prayer_jobs()

        athan.schedule_today_prayers()
        assert set(_prayer_jobs()) == {'prayer_isha'}

    def test_job_ids_are_unique(self, freeze, clean_settings):
        frozen_utc = datetime(2024, 6, 21, 4, 0, 0, tzinfo=timezone.utc)
        freeze(frozen_utc)
        _clear_prayer_jobs()
        athan.schedule_today_prayers()
        ids = [j.id for j in athan.scheduler.get_jobs()]
        assert len(ids) == len(set(ids))