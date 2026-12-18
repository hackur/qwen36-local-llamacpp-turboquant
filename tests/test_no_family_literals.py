import re
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
ALLOWLIST = REPO / "tests" / "family-literal-allowlist.txt"

# The guarded surface: everything that ships as live code or build glue. Docs,
# configs and benchmarks are deliberately outside the scan (docs carry frozen
# history and per-model guides; configs/models/*.env exist to name families).
SCANNED_DIRS = ("scripts", "proxy/src")
SCANNED_FILES = ("Makefile",)
SCANNED_TEST_GLOB = "tests/*.py"

FAMILY_PATTERN = re.compile(r"qwen3[68]|qwen3\.8")
SKIP_PARTS = {"__pycache__", ".DS_Store", "node_modules"}


def load_allowlist():
    """Parse tests/family-literal-allowlist.txt into (exact, prefix) sets."""
    exact, prefixes = set(), set()
    for raw in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        entry = line.split(None, 1)[0]
        if entry.endswith("/"):
            prefixes.add(entry)
        else:
            exact.add(entry)
    return exact, prefixes


class NoFamilyLiteralsTests(unittest.TestCase):
    """Task 11 of NORMALIZATION-TASKLIST.md: family literals cannot creep back.

    scripts/, Makefile, proxy/src and tests/ may only name a model family
    (qwen36/qwen38/qwen3.8) on lines listed in family-literal-allowlist.txt.
    Every allowlisted line must still contain a literal, so the list cannot
    silently rot as code changes shift line numbers or remove the literals.
    """

    def setUp(self):
        self.exact, self.prefixes = load_allowlist()
        self.hits = {}  # "path:line" -> matched text
        targets = [REPO / name for name in SCANNED_FILES]
        for directory in SCANNED_DIRS:
            targets.extend(p for p in (REPO / directory).rglob("*") if p.is_file())
        targets.extend(REPO.glob(SCANNED_TEST_GLOB))
        for path in targets:
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # binary or unreadable artifacts are not code
            rel = path.relative_to(REPO).as_posix()
            for lineno, line in enumerate(text.splitlines(), start=1):
                match = FAMILY_PATTERN.search(line)
                if match:
                    self.hits[f"{rel}:{lineno}"] = match.group(0)

    def test_allowlist_file_exists_and_is_parsed(self):
        self.assertTrue(ALLOWLIST.is_file(), "missing tests/family-literal-allowlist.txt")
        self.assertTrue(self.exact or self.prefixes, "allowlist parsed to nothing")

    def test_no_unapproved_family_literals(self):
        unapproved = sorted(
            key for key in self.hits
            if key not in self.exact
            and not any(key.startswith(prefix) for prefix in self.prefixes)
        )
        self.assertFalse(
            unapproved,
            "family literals outside the allowlist:\n  "
            + "\n  ".join(f"{key} ({self.hits[key]})" for key in unapproved),
        )

    def test_allowlist_has_no_stale_entries(self):
        """Every exact entry must still point at a line holding a literal."""
        stale = sorted(key for key in self.exact if key not in self.hits)
        self.assertFalse(
            stale,
            "allowlist entries no longer contain a family literal (delete them):\n  "
            + "\n  ".join(stale),
        )

    def test_proxy_src_is_fully_clean(self):
        # The proxy source tree has earned zero literals; keep it that way
        # without needing allowlist churn.
        leaked = sorted(key for key in self.hits if key.startswith("proxy/src/"))
        self.assertFalse(leaked, f"family literals returned to proxy/src: {leaked}")


if __name__ == "__main__":
    unittest.main()