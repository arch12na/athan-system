"""Subprocess tests for scripts/migrate.py (stdlib-only CLI).

Builds synthetic legacy layouts (v1.0 - v1.3.1) in tmp_path and verifies:
dry-run changes nothing, real migration copies settings + audio, reruns are
idempotent, conflicting target settings exit 1, two different legacy
settings files exit 2, --force-settings replaces, --settings disambiguates,
--include-logs copies logs only on request, and error paths exit 1.
"""

import hashlib
import json
import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIGRATE = os.path.join(REPO_ROOT, 'scripts', 'migrate.py')

SETTINGS_BODY = {
    'location': {'latitude': 21.4225, 'longitude': 39.8262,
                 'city': 'Makkah'},
    'timezone': 'Asia/Riyadh',
    'calculation_method': 'Umm_Al_Qura',
    'athan_volume': 60,
    'enabled_prayers': {'fajr': True, 'dhuhr': True, 'asr': True,
                        'maghrib': True, 'isha': True},
}


def run_migrate(*args, timeout=60):
    env = os.environ.copy()
    env.pop('ATHAN_DATA_DIR', None)  # target is always passed explicitly
    return subprocess.run(
        [sys.executable, MIGRATE, *args],
        capture_output=True, text=True, timeout=timeout, env=env,
        cwd=REPO_ROOT,
    )


