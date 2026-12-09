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

from pip._vendor.packaging.requirements import Requirement


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github" / "skills" / "make-video" / "scripts"
spec = importlib.util.spec_from_file_location("kokoro_assets_test", SCRIPTS / "kokoro_assets.py")
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)


def normalized_newlines(data):
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def locked_requirements():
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
    if current:
        raise ValueError("Unterminated lock entry")
    entries = []
    for line in logical_lines:
        requirement, *hashes = re.split(r"\s+(?=--hash=)", line)
        entries.append((Requirement(requirement), hashes))
    return policies, entries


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
        engines = [types.SimpleNamespace(voices=mock.Mock(), config=types.SimpleNamespace()) for _ in range(2)]
        original_banks = [engine.voices for engine in engines]
        memory_banks = [object(), object()]
        staged = []

        def direct(model, bank):
            staged.extend((Path(model), Path(bank)))
            self.assertEqual(Path(model).read_bytes(), b"approved model")
            self.assertEqual(Path(bank).read_bytes(), b"approved bank")
            return engines[0]

        def inference(model, options, providers):
            staged.append(Path(model))
            self.assertEqual(Path(model).read_bytes(), b"approved model")
            self.assertEqual(options.intra_op_num_threads, 4)
            self.assertEqual(providers, ["CPUExecutionProvider"])
            return "session"

        def from_session(session, bank):
            self.assertEqual(session, "session")
            staged.append(Path(bank))
            self.assertEqual(Path(bank).read_bytes(), b"approved bank")
            return engines[1]

        def memory_bank(stream):
            self.assertEqual(stream.read(), b"approved bank")
            return memory_banks.pop(0)

        constructor = mock.Mock(side_effect=direct)
        constructor.from_session.side_effect = from_session
        session = mock.Mock(side_effect=inference)
        runtime = types.SimpleNamespace(SessionOptions=lambda: types.SimpleNamespace(), InferenceSession=session)
        numpy = types.SimpleNamespace(load=mock.Mock(side_effect=memory_bank))
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor),
                                          "onnxruntime": runtime, "numpy": numpy}):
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
            self.assertIs(assets.load_kokoro(self.model, self.bank), engines[0])
            self.assertIs(assets.load_kokoro(self.model, self.bank, threads=4), engines[1])
        constructor.assert_called_once()
        constructor.from_session.assert_called_once()
        session.assert_called_once()
        for original_bank in original_banks:
            original_bank.close.assert_called_once()
        for engine in engines:
            self.assertEqual((engine.config.model_path, engine.config.voices_path),
                             (str(self.model), str(self.bank)))
        self.assertEqual(len(staged), 4)
        self.assertTrue(all(not path.exists() for path in staged))

    def test_source_replacement_after_snapshot_does_not_change_loaded_assets(self):
        for threads in (None, 4):
            with self.subTest(threads=threads):
                self.model.write_bytes(b"approved model")
                self.bank.write_bytes(b"approved bank")
                engine = types.SimpleNamespace(voices=mock.Mock(), config=types.SimpleNamespace())
                original_bank = engine.voices
                memory_bank = object()

                def replace_sources(model):
                    self.model.write_bytes(b"replaced model")
                    self.bank.write_bytes(b"replaced bank")
                    self.assertEqual(Path(model).read_bytes(), b"approved model")

                def direct(model, bank):
                    replace_sources(model)
                    self.assertEqual(Path(bank).read_bytes(), b"approved bank")
                    return engine

                def inference(model, options, providers):
                    replace_sources(model)
                    return "session"

                def from_session(session, bank):
                    self.assertEqual(Path(bank).read_bytes(), b"approved bank")
                    return engine

                def load_bank(stream):
                    self.assertEqual(stream.read(), b"approved bank")
                    return memory_bank

                constructor = mock.Mock(side_effect=direct)
                constructor.from_session.side_effect = from_session
                runtime = types.SimpleNamespace(SessionOptions=lambda: types.SimpleNamespace(),
                                                InferenceSession=inference)
                with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor),
                                                  "onnxruntime": runtime,
                                                  "numpy": types.SimpleNamespace(load=load_bank)}):
                    self.assertIs(assets.load_kokoro(self.model, self.bank, threads=threads), engine)
                original_bank.close.assert_called_once()
                self.assertIs(engine.voices, memory_bank)

    def test_failed_constructor_closes_staged_bank_before_cleanup(self):
        directories = []

        class LazyBank:
            def __init__(self, path):
                self.file = Path(path).open("rb")

            def __del__(self):
                self.file.close()

        def fail(bank):
            directories.append(Path(bank).parent)
            held_open = LazyBank(bank)
            self.assertFalse(held_open.file.closed)
            raise RuntimeError("constructor failed")

        constructor = mock.Mock(side_effect=lambda model, bank: fail(bank))
        constructor.from_session.side_effect = lambda session, bank: fail(bank)
        runtime = types.SimpleNamespace(SessionOptions=lambda: types.SimpleNamespace(),
                                        InferenceSession=lambda *args, **kwargs: "session")
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor),
                                          "onnxruntime": runtime}):
            for threads in (None, 4):
                with self.subTest(threads=threads), self.assertRaisesRegex(RuntimeError, "constructor failed"):
                    assets.load_kokoro(self.model, self.bank, threads=threads)
        self.assertEqual(len(directories), 2)
        self.assertTrue(all(not path.exists() for path in directories))

    def test_browsing_reads_verified_bank_bytes(self):
        with assets.open_verified_bank(self.bank) as verified:
            self.bank.write_bytes(b"replaced bank")
            self.assertEqual(verified.read(), b"approved bank")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            assets.open_verified_bank(self.bank)

    def test_tampered_staged_model_is_rejected_before_constructor(self):
        copy = assets._copy_verified_model
        constructor = mock.Mock()

        def tamper(model, destination):
            copy(model, destination)
            destination.write_bytes(b"changed after copying")

        with mock.patch.object(assets, "_copy_verified_model", side_effect=tamper), \
             mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor)}):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                assets.load_kokoro(self.model, self.bank)
        constructor.assert_not_called()

    def test_oversized_assets_are_rejected_before_constructor(self):
        constructor = mock.Mock()
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.SimpleNamespace(Kokoro=constructor)}):
            for name, path in (("MODEL_BYTES", self.model), ("BANK_BYTES", self.bank)):
                with self.subTest(asset=path.name), mock.patch.object(assets, name, path.stat().st_size - 1):
                    for check in (assets.verify_assets, assets.load_kokoro):
                        with self.assertRaisesRegex(ValueError, "exceeds approved size"):
                            check(self.model, self.bank)
        constructor.assert_not_called()

    def test_bundled_lock_matches_repository_lock(self):
        data = (SCRIPTS / "requirements.txt").read_bytes()
        self.assertEqual(normalized_newlines(data),
                         normalized_newlines((ROOT / "examples" / "voices" / "requirements.lock").read_bytes()))

    def test_bundled_lock_pins_and_hashes_every_requirement(self):
        policies, entries = locked_requirements()
        self.assertEqual(policies, {"--require-hashes", "--only-binary=:all:"})
        self.assertTrue(entries)
        for requirement, hashes in entries:
            with self.subTest(requirement=str(requirement)):
                self.assertIsNone(requirement.url)
                self.assertEqual(len(requirement.specifier), 1)
                pin = next(iter(requirement.specifier))
                self.assertEqual(pin.operator, "==")
                self.assertNotIn("*", pin.version)
                self.assertTrue(hashes)
                for digest in hashes:
                    self.assertRegex(digest, r"^--hash=sha256:[a-f0-9]{64}$")

    def test_platform_markers_select_approved_runtime_and_transitives(self):
        _, entries = locked_requirements()
        targets = (
            ("darwin", "x86_64", "1.23.2", True),
            ("darwin", "arm64", "1.32.0", False),
            ("win32", "AMD64", "1.32.0", False),
            ("linux", "x86_64", "1.32.0", False),
            ("linux", "aarch64", "1.32.0", False),
        )
        intel_dependencies = {"coloredlogs", "humanfriendly", "sympy", "mpmath"}
        for system, machine, version, needs_intel in targets:
            environment = {"sys_platform": system, "platform_machine": machine}
            selected = [requirement for requirement, _ in entries
                        if requirement.marker is None or requirement.marker.evaluate(environment)]
            runtimes = [item for item in selected if item.name == "onnxruntime"]
            names = {item.name for item in selected}
            with self.subTest(system=system, machine=machine):
                self.assertEqual(len(runtimes), 1)
                self.assertEqual(str(runtimes[0].specifier), f"=={version}")
                self.assertEqual(intel_dependencies & names, intel_dependencies if needs_intel else set())

    def test_remote_kokoro_smoke_requires_explicit_dispatch(self):
        workflow = (ROOT / ".github" / "workflows" / "smoke.yml").read_text(encoding="utf-8")
        input_block = re.search(r"(?ms)^      kokoro:\n(.*?)(?=^ {6}\S|^\S)", workflow)
        job = re.search(r"(?ms)^  kokoro:\n(.*?)(?=^  \S|\Z)", workflow)
        self.assertIsNotNone(input_block)
        self.assertIsNotNone(job)
        self.assertRegex(input_block.group(1), r"(?m)^        default: false\s*$")
        self.assertRegex(job.group(1),
                         r"(?m)^    if: github\.event_name == 'workflow_dispatch' && inputs\.kokoro\s*$")
        self.assertRegex(job.group(1), r"(?m)^        os: \[ubuntu-latest, macos-15-intel\]\s*$")
        self.assertIn("runs-on: ${{ matrix.os }}", job.group(1))
        self.assertRegex(job.group(1), r"(?m)^        if: matrix\.os == 'macos-15-intel'\s*$")
        self.assertIn("onnxruntime.__version__ == '1.23.2'", job.group(1))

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


