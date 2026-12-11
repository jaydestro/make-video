import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.package_m365_plugin import ROOT, skill_files


class M365Plugin(unittest.TestCase):
    def test_only_version_controlled_files_are_packaged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / "SKILL.md").write_text("---\n", encoding="utf-8")
            (root / "local-notes.txt").write_text("Draft", encoding="utf-8")
            subprocess.run(["git", "add", "SKILL.md"], cwd=root, check=True)
            self.assertEqual(skill_files(root), [Path("SKILL.md")])

    def test_package_is_an_installable_app_and_personal_skill(self):
        manifest = json.loads((ROOT / "m365/manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                [sys.executable, str(ROOT / "scripts/package_m365_plugin.py"), "--out", folder],
                check=True, capture_output=True, text=True,
            )
            version = manifest["version"]
            with zipfile.ZipFile(Path(folder) / f"make-video-m365-{version}.zip") as app:
                self.assertIsNone(app.testzip())
                names = set(app.namelist())
                self.assertEqual(json.loads(app.read("manifest.json")), manifest)
                self.assertIn("color.png", names)
                self.assertIn("outline.png", names)
                self.assertIn("skills/make-video/SKILL.md", names)
                for relative in skill_files():
                    name = "LICENSE.txt" if relative == Path("LICENSE") else relative.as_posix()
                    self.assertIn(f"skills/make-video/{name}", names)
                self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in names))
            with zipfile.ZipFile(Path(folder) / f"make-video-skill-{version}.zip") as skill:
                self.assertIsNone(skill.testzip())
                self.assertIn("SKILL.md", skill.namelist())
                self.assertNotIn("skills/make-video/SKILL.md", skill.namelist())
                with skill.open("SKILL.md") as document:
                    self.assertIn(document.readline(), (b"---\n", b"---\r\n"))
                self.assertEqual(skill.read("LICENSE.txt"), (ROOT / ".github/skills/make-video/LICENSE").read_bytes())
