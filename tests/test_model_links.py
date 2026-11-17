import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class ModelLinkPreservationTests(unittest.TestCase):
    def test_other_links_and_real_files_survive_primary_linking(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            (root / 'scripts').mkdir(parents=True)
            (root / 'models').mkdir()
            script = root / 'scripts/symlink-models.sh'
            shutil.copy2(REPO / 'scripts/symlink-models.sh', script)
            store = Path(tmp) / 'store/lmstudio-community/Qwen3.8-27B-GGUF'
            store.mkdir(parents=True)
            for name in ('Qwen3.8-27B-Q8_0.gguf', 'mmproj-Qwen3.8-27B-BF16.gguf'):
                (store / name).write_bytes(b'fake weights')
            external = Path(tmp) / 'other.gguf'; external.write_bytes(b'other')
            link = root / 'models/other-family.gguf'; link.symlink_to(external)
            env = {**os.environ, 'MODELS_ROOT': str(Path(tmp) / 'store')}
            result = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(link.is_symlink())
            canonical = root / 'models/qwen38-27b.gguf'
            canonical.unlink(); canonical.write_bytes(b'valuable existing file')
            result = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(canonical.read_bytes(), b'valuable existing file')
            self.assertTrue(link.is_symlink())
