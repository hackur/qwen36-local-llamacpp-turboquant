import os
import re
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]

# Runtime knobs the launchers read from the environment. A developer shell (or
# a sourced profile env) may export any of these; they must not leak into
# dry-run assertions. Mirrors tests/test_launchers.py RUNTIME_KEYS plus the
# rope/yarn and sampling extras append_runtime_features can emit.
RUNTIME_KEYS = (
    "MODEL_PROFILE", "SERVER_BIN", "MODEL_FILE", "MMPROJ_FILE",
    "TURBOQUANT_BIN", "MAINLINE_BIN", "MODEL_NAME", "PORT", "CTX",
    "KV_K", "KV_V", "MTP", "MTP_TYPE", "MTP_MIN", "MTP_MAX", "MTP_CHAIN",
    "MTP_P_MIN", "AGENT", "METRICS", "REASONING_PRESERVE", "MCP_CONFIG",
    "IMAGE_MIN_TOKENS", "TEMP", "TOP_P", "TOP_K", "MIN_P",
    "PRESENCE_PENALTY", "REPEAT_PENALTY", "GPU_LAYERS", "FLASH_ATTN",
    "PARALLEL", "CORS_ORIGINS", "ROPE_SCALING", "ROPE_SCALE", "YARN_ORIG_CTX",
)

# The fake server's --help must advertise every flag the launchers gate on.
FAKE_SERVER_HELP = (
    "turbo3 draft-mtp-adaptive --spec-chain --mmproj --image-min-tokens "
    "--reasoning-preserve --metrics --agent --mcp-servers-config"
)

ASSIGN_RE = re.compile(r'^\s*:\s*"\$\{([A-Z_]+):=(.*)\}"\s*$')
# Plain assignments (e.g. nanbeige's MMPROJ_FILE="" text-only clearance, or
# the REPO plumbing line). Captured so the test sees overrides too; REPO is
# filtered out by callers where it would matter.
PLAIN_ASSIGN_RE = re.compile(r'^([A-Z_]+)=(.*)$')

def parse_env_file(path):
    """Parse a profile env file's := defaults into {name: value}.

    Only the simple `: "${NAME:=value}"` form is interpreted (every knob the
    launchers read uses it). Plain assignments like REPO=... are ignored —
    they are shell plumbing, not runtime knobs.
    """
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ASSIGN_RE.match(line)
        if match:
            values[match.group(1)] = match.group(2)
            continue
        plain = PLAIN_ASSIGN_RE.match(line)
        if plain and plain.group(1) != "REPO":
            values[plain.group(1)] = plain.group(2).strip('"').strip("'")
    return values


# The neutral + qwen38 layers every profile inherits unset knobs from; loaded
# at module import so resolve_knob can consult them.
NEUTRAL_DEFAULTS = parse_env_file(REPO / "configs" / "defaults.env")
RUNTIME_DEFAULTS = parse_env_file(REPO / "configs" / "runtime.env")


def expand(value):
    """Expand the $REPO / $HOME references profile env files use."""
    return value.replace("$REPO", str(REPO)).replace("$HOME", os.path.expanduser("~"))


# _common.sh's final fallbacks for knobs no env layer declares: the built-in
# weight/projector paths (MMPROJ_FILE resolves empty only when a profile sets
# it explicitly, e.g. nanbeige's text-only clearance).
COMMON_FALLBACKS = {
    "MODEL_FILE": "$REPO/models/qwen38-27b.gguf",
    "MMPROJ_FILE": "$REPO/models/qwen38-27b.mmproj.gguf",
}


def resolve_knob(profile_values, name, default=""):
    """Resolve one knob through the launcher's layering order.

    start-turboquant.sh sources the profile env first (with set -a), then
    _common.sh fills whatever is unset from defaults.env and runtime.env with
    := semantics, then applies its own ${VAR:-fallback} for the built-in
    artifact paths. So: profile file wins, then runtime.env, then defaults.env,
    then _common.sh fallbacks, then `default`. Knobs no layer declares fall
    back to `default` — mirroring the launcher's plain ${VAR:-} behavior.
    """
    for source in (profile_values, RUNTIME_DEFAULTS, NEUTRAL_DEFAULTS):
        if name in source:
            return source[name]
    if name in COMMON_FALLBACKS:
        return expand(COMMON_FALLBACKS[name])
    return default


