import ast
import base64
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
import zlib
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github" / "skills" / "make-video" / "scripts"
spec = importlib.util.spec_from_file_location("kokoro_assets_test", SCRIPTS / "kokoro_assets.py")
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)


def normalized_newlines(data):
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


class KokoroIntegrity(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.folder.cleanup)
        self.model = Path(self.folder.name) / "model"
        self.bank = Path(self.folder.name) / "bank"
        self.model.write_bytes(b"approved model")
        self.bank.write_bytes(b"approved bank")
        self.model_hash = mock.patch.object(assets, "MODEL_SHA256", hashlib.sha256(b"approved model").hexdigest())
        self.bank_hash = mock.patch.object(assets, "BANK_SHA256", hashlib.sha256(b"approved bank").hexdigest())
        self.model_hash.start()
        self.bank_hash.start()
        self.addCleanup(self.model_hash.stop)
        self.addCleanup(self.bank_hash.stop)

    def test_matching_assets_and_both_mismatches(self):
        assets.verify_assets(self.model, self.bank)
        for path in (self.model, self.bank):
            original = path.read_bytes()
            path.write_bytes(b"tampered")
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                assets.verify_assets(self.model, self.bank)
            path.write_bytes(original)
        self.bank.unlink()
        with self.assertRaises(FileNotFoundError):
            assets.verify_assets(self.model, self.bank)

    def test_published_hashes_match_repository_guide(self):
        readme = (ROOT / "examples" / "voices" / "README.md").read_text(encoding="utf-8")
        for value in (self.model_hash.temp_original, self.bank_hash.temp_original):
            self.assertIn(value, readme)

    def test_verification_precedes_both_constructor_variants(self):
        constructor = mock.Mock(return_value="engine")
        constructor.from_session.return_value = "session engine"
        session = mock.Mock(return_value="session")
        runtime = types.SimpleNamespace(SessionOptions=lambda: types.SimpleNamespace(), InferenceSession=session)
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor),
                                          "onnxruntime": runtime}):
            self.bank.write_bytes(b"tampered")
            for threads in (None, 4):
                with self.assertRaises(ValueError):
                    assets.load_kokoro(self.model, self.bank, threads=threads)
            constructor.assert_not_called()
            constructor.from_session.assert_not_called()
            session.assert_not_called()
            self.bank.write_bytes(b"approved bank")
            self.assertEqual(assets.load_kokoro(self.model, self.bank), "engine")
            constructor.assert_called_once_with(str(self.model), str(self.bank))
            self.assertEqual(assets.load_kokoro(self.model, self.bank, threads=4), "session engine")
            constructor.from_session.assert_called_once_with("session", str(self.bank))
            session.assert_called_once()

    def test_embedded_lock_matches_repository_lock(self):
        tree = ast.parse((SCRIPTS / "kokoro.py").read_text(encoding="utf-8"))
        assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "LOCK" for t in n.targets))
        data = zlib.decompress(base64.b64decode(ast.literal_eval(assignment.value)))
        self.assertEqual(normalized_newlines(data),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))

    def test_newline_normalization_preserves_content(self):
        self.assertEqual(normalized_newlines(b"first\r\nsecond\rthird\n"), b"first\nsecond\nthird\n")
        self.assertNotEqual(normalized_newlines(b"first\r\nsecond"), normalized_newlines(b"first\nchanged"))

    def test_standalone_import_and_lock_export_ignore_pythonpath(self):
        shadow = Path(self.folder.name) / "kokoro_assets.py"
        shadow.write_text('raise RuntimeError("wrong helper imported")', encoding="utf-8")
        lock = Path(self.folder.name) / "requirements.lock"
        env = dict(os.environ, PYTHONPATH=self.folder.name)
        subprocess.run([sys.executable, str(SCRIPTS / "kokoro.py"), "--write-lock", str(lock)],
                       cwd=self.folder.name, env=env, check=True, capture_output=True)
        self.assertEqual(normalized_newlines(lock.read_bytes()),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))
        second = subprocess.run([sys.executable, str(SCRIPTS / "kokoro.py"), "--write-lock", str(lock)],
                                cwd=self.folder.name, env=env, capture_output=True)
        self.assertNotEqual(second.returncode, 0)

    def test_release_archive_contains_both_bundled_scripts(self):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "package_plugin.py"),
                        "--out", self.folder.name], cwd=ROOT, check=True, capture_output=True)
        archive = next(Path(self.folder.name).glob("*.zip"))
        with zipfile.ZipFile(archive) as package:
            for name in ("kokoro.py", "kokoro_assets.py"):
                self.assertEqual(package.read(f"make-video/scripts/{name}"), (SCRIPTS / name).read_bytes())

    def test_generated_child_rejects_bad_assets_before_engine_import(self):
        spec = importlib.util.spec_from_file_location("prereqs_child_test", ROOT / "scripts" / "prereqs.py")
        prereqs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prereqs)
        shadow = Path(self.folder.name) / "kokoro_assets.py"
        shadow.write_text('raise RuntimeError("wrong helper imported")', encoding="utf-8")
        fake = Path(self.folder.name) / "kokoro_onnx.py"
        fake.write_text('raise RuntimeError("engine imported before validation")', encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=self.folder.name)
        result = subprocess.run([sys.executable, "-c", prereqs.SYNTH, str(self.model), str(self.bank),
                                 str(Path(self.folder.name) / "out.wav"), str(SCRIPTS / "kokoro_assets.py")],
                                cwd=self.folder.name, env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 mismatch", result.stderr)
        self.assertNotIn("wrong helper imported", result.stderr)
        self.assertNotIn("engine imported before validation", result.stderr)

    def test_all_construction_sites_are_in_verified_loader(self):
        paths = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "--", "*.py"],
                                        cwd=ROOT, text=True).splitlines()
        sites = []
        for name in paths:
            path = ROOT / name
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id == "Kokoro":
                        sites.append(name)
                    if isinstance(node.func, ast.Attribute) and node.func.attr in ("from_session", "InferenceSession"):
                        sites.append(name)
        self.assertEqual(len(sites), 3)
        self.assertTrue(all(Path(name) == (SCRIPTS / "kokoro_assets.py").relative_to(ROOT) for name in sites), sites)

    def test_callers_resolve_bundled_helper_and_generated_child(self):
        for name in ("examples/voices/synthesize.py", "examples/moonshift/moonshift_audio.py"):
            source = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn('spec_from_file_location("make_video_kokoro_assets", HELPER)', source)
            self.assertIn('"kokoro_assets.py"', source)
            self.assertIn("assets.load_kokoro(", source)
        self.assertIn("from kokoro_assets import load_kokoro", (SCRIPTS / "kokoro.py").read_text())
        spec = importlib.util.spec_from_file_location("prereqs_test", ROOT / "scripts" / "prereqs.py")
        prereqs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prereqs)
        self.assertIn('spec_from_file_location("make_video_kokoro_assets", sys.argv[4])', prereqs.SYNTH)
        self.assertIn("assets.load_kokoro(", prereqs.SYNTH)
        self.assertNotIn("Kokoro(", prereqs.SYNTH)
        self.assertIn('"kokoro_assets.py"', (ROOT / "scripts" / "prereqs.py").read_text())


if __name__ == "__main__":
    unittest.main()
