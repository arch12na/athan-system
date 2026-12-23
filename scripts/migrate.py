#!/usr/bin/env python3
"""Athan System data migration utility (v1.3.2).

Migrates settings and audio from legacy layouts (v1.0.0 - v1.3.1) into the
unified data directory introduced in v1.3.2::

    <data-dir>/
      settings/athan_settings.json
      audio/
      logs/            (only with --include-logs)

Legacy layouts detected inside --source (default: the current directory):

  settings  athan_settings_v13.json   (v1.3 / v1.3.1, Docker bind-mount source)
            athan_settings.json       (v1.0 - v1.2 bare metal / in-container)
            athan_settings_v12.json   (v1.2 variant, if present)
  audio     static_v13/audio  (v1.3 / v1.3.1)
            static_v12/audio  (v1.2)
            static/audio      (v1.0 / v1.1)
  logs      logs_v13, logs_v12, logs - diagnostic only. NOT migrated by
            default because log files may contain device names and IP
            addresses; use --include-logs if you want them anyway.

Safety model:
  * --dry-run shows exactly what would happen and changes nothing.
  * The existing target data directory is backed up (tar.gz) before any
    change; originals in --source are never modified or deleted.
  * Existing target files are never silently overwritten: identical files
    are skipped (making reruns idempotent) and conflicting files are
    reported and left alone unless --force-settings is given for settings.
  * After migrating, contents are re-read and verified.

Exit codes: 0 = success or nothing to do, 1 = error, 2 = ambiguous input
(needs an explicit choice, e.g. --settings FILE).

Examples:
    # Preview migration from a legacy checkout / compose directory
    python3 scripts/migrate.py --source /path/to/legacy --dry-run

    # Migrate for real
    python3 scripts/migrate.py --source /path/to/legacy --data-dir ./data
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
from datetime import datetime

LEGACY_SETTINGS = (
    'athan_settings_v13.json',   # v1.3 / v1.3.1 (Docker bind-mount source)
    'athan_settings_v12.json',   # v1.2 variant, if present
    'athan_settings.json',       # v1.0 - v1.2 bare metal / in-container
)
LEGACY_AUDIO_DIRS = (
    os.path.join('static_v13', 'audio'),  # v1.3 / v1.3.1
    os.path.join('static_v12', 'audio'),  # v1.2
    os.path.join('static', 'audio'),      # v1.0 / v1.1
)
LEGACY_LOG_DIRS = ('logs_v13', 'logs_v12', 'logs')


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _fmt_size(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f"{n:.1f}{unit}" if unit != 'B' else f"{n}B"
        n /= 1024
    return f"{n}B"


def find_settings(source, explicit=None):
    """Return the path of the settings file to migrate, or raise SystemExit(2)."""
    if explicit:
        if not os.path.isfile(explicit):
            print(f"ERROR: --settings file not found: {explicit}")
            sys.exit(1)
        return explicit

    candidates = []
    for name in LEGACY_SETTINGS:
        path = os.path.join(source, name)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            candidates.append(path)

    if not candidates:
        return None

    hashes = {path: _sha256(path) for path in candidates}
    if len(set(hashes.values())) == 1:
        # All candidates are identical - unambiguous.
        return candidates[0]

    print("ERROR: multiple different settings files found in the source:")
    for path in candidates:
        stat = os.stat(path)
        print(f"  {path}  ({_fmt_size(stat.st_size)}, "
              f"modified {datetime.fromtimestamp(stat.st_mtime):%Y-%m-%d %H:%M})")
    print("Refusing to guess. Re-run with --settings <file> to choose one.")
    sys.exit(2)


def collect_audio(source):
    """Collect audio files from all legacy audio dirs.

    Returns (plan, conflicts):
      plan      list of (src_path, filename, size) to copy
      conflicts list of human-readable conflict descriptions
    """
    found = {}   # filename -> (path, mtime, size)
    conflicts = []
    for rel in LEGACY_AUDIO_DIRS:
        directory = os.path.join(source, rel)
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            path = os.path.join(directory, name)
            if not os.path.isfile(path):
                continue
            stat = os.stat(path)
            if name in found:
                prev_path, prev_mtime, prev_size = found[name]
                if (prev_mtime, prev_size) != (stat.st_mtime, stat.st_size):
                    winner, loser = ((path, stat), (prev_path, prev_mtime)) \
                        if stat.st_mtime > prev_mtime else ((prev_path, prev_mtime), (path, stat))
                    conflicts.append(
                        f"'{name}' exists in more than one legacy audio dir "
                        f"with different contents; keeping the newest "
                        f"({winner[0]}), ignoring {loser[0]}")
                    if stat.st_mtime > prev_mtime:
                        found[name] = (path, stat.st_mtime, stat.st_size)
                else:
                    conflicts.append(
                        f"'{name}' exists identically in {prev_path} and {path} "
                        f"(counting once)")
                continue
            found[name] = (path, stat.st_mtime, stat.st_size)
    plan = [(info[0], name, info[2]) for name, info in sorted(found.items())]
    return plan, conflicts


def validate_settings(path):
    """Parse the settings JSON; return (ok, warnings)."""
    warnings = []
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        return False, [f"cannot parse {path}: {exc}"]
    if not isinstance(data, dict):
        return False, [f"{path} does not contain a JSON object"]
    for key in ('location', 'calculation_method', 'timezone'):
        if key not in data:
            warnings.append(f"settings have no '{key}' key - the app will "
                            f"fall back to defaults for it on first start")
    return True, warnings


def backup_data_dir(data_dir, dry_run):
    """Tar the existing data directory next to itself. Returns archive path or None."""
    if not os.path.isdir(data_dir) or not os.listdir(data_dir):
        return None
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    archive = os.path.join(os.path.dirname(os.path.abspath(data_dir)) or '.',
                           f"{os.path.basename(os.path.abspath(data_dir))}"
                           f".pre-migrate-{stamp}.tar.gz")
    if dry_run:
        print(f"  [dry-run] would back up {data_dir} -> {archive}")
        return archive
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(data_dir, arcname=os.path.basename(os.path.abspath(data_dir)))
    print(f"  Backup created: {archive}")
    return archive


def migrate(source, data_dir, args):
    source = os.path.abspath(source)
    data_dir = os.path.abspath(data_dir)
    settings_dst_dir = os.path.join(data_dir, 'settings')
    audio_dst_dir = os.path.join(data_dir, 'audio')
    logs_dst_dir = os.path.join(data_dir, 'logs')

    print(f"Source:   {source}")
    print(f"Target:   {data_dir}")
    print(f"Mode:     {'DRY RUN (no changes)' if args.dry_run else 'MIGRATE'}")
    print()

    # ---- locate sources -------------------------------------------------
    settings_src = find_settings(source, args.settings)
    audio_plan, audio_conflicts = collect_audio(source)
    log_files = []
    if args.include_logs:
        for rel in LEGACY_LOG_DIRS:
            directory = os.path.join(source, rel)
            if os.path.isdir(directory):
                for name in sorted(os.listdir(directory)):
                    if name.endswith('.log') or '.log.' in name:
                        log_files.append(os.path.join(directory, name))

    if settings_src is None and not audio_plan and not log_files:
        print("Nothing to migrate: no legacy settings, audio or logs found "
              f"in {source}.")
        return 0

    # ---- validate settings before touching anything ---------------------
    if settings_src:
        ok, warns = validate_settings(settings_src)
        if not ok:
            for w in warns:
                print(f"ERROR: {w}")
            return 1
        for w in warns:
            print(f"  note: {w}")
        print(f"  settings source: {settings_src}")
    for conflict in audio_conflicts:
        print(f"  conflict: {conflict}")

    # ---- plan summary ---------------------------------------------------
    print()
    print("Planned actions:")
    if settings_src:
        print(f"  settings: {settings_src} -> "
              f"{os.path.join(settings_dst_dir, 'athan_settings.json')}")
    print(f"  audio:    {len(audio_plan)} file(s) -> {audio_dst_dir}")
    for src, name, size in audio_plan:
        print(f"            {name} ({_fmt_size(size)}) from {os.path.relpath(src, source)}")
    if args.include_logs:
        print(f"  logs:     {len(log_files)} file(s) -> {logs_dst_dir}")
    print("  originals in the source directory are preserved.")

    if args.dry_run:
        print()
        print("Dry run complete - nothing was changed. Re-run without "
              "--dry-run to migrate.")
        return 0

    # ---- backup ----------------------------------------------------------
    print()
    backup_data_dir(data_dir, args.dry_run)

    # ---- apply -----------------------------------------------------------
    os.makedirs(settings_dst_dir, exist_ok=True)
    os.makedirs(audio_dst_dir, exist_ok=True)

    copied_audio = skipped_audio = 0
    for src, name, size in audio_plan:
        dst = os.path.join(audio_dst_dir, name)
        if os.path.exists(dst):
            if os.path.getsize(dst) == size:
                skipped_audio += 1     # idempotent rerun
                continue
            print(f"  SKIP (target exists with different size - not "
                  f"overwriting): {dst}")
            skipped_audio += 1
            continue
        shutil.copy2(src, dst)
        copied_audio += 1

    settings_status = 'unchanged'
    if settings_src:
        settings_dst = os.path.join(settings_dst_dir, 'athan_settings.json')
        if os.path.exists(settings_dst):
            if _sha256(settings_src) == _sha256(settings_dst):
                settings_status = 'already present (identical)'
            elif args.force_settings:
                shutil.copy2(settings_src, settings_dst)
                settings_status = 'replaced (--force-settings)'
            else:
                settings_status = ('CONFLICT: target settings differ - left '
                                   'untouched (use --force-settings to '
                                   'replace)')
        else:
            shutil.copy2(settings_src, settings_dst)
            settings_status = 'migrated'

    if args.include_logs:
        os.makedirs(logs_dst_dir, exist_ok=True)
        for src in log_files:
            dst = os.path.join(logs_dst_dir, os.path.basename(src))
            if os.path.exists(dst):
                continue
            shutil.copy2(src, dst)

    # ---- verify ----------------------------------------------------------
    print()
    print("Verification:")
    verify_ok = True
    if settings_src:
        if settings_status.startswith('CONFLICT'):
            verify_ok = False
        settings_dst = os.path.join(settings_dst_dir, 'athan_settings.json')
        if os.path.isfile(settings_dst):
            ok, warns = validate_settings(settings_dst)
            print(f"  settings file present and valid JSON: {ok} ({settings_status})")
            verify_ok = verify_ok and ok
        else:
            print(f"  settings NOT at target: {settings_dst}")
            verify_ok = False
    audio_ok = 0
    for src, name, size in audio_plan:
        dst = os.path.join(audio_dst_dir, name)
        if os.path.isfile(dst) and os.path.getsize(dst) == size:
            audio_ok += 1
        else:
            print(f"  audio verify FAILED for {name}")
            verify_ok = False
    print(f"  audio files verified: {audio_ok}/{len(audio_plan)} "
          f"(copied {copied_audio}, skipped {skipped_audio})")

    print()
    if verify_ok:
        print("Migration complete. Start the app; it will read settings from")
        print(f"  {os.path.join(settings_dst_dir, 'athan_settings.json')}")
        print("and serve audio from the audio directory above.")
    else:
        print("Migration finished with verification problems - review the "
              "messages above before starting the app.")
    return 0 if verify_ok else 1


def main():
    parser = argparse.ArgumentParser(
        description="Migrate Athan System settings/audio from a legacy "
                    "(<= v1.3.1) layout into the unified v1.3.2 data "
                    "directory.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--source', default='.',
                        help="legacy install / compose directory to read from")
    parser.add_argument('--data-dir',
                        default=os.environ.get('ATHAN_DATA_DIR', 'data'),
                        help="target unified data directory")
    parser.add_argument('--settings', default=None, metavar='FILE',
                        help="explicit settings file (required when several "
                             "different legacy settings files exist)")
    parser.add_argument('--include-logs', action='store_true',
                        help="also copy legacy log files (they may contain "
                             "device names and IP addresses)")
    parser.add_argument('--force-settings', action='store_true',
                        help="replace existing target settings when they "
                             "differ (a backup is taken first)")
    parser.add_argument('--dry-run', action='store_true',
                        help="show what would happen without changing anything")
    args = parser.parse_args()

    if not os.path.isdir(args.source):
        print(f"ERROR: --source is not a directory: {args.source}")
        sys.exit(1)

    try:
        sys.exit(migrate(args.source, args.data_dir, args))
    except KeyboardInterrupt:
        print("\nAborted.")
        sys.exit(130)
    except OSError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)


if __name__ == '__main__':
    main()