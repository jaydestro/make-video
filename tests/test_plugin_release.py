import json
import shutil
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

    def test_packaging_against_base_requires_a_bump_only_for_shipped_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "scripts/package_plugin.py"
            script.parent.mkdir()
            shutil.copyfile(ROOT / "scripts/package_plugin.py", script)
            manifest = root / MANIFEST
            manifest.parent.mkdir(parents=True)
            manifest.write_text('{"version": "1.3.0"}', encoding="utf-8")
            skill = root / ".github/skills/make-video/SKILL.md"
            skill.parent.mkdir()
            skill.write_text("Original skill\n", encoding="utf-8")

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True)

            git("init", "--template=", "-q")
            git("add", "--", MANIFEST, str(skill.relative_to(root)))
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "Release 1.3.0", "--no-gpg-sign")
            base = git("rev-parse", "HEAD").strip()

            def package(output, **kwargs):
                return subprocess.run(
                    [sys.executable, str(script), "--base", base, "--out", str(root / output)],
                    capture_output=True, text=True, **kwargs,
                )

            (root / "README.md").write_text("Project documentation\n", encoding="utf-8")
            git("add", "README.md")
            package("docs", check=True)
            self.assertTrue((root / "docs/video-1.3.0.zip").is_file())

            skill.write_text("Updated skill\n", encoding="utf-8")
            rejected = package("rejected")
            self.assertEqual(rejected.returncode, 1)
            self.assertIn(MANIFEST, rejected.stderr)
            self.assertIn("1.3.1 (patch)", rejected.stderr)
            self.assertFalse((root / "rejected").exists())

            manifest.write_text('{"version": "1.3.1"}', encoding="utf-8")
            package("release", check=True)
            with zipfile.ZipFile(root / "release/video-1.3.1.zip") as archive:
                self.assertEqual(archive.read("make-video/SKILL.md"), b"Updated skill\n")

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
