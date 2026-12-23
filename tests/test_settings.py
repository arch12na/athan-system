"""Settings load/save behaviour (unit level - no HTTP involved).

Covers: defaults when the settings file is missing, save/load round-trip
persistence, the loader filling in missing keys (e.g. athan_volume), nested
dict merging and legacy prayer-key case normalisation.
"""

import json
import os

import pytest

import athan_controller as athan


def _write_settings(tmp_path, payload, name='athan_settings.json'):
    path = tmp_path / name
    path.write_text(json.dumps(payload))
    return str(path)


class TestDefaults:
    def test_missing_file_returns_defaults(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            athan, 'SETTINGS_FILE', str(tmp_path / 'missing.json'))
        s = athan.load_settings()
        assert s['athan_volume'] == 50
        assert s['timezone'] == 'America/New_York'
        assert s['calculation_method'] == 'ISNA'
        assert s['cast_name'] == 'Athan Speaker Group'
        assert s['enabled_prayers'] == {
            'fajr': True, 'dhuhr': True, 'asr': True,
            'maghrib': True, 'isha': True,
        }
        assert s['location']['latitude'] == 40.7128
        assert s['location']['longitude'] == -74.0060
        assert set(s['athan_files']) == {
            'fajr', 'dhuhr', 'asr', 'maghrib', 'isha'}

    def test_defaults_do_not_write_file(self, monkeypatch, tmp_path):
        path = tmp_path / 'athan_settings.json'
        monkeypatch.setattr(athan, 'SETTINGS_FILE', str(path))
        athan.load_settings()
        assert not path.exists()


class TestRoundTrip:
    def test_save_then_load_is_identical(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            athan, 'SETTINGS_FILE', str(tmp_path / 'athan_settings.json'))
        s = athan.load_settings()
        s['athan_volume'] = 77
        s['cast_name'] = 'Round Trip Group'
        s['enabled_prayers']['isha'] = False
        athan.save_settings(s)
        loaded = athan.load_settings()
        assert loaded == s

    def test_save_is_atomic_no_tmp_leftover(self, monkeypatch, tmp_path):
        path = tmp_path / 'athan_settings.json'
        monkeypatch.setattr(athan, 'SETTINGS_FILE', str(path))
        athan.save_settings(athan.load_settings())
        assert path.exists()
        assert not os.path.exists(str(path) + '.tmp')

    def test_saved_file_is_valid_json(self, monkeypatch, tmp_path):
        path = tmp_path / 'athan_settings.json'
        monkeypatch.setattr(athan, 'SETTINGS_FILE', str(path))
        athan.save_settings({'athan_volume': 10})
        with open(path) as fh:
            assert json.load(fh) == {'athan_volume': 10}


class TestLoaderMerging:
    def test_loader_fills_missing_keys(self, monkeypatch, tmp_path):
        # A settings file with only one key must be completed from defaults.
        monkeypatch.setattr(
            athan, 'SETTINGS_FILE',
            _write_settings(tmp_path, {'athan_volume': 30}))
        s = athan.load_settings()
        assert s['athan_volume'] == 30          # user value kept
        assert s['timezone'] == 'America/New_York'   # default filled in
        assert s['calculation_method'] == 'ISNA'
        assert set(s['enabled_prayers']) == {
            'fajr', 'dhuhr', 'asr', 'maghrib', 'isha'}
        assert 'location' in s and 'city' in s['location']

    def test_nested_dict_merged_not_replaced(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            athan, 'SETTINGS_FILE',
            _write_settings(tmp_path, {'location': {'latitude': 21.4225,
                                                    'longitude': 39.8262}}))
        s = athan.load_settings()
        assert s['location']['latitude'] == 21.4225
        assert s['location']['longitude'] == 39.8262
        assert 'city' in s['location']  # missing nested key filled

    def test_legacy_prayer_keys_lowercased(self, monkeypatch, tmp_path):
        # Regression (fixed in v1.3.2): normalisation used to run AFTER the
        # defaults merge, so lowercase defaults overwrote legacy values.
        monkeypatch.setattr(
            athan, 'SETTINGS_FILE',
            _write_settings(tmp_path, {'enabled_prayers': {
                'Fajr': False, 'DHUHR': True}}))
        s = athan.load_settings()
        assert s['enabled_prayers']['fajr'] is False
        assert s['enabled_prayers']['dhuhr'] is True
        # missing prayers filled from defaults
        assert s['enabled_prayers']['isha'] is True
        assert 'Fajr' not in s['enabled_prayers']

    def test_corrupt_file_raises(self, monkeypatch, tmp_path):
        path = tmp_path / 'athan_settings.json'
        path.write_text('{not valid json')
        monkeypatch.setattr(athan, 'SETTINGS_FILE', str(path))
        import pytest
        with pytest.raises(json.JSONDecodeError):
            athan.load_settings()