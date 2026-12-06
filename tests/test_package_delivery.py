import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/skills/make-video/scripts"))

import package_delivery


class PackageDelivery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.completed = self.root / "completed/v1"
        self.variant = self.completed / "portrait/burned"
        self.variant.mkdir(parents=True)
        for name in package_delivery.SHARED_FILES:
            (self.completed / name).write_text(f"{name}\n", encoding="utf-8")
        for name in package_delivery.VARIANT_FILES:
            (self.variant / name).write_bytes(f"{name}\n".encode())
        self.qa = self.root / "work/v1/qa-report.json"
        self.qa.parent.mkdir(parents=True)
        self.qa.write_text('{"status":"Needs review"}\n', encoding="utf-8")
        self.verification = self.root / "work/v1/verification.json"
        self.verification.write_text('{"checks":[]}\n', encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_builds_verified_viewer_bundle_and_checksum_manifest(self):
        (self.completed / "as-delivered").mkdir()
        (self.completed / "as-delivered/HANDOFF.md").write_text("baseline\n")
        (self.completed / "unlisted-private-input.txt").write_text("excluded\n")

        target = package_delivery.build_bundle(
            self.completed, self.qa, verification_report=self.verification
        )
        self.assertEqual(target, self.completed / "download-bundle.zip")
        with zipfile.ZipFile(target) as archive:
            self.assertIsNone(archive.testzip())
            names = set(archive.namelist())
            self.assertIn("portrait/burned/video.mp4", names)
            self.assertIn("portrait/burned/captions.srt", names)
            self.assertIn("portrait/burned/captions.vtt", names)
            self.assertIn("portrait/burned/thumbnail.jpg", names)
            self.assertIn("QA/qa-report.json", names)
            self.assertIn("QA/verification.json", names)
            self.assertNotIn("as-delivered/HANDOFF.md", names)
            self.assertNotIn("unlisted-private-input.txt", names)
            manifest = archive.read("SHA256SUMS.txt").decode()
            digest = hashlib.sha256(archive.read("portrait/burned/video.mp4")).hexdigest()
            self.assertIn(f"{digest}  portrait/burned/video.mp4\n", manifest)

    def test_refuses_missing_variant_sidecar(self):
        (self.variant / "captions.vtt").unlink()
        with self.assertRaisesRegex(ValueError, "captions.vtt"):
            package_delivery.build_bundle(self.completed, self.qa)

    def test_refuses_symlink_inputs(self):
        (self.variant / "thumbnail.jpg").unlink()
        (self.variant / "thumbnail.jpg").symlink_to(self.variant / "video.mp4")
        with self.assertRaisesRegex(ValueError, "regular files"):
            package_delivery.build_bundle(self.completed, self.qa)

    def test_refuses_to_overwrite_an_existing_bundle(self):
        target = self.completed / "download-bundle.zip"
        target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            package_delivery.build_bundle(self.completed, self.qa)
        self.assertEqual(target.read_bytes(), b"existing")

    def test_requires_at_least_one_video_variant(self):
        (self.variant / "video.mp4").unlink()
        with self.assertRaisesRegex(ValueError, "video.mp4"):
            package_delivery.build_bundle(self.completed, self.qa)


if __name__ == "__main__":
    unittest.main()
