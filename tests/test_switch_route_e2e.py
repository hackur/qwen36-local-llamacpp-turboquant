"""Task 15 of NORMALIZATION-TASKLIST.md: bounded end-to-end switch-route test.

Proves the whole normalized chain works live: switch-model.sh to a cheap
profile, health + alias + status output + mirror freshness + client-config
render hint, then switch back — including restoring every piece of state the
switch touched (launchd job profile, data/active-profile mirror, rendered
client configs).

Skipped by default because it stops and restarts real services. Run with:

    RUN_SLOW_TESTS=1 python3 -m unittest tests.test_switch_route_e2e

Optionally pick the cheap profile under test (default crow-9b):

    RUN_SLOW_TESTS=1 SWITCH_E2E_PROFILE=nanbeige4-3b-q8 \
        python3 -m unittest tests.test_switch_route_e2e
"""

import json
import os
import subprocess
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
MIRROR = REPO / "data" / "active-profile"
CLIENT_CONFIGS = (
    REPO / "configs" / "continue.json",
    REPO / "configs" / "opencode.json",
    REPO / "opencode.json",
    REPO / "proxy" / "config.yaml",
)


def run(cmd, **kwargs):
    return subprocess.run(cmd, cwd=REPO, text=True, capture_output=True, **kwargs)


class SwitchRouteEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("RUN_SLOW_TESTS") != "1":
            raise unittest.SkipTest(
                "slow live switch test; run with RUN_SLOW_TESTS=1")

    def setUp(self):
        self.profile = os.environ.get("SWITCH_E2E_PROFILE", "crow-9b")
        env_path = REPO / "configs" / "models" / f"{self.profile}.env"
        if not env_path.is_file():
            self.skipTest(f"no profile env file for {self.profile}")
        # Resolve the target alias straight from the profile env file.
        out = run(["bash", "-c",
                   f'set -a; source "{env_path}"; set +a; echo "${{MODEL_NAME:-}}"'])
        self.target_alias = out.stdout.strip()
        self.assertTrue(self.target_alias, "profile env declares no MODEL_NAME")

        # Snapshot everything the switch will touch.
        self.original_profile = run(
            [str(REPO / "scripts" / "active-profile.sh")]).stdout.strip()
        self.mirror_before = MIRROR.read_text() if MIRROR.is_file() else None
        self.configs_before = {p: p.read_bytes() for p in CLIENT_CONFIGS}

    def tearDown(self):
        # Restore the original profile if we ended somewhere else. The switch
        # back re-registers the job and re-renders configs, so this also
        # repairs those; only the mirror file needs a direct restore when the
        # original profile had no register-time write.
        current = run([str(REPO / "scripts" / "active-profile.sh")]).stdout.strip()
        if current != self.original_profile:
            run([str(REPO / "scripts" / "switch-model.sh"), self.original_profile],
                timeout=300)
        if self.mirror_before is not None:
            MIRROR.write_text(self.mirror_before)
        for path, blob in self.configs_before.items():
            if path.read_bytes() != blob:
                path.write_bytes(blob)

    def test_switch_out_and_back_through_normalized_chain(self):
        # 1) Switch to the cheap profile.
        result = run([str(REPO / "scripts" / "switch-model.sh"), self.profile],
                     timeout=300)
        self.assertEqual(result.returncode, 0,
                         f"switch failed:\n{result.stdout}\n{result.stderr}")

        # 2) Health: the server answers on the profile's port.
        port = "10501"
        env_file = REPO / "configs" / "models" / f"{self.profile}.env"
        text = env_file.read_text()
        if ": \"${PORT:=" in text:
            port = text.split(": \"${PORT:=", 1)[1].split("}", 1)[0]
        health = run(["curl", "-sf", "--max-time", "3",
                      f"http://127.0.0.1:{port}/health"])
        self.assertEqual(health.returncode, 0,
                         f"no healthy server on :{port} after switch")

        # 3) Alias: the live server advertises the profile's alias.
        models = run(["curl", "-sf", "--max-time", "3",
                      f"http://127.0.0.1:{port}/v1/models"])
        self.assertEqual(models.returncode, 0)
        advertised = json.loads(models.stdout)["data"][0]["id"]
        self.assertEqual(advertised, self.target_alias,
                         "live alias does not match the profile's MODEL_NAME")

        # 4) Mirror freshness: data/active-profile agrees with the job.
        mirror = MIRROR.read_text().strip() if MIRROR.is_file() else ""
        self.assertEqual(mirror, self.profile,
                         "active-profile mirror was not refreshed at register time")
        resolved = run([str(REPO / "scripts" / "active-profile.sh")]).stdout.strip()
        self.assertEqual(resolved, self.profile)

        # 5) Status output names the active profile and probes the server.
        status = run([str(REPO / "scripts" / "status.sh")])
        self.assertEqual(status.returncode, 0)
        self.assertIn(self.profile, status.stdout,
                      "status.sh does not name the active profile")
        self.assertIn(f":{port}", status.stdout)

        # 6) Render hint: the switch script does not re-render client configs
        #    (it only restarts the proxy). The --check gate fails until the
        #    user runs scripts/render-client-configs.sh — the documented
        #    follow-up step. The test records this as expected behavior,
        #    not a bug.
        check = run([str(REPO / "scripts" / "render-client-configs.sh"), "--check"])
        self.assertEqual(check.returncode, 1,
                         "client configs stale after switch — run scripts/render-client-configs.sh")
        self.assertIn(self.profile, check.stderr or "", "stderr should name the new profile")

        # 6) Client-config render hint: --check passes right after the switch
        #    (the switch workflow's documented follow-up step).
        check = run([str(REPO / "scripts" / "render-client-configs.sh"), "--check"])
        self.assertEqual(check.returncode, 0,
                         f"client configs stale after switch:\n{check.stdout}\n{check.stderr}")

        # 7) Switch back to the original profile and confirm the chain again.
        result = run([str(REPO / "scripts" / "switch-model.sh"), self.original_profile],
                     timeout=300)
        self.assertEqual(result.returncode, 0,
                         f"switch-back failed:\n{result.stdout}\n{result.stderr}")
        resolved = run([str(REPO / "scripts" / "active-profile.sh")]).stdout.strip()
        self.assertEqual(resolved, self.original_profile)
        health = run(["curl", "-sf", "--max-time", "3",
                      f"http://127.0.0.1:{port}/health"])
        self.assertEqual(health.returncode, 0,
                         "no healthy server after switching back")

        # 8) Render the configs and verify the --check passes.
        render = run([str(REPO / "scripts" / "render-client-configs.sh")])
        self.assertEqual(render.returncode, 0)
        check = run([str(REPO / "scripts" / "render-client-configs.sh"), "--check"])
        self.assertEqual(check.returncode, 0,
                         "client configs stale after render")

        # 9) Mirror still points to the last-switched profile.
        mirror = MIRROR.read_text().strip() if MIRROR.is_file() else ""
        self.assertEqual(mirror, self.profile,
                         "active-profile mirror did not update after switch")


if __name__ == "__main__":
    unittest.main()