def flag_value(tokens, flag):
    """Return the argument following `flag` in a token list, or None."""
    for i, tok in enumerate(tokens):
        if tok == flag and i + 1 < len(tokens):
            return tokens[i + 1]
    return None


class ProfileDryRunTests(unittest.TestCase):
    """Task 14 of NORMALIZATION-TASKLIST.md: lock the phase-3 acceptance.

    Every profile (the built-in qwen38 layer plus each configs/models/*.env)
    must produce a dry-run command line whose alias, context, KV pair and MTP
    flags match what its env file declares — with a clean environment, fake
    server binaries, and no tmpdir noise in the output. This is the automated
    form of the manual "all profiles bit-identical" verification.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        # One fake weight/projector pair per profile keeps ensure_artifacts
        # happy without touching the real models/ tree.
        self.model = root / "fake.gguf"
        self.mmproj = root / "fake.mmproj.gguf"
        self.model.touch()
        self.mmproj.touch()
        self.server = root / "llama-server"
        self.server.write_text(
            "#!/usr/bin/env bash\n"
            f'if [[ "${{1:-}}" == --help ]]; then echo \'{FAKE_SERVER_HELP}\'; exit 0; fi\n'
            "echo 'fake server must never launch during a dry-run' >&2\n"
            "exit 97\n",
            encoding="utf-8",
        )
        self.server.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def clean_env(self, **overrides):
        env = {k: v for k, v in os.environ.items() if k not in RUNTIME_KEYS}
        # Engine binaries always point at the fake server; artifact paths are
        # injected by dry_run() only where the profile leaves them unset.
        env.update(
            {
                "TURBOQUANT_BIN": str(self.server),
                "MAINLINE_BIN": str(self.server),
            }
        )
        env.update({k: str(v) for k, v in overrides.items()})
        return env

    def dry_run(self, profile=None, **extra_env):
        """Run start-turboquant.sh --dry-run and return its token list."""
        overrides = self.clean_env(**extra_env)
        # The fake artifacts stand in for whatever the profile declares;
        # injecting them unconditionally would clobber a profile's own :=
        # defaults (e.g. nanbeige's text-only MMPROJ_FILE=""). Only fill what
        # the profile env file leaves unset; the built-in profile has no env
        # file, so it always gets both fakes.
        overrides["MODEL_PROFILE"] = profile if profile is not None else "qwen38"
        env_path = REPO / "configs" / "models" / f"{profile}.env" if profile else None
        declared = parse_env_file(env_path) if env_path and env_path.is_file() else {}
        self.substituted = {}  # knob -> fake path used because the real one is absent
        for key, fake in (("MODEL_FILE", self.model), ("MMPROJ_FILE", self.mmproj)):
            value = declared.get(key)
            if value is None or not Path(expand(value)).exists():
                overrides[key] = str(fake)
                if value is not None:
                    self.substituted[key] = str(fake)
        result = subprocess.run(
            [str(REPO / "scripts" / "start-turboquant.sh"), "--dry-run"],
            cwd=REPO,
            env=overrides,
            check=True,
            text=True,
            capture_output=True,
        )
        stdout = result.stdout
        # No tmpdir noise beyond the declared fake artifacts: every tmp path
        # in the command line must be one of the three fakes we injected.
        allowed = {str(self.model), str(self.mmproj), str(self.server)}
        for token in shlex.split(stdout):
            if self.tmp.name in token:
                self.assertIn(token, allowed,
                              f"unexpected tmpdir leak in dry-run output: {token}")
        self.assertTrue(stdout.startswith("dry-run:"), f"unexpected output: {stdout!r}")
        return shlex.split(stdout)[1:]

    def assert_flags(self, tokens, profile_values, profile_label):
        """Assert the dry-run command matches the resolved knob values."""
        substituted = getattr(self, "substituted", {})
        knob = lambda name: resolve_knob(profile_values, name)  # noqa: E731
        resolved_mmproj = (substituted["MMPROJ_FILE"]
                           if "MMPROJ_FILE" in substituted
                           else resolve_knob(profile_values, "MMPROJ_FILE"))
        # Alias always follows the resolved MODEL_NAME.
        self.assertEqual(
            flag_value(tokens, "--alias"), knob("MODEL_NAME"),
            f"{profile_label}: alias mismatch",
        )
        self.assertEqual(flag_value(tokens, "--ctx-size"), knob("CTX"),
                         f"{profile_label}: ctx mismatch")
        self.assertEqual(flag_value(tokens, "--cache-type-k"), knob("KV_K"),
                         f"{profile_label}: KV_K mismatch")
        self.assertEqual(flag_value(tokens, "--cache-type-v"), knob("KV_V"),
                         f"{profile_label}: KV_V mismatch")
        # MTP block presence and shape follow the resolved MTP.
        mtp_on = knob("MTP") == "1"
        has_spec = "--spec-type" in tokens
        self.assertEqual(has_spec, mtp_on,
                         f"{profile_label}: spec flags vs MTP={knob('MTP')}")
        if mtp_on:
            self.assertEqual(flag_value(tokens, "--spec-type"), knob("MTP_TYPE"),
                             f"{profile_label}: spec type mismatch")
            self.assertEqual(flag_value(tokens, "--spec-draft-n-min-adaptive"),
                             knob("MTP_MIN"), f"{profile_label}: MTP_MIN mismatch")
            self.assertEqual(flag_value(tokens, "--spec-draft-n-max"),
                             knob("MTP_MAX"), f"{profile_label}: MTP_MAX mismatch")
            self.assertEqual(flag_value(tokens, "--spec-chain"),
                             knob("MTP_CHAIN"), f"{profile_label}: spec chain mismatch")
        # Vision block follows the resolved MMPROJ_FILE presence (layers: the
        # profile may clear it with := "", or inherit a path from runtime.env).
        mmproj = resolved_mmproj
        has_mmproj = "--mmproj" in tokens
        self.assertEqual(has_mmproj, bool(mmproj),
                         f"{profile_label}: --mmproj vs declared projector")
        if mmproj:
            self.assertEqual(flag_value(tokens, "--image-min-tokens"),
                             knob("IMAGE_MIN_TOKENS"),
                             f"{profile_label}: image-min-tokens mismatch")

    def test_builtin_qwen38_profile_dryrun(self):
        # The built-in profile sources no env file; its contract is the
        # defaults.env + runtime.env layer.
        tokens = self.dry_run(profile="qwen38")
        self.assert_flags(tokens, {}, "qwen38 (built-in)")
        # Built-in runs the TurboQuant fork: wrapped in `env TURBO_LAYER_ADAPTIVE=1`.
        self.assertIn("TURBO_LAYER_ADAPTIVE=1", tokens)

    def test_every_profile_env_dryrun_matches_its_file(self):
        env_files = sorted((REPO / "configs" / "models").glob("*.env"))
        self.assertTrue(env_files, "no profile env files found")
        for path in env_files:
            profile = path.stem
            with self.subTest(profile=profile):
                env_values = parse_env_file(path)
                # MODEL_NAME is the profile's identity: every env file declares it.
                self.assertIn("MODEL_NAME", env_values,
                              f"{profile}: env file lacks MODEL_NAME")
                extra = {}
                if resolve_knob(env_values, "MTP") == "1":
                    for mtp_key in ("MTP_TYPE", "MTP_MIN", "MTP_MAX", "MTP_CHAIN"):
                        self.assertIn(mtp_key, env_values, f"{profile}: MTP=1 without {mtp_key}")
                if env_values.get("MMPROJ_FILE"):
                    # Resolvable through the layering (profile, runtime.env or
                    # defaults.env) — append_runtime_features always reads it.
                    resolve_knob(env_values, "IMAGE_MIN_TOKENS")
                # Profiles pointing at a dedicated engine build exercise the
                # SERVER_BIN path; point it at the fake server too.
                if env_values.get("SERVER_BIN"):
                    extra["SERVER_BIN"] = str(self.server)
                tokens = self.dry_run(profile=profile, **extra)
                self.assert_flags(tokens, env_values, profile)

    def test_dryruns_are_stable_across_repeats(self):
        # The phase-3 acceptance was "bit-identical dry-runs": two runs of the
        # same profile must produce identical command lines.
        first = self.dry_run(profile="nanbeige4-3b-q8", SERVER_BIN=str(self.server))
        second = self.dry_run(profile="nanbeige4-3b-q8", SERVER_BIN=str(self.server))
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()