class KokoroPronunciation(unittest.TestCase):
    def test_espeak_ipa_maps_to_misaki_tokens(self):
        self.assertEqual(assets.misaki_from_espeak("bˈa^ɪ wˈɔːtɚ ɡˈo^ʊ d^ʒˈʌst"), "bˈI wˈɔtəɹ ɡˈO ʤˈʌst")
        self.assertEqual(assets.misaki_from_espeak("bˈɛɾɚ ʔˈe^ɪ t^ʃˈɔ^ɪs"), "bˈɛTəɹ tˈA ʧˈYs")
        self.assertEqual(assets.misaki_from_espeak("həlˈə^ʊ wˈɜːld", british=True), "həlˈQ wˈɜːld")

    def test_british_square_and_near_keep_their_own_vowels(self):
        self.assertEqual(assets.misaki_from_espeak("skwˈe^ə nˈi^ə fˈe^ɪs", british=True),
                         "skwˈɛː nˈɪə fˈAs")

    def test_dotted_initials_are_one_word_without_losing_real_stops(self):
        for text, expected in (
            ("The U.S. API shows 3.14 on api.example.org.", "The US API shows 3.14 on api.example.org."),
            ("N.A.S.A. launched from the U.S. Then it returned.", "NASA launched from the US. Then it returned."),
            ("From the U.S. NASA sent a reply.", "From the US. NASA sent a reply."),
            ("U.K.\nCatalog", "UK. Catalog"),
            ("Is it the U.K.?", "Is it the UK?"),
            ("A U.S.-based team.", "A US-based team."),
        ):
            with self.subTest(text=text):
                espeak = mock.Mock(return_value="t")
                assets.english_phonemes(text, espeak=espeak)
                espeak.assert_called_once_with(expected, False)

    def test_dotted_initials_honor_lexicon_and_keep_sentence_punctuation(self):
        for key in ("US", "U.S", "U.S."):
            with self.subTest(key=key):
                espeak = mock.Mock(return_value="t")
                actual = assets.english_phonemes("U.S. maps from the U.S.", lexicon={key: "jˈuɛs"},
                                                 espeak=espeak)
                espeak.assert_called_once_with("maps from the", False)
                self.assertEqual(actual, "jˈuɛs t jˈuɛs.")

    def test_synthesis_keeps_model_spacing_and_overlaps_only_beyond_the_phoneme_limit(self):
        config = types.SimpleNamespace(MAX_PHONEME_LENGTH=9)
        for voice, british, lang, count, overlap in (
            ("af_heart", False, "en-us", 1, False),
            ("bm_george", True, "en-gb", 4, False),
            ("bm_george", True, "en-gb", 5, True),
        ):
            with self.subTest(voice=voice, count=count), mock.patch.dict(sys.modules, {"kokoro_onnx.config": config}):
                espeak = mock.Mock(return_value="t" * count + ".")
                engine = mock.Mock()
                with mock.patch.object(assets, "_espeak", espeak):
                    audio = assets.synthesize_english(engine, "Orbit, go.", voice, speed=1.15,
                                                      lexicon={"Orbit": "ˈɔ"})
                espeak.assert_called_once_with("go.", british)
                engine.create.assert_called_once_with("ˈɔ, " + "t" * count + ".", voice=voice, lang=lang,
                                                      speed=1.15, is_phonemes=True, sentence_pause=0.0,
                                                      clause_pause=0.0, continuous=overlap)
                self.assertIs(audio, engine.create.return_value)

    def test_lexicon_overrides_words_and_keeps_sentence_context(self):
        calls = []

        def espeak(text, british):
            calls.append(text)
            return " ".join("tˈe^ɪ" for _ in text.split())

        result = assets.english_phonemes('Jeremy Latcham, runs "DC" now.', lexicon={"latcham": "lˈæʧəm"},
                                         espeak=espeak)
        self.assertEqual(calls, ["Jeremy", 'runs "DC" now.'])
        self.assertEqual(result, "tˈA lˈæʧəm, tˈA tˈA tˈA")
        self.assertEqual(len(result.split()), 5)

    def test_lexicon_rejects_unsupported_or_multiword_entries(self):
        for spoken in ("lˈæt^ʃəm", "lˈæ ʧəm", "", "wˈɔːtɚ"):
            with self.assertRaises(ValueError):
                assets.english_phonemes("Latcham", lexicon={"Latcham": spoken}, espeak=lambda *_: "")


if __name__ == "__main__":
    unittest.main()
