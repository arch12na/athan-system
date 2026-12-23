"""Audio upload and /audio serving tests.

Giant files are NOT generated: the size constants are monkeypatched down
instead (per the task spec).  The real constants are separately asserted so
a regression in the 50 MB / 52 MB configuration is caught.
"""

import io
import os

import pytest

import athan_controller as athan

UPLOAD_URL = '/api/upload-audio'


def _upload(client, filename, payload):
    return client.post(
        UPLOAD_URL,
        data={'audio_file': (io.BytesIO(payload), filename)},
        content_type='multipart/form-data',
    )


class TestSizeConstants:
    def test_advertised_limits(self):
        assert athan.MAX_AUDIO_FILE_MB == 50
        assert athan.MAX_AUDIO_TOTAL_MB == 500

    def test_framework_cap_covers_multipart_overhead(self):
        # MAX_CONTENT_LENGTH must sit slightly above the per-file limit so a
        # legitimate 50 MB upload is not rejected by the framework (v1.3.1
        # capped at 16 MB while advertising 50 MB - fixed in v1.3.2).
        assert athan.MAX_FILE_SIZE == 52 * 1024 * 1024
        if type(athan.app).__name__ != 'DummyApp':
            assert athan.app.config['MAX_CONTENT_LENGTH'] == \
                athan.MAX_FILE_SIZE


class TestFrameworkCap:
    def test_oversized_request_gets_json_413(self, client, monkeypatch):
        # Shrink the framework cap instead of generating a 52 MB file.
        # (Flask's Config is dict-like; use setitem, not setattr.)
        monkeypatch.setitem(athan.app.config, 'MAX_CONTENT_LENGTH', 4096)
        resp = _upload(client, 'huge.mp3', b'\x00' * 64 * 1024)  # 64 KB
        assert resp.status_code == 413
        assert resp.is_json
        data = resp.get_json()
        assert data['success'] is False
        assert 'too large' in data['error'].lower()

    def test_request_under_cap_is_not_413(self, client, monkeypatch):
        monkeypatch.setitem(athan.app.config, 'MAX_CONTENT_LENGTH',
                            1024 * 1024)
        name = 'small_ok.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        try:
            resp = _upload(client, name, b'\x00' * 2048)
            assert resp.status_code != 413
            assert resp.status_code == 200
        finally:
            if os.path.exists(path):
                os.remove(path)


class TestPerFileLimit:
    def test_actual_size_over_limit_deleted_and_400(self, client, monkeypatch,
                                                    tmp_path):
        # Declared-size pre-check cannot see multipart part sizes, so the
        # authoritative check runs on the saved file.  Shrink the limit.
        monkeypatch.setattr(athan, 'MAX_AUDIO_FILE_MB', 0.001)  # 1 KB
        name = 'oversize_check.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        try:
            resp = _upload(client, name, b'\x01' * 4096)  # 4 KB > 1 KB
            assert resp.status_code == 400
            data = resp.get_json()
            assert data['success'] is False
            assert 'too large' in data['error'].lower()
            # The over-limit file must have been deleted after saving.
            assert not os.path.exists(path)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_total_storage_limit_413(self, client, monkeypatch):
        monkeypatch.setattr(athan, 'MAX_AUDIO_TOTAL_MB', 0.001)  # 1 KB
        name = 'fills_storage.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        try:
            resp = _upload(client, name, b'\x02' * 4096)  # 4 KB > 1 KB total
            assert resp.status_code == 413
            data = resp.get_json()
            assert data['success'] is False
            assert 'storage full' in data['error'].lower()
            assert not os.path.exists(path)
        finally:
            if os.path.exists(path):
                os.remove(path)


class TestHappyPath:
    def test_upload_small_file_succeeds(self, client):
        name = 'ok_tone.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        try:
            resp = _upload(client, name, b'ID3' + b'\x00' * 61)
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert data['filename'] == name
            assert os.path.isfile(path)
            # ... and it shows up in the audio-files listing.
            listing = client.get('/api/audio-files').get_json()
            assert name in listing['audio_files']
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_duplicate_upload_rejected(self, client):
        name = 'dup_upload.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        try:
            assert _upload(client, name, b'first').status_code == 200
            resp = _upload(client, name, b'second')
            assert resp.status_code == 400
            assert 'already exists' in resp.get_json()['error']
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_disallowed_extension_rejected(self, client):
        resp = _upload(client, 'notes.txt', b'hello')
        assert resp.status_code == 400
        assert 'not allowed' in resp.get_json()['error'].lower()
        assert not os.path.exists(os.path.join(athan.AUDIO_DIR, 'notes.txt'))

    def test_missing_file_rejected(self, client):
        resp = client.post(UPLOAD_URL, data={},
                           content_type='multipart/form-data')
        assert resp.status_code == 400
        assert resp.get_json()['success'] is False


class TestAudioServing:
    def test_serves_existing_file(self, client):
        name = 'serve_me.mp3'
        path = os.path.join(athan.AUDIO_DIR, name)
        payload = b'PAYLOAD-XYZ-123'
        try:
            with open(path, 'wb') as fh:
                fh.write(payload)
            resp = client.get('/audio/' + name)
            assert resp.status_code == 200
            assert resp.data == payload
        finally:
            os.remove(path)

    @pytest.mark.parametrize('url', [
        '/audio/..%2Fsecret_canary.txt',
        '/audio/%2e%2e%2fsecret_canary.txt',
        '/audio/..%2F..%2Fsettings%2Fathan_settings.json',
        '/audio/..%2F..%2F..%2Fetc%2Fpasswd',
    ])
    def test_path_traversal_rejected(self, client, url):
        canary = os.path.join(athan.DATA_DIR, 'secret_canary.txt')
        with open(canary, 'wb') as fh:
            fh.write(b'TOP-SECRET-CANARY')
        try:
            resp = client.get(url)
            assert resp.status_code in (400, 404), resp.status_code
            assert b'TOP-SECRET-CANARY' not in resp.data
            assert b'root:' not in resp.data
        finally:
            os.remove(canary)