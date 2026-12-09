import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/skills/make-video/scripts"))

import package_delivery


class PackageDelivery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.completed = self.root / "completed/v1"
        self.variant = self.completed / "portrait/burned"
        self.variant.mkdir(parents=True)
        for name in package_delivery.SHARED_FILES:
            (self.completed / name).write_text(f"{name}\n", encoding="utf-8")
        for name in package_delivery.VARIANT_FILES:
            (self.variant / name).write_bytes(f"{name}\n".encode())
        self.qa = self.root / "work/v1/qa-report.json"
        self.qa.parent.mkdir(parents=True)
        self.qa.write_text(json.dumps({
            "status": "Needs review",
            "outputs": [{
                "orientation": "portrait",
                "variant": "burned",
                "width": 1080,
                "height": 1920,
                "fps": 30,
                "duration_seconds": 92.333,
                "integrated_lufs": -16.0,
                "max_true_peak_dbtp": -5.2,
            }],
        }) + "\n", encoding="utf-8")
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

    def test_verifies_large_members_without_reading_them_whole(self):
        (self.variant / "video.mp4").write_bytes(b"video" * (1024 * 1024))
        target = package_delivery.build_bundle(self.completed, self.qa)
        files = package_delivery.collect_files(self.completed, self.qa)
        original_read = zipfile.ZipFile.read
        original_member_read = zipfile.ZipExtFile.read

        def manifest_only(archive, name, *args, **kwargs):
            self.assertEqual(name, "SHA256SUMS.txt")
            return original_read(archive, name, *args, **kwargs)

        def bounded_read(member, size=-1):
            if member.name != "SHA256SUMS.txt":
                self.assertGreater(size, 0)
                self.assertLessEqual(size, 1024 * 1024)
            return original_member_read(member, size)

        with patch.object(zipfile.ZipFile, "read", manifest_only), \
                patch.object(zipfile.ZipExtFile, "read", bounded_read):
            package_delivery.verify_bundle(target, files)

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

    def test_stages_pr_copy_and_output_metadata(self):
        pr_bundle = self.root / "artifacts/video-delivery.zip"
        target = package_delivery.build_bundle(
            self.completed, self.qa, pr_copy=pr_bundle
        )
        metadata_path = pr_bundle.with_suffix(".json")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.assertEqual(pr_bundle.read_bytes(), target.read_bytes())
        self.assertEqual(metadata["schema_version"], 1)
        self.assertEqual(metadata["status"], "Needs review")
        self.assertEqual(
            metadata["bundle_sha256"],
            hashlib.sha256(pr_bundle.read_bytes()).hexdigest(),
        )
        self.assertEqual(metadata["outputs"], [{
            "orientation": "portrait",
            "variant": "burned",
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "duration_seconds": 92.333,
            "integrated_lufs": -16.0,
            "max_true_peak_dbtp": -5.2,
        }])

    def _set_audio_mode(self, mode):
        report = json.loads(self.qa.read_text(encoding="utf-8"))
        report["audio_mode"] = mode
        self.qa.write_text(json.dumps(report), encoding="utf-8")

    def test_no_narration_cut_needs_text_alternative_not_speech_captions(self):
        self._set_audio_mode("music-only")
        for name in ("captions.srt", "captions.vtt"):
            (self.variant / name).unlink()
        (self.completed / "transcript.txt").unlink()
        with self.assertRaisesRegex(ValueError, "text-alternative.txt"):
            package_delivery.build_bundle(self.completed, self.qa)
        (self.completed / "text-alternative.txt").write_text("Frito.\n", encoding="utf-8")
        pr_bundle = self.root / "artifacts/video-delivery.zip"
        target = package_delivery.build_bundle(self.completed, self.qa, pr_copy=pr_bundle)
        with zipfile.ZipFile(target) as archive:
            names = set(archive.namelist())
        self.assertIn("text-alternative.txt", names)
        self.assertIn("portrait/burned/video.mp4", names)
        self.assertFalse({"transcript.txt", "portrait/burned/captions.srt",
                          "portrait/burned/captions.vtt"} & names)
        metadata = json.loads(pr_bundle.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["audio_mode"], "music-only")

    def test_no_narration_captions_must_be_a_complete_pair(self):
        self._set_audio_mode("silent")
        (self.completed / "text-alternative.txt").write_text("Frito.\n", encoding="utf-8")
        (self.variant / "captions.vtt").unlink()
        with self.assertRaisesRegex(ValueError, "both SRT and WebVTT"):
            package_delivery.build_bundle(self.completed, self.qa)

    def test_rejects_unknown_audio_mode(self):
        self._set_audio_mode("none")
        with self.assertRaisesRegex(ValueError, "audio_mode"):
            package_delivery.build_bundle(self.completed, self.qa)

    def test_requires_at_least_one_video_variant(self):
        import shutil
        shutil.rmtree(self.variant)
        with self.assertRaisesRegex(ValueError, "at least one"):
            package_delivery.build_bundle(self.completed, self.qa)


if __name__ == "__main__":
    unittest.main()
