import importlib.util
import errno
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('model_sessions', Path(__file__).resolve().parents[1] / 'scripts/model_sessions.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class SessionLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='model sessions ')
        self.root = Path(self.tmp.name)
        server = self.root / 'fake server.py'
        server.write_text('''from http.server import BaseHTTPRequestHandler, HTTPServer
import sys
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.end_headers();self.wfile.write(b'ok')
 def log_message(self,*args):pass
HTTPServer(('127.0.0.1',int(sys.argv[1])),Handler).serve_forever()
''')
        self.port = free_port()
        profile = {'argv': [sys.executable, str(server), '{port}'], 'port': self.port, 'ctx': 4096, 'memory_gib': 1, 'role': 'collector', 'settings': {'temp': '0.1'}}
        self.config = {'reserve_gib': 1, 'profiles': {'small': profile, 'other': {**profile, 'role': 'reviewer'}, 'broken': {**profile, 'argv': [sys.executable, '-c', 'raise SystemExit(2)']}}, 'groups': {'pair': {'members': {'collector': {'profile': 'small', 'port': self.port}, 'reviewer': {'profile': 'other', 'port': free_port()}}}}}
        self.manager = m.Sessions(self.config, self.root / 'state', memory_probe=lambda: 100)

    def tearDown(self):
        for state in self.manager.status():
            if state['running_owned']:
                self.manager.unload(state['name'])
        self.tmp.cleanup()

    def test_real_load_switch_unload_and_failed_switch_rollback(self):
        a = self.manager.load('work', self.manager.plan('small'), timeout=4)
        self.assertTrue(m.owned(a))
        b = self.manager.switch('work', 'other', ctx=8192, timeout=4)
        self.assertNotEqual(a['pid'], b['pid'])
        self.assertFalse(m.owned(a))
        self.assertEqual(b['ctx'], 8192)
        with self.assertRaisesRegex(ValueError, 'previous session restored'):
            self.manager.switch('work', 'broken', timeout=4)
        self.assertEqual(self.manager.read('work')['profile'], 'other')
        self.assertTrue(m.owned(self.manager.read('work')))
        stopped = self.manager.unload('work')
        self.assertEqual(stopped['status'], 'stopped')
        self.assertFalse(m.owned(stopped))

    def test_groups_are_explicit_concurrent_sessions_with_distinct_roles(self):
        loaded = self.manager.load_group('pair', timeout=4)
        self.assertEqual({s['role'] for s in loaded}, {'collector', 'reviewer'})
        self.assertTrue(all(m.owned(s) for s in loaded))
        self.assertEqual(len({s['port'] for s in loaded}), 2)
        switched = self.manager.switch('pair-collector', 'other', timeout=4)
        self.assertEqual(switched['group'], 'pair')
        self.assertEqual(switched['role'], 'collector')
        self.manager.unload_group('pair')
        self.assertTrue(all(not s['running_owned'] for s in self.manager.status()))

    def test_port_and_memory_failures_do_not_touch_an_unmanaged_listener(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', self.port)); listener.listen()
            with self.assertRaisesRegex(ValueError, 'port'):
                self.manager.load('blocked', self.manager.plan('small'), timeout=1)
            self.assertEqual(listener.getsockname()[1], self.port)
        with patch.object(m.socket, 'socket') as mocked_socket:
            mocked_socket.return_value.__enter__.return_value.bind.side_effect = PermissionError(errno.EPERM, 'denied')
            with self.assertRaisesRegex(ValueError, 'cannot probe') as raised:
                m.port_free(self.port)
            self.assertNotIsInstance(raised.exception, m.PortInUse)
        self.manager.memory_probe = lambda: 0
        with self.assertRaisesRegex(ValueError, 'headroom'):
            self.manager.load('blocked', self.manager.plan('small'), timeout=1)
        self.assertFalse(self.manager.path('blocked').exists())

    def test_stale_identity_is_never_signalled_and_settings_are_profile_scoped(self):
        plan = self.manager.plan('small', ctx=8192, settings={'temp': '0.2'})
        self.assertEqual(plan['settings']['temp'], '0.2')
        with self.assertRaisesRegex(ValueError, 'unknown profile settings'):
            self.manager.plan('small', settings={'unsupported': '1'})
        state = self.manager.load('work', plan, timeout=4)
        altered = {**state, 'identity': {**state['identity'], 'started': 'different birth'}}
        self.manager.save('stale', altered)
        with self.assertRaisesRegex(ValueError, 'refusing'):
            self.manager.unload('stale')
        self.assertTrue(m.owned(state))

    def test_failed_identity_registration_cleans_up_its_direct_child(self):
        with patch.object(m, 'identity', return_value=None):
            with self.assertRaisesRegex(ValueError, 'before session registration'):
                self.manager.load('not-registered', self.manager.plan('small'), timeout=4)
        with patch.object(m, 'identity', side_effect=PermissionError('denied')):
            with self.assertRaises(PermissionError):
                self.manager.load('not-registered', self.manager.plan('small'), timeout=4)
        m.port_free(self.port)
        self.assertFalse(self.manager.children)
        self.assertFalse(self.manager.path('not-registered').exists())

    def test_group_partial_failure_rolls_back_only_new_members(self):
        self.config['groups']['pair']['members']['reviewer']['profile'] = 'broken'
        with self.assertRaises(ValueError):
            self.manager.load_group('pair', timeout=4)
        self.assertTrue(all(not s['running_owned'] for s in self.manager.status()))
        self.config['groups']['pair']['members']['reviewer']['port'] = self.port
        with self.assertRaisesRegex(ValueError, 'distinct ports'):
            self.manager.group_plan('pair')

    def test_model_identity_is_explicit_and_overridable_in_plan(self):
        profile = self.config['profiles']['small']
        profile['settings']['model_id'] = 'small-default'
        profile['argv'].extend(['--alias', '{model_id}'])
        profile['env'] = {'MODEL_NAME': '{model_id}'}
        initial = self.manager.plan('small')
        changed = self.manager.plan('small', settings={'model_id': 'research-collector'})
        self.assertEqual(initial['model_id'], 'small-default')
        self.assertEqual(changed['model_id'], 'research-collector')
        self.assertEqual(changed['argv'][-1], 'research-collector')
        self.assertEqual(changed['env']['MODEL_NAME'], 'research-collector')
