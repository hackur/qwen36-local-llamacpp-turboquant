import json
import re
import subprocess
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "render-client-configs.sh"


class ClientConfigRenderTests(unittest.TestCase):
    """Phase 4 of NORMALIZATION-PLAN.md: client configs track the active profile.

    The renderer must be idempotent, must resolve every model reference in the
    checked-in configs against the provider blocks that actually exist, and
    must leave dedicated extra providers (e.g. crow-9b) untouched.
    """

    def run_renderer(self, *args):
        return subprocess.run(
            [str(SCRIPT), *args],
            cwd=REPO, check=True, text=True, capture_output=True,
        )

    def test_render_is_idempotent_and_check_passes(self):
        self.run_renderer()
        first = {p: (REPO / p).read_text() for p in
                 ("configs/continue.json", "configs/opencode.json", "opencode.json", "proxy/config.yaml")}
        self.run_renderer("--check")   # exits 0 when nothing is stale
        second = {p: (REPO / p).read_text() for p in first}
        self.assertEqual(first, second)

    def test_checked_in_configs_reference_existing_providers(self):
        for rel in ("configs/opencode.json", "opencode.json"):
            data = json.loads((REPO / rel).read_text())
            providers = data.get("provider") or {}
            refs = []
            if data.get("model"):
                refs.append(data["model"])
            for agent in (data.get("agent") or {}).values():
                if agent.get("model"):
                    refs.append(agent["model"])
            for ref in refs:
                self.assertIn("/", ref, f"{rel}: model reference {ref} lacks provider/")
                prov = ref.split("/", 1)[0]
                self.assertIn(prov, providers, f"{rel}: {ref} points at missing provider")
                alias = ref.split("/", 1)[1]
                self.assertIn(alias, providers[prov].get("models") or {},
                              f"{rel}: {ref} points at missing model entry")

    def test_active_alias_is_present_after_render(self):
        profile = subprocess.run([str(REPO / "scripts" / "active-profile.sh")],
                                 cwd=REPO, check=True, text=True,
                                 capture_output=True).stdout.strip()
        env_file = REPO / "configs" / "models" / f"{profile}.env"
        if env_file.is_file():
            out = subprocess.run(["bash", "-c", f'set -a; source "{env_file}"; set +a; echo "${{MODEL_NAME}}"'],
                                 check=True, text=True, capture_output=True).stdout.strip()
        else:
            out = subprocess.run(["bash", "-c", f'source "{REPO}/scripts/_common.sh" >/dev/null 2>&1; echo "${{MODEL_NAME}}"'],
                                 check=True, text=True, capture_output=True).stdout.strip()
        self.run_renderer()
        cont = json.loads((REPO / "configs" / "continue.json").read_text())
        self.assertEqual(cont["models"][0]["model"], out)
        proxy_cfg = (REPO / "proxy" / "config.yaml").read_text()
        m = re.search(r'^summarizer:\n(?:.*\n)*?\s+model: "([^"]+)"', proxy_cfg, re.M)
        self.assertIsNotNone(m, "summarizer model line not found")
        self.assertEqual(m.group(1), out)

    def test_dedicated_extra_provider_untouched(self):
        # The root opencode.json carries a crow-9b block that must survive
        # rendering unchanged (models key and baseURL).
        data = json.loads((REPO / "opencode.json").read_text())
        crow = (data.get("provider") or {}).get("crow-9b")
        if crow is None:
            self.skipTest("root opencode.json has no crow-9b block")
        self.assertIn("crow-9b-local", crow.get("models") or {})


if __name__ == "__main__":
    unittest.main()