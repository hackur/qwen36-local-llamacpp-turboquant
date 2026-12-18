import re
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]


def env_assignments(text):
    """Variable names assigned with := defaults in a shell env file."""
    return set(re.findall(r'^: "\$\{([A-Z_]+):=', text, re.M))


class DefaultsSplitTests(unittest.TestCase):
    """Phase 3 of NORMALIZATION-PLAN.md: the defaults layer is family-neutral.

    configs/defaults.env holds everything any profile may rely on;
    configs/runtime.env keeps only the qwen38 profile layer. These guards stop
    family-specific values from creeping back into the neutral file.
    """

    def setUp(self):
        self.defaults = (REPO / "configs" / "defaults.env").read_text(encoding="utf-8")
        self.runtime = (REPO / "configs" / "runtime.env").read_text(encoding="utf-8")
        self.common = (REPO / "scripts" / "_common.sh").read_text(encoding="utf-8")

    def test_defaults_env_exists_and_is_sourced_first(self):
        self.assertIn('source "$REPO/configs/defaults.env"', self.common)
        # runtime.env must be sourced after defaults so its := values only fill
        # what the neutral layer (or the environment) left unset.
        self.assertLess(
            self.common.index('source "$REPO/configs/defaults.env"'),
            self.common.index('source "$REPO/configs/runtime.env"'),
        )

    def test_defaults_env_holds_no_family_values(self):
        names = env_assignments(self.defaults)
        # Family-specific knobs must not appear in the neutral layer at all.
        family_only = {
            "MODEL_NAME", "CTX", "KV_K", "KV_V", "MTP", "MTP_TYPE", "MTP_MIN",
            "MTP_MAX", "MTP_CHAIN", "MTP_P_MIN", "IMAGE_MIN_TOKENS",
            "ROPE_SCALING", "ROPE_SCALE", "YARN_ORIG_CTX",
        }
        self.assertFalse(names & family_only, f"family vars leaked into defaults.env: {sorted(names & family_only)}")
        # The neutral layer must still provide the stack-wide essentials.
        for required in {"PORT", "PORT_BASELINE", "PORT_PROXY", "PORT_LAYA",
                         "METRICS", "AGENT", "REASONING_PRESERVE", "MCP_CONFIG"}:
            self.assertIn(required, names)

    def test_runtime_env_keeps_qwen38_layer(self):
        names = env_assignments(self.runtime)
        for required in {"MODEL_NAME", "CTX", "KV_K", "KV_V", "MTP", "MTP_TYPE",
                         "IMAGE_MIN_TOKENS"}:
            self.assertIn(required, names)

    def test_every_profile_env_overrides_what_it_cares_about(self):
        # Sanity guard for the split contract: profile files only use := defaults
        # (environment wins), never plain assignments that would clobber them.
        for path in sorted((REPO / "configs" / "models").glob("*.env")):
            text = path.read_text(encoding="utf-8")
            bad = re.findall(r'^([A-Z_]+)=(?!.*\$\{)', text, re.M)
            self.assertFalse(bad, f"{path.name}: plain assignments found (should be := defaults): {bad}")


if __name__ == "__main__":
    unittest.main()