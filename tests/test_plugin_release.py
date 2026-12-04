import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.package_plugin import MANIFEST, ROOT, check_increment


class PluginRelease(unittest.TestCase):
    def test_only_single_semantic_increments(self):
        check_increment(None, "1.0.0")
        for value in ("1.2.4", "1.3.0", "2.0.0"):
            check_increment("1.2.3", value)
        for value in ("1.2.3", "1.2.2", "1.2.5", "1.3.1", "2.1.0", "01.2.4"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check_increment("1.2.3", value)

    def test_zip_contains_the_skill_and_its_references(self):
        manifest = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, str(ROOT / "scripts/package_plugin.py"),
                            "--out", folder], check=True, capture_output=True)
            with zipfile.ZipFile(Path(folder) / f"video-{manifest['version']}.zip") as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(json.loads(archive.read(".claude-plugin/plugin.json")), manifest)
                self.assertIn("LICENSE", archive.namelist())
                skill = Path(manifest["skills"][0])
                for path in [skill / "SKILL.md", *(
                        skill / "references" / p.name for p in
                        (ROOT / ".github/skills" / skill / "references").glob("*.md"))]:
                    self.assertEqual(archive.read(path.as_posix()), (ROOT / ".github/skills" / path).read_bytes())
