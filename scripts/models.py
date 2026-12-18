#!/usr/bin/env python3
"""Local model profiles: foreground runs or explicit managed instances/groups.

The built-in foreground profile set is derived, never hardcoded: the primary
profile named by configs/model-sessions.json (`primary_profile`, running
through scripts/start-turboquant.sh) plus every registry entry in
scripts/experimental-models.py. Adding a profile means editing config or the
experimental registry — not this file.
"""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MANAGED = ('load', 'unload', 'switch', 'status', 'load-group', 'unload-group', 'profiles')


def primary_profile():
    """Name of the launchd-primary foreground profile (session config data)."""
    cfg_path = ROOT / 'configs' / 'model-sessions.json'
    try:
        cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    name = cfg.get('primary_profile')
    if name and name in cfg.get('profiles', {}):
        return name
    return None


def experimental_profiles():
    """Names registered in scripts/experimental-models.py (registry data)."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    try:
        import experimental_models  # noqa: F401  (dash-named file fallback below)
    except ModuleNotFoundError:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'experimental_models', ROOT / 'scripts' / 'experimental-models.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules['experimental_models'] = module
    from types import SimpleNamespace
    mod = sys.modules.get('experimental_models')
    repo_root, home = ROOT, Path.home()
    try:
        registry = mod.profiles(repo_root, home)
    except AttributeError:
        return []
    return sorted(registry)


def builtin_profiles():
    """Ordered built-in foreground profile names (primary first)."""
    names = []
    primary = primary_profile()
    if primary:
        names.append(primary)
    for name in experimental_profiles():
        if name not in names:
            names.append(name)
    return tuple(names)


def command(profile, dry_run=False, *, port=None, ctx=None, engine=None):
    builtin = builtin_profiles()
    if profile not in builtin:
        raise ValueError('unknown built-in foreground profile')
    if profile == primary_profile():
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
    profiles = builtin_profiles()
    p = argparse.ArgumentParser(description=__doc__, epilog='Use load/unload/switch/status, load-group/unload-group, or list for configured managed profiles.')
    sub = p.add_subparsers(dest='action', required=True)
    start = sub.add_parser('start', help='foreground compatibility launcher; Ctrl+C stops it')
    start.add_argument('profile', choices=profiles)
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