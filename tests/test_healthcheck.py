import contextlib
import importlib.util
import io
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import threading
import unittest

spec = importlib.util.spec_from_file_location("healthcheck", Path(__file__).resolve().parents[1] / "scripts/healthcheck.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class HealthcheckTests(unittest.TestCase):
    def setUp(self):
        self.posts = []
        self.listing = {"data": [{"id": "lfm3-1.7b-local"}]}
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def send_json(self, value):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(value).encode())
            def do_GET(self):
                self.send_json({"status": "ok"} if self.path == "/health" else owner.listing)
            def do_POST(self):
                owner.posts.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_json({"choices": [{"message": {"content": "Hello"}, "finish_reason": "stop"}]})
            def log_message(self, *args):
                pass
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def run_check(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            m.check(self.port, **kwargs)

    def test_actual_server_id_and_native_thinking_are_preserved(self):
        self.run_check()
        self.assertEqual(self.posts[0]["model"], "lfm3-1.7b-local")
        self.assertNotIn("chat_template_kwargs", self.posts[0])
        self.assertEqual(self.posts[0]["max_tokens"], 256)
        self.run_check(thinking="off")
        self.assertEqual(self.posts[1]["chat_template_kwargs"], {"enable_thinking": False})

    def test_ambiguous_or_wrong_server_model_refuses_inference(self):
        self.listing = {"models": [{"model": "crow-9b-local"}, {"name": "mimo-9b-local"}]}
        with self.assertRaisesRegex(ValueError, "multiple models"):
            self.run_check()
        with self.assertRaisesRegex(ValueError, "not advertised"):
            # Any alias the fake server does not advertise must be refused;
            # deliberately family-neutral (the checker serves every profile).
            self.run_check(model="some-other-profile-local")
        self.assertEqual(self.posts, [])
        self.run_check(model="crow-9b-local")
        self.assertEqual(self.posts[0]["model"], "crow-9b-local")

    def test_health_only_uses_legacy_listing_without_inference(self):
        self.listing = {"models": [{"model": "crow-9b-local"}], "data": [{"id": "crow-9b-local"}]}
        self.run_check(health_only=True)
        self.assertEqual(self.posts, [])
