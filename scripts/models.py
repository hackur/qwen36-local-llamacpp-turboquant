#!/usr/bin/env python3
"""Local model profiles: foreground runs or explicit managed instances/groups."""
import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ('qwen38', 'lfm3-1.7b', 'crow-9b', 'mimo-9b', 'journalist-9b')
MANAGED = ('load', 'unload', 'switch', 'status', 'load-group', 'unload-group', 'profiles')


def command(profile, dry_run=False, *, port=None, ctx=None, engine=None):
    if profile not in PROFILES:
        raise ValueError('unknown built-in foreground profile')
    if profile == 'qwen38':
        argv = ['bash', str(ROOT / 'scripts/start-turboquant.sh'), '--dry-run' if dry_run else 'foreground']
        overrides = []
        for key, value in [('PORT', port), ('CTX', ctx), ('TURBOQUANT_BIN', engine)]:
            if value is not None:
                overrides.append(f'{key}={value}')
        return ['env', *overrides, *argv] if overrides else argv
    argv = [sys.executable, str(ROOT / 'scripts/experimental-models.py'), 'start', profile]
    for flag, value in [('--port', port), ('--ctx', ctx), ('--engine', engine)]:
        if value is not None:
            argv.extend([flag, str(value)])
    return argv + (['--dry-run'] if dry_run else [])


def main():
    if len(sys.argv) > 1 and sys.argv[1] in (*MANAGED, 'list'):
        from model_sessions import main as sessions_main
        return sessions_main([('profiles' if sys.argv[1] == 'list' else sys.argv[1]), *sys.argv[2:]])
    p = argparse.ArgumentParser(description=__doc__, epilog='Use load/unload/switch/status, load-group/unload-group, or list for configured managed profiles.')
    sub = p.add_subparsers(dest='action', required=True)
    start = sub.add_parser('start', help='foreground compatibility launcher; Ctrl+C stops it')
    start.add_argument('profile', choices=PROFILES)
    start.add_argument('--dry-run', action='store_true')
    start.add_argument('--port', type=int)
    start.add_argument('--ctx', type=int)
    start.add_argument('--engine', type=Path)
    for action in (*MANAGED, 'list'):
        sub.add_parser(action, help='configured session/group operation; use this command with --help')
    a = p.parse_args()
    if a.port is not None and not 1024 <= a.port <= 65535:
        p.error('port must be 1024-65535')
    if a.ctx is not None and not 256 <= a.ctx <= 262144:
        p.error('context must be 256-262144; independent profiles further limit it')
    argv = command(a.profile, a.dry_run, port=a.port, ctx=a.ctx, engine=a.engine)
    os.execvpe(argv[0], argv, os.environ.copy())


if __name__ == '__main__':
    raise SystemExit(main())
