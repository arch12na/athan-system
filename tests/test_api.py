"""HTTP endpoint tests via the Flask test client.

No test here may touch the network or a Chromecast: conftest replaces
pychromecast.get_chromecasts with a no-discovery stub, and playback paths
are never invoked (no /api/play-athan calls).
"""

import json
import os

import pytest

import athan_controller as athan


class TestDashboard:
    def test_index_renders(self, client):
        resp = client.get('/')
        assert resp.status_code == 200
        assert resp.headers['Content-Type'].startswith('text/html')
        body = resp.data.decode('utf-8', errors='replace').lower()
        assert '<html' in body
        # Security headers from the after_request hook.
        assert resp.headers['X-Content-Type-Options'] == 'nosniff'
        assert 'Content-Security-Policy' in resp.headers

    def test_favicon_served(self, client):
        resp = client.get('/favicon.ico')
        assert resp.status_code == 200
        assert resp.headers['Content-Type'] == 'image/png'


class TestSettingsEndpoint:
    def test_get_settings(self, client, clean_settings):
        resp = client.get('/api/settings')
        assert resp.status_code == 200
        data = resp.get_json()
        for key in ('cast_name', 'athan_volume', 'timezone', 'location',
                    'enabled_prayers', 'calculation_method', 'athan_files'):
            assert key in data, key

    def test_post_settings_persists_and_reschedules(self, client,
                                                    clean_settings,
                                                    monkeypatch):
        calls = []
        monkeypatch.setattr(athan, 'schedule_today_prayers',
                            lambda: calls.append(1))
        resp = client.post('/api/settings', json={
            'athan_volume': 80,
            'cast_name': 'CI Test Group',
        })
        assert resp.status_code == 200
        assert resp.get_json()['success'] is True
        assert athan.settings['athan_volume'] == 80
        assert athan.settings['cast_name'] == 'CI Test Group'
        # Persisted to disk.
        with open(athan.SETTINGS_FILE) as fh:
            persisted = json.load(fh)
        assert persisted['athan_volume'] == 80
        assert persisted['cast_name'] == 'CI Test Group'
        # Rescheduling was triggered exactly once.
        assert len(calls) == 1

    def test_post_clamps_volume(self, client, clean_settings, monkeypatch):
        monkeypatch.setattr(athan, 'schedule_today_prayers', lambda: None)
        client.post('/api/settings', json={'athan_volume': 150})
        assert athan.settings['athan_volume'] == 100
        client.post('/api/settings', json={'athan_volume': -5})
        assert athan.settings['athan_volume'] == 0
        # Non-numeric keeps the previous value.
        client.post('/api/settings', json={'athan_volume': 'abc'})
        assert athan.settings['athan_volume'] == 0

    def test_post_updates_enabled_prayers_and_method(self, client,
                                                     clean_settings,
                                                     monkeypatch):
        monkeypatch.setattr(athan, 'schedule_today_prayers', lambda: None)
        client.post('/api/settings', json={
            'enabled_prayers': {'fajr': False},
            'calculation_method': 'Muslim_World_League',
        })
        assert athan.settings['enabled_prayers']['fajr'] is False
        assert athan.settings['calculation_method'] == 'Muslim_World_League'
        assert athan.calculator.method['fajr_angle'] == 18

    def test_post_without_json_body_is_400(self, client, clean_settings):
        resp = client.post('/api/settings')
        assert resp.status_code == 400
        assert resp.get_json()['success'] is False


class TestConnectivityEndpoints:
    """Discovery is stubbed to return no devices - these must degrade
    gracefully without any network activity."""

    def test_available_casts_empty(self, client):
        resp = client.get('/api/available-casts')
        assert resp.status_code == 200
        assert resp.get_json() == {'casts': []}

    def test_test_connection_no_device(self, client):
        resp = client.get('/api/test-connection')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is False
        assert 'not found' in data['error'].lower()

    def test_volume_requires_device(self, client):
        resp = client.post('/api/volume', json={'volume': 0.5})
        assert resp.status_code == 404
        assert resp.get_json()['success'] is False

    def test_volume_validates_range(self, client):
        assert client.post('/api/volume', json={'volume': 2}).status_code == 400
        assert client.post('/api/volume', json={'volume': -1}).status_code == 400
        assert client.post('/api/volume', json={}).status_code == 400


class TestAudioFilesEndpoint:
    def test_listing_and_delete(self, client, clean_settings):
        name = 'api_lifecycle.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        with open(path, 'wb') as fh:
            fh.write(b'delete-me')
        try:
            listing = client.get('/api/audio-files').get_json()
            assert name in listing['audio_files']

            resp = client.delete('/api/delete-audio', json={'filename': name})
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert data['was_in_use'] is False
            assert not os.path.exists(path)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_delete_in_use_file_clears_settings(self, client, clean_settings):
        name = 'api_inuse_fajr.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        athan.settings['athan_files']['fajr'] = name
        with open(path, 'wb') as fh:
            fh.write(b'in-use')
        try:
            resp = client.delete('/api/delete-audio', json={'filename': name})
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['was_in_use'] is True
            assert 'fajr' in data['prayers_affected']
            assert athan.settings['athan_files']['fajr'] == ''
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_delete_missing_file_404(self, client, clean_settings):
        resp = client.delete('/api/delete-audio',
                             json={'filename': 'definitely_missing.mp3'})
        assert resp.status_code == 404
        assert resp.get_json()['success'] is False

    def test_delete_requires_filename(self, client, clean_settings):
        resp = client.delete('/api/delete-audio', json={'filename': '  '})
        assert resp.status_code == 400