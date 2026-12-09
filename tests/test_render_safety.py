import errno
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

from scripts import prereqs


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".github" / "skills" / "make-video" / "scripts" / "render_safety.py"
CORPUS = ROOT / "tests" / "fixtures" / "security" / "render-boundaries.json"
DATA = json.loads(CORPUS.read_text(encoding="utf-8"))
SPEC = importlib.util.spec_from_file_location("render_safety", HELPER)
render_safety = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render_safety)


class RenderSafety(unittest.TestCase):
    def test_ass_text_corpus(self):
        for case in DATA["texts"]:
            with self.subTest(text=case["input"]):
                self.assertEqual(render_safety.escape_ass_text(case["input"]), case["expected"])

    def test_filter_filename_corpus(self):
        for name in DATA["safe_ass_filenames"]:
            with self.subTest(name=name):
                self.assertEqual(render_safety.ass_filter_path(name), f"ass=filename={name}")
        for name in DATA["unsafe_ass_filenames"] + [None, 42]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                render_safety.ass_filter_path(name)

    def test_cli_uses_same_corpus(self):
        output = subprocess.run([sys.executable, str(HELPER), str(CORPUS)],
                                check=True, capture_output=True)
        result = json.loads(output.stdout.decode("utf-8"))
        self.assertEqual(result["escaped"], [case["expected"] for case in DATA["texts"]])
        self.assertEqual(result["ass_filters"], {
            name: f"ass=filename={name}" for name in DATA["safe_ass_filenames"]
        })

    def test_prereqs_run_preserves_source_arguments_without_shell(self):
        for source in DATA["source_paths"]:
            with self.subTest(source=source), patch("scripts.prereqs.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = b"ok"
                args = ["ffmpeg", "-i", source, "-vf", render_safety.ass_filter_path("scenes.ass")]
                self.assertEqual(prereqs.run(args, cwd=ROOT), b"ok")
                positional, kwargs = run.call_args
                self.assertEqual(positional[0], args)
                self.assertFalse(kwargs.get("shell", False))
                self.assertNotIn(source, positional[0][-1])


class MediaStaging(unittest.TestCase):
    def setUp(self):
        cases = ROOT / ".local" / "media-staging-tests"
        cases.mkdir(parents=True, exist_ok=True)
        self.case = cases / uuid.uuid4().hex
        self.case.mkdir()
        self.addCleanup(shutil.rmtree, self.case)
        self.drop = self.case / "drop"
        self.snapshot = self.case / "snapshot"
        self.outside = self.case / "outside"
        for directory in (self.drop, self.snapshot, self.outside):
            directory.mkdir()

    def file(self, root, relative, content=b"original"):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def symlink(self, target, link, directory=False):
        try:
            os.symlink(target, link, target_is_directory=directory)
        except NotImplementedError as error:
            self.skipTest(f"Symlink creation unavailable: {error}")
        except OSError as error:
            if (error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP)
                    or getattr(error, "winerror", None) in (50, 1314)):
                self.skipTest(f"Symlink creation unavailable: {error}")
            raise

    def junction(self, target, link):
        env = os.environ.copy()
        env.update(TEST_JUNCTION_LINK=str(link), TEST_JUNCTION_TARGET=str(target))
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
             "-Path $env:TEST_JUNCTION_LINK -Target $env:TEST_JUNCTION_TARGET | Out-Null"],
            env=env, capture_output=True, text=True)
        if result.returncode:
            self.skipTest(f"Junction creation unavailable: {result.stderr.strip()}")
        self.assertTrue(link.lstat().st_file_attributes & 0x400)

    def test_trusted_workspace_alias_can_be_resolved_before_selecting_media(self):
        storage = self.case / "storage"
        project = storage / "video"
        drop = project / "drop-assets"
        snapshot = project / "assets" / "v1"
        drop.mkdir(parents=True)
        snapshot.mkdir(parents=True)
        alias = self.case / ".local"
        if os.name == "nt":
            self.junction(storage, alias)
        else:
            self.symlink(storage, alias, directory=True)
        relative = Path("café & 音") / "-clip.png"
        self.file(drop, relative, b"exact media bytes")

        with self.assertRaises(OSError):
            render_safety.stage_media(alias / "video" / "drop-assets", relative,
                                      alias / "video" / "assets" / "v1")

        trusted_project = (alias / "video").resolve(strict=True)
        drop_root = trusted_project / "drop-assets"
        snapshot_root = trusted_project / "assets" / "v1"
        staged = render_safety.stage_media(
            drop_root, relative, snapshot_root, Path("user-media") / relative)
        self.assertEqual(staged.read_bytes(), b"exact media bytes")

        self.file(self.outside, "secret.png", b"outside")
        link = drop_root / "untrusted-link"
        if os.name == "nt":
            self.junction(self.outside, link)
        else:
            self.symlink(self.outside, link, directory=True)
        with self.assertRaises(OSError):
            render_safety.stage_media(drop_root, Path("untrusted-link") / "secret.png",
                                      snapshot_root)
        self.assertFalse((snapshot_root / "untrusted-link").exists())

    def test_nested_unicode_punctuation_and_bytes_are_preserved(self):
        relative = Path("mañana & 音") / "-clip's #1 — [x].webm"
        content = bytes(range(256)) + b"\x00\xffmedia"
        source = self.file(self.drop, relative, content)
        destination = Path("user-media") / relative
        staged = render_safety.stage_media(self.drop, relative, self.snapshot, destination)
        self.assertEqual(staged, self.snapshot / destination)
        self.assertEqual(staged.read_bytes(), content)
        self.assertEqual(source.read_bytes(), content)

        second = Path("音") / "café (mix).mp3"
        self.file(self.drop, second, b"other")
        self.assertEqual(render_safety.stage_media(self.drop, second, self.snapshot),
                         self.snapshot / second)
        self.assertEqual((self.snapshot / second).read_bytes(), b"other")

    def test_traversal_and_absolute_paths_are_rejected_for_both_sides(self):
        self.file(self.drop, "valid.mp4")
        invalid = [
            "", ".", "..", "../secret.mp4", "dir/../secret.mp4",
            r"dir\..\secret.mp4", "/absolute.mp4", r"\rooted.mp4",
            r"C:\secret.mp4", r"C:secret.mp4",
            r"\\server\share\secret.mp4", r"\\?\C:\secret.mp4",
        ]
        if os.name == "nt":
            invalid.append("valid.mp4:stream")
        for path in invalid:
            with self.subTest(path=path, side="source"), self.assertRaises(ValueError):
                render_safety.stage_media(self.drop, path, self.snapshot)
            with self.subTest(path=path, side="destination"), self.assertRaises(ValueError):
                render_safety.stage_media(self.drop, "valid.mp4", self.snapshot, path)
        self.assertEqual(list(self.snapshot.iterdir()), [])

    def test_roots_must_be_absolute_and_sources_must_be_regular(self):
        with self.assertRaises(ValueError):
            render_safety.stage_media("relative-drop", "clip.mp4", self.snapshot)
        with self.assertRaises(ValueError):
            render_safety.stage_media(self.drop, "clip.mp4", "relative-snapshot")
        (self.drop / "directory").mkdir()
        with self.assertRaises((ValueError, OSError)):
            render_safety.stage_media(self.drop, "directory", self.snapshot)
        self.assertEqual(list(self.snapshot.iterdir()), [])

    @unittest.skipUnless(os.name == "posix", "POSIX directory APIs are not used")
    def test_missing_posix_directory_primitives_fail_closed(self):
        self.file(self.drop, "input.mp4")
        with patch.object(render_safety.os, "supports_dir_fd", set()):
            with self.assertRaises(NotImplementedError):
                render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
        self.assertEqual(list(self.snapshot.iterdir()), [])

    def test_existing_snapshots_are_never_replaced(self):
        self.file(self.drop, "input.mp4", b"new bytes")
        existing = self.file(self.snapshot, "user-media/previous.mp4", b"prior cut")
        with self.assertRaises(FileExistsError):
            render_safety.stage_media(
                self.drop, "input.mp4", self.snapshot, "user-media/previous.mp4")
        self.assertEqual(existing.read_bytes(), b"prior cut")
        staged = render_safety.stage_media(
            self.drop, "input.mp4", self.snapshot, "user-media/new.mp4")
        self.assertEqual(staged.read_bytes(), b"new bytes")
        self.assertEqual(existing.read_bytes(), b"prior cut")

    def test_source_file_and_parent_symlinks_are_rejected(self):
        outside = self.file(self.outside, "secret.mp4", b"outside")
        self.file(self.outside / "nested", "secret.mp4", b"outside")
        self.symlink(outside, self.drop / "link.mp4")
        self.symlink(self.outside, self.drop / "linked-dir", directory=True)
        for relative in ("link.mp4", "linked-dir/secret.mp4"):
            with self.subTest(relative=relative), self.assertRaises(OSError):
                render_safety.stage_media(self.drop, relative, self.snapshot)
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop / "linked-dir", "secret.mp4", self.snapshot)
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop / "linked-dir" / "nested", "secret.mp4",
                                      self.snapshot)
        self.assertEqual(list(self.snapshot.iterdir()), [])

    def test_destination_file_and_parent_symlinks_are_rejected(self):
        self.file(self.drop, "input.mp4", b"new")
        outside = self.file(self.outside, "existing.mp4", b"untouched")
        (self.outside / "nested").mkdir()
        self.symlink(outside, self.snapshot / "existing.mp4")
        self.symlink(self.outside / "missing.mp4", self.snapshot / "dangling.mp4")
        self.symlink(self.outside, self.snapshot / "linked-dir", directory=True)
        with self.assertRaises(FileExistsError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot, "existing.mp4")
        with self.assertRaises(FileExistsError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot, "dangling.mp4")
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot, "linked-dir/new.mp4")
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot / "linked-dir")
        with self.assertRaises(OSError):
            render_safety.stage_media(
                self.drop, "input.mp4", self.snapshot / "linked-dir" / "nested")
        self.assertEqual(outside.read_bytes(), b"untouched")
        self.assertFalse((self.outside / "new.mp4").exists())
        self.assertFalse((self.outside / "missing.mp4").exists())
        self.assertFalse((self.outside / "nested" / "input.mp4").exists())

    @unittest.skipUnless(os.name == "nt", "Windows junctions are not available")
    def test_source_and_destination_junctions_are_rejected(self):
        self.file(self.drop, "input.mp4")
        target = self.outside / "folder & 音"
        self.file(target, "secret.mp4", b"outside")
        name = "junction & 音"
        for link in (self.drop / name, self.snapshot / name):
            self.junction(target, link)
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop, Path(name) / "secret.mp4", self.snapshot)
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop / name, "secret.mp4", self.snapshot)
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot, Path(name) / "new.mp4")
        with self.assertRaises(OSError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot / name)
        self.assertFalse((target / "new.mp4").exists())

    def test_source_replaced_between_check_and_open_is_rejected(self):
        source = self.file(self.drop, "input.mp4", b"authorized")
        original_check = render_safety._require_regular_file
        replaced = False

        def replace_after_check(info, path):
            nonlocal replaced
            original_check(info, path)
            if not replaced:
                replaced = True
                source.replace(self.drop / "moved.mp4")
                source.write_bytes(b"replacement")

        with patch.object(render_safety, "_require_regular_file", side_effect=replace_after_check):
            with self.assertRaisesRegex(OSError, "changed while it was being opened"):
                render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
        self.assertTrue(replaced)
        self.assertEqual(list(self.snapshot.iterdir()), [])

    def test_source_swapped_to_symlink_before_open_is_rejected(self):
        source = self.file(self.drop, "input.mp4", b"authorized")
        outside = self.file(self.outside, "secret.mp4", b"outside")
        link = self.drop / "replacement-link"
        self.symlink(outside, link)
        original_check = render_safety._require_regular_file
        replaced = False

        def link_after_check(info, path):
            nonlocal replaced
            original_check(info, path)
            if not replaced:
                link.replace(source)
                replaced = True

        with patch.object(render_safety, "_require_regular_file", side_effect=link_after_check):
            with self.assertRaises(OSError):
                render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
        self.assertTrue(replaced)
        self.assertEqual(list(self.snapshot.iterdir()), [])
        self.assertEqual(outside.read_bytes(), b"outside")

    def test_open_source_handle_does_not_read_a_replacement(self):
        source = self.file(self.drop, "input.mp4", b"authorized")
        original_copy = shutil.copyfileobj

        def replace_before_copy(src, dst, length):
            try:
                source.replace(self.drop / "moved.mp4")
            except OSError:
                pass
            else:
                source.write_bytes(b"replacement")
            original_copy(src, dst, length)

        with patch.object(render_safety.shutil, "copyfileobj", side_effect=replace_before_copy):
            try:
                staged = render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
            except OSError:
                staged = self.snapshot / "input.mp4"
        self.assertEqual(staged.read_bytes(), b"authorized")

    @unittest.skipUnless(os.name == "posix", "Windows denies concurrent source writes")
    def test_source_change_during_copy_fails_and_partial_is_not_replaced(self):
        source = self.file(self.drop, "input.mp4", b"before")
        original_copy = shutil.copyfileobj

        def change_during_copy(src, dst, length):
            original_copy(src, dst, length)
            source.write_bytes(b"changed while copying")

        with patch.object(render_safety.shutil, "copyfileobj", side_effect=change_during_copy):
            with self.assertRaisesRegex(OSError, "changed while"):
                render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
        partial = self.snapshot / "input.mp4"
        self.assertEqual(partial.read_bytes(), b"before")
        with self.assertRaises(FileExistsError):
            render_safety.stage_media(self.drop, "input.mp4", self.snapshot)
        self.assertEqual(partial.read_bytes(), b"before")

    def test_selected_media_is_normalized_from_stdin_without_reference_protocols(self):
        fixtures = ROOT / "tests" / "fixtures" / "printing" / "sample"
        cases = (
            ("video.mp4", ".mkv", b"video"),
            ("thumbnail.jpg", ".png", b"image"),
            (ROOT / "tests" / "fixtures" / "printing" / "narration.wav", ".wav", b"audio"),
        )
        for index, (source, extension, kind) in enumerate(cases):
            with self.subTest(kind=kind):
                source = source if isinstance(source, Path) else fixtures / source
                relative = Path("input") / f"{index}-{source.name}"
                target = self.file(self.drop, relative, source.read_bytes())
                staged = render_safety.stage_media(
                    self.drop, relative, self.snapshot, Path("original") / relative)
                destination = Path("normalized") / f"{kind}-{index}"
                normalized = render_safety.normalize_media(
                    self.snapshot, staged.relative_to(self.snapshot), self.snapshot, destination)
                self.assertEqual(normalized.suffix, extension)
                self.assertTrue(normalized.is_file())
                self.assertTrue(normalized.stat().st_size > 0)
                self.assertEqual(target.read_bytes(), source.read_bytes())
                probe = subprocess.run([
                    "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(normalized),
                ], check=True, capture_output=True)
                streams = json.loads(probe.stdout)["streams"]
                types = {stream["codec_type"] for stream in streams}
                self.assertTrue({"video"} <= types if kind == b"video" else
                                {"audio"} <= types if kind == b"audio" else
                                {"video"} <= types)
                if kind != b"video":
                    self.assertNotIn("subtitle", types)

    def test_normalizer_rejects_reference_capable_manifest_without_external_access(self):
        outside = self.file(self.outside, "secret.ts", b"private segment")
        manifest = (
            b"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n"
            b"#EXTINF:1.0,\n" + outside.as_uri().encode("ascii") + b"\n#EXT-X-ENDLIST\n"
        )
        self.file(self.drop, "untrusted.m3u8", manifest)
        staged = render_safety.stage_media(
            self.drop, "untrusted.m3u8", self.snapshot, "original/untrusted.m3u8")
        with self.assertRaisesRegex(
                render_safety.MediaNormalizationError, "without external references"):
            render_safety.normalize_media(
                self.snapshot, staged.relative_to(self.snapshot), self.snapshot,
                "normalized/untrusted")
        self.assertEqual(list((self.snapshot / "normalized").glob("*")), [])
        self.assertEqual(outside.read_bytes(), b"private segment")

    def test_image_output_pattern_is_reserved_and_written_literally(self):
        source = ROOT / "tests" / "fixtures" / "printing" / "sample" / "thumbnail.jpg"
        self.file(self.drop, "frame%03d.jpg", source.read_bytes())
        staged = render_safety.stage_media(
            self.drop, "frame%03d.jpg", self.snapshot, "original/frame%03d.jpg")
        normalized = render_safety.normalize_media(
            self.snapshot, staged.relative_to(self.snapshot), self.snapshot,
            "normalized/frame%03d")
        self.assertEqual(normalized.name, "frame%03d.png")
        self.assertFalse((normalized.parent / "frame000.png").exists())

    def test_unknown_image_frame_count_stays_on_video_path(self):
        streams = [{"codec_type": "video", "codec_name": "mjpeg", "disposition": {}}]
        self.assertEqual(render_safety._normalization_profile(streams), ("video", ".mkv"))

    def test_video_mapping_excludes_attached_picture_streams(self):
        self.file(self.drop, "input.bin", b"content")
        staged = render_safety.stage_media(self.drop, "input.bin", self.snapshot)
        stream_result = type("Result", (), {
            "returncode": 0,
            "stdout": json.dumps({"streams": [
                {"codec_type": "video", "codec_name": "mjpeg", "nb_read_frames": "1",
                 "disposition": {"attached_pic": 1}},
                {"codec_type": "video", "codec_name": "h264", "nb_read_frames": "30",
                 "disposition": {"attached_pic": 0}},
            ]}).encode(),
            "stderr": b"",
        })()
        converted = type("Result", (), {"returncode": 0, "stdout": b"", "stderr": b""})()

        def controlled(command, **kwargs):
            if command[0] == "controlled-ffprobe":
                return stream_result
            Path(command[-1]).write_bytes(b"normalized")
            return converted

        with patch.object(render_safety.subprocess, "run", side_effect=controlled) as run:
            render_safety.normalize_media(
                self.snapshot, staged.relative_to(self.snapshot), self.snapshot,
                "normalized/input", ffmpeg="controlled-ffmpeg", ffprobe="controlled-ffprobe")
        conversion = run.call_args_list[1].args[0]
        self.assertIn("0:V:0", conversion)
        self.assertNotIn("0:v:0", conversion)
        with self.assertRaisesRegex(render_safety.MediaNormalizationError, "usable image, video, or audio"):
            render_safety._normalization_profile([{
                "codec_type": "video", "codec_name": "mjpeg",
                "nb_read_frames": "1", "disposition": {"attached_pic": 1},
            }])

    def test_same_stem_different_formats_get_distinct_normalized_names(self):
        fixtures = ROOT / "tests" / "fixtures" / "printing" / "sample"
        for source, name in ((fixtures / "video.mp4", "clip.mp4"),
                             (fixtures / "thumbnail.jpg", "clip.jpg")):
            self.file(self.drop, name, source.read_bytes())
            snapshot = render_safety.stage_media(
                self.drop, name, self.snapshot, Path("original") / name)
            normalized = render_safety.normalize_media(
                self.snapshot, snapshot.relative_to(self.snapshot), self.snapshot,
                Path("normalized") / (Path(name).name + ".normalized"))
            self.assertTrue(normalized.exists())
        self.assertEqual(
            {path.name for path in (self.snapshot / "normalized").iterdir()},
            {"clip.jpg.png", "clip.mp4.mkv"},
        )

    def test_same_named_images_keep_their_directories_without_overwriting(self):
        png = subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=16x16",
            "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "pipe:1",
        ], check=True, capture_output=True).stdout
        for relative in (Path("opening/photo.png"), Path("closing/photo.png")):
            self.file(self.drop, relative, png)
            snapshot = render_safety.stage_media(
                self.drop, relative, self.snapshot, Path("user-media") / relative)
            destination = Path("render-media") / relative.parent / (relative.name + ".normalized")
            args = (self.snapshot, snapshot.relative_to(self.snapshot), self.snapshot, destination)
            normalized = render_safety.normalize_media(*args)
            self.assertEqual(normalized, self.snapshot / "render-media" / relative.parent / "photo.png.png")
            original = normalized.read_bytes()
            self.assertTrue(original)
            with self.assertRaises(FileExistsError):
                render_safety.normalize_media(*args)
            self.assertEqual(normalized.read_bytes(), original)

    def test_normalizer_never_places_source_path_in_media_tool_arguments(self):
        self.file(self.drop, "input.bin", b"content")
        staged = render_safety.stage_media(self.drop, "input.bin", self.snapshot)
        probe = type("Result", (), {
            "returncode": 0,
            "stdout": json.dumps({"streams": [{"codec_type": "audio"}]}).encode(),
            "stderr": b"",
        })()
        converted = type("Result", (), {"returncode": 0, "stdout": b"", "stderr": b""})()

        def write_output(*args, **kwargs):
            command = args[0]
            Path(command[-1]).write_bytes(b"RIFF" + b"\0" * 20)
            return converted

        def controlled(*args, **kwargs):
            command = args[0]
            if command[0] == "controlled-ffprobe":
                return probe
            return write_output(*args, **kwargs)

        with patch.object(render_safety.subprocess, "run", side_effect=controlled) as run:
            normalized = render_safety.normalize_media(
                self.snapshot, staged.relative_to(self.snapshot), self.snapshot,
                "normalized/input", ffmpeg="controlled-ffmpeg", ffprobe="controlled-ffprobe")
        self.assertEqual(normalized.suffix, ".wav")
        for call in run.call_args_list:
            command = call.args[0]
            self.assertNotIn(str(staged), command)
            self.assertIn("pipe:0", command)
            self.assertLess(command.index("-protocol_whitelist") + 1, command.index("-i"))
            self.assertEqual(command[command.index("-protocol_whitelist") + 1], "pipe")


if __name__ == "__main__":
    unittest.main()