def sha(path):
    with open(path, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def make_legacy(root, settings=True, settings_name='athan_settings_v13.json',
                settings_body=None, audio_dirs=('static_v13',),
                audio_files=('athan_fajr.mp3', 'athan_dhuhr.mp3'),
                log_files=()):
    """Create a synthetic legacy install directory."""
    os.makedirs(root, exist_ok=True)
    if settings:
        with open(os.path.join(root, settings_name), 'w') as fh:
            json.dump(settings_body or SETTINGS_BODY, fh)
    for rel in audio_dirs:
        # Legacy layout nests the audio dir: e.g. static_v13/audio/
        audio_root = os.path.join(root, rel, 'audio')
        os.makedirs(audio_root, exist_ok=True)
        for name in audio_files:
            with open(os.path.join(audio_root, name), 'w') as fh:
                fh.write(f'{name}-content-from-{rel}')
    if log_files:
        os.makedirs(os.path.join(root, 'logs_v13'), exist_ok=True)
        for name in log_files:
            with open(os.path.join(root, 'logs_v13', name), 'w') as fh:
                fh.write('log line\n')
    return root


@pytest.fixture()
def legacy(tmp_path):
    return str(make_legacy(tmp_path / 'legacy'))


@pytest.fixture()
def target(tmp_path):
    return str(tmp_path / 'data')


class TestDryRun:
    def test_dry_run_changes_nothing(self, legacy, target):
        result = run_migrate('--source', legacy, '--data-dir', target,
                             '--dry-run')
        assert result.returncode == 0, result.stderr
        assert 'DRY RUN' in result.stdout
        assert not os.path.exists(os.path.join(target, 'settings'))
        assert not os.path.exists(os.path.join(target, 'audio'))
        # source untouched
        assert os.path.isfile(os.path.join(legacy, 'athan_settings_v13.json'))


class TestMigration:
    def test_copies_settings_and_audio(self, legacy, target):
        result = run_migrate('--source', legacy, '--data-dir', target)
        assert result.returncode == 0, result.stdout + result.stderr
        dst_settings = os.path.join(target, 'settings', 'athan_settings.json')
        assert os.path.isfile(dst_settings)
        with open(dst_settings) as fh:
            assert json.load(fh) == SETTINGS_BODY
        for name in ('athan_fajr.mp3', 'athan_dhuhr.mp3'):
            dst = os.path.join(target, 'audio', name)
            assert os.path.isfile(dst)
            with open(dst) as fh:
                assert fh.read() == f'{name}-content-from-static_v13'
        # originals preserved
        assert os.path.isfile(os.path.join(legacy, 'athan_settings_v13.json'))
        assert os.path.isfile(
            os.path.join(legacy, 'static_v13', 'audio', 'athan_fajr.mp3'))

    def test_rerun_is_idempotent(self, legacy, target):
        assert run_migrate('--source', legacy, '--data-dir',
                           target).returncode == 0
        dst_settings = os.path.join(target, 'settings',
                                    'athan_settings.json')
        before = {p: sha(p) for p in
                  (dst_settings, os.path.join(target, 'audio',
                                              'athan_fajr.mp3'))}
        result = run_migrate('--source', legacy, '--data-dir', target)
        assert result.returncode == 0, result.stdout + result.stderr
        assert 'already present (identical)' in result.stdout
        assert 'copied 0' in result.stdout
        after = {p: sha(p) for p in before}
        assert before == after

    def test_existing_target_is_backed_up(self, legacy, target, tmp_path):
        os.makedirs(target)
        with open(os.path.join(target, 'pre_existing.txt'), 'w') as fh:
            fh.write('keep me')
        result = run_migrate('--source', legacy, '--data-dir', target)
        assert result.returncode == 0, result.stdout + result.stderr
        backups = list(tmp_path.glob('data.pre-migrate-*.tar.gz'))
        assert len(backups) == 1
        assert os.path.isfile(os.path.join(target, 'pre_existing.txt'))

    def test_nothing_to_migrate(self, tmp_path, target):
        empty = tmp_path / 'empty'
        empty.mkdir()
        result = run_migrate('--source', str(empty), '--data-dir', target)
        assert result.returncode == 0
        assert 'Nothing to migrate' in result.stdout


class TestConflicts:
    def _seed_conflicting_target(self, target):
        os.makedirs(os.path.join(target, 'settings'))
        with open(os.path.join(target, 'settings', 'athan_settings.json'),
                  'w') as fh:
            json.dump({'athan_volume': 5, 'cast_name': 'Existing'}, fh)

    def test_conflicting_target_settings_exit_1(self, legacy, target):
        self._seed_conflicting_target(target)
        result = run_migrate('--source', legacy, '--data-dir', target)
        assert result.returncode == 1
        assert 'CONFLICT' in result.stdout
        # target settings left untouched
        with open(os.path.join(target, 'settings', 'athan_settings.json')) as fh:
            assert json.load(fh)['athan_volume'] == 5

    def test_force_settings_replaces(self, legacy, target):
        self._seed_conflicting_target(target)
        result = run_migrate('--source', legacy, '--data-dir', target,
                             '--force-settings')
        assert result.returncode == 0, result.stdout + result.stderr
        assert 'replaced (--force-settings)' in result.stdout
        with open(os.path.join(target, 'settings', 'athan_settings.json')) as fh:
            assert json.load(fh) == SETTINGS_BODY

    def test_two_different_legacy_settings_exit_2(self, tmp_path, target):
        root = str(make_legacy(tmp_path / 'ambiguous'))
        with open(os.path.join(root, 'athan_settings.json'), 'w') as fh:
            json.dump({'athan_volume': 11, 'city': 'Different'}, fh)
        result = run_migrate('--source', root, '--data-dir', target)
        assert result.returncode == 2
        assert 'multiple different' in result.stdout
        assert not os.path.exists(os.path.join(target, 'settings'))

    def test_identical_duplicates_are_unambiguous(self, tmp_path, target):
        root = str(make_legacy(tmp_path / 'dup'))
        with open(os.path.join(root, 'athan_settings.json'), 'w') as fh:
            json.dump(SETTINGS_BODY, fh)
        result = run_migrate('--source', root, '--data-dir', target)
        assert result.returncode == 0, result.stdout + result.stderr

    def test_explicit_settings_disambiguates(self, tmp_path, target):
        root = str(make_legacy(tmp_path / 'ambiguous2'))
        chosen_path = os.path.join(root, 'athan_settings_v12.json')
        with open(chosen_path, 'w') as fh:
            json.dump({'athan_volume': 42}, fh)
        with open(os.path.join(root, 'athan_settings.json'), 'w') as fh:
            json.dump({'athan_volume': 11}, fh)
        result = run_migrate('--source', root, '--data-dir', target,
                             '--settings', chosen_path)
        assert result.returncode == 0, result.stdout + result.stderr
        with open(os.path.join(target, 'settings', 'athan_settings.json')) as fh:
            assert json.load(fh) == {'athan_volume': 42}


class TestLogsAndErrors:
    def test_logs_only_with_include_logs(self, tmp_path, target):
        root = str(make_legacy(tmp_path / 'withlogs',
                               log_files=('athan.log', 'health.log')))
        result = run_migrate('--source', root, '--data-dir', target)
        assert result.returncode == 0
        assert not os.path.exists(os.path.join(target, 'logs'))

        result = run_migrate('--source', root, '--data-dir', target,
                             '--include-logs')
        assert result.returncode == 0
        for name in ('athan.log', 'health.log'):
            assert os.path.isfile(os.path.join(target, 'logs', name)), name

    def test_missing_source_exits_1(self, tmp_path, target):
        result = run_migrate('--source', str(tmp_path / 'nonexistent'),
                             '--data-dir', target)
        assert result.returncode == 1
        assert 'not a directory' in result.stdout

    def test_corrupt_settings_exits_1(self, tmp_path, target):
        root = str(tmp_path / 'corrupt')
        os.makedirs(root)
        with open(os.path.join(root, 'athan_settings_v13.json'), 'w') as fh:
            fh.write('{this is not json')
        result = run_migrate('--source', root, '--data-dir', target)
        assert result.returncode == 1
        assert 'cannot parse' in result.stdout

    def test_settings_missing_keys_warns_but_migrates(self, tmp_path,
                                                      target):
        root = str(make_legacy(
            tmp_path / 'sparse',
            settings_body={'athan_volume': 33}))
        result = run_migrate('--source', root, '--data-dir', target)
        assert result.returncode == 0, result.stdout + result.stderr
        assert 'note:' in result.stdout
        assert os.path.isfile(os.path.join(target, 'settings',
                                           'athan_settings.json'))