"""Explicit local model sessions. Own only processes launched by this registry."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import errno
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def service_labels():
    """(current, legacy) launchd labels from configs/service.env.

    Falls back to the documented defaults when the env file is absent so a
    partially checked-out tree still behaves."""
    current, legacy = 'com.local.model-harness', 'com.local.qwen3-8.turboquant'
    env_file = ROOT / 'configs' / 'service.env'
    if env_file.is_file():
        for line in env_file.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line.startswith(': "${SERVICE_LABEL:='):
                current = line.split(':=', 1)[1].rstrip('}"')
            elif line.startswith(': "${SERVICE_LEGACY_LABEL:='):
                legacy = line.split(':=', 1)[1].rstrip('}"')
    return current, legacy


def name_ok(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', value):
        raise ValueError('session names must be 1-64 letters, digits, dots, underscores or hyphens')
    return value


class PortInUse(ValueError):
    pass


def identity(pid):
    p = subprocess.run(['ps', '-p', str(pid), '-o', 'lstart=', '-o', 'pgid=', '-o', 'stat='], capture_output=True, text=True)
    fields = p.stdout.split()
    if p.returncode and p.stderr.strip():
        raise ValueError('cannot inspect process identity: ' + p.stderr.strip())
    if p.returncode or len(fields) < 3 or 'Z' in fields[-1]:
        return None
    return {'started': ' '.join(fields[:-2]), 'pgid': int(fields[-2])}


def owned(state):
    current = identity(state['pid'])
    return current is not None and current == state['identity'] and current['pgid'] == state['pid']


def available_gib():
    if sys.platform == 'darwin':
        total = int(subprocess.check_output(['sysctl', '-n', 'hw.memsize'], text=True))
        output = subprocess.check_output(['memory_pressure'], text=True, timeout=10)
        match = re.search(r'System-wide memory free percentage:\s*(\d+)%', output)
        if not match:
            raise ValueError('cannot measure memory headroom; inspect memory_pressure before loading')
        return total * int(match[1]) / 100 / 1024**3
    info = Path('/proc/meminfo').read_text()
    return int(re.search(r'MemAvailable:\s*(\d+)', info)[1]) / 1024**2


def port_free(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(('127.0.0.1', port))
        except OSError as e:
            if e.errno == errno.EADDRINUSE:
                raise PortInUse(f'port {port} is unavailable; choose another port or coordinate its owner') from e
            raise ValueError(f'cannot probe port {port}: {e}') from e


class Sessions:
    def __init__(self, config, state_dir, *, memory_probe=available_gib):
        self.config = config
        self.root = Path(state_dir)
        self.memory_probe = memory_probe
        self.children = {}

    def primary_port(self):
        """Port of the launchd-managed primary profile.

        Declared as `primary_profile` in the session config when present;
        otherwise falls back to the profile bound to the harness default port
        (configs/defaults.env PORT, historically 10501). Never hardcodes a
        model-family name."""
        name = self.config.get('primary_profile')
        profiles = self.config.get('profiles', {})
        if name and name in profiles:
            return int(profiles[name]['port'])
        default_port = 10501
        defaults_env = ROOT / 'configs' / 'defaults.env'
        if defaults_env.is_file():
            m = re.search(r'^: "\$\{PORT:=(\d+)\}"', defaults_env.read_text(), re.M)
            if m:
                default_port = int(m.group(1))
        for profile in profiles.values():
            if int(profile['port']) == default_port:
                return default_port
        return default_port

    @contextmanager
    def lock(self):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.root / 'manager.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def path(self, name):
        return self.root / (name_ok(name) + '.json')

    def read(self, name):
        return json.loads(self.path(name).read_text())

    def save(self, name, state):
        state['updated_at'] = datetime.now(timezone.utc).isoformat()
        tmp = self.root / (name_ok(name) + '.' + uuid4().hex + '.tmp')
        with tmp.open('x') as out:
            os.chmod(tmp, 0o600)
            json.dump(state, out, indent=2)
            out.write('\n')
        tmp.replace(self.path(name))
        with (self.root / (name + '.events.jsonl')).open('a') as out:
            os.chmod(out.name, 0o600)
            out.write(json.dumps(state) + '\n')

    def expand(self, value, port, ctx, settings=None):
        for key, replacement in {'repo': ROOT, 'home': Path.home(), 'python': sys.executable, 'port': port, 'ctx': ctx, **(settings or {})}.items():
            value = value.replace('{' + key + '}', str(replacement))
        return value

    def environment(self, plan):
        unset = set(plan.get('unset_env', []))
        return {**{k: v for k, v in os.environ.items() if not k.startswith('LLAMA_ARG_') and k not in unset}, **plan.get('env', {})}

    def plan(self, profile, port=None, ctx=None, settings=None):
        p = self.config['profiles'].get(profile)
        if not p:
            raise ValueError('unknown configured profile: ' + profile)
        port = port if port is not None else p['port']
        ctx = ctx if ctx is not None else p['ctx']
        if not 1024 <= port <= 65535 or not 256 <= ctx <= p.get('max_ctx', 32768):
            raise ValueError('port/context outside this profile\'s configured bounds')
        budget = float(p['memory_gib'])
        if not math.isfinite(budget) or budget <= 0:
            raise ValueError('profile memory_gib must be positive')
        configured = dict(p.get('settings', {}))
        unknown = set(settings or {}) - set(configured)
        if unknown:
            raise ValueError('unknown profile settings: ' + ', '.join(sorted(unknown)))
        configured.update(settings or {})
        if not isinstance(p['argv'], list) or not p['argv'] or not all(isinstance(v, str) for v in p['argv']):
            raise ValueError('profile argv must be a nonempty string array')
        argv = [self.expand(v, port, ctx, configured) for v in p['argv']]
        env = {k: self.expand(str(v), port, ctx, configured) for k, v in p.get('env', {}).items()}
        if not Path(argv[0]).is_file() or not os.access(argv[0], os.X_OK):
            raise ValueError('profile executable is missing: ' + argv[0])
        for value in p.get('artifacts', []):
            path = Path(self.expand(value, port, ctx))
            if not path.is_file():
                raise ValueError('missing profile artifact: ' + str(path))
        # Existing launchers validate their engines and feature flags without loading.
        if p.get('dry_run_flag'):
            check = subprocess.run(argv + [p['dry_run_flag']], capture_output=True, text=True, env=self.environment({'env': env, 'unset_env': p.get('unset_env', [])}), timeout=15)
            if check.returncode:
                raise ValueError('profile preflight failed: ' + check.stderr.strip())
        return {'profile': profile, 'model_id': configured.get('model_id'), 'port': port, 'ctx': ctx, 'memory_gib': budget, 'argv': argv, 'env': env, 'settings': configured, 'role': p.get('role', 'unspecified'), 'health_path': p.get('health_path', '/health'), 'unset_env': p.get('unset_env', [])}

    def memory_check(self, plan, reclaim=0):
        available = self.memory_probe()
        if not math.isfinite(available) or available < 0:
            raise ValueError('cannot determine finite memory headroom')
        reserve = float(self.config.get('reserve_gib', 4))
        if not math.isfinite(reserve) or reserve < 0:
            raise ValueError('reserve_gib must be finite and nonnegative')
        required = plan['memory_gib'] + reserve
        if available + reclaim < required:
            raise ValueError(f'insufficient estimated headroom: {available:.1f} GiB available, {required:.1f} GiB required including reserve')

    def stop_primary_stack(self):
        """Stop the launchd-managed primary model server so a session may take its port.

        Delegates to scripts/stop-all.sh (the same two-phase, verifying stop
        used by make stop): the launchd job, the proxy, and any repo
        llama-server processes. Returns the script's exit code; nonzero means
        cleanup did not complete and the caller must refuse to continue."""
        script = ROOT / 'scripts' / 'stop-all.sh'
        if not script.is_file():
            return 1
        result = subprocess.run(['bash', str(script)], cwd=ROOT, capture_output=True, text=True, timeout=300)
        if result.stdout.strip():
            print(result.stdout.strip())
        if result.returncode:
            tail = (result.stderr or '').strip().splitlines()[-10:]
            print('error: primary stack stop incomplete:', *tail, sep='\n', file=sys.stderr)
        return result.returncode

    def restore_primary_stack(self):
        """Restart the primary model server after a failed coordinated switch.

        Best effort: if the launchd login agent is registered it is (re)loaded
        and owns the server from there; otherwise the primary is simply gone
        and 'make start' restores it manually. Failures are reported, never raised."""
        labels = service_labels()
        plist_present = any(
            (Path.home() / 'Library' / 'LaunchAgents' / f'{label}.plist').is_file()
            for label in labels
        )
        if plist_present:
            result = subprocess.run(['bash', str(ROOT / 'scripts' / 'service.sh'), 'start'],
                                    cwd=ROOT, capture_output=True, text=True, timeout=60)
            if result.returncode:
                print('error: failed to restore the primary launchd job; run: make service-start', file=sys.stderr)
                return
        print('note: primary not restored (launchd agent not registered); restart it with: make start', file=sys.stderr)

    def stop_child(self, child):
        # A direct Popen child cannot have its PID reused before it is reaped.
        # Use this on failed startup even when ps-based identity probing fails.
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
        self.children.pop(child.pid, None)

    def load(self, name, plan, timeout=60):
        name_ok(name)
        if self.path(name).exists() and owned(self.read(name)):
            raise ValueError('session already running: ' + name)
        port_free(plan['port'])
        self.memory_check(plan)
        log_dir = self.root / 'logs'; log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / (name + '-' + uuid4().hex + '.log')
        with log_path.open('x') as out:
            os.chmod(log_path, 0o600)
            child = subprocess.Popen(plan['argv'], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=True,
                                     env=self.environment(plan))
        self.children[child.pid] = child
        try:
            birth = identity(child.pid)
        except BaseException:
            self.stop_child(child)
            raise
        if birth is None:
            self.stop_child(child)
            raise ValueError('launcher exited before session registration; inspect ' + str(log_path))
        state = {**plan, 'pid': child.pid, 'identity': birth, 'status': 'loading', 'log': str(log_path)}
        try:
            self.save(name, state)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if child.poll() is not None:
                    raise ValueError('model launcher exited; inspect ' + str(log_path))
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{plan['port']}{plan.get('health_path', '/health')}", timeout=1) as response:
                        healthy = response.status == 200
                except OSError:
                    healthy = False
                if healthy and owned(state):
                    state['status'] = 'ready'
                    self.save(name, state)
                    return state
                time.sleep(.2)
            raise ValueError('model health wait timed out; inspect ' + str(log_path))
        except BaseException as error:
            self.stop_child(child)
            state.update(status="failed", error=str(error))
            try:
                self.save(name, state)
            except OSError:
                pass  # Preserve the original failure; the direct child is stopped.
            raise

    def unload(self, name):
        state = self.read(name)
        if not owned(state):
            raise ValueError('session is not running with its recorded PID/start time; refusing to signal another process')
        try:
            os.killpg(state['pid'], signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 10
        while owned(state) and time.monotonic() < deadline:
            time.sleep(.1)
        if owned(state):
            os.killpg(state['pid'], signal.SIGKILL)
            deadline = time.monotonic() + 5
            while owned(state) and time.monotonic() < deadline:
                time.sleep(.1)
        if owned(state):
            raise ValueError('session survived shutdown; inspect its log')
        child = self.children.pop(state['pid'], None)
        if child is not None:
            child.wait(timeout=5)
        state['status'] = 'stopped'
        self.save(name, state)
        return state

    def switch(self, name, profile, *, port=None, ctx=None, settings=None, timeout=60, stop_primary=False):
        """Switch a running session to another profile.

        With stop_primary=True the launchd primary stack is stopped first
        (and restored on failure), so a session may move onto the primary
        port. This is a coordinated takeover: while the operation runs, nothing
        serves the primary port."""
        old = self.read(name)
        if not owned(old):
            raise ValueError('switch requires a running session owned by this manager')
        plan = self.plan(profile, port if port is not None else old['port'], ctx, settings)
        if 'group' in old:
            plan.update(group=old['group'], role=old['role'])
        if plan['port'] != old['port']:
            port_free(plan['port'])
        self.memory_check(plan, reclaim=old['memory_gib'])
        primary_was_stopped = stop_primary and self.stop_primary_stack() == 0
        try:
            self.unload(name)
            try:
                return self.load(name, plan, timeout)
            except Exception as error:
                try:
                    self.load(name, {key: old[key] for key in ('profile', 'port', 'ctx', 'memory_gib', 'argv', 'env', 'settings', 'role', 'health_path', 'unset_env') + (('group',) if 'group' in old else ())}, timeout)
                except Exception as rollback:
                    if primary_was_stopped:
                        self.restore_primary_stack()
                    raise ValueError(f'switch failed: {error}; rollback also failed: {rollback}') from error
                if primary_was_stopped:
                    self.restore_primary_stack()
                raise ValueError(f'switch failed: {error}; previous session restored') from error
        except BaseException:
            if primary_was_stopped and not owned(self.read(name)):
                self.restore_primary_stack()
            raise

    def group_plan(self, group):
        name_ok(group)
        definition = self.config.get('groups', {}).get(group)
        if not definition or not definition.get('members'):
            raise ValueError('unknown or empty group: ' + group)
        plans = []
        for role, member in definition['members'].items():
            name = name_ok(group + '-' + name_ok(role))
            plan = self.plan(member['profile'], member.get('port'), member.get('ctx'), member.get('settings'))
            plan.update(group=group, role=role)
            plans.append((name, plan))
        if len({p['port'] for _, p in plans}) != len(plans):
            raise ValueError('group members require distinct ports')
        return plans

    def load_group(self, group, timeout=60):
        plans = self.group_plan(group)
        for name, plan in plans:
            if self.path(name).exists() and owned(self.read(name)):
                raise ValueError('group member already running: ' + name)
            port_free(plan['port'])
        reserve = float(self.config.get('reserve_gib', 4))
        if not math.isfinite(reserve) or reserve < 0:
            raise ValueError('reserve_gib must be finite and nonnegative')
        required = sum(p['memory_gib'] for _, p in plans) + reserve
        if self.memory_probe() < required:
            raise ValueError(f'group requires {required:.1f} GiB estimated headroom including reserve')
        loaded = []
        try:
            for name, plan in plans:
                self.load(name, plan, timeout)
                loaded.append(name)
        except BaseException:
            for name in reversed(loaded):
                if owned(self.read(name)):
                    self.unload(name)
            raise
        return [self.read(name) for name in loaded]

    def unload_group(self, group):
        name_ok(group)
        stopped = []
        for state in reversed(self.status()):
            if state.get('group') == group and state['running_owned']:
                stopped.append(self.unload(state['name']))
        return stopped

    def status(self):
        states = []
        if self.root.exists():
            for path in sorted(self.root.glob('*.json')):
                state = json.loads(path.read_text())
                states.append({'name': path.stem, **state, 'running_owned': owned(state)})
        return states


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('load', 'unload', 'switch', 'status', 'load-group', 'unload-group', 'profiles'))
    p.add_argument('items', nargs='*')
    p.add_argument('--verbose', action='store_true', help='include complete plans and registry details')
    p.add_argument('--name')
    p.add_argument('--setting', action='append', default=[], metavar='KEY=VALUE')
    p.add_argument('--port', type=int)
    p.add_argument('--ctx', type=int)
    p.add_argument('--timeout', type=int, default=60)
    p.add_argument('--stop-primary', action='store_true',
                   help='also stop the launchd Qwen primary (and restore it on switch failure) so the target session may take the primary port')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--session-config', type=Path, default=ROOT / 'configs/model-sessions.json')
    p.add_argument('--state-dir', type=Path, default=ROOT / 'data/model-sessions')
    a = p.parse_args(argv)
    try:
        if not 1 <= a.timeout <= 300:
            raise ValueError('timeout must be 1-300 seconds')
        manager = Sessions(json.loads(a.session_config.read_text()), a.state_dir)
        settings = dict(item.split('=', 1) for item in a.setting)
        if a.action not in ('load', 'switch') and (a.port is not None or a.ctx is not None or a.setting):
            raise ValueError('--port, --ctx and --setting apply to load/switch; configure group overrides per member')
        if a.name is not None and a.action != 'load':
            raise ValueError('--name applies only to load')
        if a.action == 'profiles':
            view = manager.config if a.verbose else {
                'profiles': [{'name': name, **{k: profile.get(k) for k in ('role', 'engine_family', 'features', 'port', 'ctx', 'memory_gib')}, 'model_id': profile.get('settings', {}).get('model_id'), 'adjustable_settings': sorted(profile.get('settings', {}))} for name, profile in manager.config['profiles'].items()],
                'groups': manager.config.get('groups', {}),
                'reserve_gib': manager.config.get('reserve_gib', 4),
            }
            print(json.dumps(view, indent=2)); return 0
        if a.action == 'status':
            if a.items:
                raise ValueError('status accepts no positional arguments')
            states = manager.status()
            owned_ports = {state['port'] for state in states if state['running_owned']}
            occupied = []
            configured_ports = {profile['port'] for profile in manager.config['profiles'].values()}
            configured_ports.update(member.get('port', manager.config['profiles'][member['profile']]['port']) for group in manager.config.get('groups', {}).values() for member in group['members'].values())
            for port in sorted(configured_ports - owned_ports):
                try:
                    port_free(port)
                except PortInUse:
                    occupied.append(port)
            view = states if a.verbose else [{k: state.get(k) for k in ('name', 'profile', 'model_id', 'group', 'role', 'pid', 'status', 'running_owned', 'port', 'ctx', 'memory_gib', 'log')} for state in states]
            try:
                memory = {'available_gib_estimate': manager.memory_probe(), 'reserve_gib': manager.config.get('reserve_gib', 4)}
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                memory = {'available_gib_estimate': None, 'probe_error': str(error)}
            print(json.dumps({'sessions': view, 'unmanaged_occupied_configured_ports': occupied, 'memory': memory}, indent=2)); return 0
        if a.action == 'load' and len(a.items) == 1:
            name = name_ok(a.name or a.items[0]); plan = manager.plan(a.items[0], a.port, a.ctx, settings)
            if a.dry_run:
                print(json.dumps(plan, indent=2)); return 0
            with manager.lock(): result = manager.load(name, plan, a.timeout)
        elif a.action == 'unload' and len(a.items) == 1:
            if a.dry_run:
                raise ValueError('unload has no dry-run; use status to inspect ownership')
            with manager.lock(): result = manager.unload(a.items[0])
        elif a.action == 'switch' and len(a.items) == 2:
            if a.dry_run:
                old = manager.read(a.items[0])
                print(json.dumps(manager.plan(a.items[1], a.port if a.port is not None else old['port'], a.ctx, settings), indent=2)); return 0
            stop_primary = a.stop_primary or (manager.plan(a.items[1], a.port, a.ctx, settings)['port']
                                               == manager.primary_port())
            with manager.lock(): result = manager.switch(a.items[0], a.items[1], port=a.port, ctx=a.ctx, settings=settings, timeout=a.timeout, stop_primary=stop_primary)
        elif a.action == 'load-group' and len(a.items) == 1:
            if a.dry_run:
                print(json.dumps(manager.group_plan(a.items[0]), indent=2)); return 0
            with manager.lock(): result = manager.load_group(a.items[0], a.timeout)
        elif a.action == 'unload-group' and len(a.items) == 1:
            if a.dry_run:
                raise ValueError('unload-group has no dry-run; use status')
            with manager.lock(): result = manager.unload_group(a.items[0])
        else:
            raise ValueError('usage: load PROFILE [--name NAME], unload NAME, switch NAME PROFILE, or status')
        print(json.dumps(result, indent=2)); return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print('error: ' + str(error), file=sys.stderr); return 1
