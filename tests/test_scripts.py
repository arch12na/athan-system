"""Shell script sanity checks.

Runs `bash -n` over every scripts/*.sh that exists (the installer scripts
are developed concurrently, so an empty scripts directory is skipped
gracefully).  Runs shellcheck too when the binary happens to be installed;
CI has a dedicated shellcheck job that always runs it.
"""

import glob
import os
import shutil
import subprocess

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = sorted(glob.glob(os.path.join(REPO_ROOT, 'scripts', '*.sh')))


@pytest.mark.skipif(not SCRIPTS, reason='no shell scripts present yet')
@pytest.mark.parametrize('script', SCRIPTS, ids=os.path.basename)
def test_bash_syntax(script):
    result = subprocess.run(['bash', '-n', script],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(not SCRIPTS, reason='no shell scripts present yet')
@pytest.mark.parametrize('script', SCRIPTS, ids=os.path.basename)
def test_shellcheck_if_available(script):
    if not shutil.which('shellcheck'):
        pytest.skip('shellcheck not installed')
    result = subprocess.run(['shellcheck', script],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


def test_migrate_py_compiles():
    result = subprocess.run(
        ['python3', '-m', 'py_compile',
         os.path.join(REPO_ROOT, 'scripts', 'migrate.py')],
        capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr