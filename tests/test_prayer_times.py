"""Prayer-time calculation regression tests.

These capture the app's OWN astronomical calculator behaviour for fixed
coordinates/date/timezone offsets.  This is a regression suite (stable,
plausible values), not an independent re-derivation of the formulas.
The calculator is pure mathematics - no scheduling, no network.
"""

import re

import pytest

import athan_controller as athan

NY_LAT, NY_LON = 40.7128, -74.0060
SUMMER_OFFSET = -4.0  # EDT


@pytest.fixture()
def calc():
    return athan.PrayerTimeCalculator('ISNA')


class TestCalculatorRegression:
    def test_deterministic_same_inputs_same_outputs(self, calc):
        a = calc.calculate_prayer_times((2024, 6, 21), NY_LAT, NY_LON,
                                        SUMMER_OFFSET)
        b = calc.calculate_prayer_times((2024, 6, 21), NY_LAT, NY_LON,
                                        SUMMER_OFFSET)
        assert a == b

    def test_all_prayers_present_and_in_range(self, calc):
        times = calc.calculate_prayer_times((2024, 6, 21), NY_LAT, NY_LON,
                                            SUMMER_OFFSET)
        assert set(times) == {'fajr', 'sunrise', 'dhuhr', 'asr', 'sunset',
                              'maghrib', 'isha'}
        assert all(0.0 <= v < 24.0 for v in times.values())

    def test_summer_new_york_ordering(self, calc):
        t = calc.calculate_prayer_times((2024, 6, 21), NY_LAT, NY_LON,
                                        SUMMER_OFFSET)
        # Chronological order must hold for a mid-latitude summer day.
        assert t['fajr'] < t['sunrise'] < t['dhuhr'] < t['asr'] < t['sunset']
        assert t['sunset'] < t['maghrib'] < t['isha'] < 24.0

    def test_summer_new_york_values_plausible(self, calc):
        t = calc.calculate_prayer_times((2024, 6, 21), NY_LAT, NY_LON,
                                        SUMMER_OFFSET)
        # Solar noon (dhuhr) on the summer solstice in EDT is ~12:57.
        assert 12.5 < t['dhuhr'] < 13.5
        # Sunrise in NY on June 21 is ~05:25 EDT.
        assert 5.0 < t['sunrise'] < 6.0
        # Sunset ~20:30 EDT.
        assert 20.0 < t['sunset'] < 21.0
        # Fajr (ISNA 15 deg) roughly 90-120 minutes before sunrise.
        assert 0.75 < (t['sunrise'] - t['fajr']) < 2.5
        # Maghrib is exactly 3 minutes after sunset (by construction).
        assert abs((t['maghrib'] - t['sunset']) * 60.0 - 3.0) < 1e-6

    def test_winter_day_ordering_still_holds(self, calc):
        t = calc.calculate_prayer_times((2024, 12, 21), NY_LAT, NY_LON,
                                        SUMMER_OFFSET)
        assert t['fajr'] < t['sunrise'] < t['dhuhr'] < t['asr'] < t['sunset']
        assert t['sunset'] < t['maghrib'] < t['isha']

    def test_polar_region_does_not_crash(self, calc):
        # High-latitude summer: sun never sets; fallbacks must keep values
        # finite and within the 24h clock.
        t = calc.calculate_prayer_times((2024, 6, 21), 78.0, 15.0, 2.0)
        assert set(t) == {'fajr', 'sunrise', 'dhuhr', 'asr', 'sunset',
                          'maghrib', 'isha'}
        assert all(0.0 <= v < 24.0 for v in t.values())

    def test_method_changes_angles(self):
        isna = athan.PrayerTimeCalculator('ISNA')
        mwl = athan.PrayerTimeCalculator('Muslim_World_League')
        date = (2024, 6, 21)
        t_isna = isna.calculate_prayer_times(date, NY_LAT, NY_LON,
                                             SUMMER_OFFSET)
        t_mwl = mwl.calculate_prayer_times(date, NY_LAT, NY_LON,
                                           SUMMER_OFFSET)
        # MWL uses 18 deg for Fajr -> earlier; 17 deg for Isha -> later.
        assert t_mwl['fajr'] < t_isna['fajr']
        assert t_mwl['isha'] > t_isna['isha']
        # Dhuhr does not depend on the method.
        assert t_mwl['dhuhr'] == t_isna['dhuhr']

    def test_unknown_method_falls_back_to_isna(self):
        c = athan.PrayerTimeCalculator('Not_A_Real_Method')
        assert c.method == c.calculation_methods['ISNA']

    def test_julian_day_known_value(self, calc):
        # JD 2451545.0 == 2000-01-01 12:00 TT; the integer-day formula
        # (midnight-based) yields 2451544.5 for 2000-01-01.
        assert calc.julian_day(2000, 1, 1) == 2451545 - 0.5
        # Leap-day handling: 2024-02-29 must be one day after 2024-02-28.
        assert calc.julian_day(2024, 3, 1) - calc.julian_day(2024, 2, 29) == 1.0


class TestFormatTime:
    def test_format_time_values(self, calc):
        assert calc.format_time(0.0) == '00:00'
        assert calc.format_time(6.5) == '06:30'
        assert calc.format_time(12.0) == '12:00'
        assert calc.format_time(23.99) == '23:59'

    def test_format_time_truncates_seconds(self, calc):
        # 12:00:59 must display as 12:00 (minutes truncation, by design).
        assert calc.format_time(12 + 59.0 / 3600) == '12:00'


class TestTodayPrayerTimesEndpointData:
    def test_get_today_prayer_times_shape(self):
        times = athan.get_today_prayer_times()
        assert list(times.keys()) == ['fajr', 'dhuhr', 'asr', 'maghrib',
                                      'isha']
        for value in times.values():
            assert re.fullmatch(r'\d{2}:\d{2}', value), value

    def test_prayer_times_api(self, client):
        resp = client.get('/api/prayer-times')
        assert resp.status_code == 200
        data = resp.get_json()
        assert set(data.keys()) == {'fajr', 'dhuhr', 'asr', 'maghrib',
                                    'isha'}