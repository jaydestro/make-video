import ast
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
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

    def test_published_hashes_match_both_guides(self):
        guides = (ROOT / "examples" / "voices" / "README.md",
                  SCRIPTS.parent / "references" / "readiness.md")
        for guide in guides:
            text = guide.read_text(encoding="utf-8")
            for value in (self.model_hash.temp_original, self.bank_hash.temp_original):
                with self.subTest(guide=guide.name):
                    self.assertIn(value, text)

    def test_verification_precedes_both_constructor_variants(self):
        constructor = mock.Mock(return_value="engine")
        constructor.from_session.return_value = "session engine"
        session = mock.Mock(return_value="session")
        runtime = types.SimpleNamespace(SessionOptions=lambda: types.SimpleNamespace(), InferenceSession=session)
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor),
                                          "onnxruntime": runtime}):
            for path in (self.model, self.bank):
                original = path.read_bytes()
                path.write_bytes(b"tampered")
                for threads in (None, 4):
                    with self.subTest(asset=path.name, threads=threads), self.assertRaises(ValueError):
                        assets.load_kokoro(self.model, self.bank, threads=threads)
                path.write_bytes(original)
            constructor.assert_not_called()
            constructor.from_session.assert_not_called()
            session.assert_not_called()
            self.assertEqual(assets.load_kokoro(self.model, self.bank), "engine")
            constructor.assert_called_once_with(str(self.model), str(self.bank))
            self.assertEqual(assets.load_kokoro(self.model, self.bank, threads=4), "session engine")
            constructor.from_session.assert_called_once_with("session", str(self.bank))
            session.assert_called_once()

    def test_bundled_lock_matches_repository_lock(self):
        data = (SCRIPTS / "requirements.txt").read_bytes()
        self.assertEqual(normalized_newlines(data),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))

    def test_bundled_lock_pins_and_hashes_every_requirement(self):
        logical_lines = []
        current = ""
        policies = set()
        for line in (SCRIPTS / "requirements.txt").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line in ("--require-hashes", "--only-binary=:all:"):
                policies.add(line)
                continue
            current += line.removesuffix("\\").strip() + " "
            if not line.endswith("\\"):
                logical_lines.append(current.strip())
                current = ""
        self.assertFalse(current, "Unterminated lock entry")
        self.assertEqual(policies, {"--require-hashes", "--only-binary=:all:"})
        self.assertTrue(logical_lines)
        pinned = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9][A-Za-z0-9._+!-]*"
                            r"(?:\s+--hash=sha256:[a-f0-9]{64})+$")
        for line in logical_lines:
            with self.subTest(requirement=line.split()[0]):
                self.assertRegex(line, pinned)

    def test_lock_policy_accepts_hashed_wheel_and_rejects_sources_and_bad_hashes(self):
        folder = Path(self.folder.name)
        wheel = folder / "mv_lock_policy_probe-1.0-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("mv_lock_policy_probe-1.0.dist-info/METADATA",
                             "Metadata-Version: 2.1\nName: mv-lock-policy-probe\nVersion: 1.0\n\n")
            archive.writestr("mv_lock_policy_probe-1.0.dist-info/WHEEL",
                             "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n\n")
            archive.writestr("mv_lock_policy_probe-1.0.dist-info/RECORD", "")
        policies = [line for line in (SCRIPTS / "requirements.txt").read_text(encoding="utf-8").splitlines()
                    if line in ("--require-hashes", "--only-binary=:all:")]
        requirements = folder / "policy-probe.txt"
        env = dict(os.environ, PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
                   PIP_NO_CACHE_DIR="1", TEMP=str(folder), TMP=str(folder), TMPDIR=str(folder))

        def dry_run(digest):
            requirements.write_text("\n".join(policies) +
                                    f"\nmv-lock-policy-probe==1.0 --hash=sha256:{digest}\n",
                                    encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "pip", "install", "--dry-run", "--ignore-installed",
                                   "--no-index", "--find-links", str(folder), "-r", str(requirements)],
                                  env=env, capture_output=True, text=True)

        approved = dry_run(hashlib.sha256(wheel.read_bytes()).hexdigest())
        self.assertEqual(approved.returncode, 0, approved.stderr)
        mismatch = dry_run("0" * 64)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("DO NOT MATCH THE HASHES", mismatch.stderr)
        wheel.unlink()
        source = folder / "mv_lock_policy_probe-1.0.tar.gz"
        source.write_bytes(b"source distribution")
        source_only = dry_run(hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertNotEqual(source_only.returncode, 0)
        self.assertIn("No matching distribution found", source_only.stderr)

    def test_newline_normalization_preserves_content(self):
        self.assertEqual(normalized_newlines(b"first\r\nsecond\rthird\n"), b"first\nsecond\nthird\n")
        self.assertNotEqual(normalized_newlines(b"first\r\nsecond"), normalized_newlines(b"first\nchanged"))

    def test_standalone_import_and_lock_export_ignore_pythonpath(self):
        shadow = Path(self.folder.name) / "kokoro_assets.py"
        shadow.write_text('raise RuntimeError("wrong helper imported")', encoding="utf-8")
        for module in ("kokoro_onnx", "onnxruntime", "numpy"):
            (Path(self.folder.name) / f"{module}.py").write_text(
                'raise RuntimeError("lock export imported an inference dependency")', encoding="utf-8")
        lock = Path(self.folder.name) / "requirements.lock"
        env = dict(os.environ, PYTHONPATH=self.folder.name)
        subprocess.run([sys.executable, str(SCRIPTS / "kokoro.py"), "--write-lock", str(lock)],
                       cwd=self.folder.name, env=env, check=True, capture_output=True)
        self.assertEqual(normalized_newlines(lock.read_bytes()),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))
        second = subprocess.run([sys.executable, str(SCRIPTS / "kokoro.py"), "--write-lock", str(lock)],
                                cwd=self.folder.name, env=env, capture_output=True)
        self.assertNotEqual(second.returncode, 0)

    def test_release_archive_contains_and_exports_standalone_lock(self):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "package_plugin.py"),
                        "--out", self.folder.name], cwd=ROOT, check=True, capture_output=True)
        archive = next(Path(self.folder.name).glob("*.zip"))
        installed = Path(self.folder.name) / "installed"
        with zipfile.ZipFile(archive) as package:
            for name in ("kokoro.py", "kokoro_assets.py", "requirements.txt"):
                self.assertEqual(package.read(f"make-video/scripts/{name}"), (SCRIPTS / name).read_bytes())
            self.assertIn(b"requirements.txt", package.read("make-video/references/readiness.md"))
            package.extractall(installed)
        shadow = Path(self.folder.name) / "kokoro_assets.py"
        shadow.write_text('raise RuntimeError("wrong helper imported")', encoding="utf-8")
        lock = Path(self.folder.name) / "installed-export.lock"
        env = dict(os.environ, PYTHONPATH=self.folder.name)
        subprocess.run([sys.executable, str(installed / "make-video" / "scripts" / "kokoro.py"),
                        "--write-lock", str(lock)], cwd=self.folder.name, env=env, check=True,
                       capture_output=True)
        self.assertEqual(normalized_newlines(lock.read_bytes()),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))

    def test_missing_bundled_lock_does_not_create_export(self):
        incomplete = Path(self.folder.name) / "incomplete"
        incomplete.mkdir()
        for name in ("kokoro.py", "kokoro_assets.py"):
            shutil.copyfile(SCRIPTS / name, incomplete / name)
        output = incomplete / "requirements-export.lock"
        result = subprocess.run([sys.executable, str(incomplete / "kokoro.py"), "--write-lock", str(output)],
                                cwd=incomplete, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requirements.txt", result.stderr)
        self.assertFalse(output.exists())

    def test_standalone_cli_rejects_each_tampered_asset_before_engine_import(self):
        model_dir = Path(self.folder.name) / "models"
        model_dir.mkdir()
        model = model_dir / "kokoro-v1.0.onnx"
        bank = model_dir / "voices-v1.0.bin"
        model.write_bytes(b"approved model")
        bank.write_bytes(b"approved bank")
        (Path(self.folder.name) / "kokoro_onnx.py").write_text(
            'raise RuntimeError("engine imported before verification")', encoding="utf-8")
        launch = (
            "import runpy,sys; from pathlib import Path; "
            "script,modeldir,out=sys.argv[1:]; sys.path.insert(0,str(Path(script).parent)); "
            "import kokoro_assets as assets; "
            f"assets.MODEL_SHA256={hashlib.sha256(b'approved model').hexdigest()!r}; "
            f"assets.BANK_SHA256={hashlib.sha256(b'approved bank').hexdigest()!r}; "
            "sys.argv=[script,'--model-dir',modeldir,'--text','Hello','--out',out]; "
            "runpy.run_path(script,run_name='__main__')"
        )
        env = dict(os.environ, PYTHONPATH=self.folder.name)
        out = Path(self.folder.name) / "out.wav"
        for path in (model, bank):
            original = path.read_bytes()
            path.write_bytes(b"tampered")
            result = subprocess.run([sys.executable, "-c", launch, str(SCRIPTS / "kokoro.py"),
                                     str(model_dir), str(out)], cwd=self.folder.name, env=env,
                                    capture_output=True, text=True)
            with self.subTest(asset=path.name):
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SHA-256 mismatch", result.stderr)
                self.assertNotIn("engine imported before verification", result.stderr)
                self.assertFalse(out.exists())
            path.write_bytes(original)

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
