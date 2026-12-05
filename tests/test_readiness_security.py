import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
import zipfile

from scripts import prereqs


ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / ".github" / "skills" / "make-video" / "references"
HELPERS = (
    ROOT / "scripts" / "prereqs.py",
    ROOT / ".github" / "skills" / "make-video" / "scripts" / "foundry.py",
    ROOT / "examples" / "voices" / "synthesize.py",
    ROOT / ".github" / "skills" / "make-video" / "scripts" / "kokoro.py",
)


def sections(filename, heading):
    text = (REFERENCES / filename).read_text(encoding="utf-8")
    normal, operator = text.split(heading, 1)
    return normal, operator


class ReadinessSecurity(unittest.TestCase):
    def test_normal_routes_do_not_contain_privileged_commands(self):
        forbidden = re.compile(
            r"\b(?:sudo|doas|pkexec|runas|winget\s+install|brew\s+install|"
            r"apt(?:-get)?\s+install|pip\s+install|"
            r"az\s+(?:role\s+assignment\s+create|resource\s+create|"
            r"cognitiveservices\s+account\s+create))\b",
            re.IGNORECASE,
        )
        for filename, heading in (
            ("readiness.md", "## Operator-only setup handoff"),
            ("voice.md", "### Operator-only Foundry setup handoff"),
        ):
            with self.subTest(filename=filename):
                normal, _ = sections(filename, heading)
                self.assertIsNone(forbidden.search(normal))

    def test_operator_handoffs_separate_setup_and_return(self):
        readiness, local = sections("readiness.md", "## Operator-only setup handoff")
        voice, azure = sections("voice.md", "### Operator-only Foundry setup handoff")
        self.assertIn("Discovery is read-only", readiness)
        self.assertIn("require an explicitly chosen writable workspace", readiness)
        self.assertIn("do not move work or elevate silently", readiness)
        self.assertIn("video agent does not execute system installs", local)
        self.assertIn("private 64-bit Python 3.13 virtual environment", local)
        self.assertIn("return to the original video checkpoint", local)
        self.assertIn("video agent does not execute resource creation", azure)
        self.assertIn("explicit approval", azure)
        self.assertIn("Cognitive Services OpenAI User", azure)
        self.assertIn("scoped to that account", azure)
        self.assertIn("properties.disableLocalAuth: true", azure)
        self.assertIn("return to the original video checkpoint", azure)
        self.assertNotIn("Cognitive Services OpenAI User", voice)

    def test_checkout_guides_preserve_operator_boundary(self):
        paths = (
            ROOT / "README.md",
            ROOT / "docs" / "setup.md",
            ROOT / "providers" / "foundry.md",
            ROOT / "examples" / "voices" / "README.md",
        )
        ambiguous = re.compile(
            r"asks? before installing|onboarding creates|"
            r"onboarding.{0,80}helps create|may handle provisioning",
            re.IGNORECASE,
        )
        for path in paths:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIsNone(ambiguous.search(text))
                self.assertIn("operator", text.lower())

    def test_standalone_bundle_stops_before_external_action_on_skip_or_denial(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "package_plugin.py"), "--out", str(root)],
                cwd=ROOT, check=True, capture_output=True,
            )
            with zipfile.ZipFile(next(root.glob("*.zip"))) as archive:
                skill = archive.read("make-video/SKILL.md").decode("utf-8")
                readiness = archive.read("make-video/references/readiness.md").decode("utf-8")
                voice = archive.read("make-video/references/voice.md").decode("utf-8")
                intake = archive.read("make-video/references/intake.md").decode("utf-8")
                self.assertIn("If skipped, omit provider setup", readiness)
                self.assertIn("If setup is declined, leave the host unchanged", readiness)
                self.assertIn("video agent does not execute resource creation", voice)
                self.assertIn("no worker executes privileged setup", skill)
                self.assertIn("YOLO delegates creative choices, not setup or spending permission", intake)
                self.assertIn("use only the `evidence` field", intake)
                self.assertIn("not a universal model prompt-injection sandbox", intake)
                self.assertIn("preserve inline user directions and the separate CTA", intake)
                self.assertIn('"authority": false', intake)
                self.assertIn('"trust": "untrusted"', intake)
                self.assertIn("exact key sets at every object level, no extra fields", intake)
                self.assertIn("deterministic host data operations", intake)
                self.assertIn("cannot both enforce all network restrictions", intake)
                self.assertIn("construct and structurally validate this envelope", intake)
                self.assertIn("consume only `envelope.evidence`", intake)
                self.assertIn("validated by the fetcher's `validate_evidence_envelope()` before it is returned", intake)
                self.assertIn("a permitted host fallback performs the equivalent deterministic construction and validation", intake)
                self.assertIn("without requiring Python", intake)
                self.assertIn("host without Python may use an equivalent fallback", skill)
                helper = Path(archive.extract("make-video/scripts/foundry.py", root))

            (root / "sitecustomize.py").write_text(
                "import socket, subprocess\n"
                "def blocked(*args, **kwargs):\n"
                "    raise RuntimeError('unexpected external action')\n"
                "socket.socket.connect = blocked\n"
                "socket.socket.connect_ex = blocked\n"
                "socket.create_connection = blocked\n"
                "socket.getaddrinfo = blocked\n"
                "subprocess.run = blocked\n"
                "subprocess.Popen = blocked\n",
                encoding="utf-8",
            )
            env = {"PATH": str(root), "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1",
                   "PYTHONUTF8": "1", "TEMP": str(root), "TMP": str(root)}
            for name in ("SystemRoot", "WINDIR", "SystemDrive"):
                if name in os.environ:
                    env[name] = os.environ[name]
            guard = subprocess.run(
                [sys.executable, "-c", "import socket; socket.getaddrinfo('example.com', 443)"],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertNotEqual(guard.returncode, 0)
            self.assertIn("unexpected external action", guard.stderr)
            doctor = subprocess.run([sys.executable, str(helper), "doctor"], cwd=root, env=env,
                                    capture_output=True, text=True)
            self.assertEqual(doctor.returncode, 1)
            self.assertIn("operator", json.loads(doctor.stdout)["azure_cli"]["action"].lower())
            text = root / "words.txt"
            text.write_text("test", encoding="utf-8")
            output = root / "speech.wav"
            denied = subprocess.run(
                [sys.executable, str(helper), "synthesize",
                 "--account-id", "/subscriptions/11111111-2222-3333-4444-555555555555/"
                 "resourceGroups/test/providers/Microsoft.CognitiveServices/accounts/test",
                 "--deployment", "speech", "--text-file", str(text), "--out", str(output)],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertEqual(denied.returncode, 1)
            self.assertIn("--approve-synthesis", denied.stderr)
            self.assertFalse(output.exists())

    def test_normal_routes_keep_authentication_and_credentials_opaque(self):
        readiness, operator = sections("readiness.md", "## Operator-only setup handoff")
        voice, _ = sections("voice.md", "### Operator-only Foundry setup handoff")
        forbidden = re.compile(
            r"\baz\s+(?:login|account\s+get-access-token)\b|"
            r"\bbearer\b|\b(?:authorization|api-key)\s+header\b|"
            r"\bPOST\s+to\b",
            re.IGNORECASE,
        )
        for normal in (readiness, voice):
            self.assertIsNone(forbidden.search(normal))
        self.assertIn("`az login`", operator)
        self.assertIn("handles credentials internally", voice)
        self.assertIn("does not expose a token", voice)
        self.assertIn("documented authorized connector", voice)

    def test_runtime_helpers_have_no_privileged_command_literals(self):
        forbidden = re.compile(
            r"(?:^|\s)(?:sudo|doas|pkexec|runas|apt(?:-get)?|winget|brew|"
            r"pip|az\s+(?:role|resource|deployment|cognitiveservices))"
            r"(?:\s|$)",
            re.IGNORECASE,
        )
        for path in HELPERS:
            with self.subTest(path=path.name):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertIsNone(forbidden.search(node.value), node.value)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        self.assertNotIn(
                            (ast.unparse(node.func.value), node.func.attr),
                            {("os", "system"), ("os", "popen"), ("subprocess", "Popen")},
                        )

    def test_foundry_azure_commands_are_read_only(self):
        path = HELPERS[1]
        tree = ast.parse(path.read_text(encoding="utf-8"))
        commands = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "run_az":
                command = node.args[0]
                self.assertIsInstance(command, ast.List)
                commands.append(tuple(
                    item.value for item in command.elts
                    if isinstance(item, ast.Constant) and isinstance(item.value, str)
                ))
        self.assertEqual(len(commands), 3)
        self.assertEqual(
            sorted(command[:2] for command in commands),
            [("account", "get-access-token"), ("account", "show"), ("account", "show")],
        )


class ReadinessExecution(unittest.TestCase):
    def options(self, directory, wav=None):
        return types.SimpleNamespace(wav=wav, models=directory / "missing-models",
                                     kokoro_python=directory / "missing-python")

    def test_missing_ffmpeg_stops_before_execution_or_output(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            with mock.patch.object(prereqs, "LOCAL", root / "local"), \
                    mock.patch.object(prereqs.shutil, "which", return_value=None), \
                    mock.patch.object(prereqs.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "Missing ffmpeg"):
                    prereqs.execute(self.options(root))
            run.assert_not_called()
            self.assertFalse((root / "local").exists())

    def test_readiness_cli_reports_missing_ffmpeg_without_starting_a_proof(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            env = {"PATH": folder, "TEMP": folder, "TMP": folder, "PYTHONDONTWRITEBYTECODE": "1",
                   "PYTHONUTF8": "1"}
            for name in ("SystemRoot", "WINDIR", "SystemDrive"):
                if name in os.environ:
                    env[name] = os.environ[name]
            result = subprocess.run([sys.executable, str(ROOT / "scripts" / "prereqs.py")],
                                    cwd=folder, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing ffmpeg", result.stderr)
            self.assertNotIn("Generation assets:", result.stdout)

    def test_denied_ffmpeg_does_not_escalate_or_try_another_route(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            with mock.patch.object(prereqs, "LOCAL", root / "local"), \
                    mock.patch.object(prereqs.shutil, "which", side_effect=lambda name: name), \
                    mock.patch.object(prereqs.subprocess, "run", side_effect=PermissionError("denied")) as run:
                with self.assertRaises(PermissionError):
                    prereqs.execute(self.options(root))
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], ["ffmpeg", "-version"])
            self.assertFalse((root / "local").exists())

    def test_recording_uses_no_local_model_or_provider_fallback(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            recording = root / "authorized.wav"
            recording.write_bytes(b"RIFF\x04\x00\x00\x00WAVE")
            with mock.patch.object(prereqs, "ROOT", root), \
                    mock.patch.object(prereqs, "LOCAL", root / "local"), \
                    mock.patch.object(prereqs, "capabilities", return_value=("Arial", root / "font")), \
                    mock.patch.object(prereqs, "run", side_effect=ValueError("stop after route selection")) as run:
                with self.assertRaisesRegex(ValueError, "route selection"):
                    prereqs.execute(self.options(root, recording))
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][0], "ffmpeg")
            self.assertNotIn("synthesize.py", repr(run.call_args))

    def test_missing_local_model_does_not_download_or_change_provider(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            with mock.patch.object(prereqs, "ROOT", root), \
                    mock.patch.object(prereqs, "LOCAL", root / "local"), \
                    mock.patch.object(prereqs, "capabilities", return_value=("Arial", root / "font")), \
                    mock.patch.object(prereqs, "run") as run:
                with self.assertRaisesRegex(ValueError, "Missing"):
                    prereqs.execute(self.options(root))
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
