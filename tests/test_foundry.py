import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest import mock
import urllib.error
import urllib.request
import uuid
import wave


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".github" / "skills" / "make-video" / "scripts" / "foundry.py"
VOICE_INSTRUCTIONS = ROOT / ".github" / "skills" / "make-video" / "references" / "voice.md"
spec = importlib.util.spec_from_file_location("foundry", HELPER)
foundry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(foundry)

SUBSCRIPTION = "11111111-2222-3333-4444-555555555555"
ACCOUNT = (f"/subscriptions/{SUBSCRIPTION}/resourceGroups/test-rg/"
           "providers/Microsoft.CognitiveServices/accounts/test-account")
DEPLOYMENT = "speech-test"
ENDPOINT = "https://test-account.openai.azure.com"
SECRET = "private-token-must-not-leak"


def completed(value=None, code=0, stdout=None):
    return subprocess.CompletedProcess(
        ["az"], code, json.dumps(value) if stdout is None else stdout, SECRET
    )


def account():
    return {
        "id": ACCOUNT, "location": "eastus2",
        "properties": {"disableLocalAuth": True,
                       "endpoints": {"OpenAI Language Model Instance API": ENDPOINT + "/"}},
    }


def deployment():
    return {
        "id": ACCOUNT + "/deployments/" + DEPLOYMENT,
        "properties": {"provisioningState": "Succeeded",
                       "model": {"name": "gpt-4o-mini-tts", "version": "2025-03-20"}},
    }


def wav_bytes(blocks=30):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x01\x00\x02\x00" * blocks)
    data = buffer.getvalue() + b"JUNK\x04\x00\x00\x00test"
    return data[:4] + (len(data) - 8).to_bytes(4, "little") + data[8:]


class VoiceInstructions(unittest.TestCase):
    def test_hosted_synthesis_uses_opaque_credentials_not_manual_request_recipes(self):
        instructions = VOICE_INSTRUCTIONS.read_text(encoding="utf-8")
        for pattern in (
            r"(?i)\baz\s+account\s+get-access-token\b",
            r"(?i)\bobtain\s+(?:a\s+)?(?:short-lived\s+)?(?:bearer\s+)?token\b",
            r"(?i)\b(?:authorization|api-key)`?\s*:\s*(?:bearer\s+)?[<{a-z0-9]",
            r"(?i)\b(?:bearer|api-key)`?\s+(?:authorization\s+)?header\b",
            r"(?i)\b(?:curl|invoke-restmethod|requests\.post)\b",
            r"(?i)\bPOST\s+to\s+`?/openai/",
        ):
            with self.subTest(pattern=pattern):
                self.assertNotRegex(instructions, pattern)
        self.assertIn("[Foundry helper](../scripts/foundry.py)", instructions)
        self.assertIn("handles credentials internally", instructions)


class FoundryHelper(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / "out" / ("foundry-test-" + uuid.uuid4().hex)
        self.folder.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.folder)
        self.text_file = self.folder / "text.txt"
        self.text = "  Hello, café!\r\nSecond line.\n"
        self.text_file.write_bytes(self.text.encode("utf-8"))
        self.output = self.folder / "speech.wav"
        self.which = mock.patch.object(foundry.shutil, "which", return_value="az").start()
        self.run = mock.patch.object(foundry.subprocess, "run").start()
        self.build_opener = mock.patch.object(foundry.urllib.request, "build_opener").start()
        self.addCleanup(mock.patch.stopall)
        self.run.side_effect = [
            completed(account()), completed(deployment()), completed(stdout=SECRET + "\n")
        ]
        self.response = self.build_opener.return_value.open.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = wav_bytes()

    def command(self, name="synthesize", approved=True, extra=()):
        args = [name, "--account-id", ACCOUNT, "--deployment", DEPLOYMENT]
        if name == "synthesize":
            args += ["--voice", "alloy", "--text-file", str(self.text_file),
                     "--out", str(self.output)]
            if approved:
                args.append("--approve-synthesis")
        return args + list(extra)

    def invoke(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = foundry.main(args)
        self.assertNotIn(SECRET, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def assert_no_requests(self):
        self.run.assert_not_called()
        self.build_opener.assert_not_called()

    def test_import_and_help_are_offline_without_cli(self):
        self.which.return_value = None
        spec.loader.exec_module(foundry)
        for args in (["--help"], ["doctor", "--help"], ["check", "--help"],
                     ["synthesize", "--help"]):
            with self.subTest(args=args), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    foundry.main(args)
                self.assertEqual(result.exception.code, 0)
        self.which.assert_not_called()
        self.assert_no_requests()

    def test_doctor_missing_cli_and_optional_render_tools_are_not_audio_requirements(self):
        self.which.return_value = None
        code, out, err = self.invoke(["doctor", "--render-tools"])
        report = json.loads(out)
        self.assertEqual(code, 1)
        self.assertFalse(report["azure_cli"]["available"])
        self.assertIn("operator", report["azure_cli"]["action"])
        self.assertFalse(report["optional_video_render_tools"]["required_for_foundry_audio"])
        self.assertEqual(err, "")
        self.assert_no_requests()

    def test_doctor_reports_missing_and_cached_public_cloud_sessions(self):
        self.which.side_effect = lambda name: "az" if name == "az" else None
        cases = [
            (completed(code=1, stdout=SECRET), False, 1),
            (completed({}), False, 1),
            (completed({"id": SUBSCRIPTION, "environmentName": "AzureCloud"}), True, 0),
            (completed({"id": SUBSCRIPTION, "environmentName": "AzureUSGovernment"}), True, 1),
        ]
        for result, present, expected in cases:
            with self.subTest(present=present, expected=expected):
                self.run.reset_mock(side_effect=True)
                self.run.return_value = result
                code, out, _ = self.invoke(["doctor", "--render-tools"])
                report = json.loads(out)
                self.assertEqual(code, expected)
                self.assertEqual(report["azure_cli"]["session_present"], present)
                self.assertFalse(report["optional_video_render_tools"]["ffmpeg"])
                self.assertFalse(report["optional_video_render_tools"]["ffprobe"])
                args = self.run.call_args.args[0]
                self.assertEqual(args[1:3], ["account", "show"])
                self.assertEqual(self.run.call_args.kwargs["stdin"], subprocess.DEVNULL)
                self.assertEqual(self.run.call_count, 1)
                self.build_opener.assert_not_called()

    def test_doctor_permission_denial_does_not_retry_or_install(self):
        self.run.side_effect = PermissionError("synthetic execution denial")
        code, out, _ = self.invoke(["doctor"])
        self.assertEqual(code, 1)
        self.assertIn("operator", json.loads(out)["azure_cli"]["action"].lower())
        self.assertEqual(self.run.call_count, 1)
        self.assertEqual(self.run.call_args.args[0][1:3], ["account", "show"])
        self.build_opener.assert_not_called()

    def test_check_reads_only_exact_account_and_intended_deployment(self):
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(report["account"], {
            "location": "eastus2", "disableLocalAuth": True, "endpoint": ENDPOINT,
        })
        self.assertEqual(report["deployment"], {
            "name": DEPLOYMENT, "model": "gpt-4o-mini-tts",
            "version": "2025-03-20", "state": "Succeeded",
        })
        self.assertFalse(report["inference_tested"])
        self.assertEqual(self.run.call_count, 2)
        for call, resource in zip(self.run.call_args_list, [ACCOUNT, ACCOUNT + "/deployments/" + DEPLOYMENT]):
            args = call.args[0]
            self.assertEqual(args[1:4], ["rest", "--method", "GET"])
            self.assertEqual(args[args.index("--url") + 1],
                             "https://management.azure.com" + resource + "?api-version=2024-10-01")
            self.assertEqual(args[args.index("--subscription") + 1], SUBSCRIPTION)
        self.build_opener.assert_not_called()

    def test_missing_deployment_keeps_account_inspection_and_reports_setup_needed(self):
        self.run.side_effect = [completed(account()), completed(code=1, stdout=SECRET)]
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["account"]["endpoint"], ENDPOINT)
        self.assertIn("Setup needed", err)
        self.assertIn("deployment", err)
        self.assertEqual(self.run.call_count, 2)
        self.build_opener.assert_not_called()

    def test_synthesis_gates_invalid_local_inputs_before_authentication(self):
        for case in ("denied", "empty", "missing", "existing", "missing_parent"):
            with self.subTest(case=case):
                self.text_file.write_bytes(self.text.encode("utf-8"))
                self.output = self.folder / "speech.wav"
                if case == "empty":
                    self.text_file.write_text(" \n\t", encoding="utf-8")
                elif case == "missing":
                    self.text_file.unlink()
                elif case == "existing":
                    self.output.write_bytes(b"keep")
                elif case == "missing_parent":
                    self.output = self.folder / "not-created" / "speech.wav"
                code, _, _ = self.invoke(self.command(approved=case != "denied"))
                self.assertEqual(code, 1)
                self.assert_no_requests()
                if case == "existing":
                    self.assertEqual(self.output.read_bytes(), b"keep")
                    self.output.unlink()
                else:
                    self.assertFalse(self.output.exists())

    def test_denied_output_permission_prevents_authentication_and_spending(self):
        open_file = Path.open

        def deny_output(path, *args, **kwargs):
            if path == self.output and args and args[0] == "x+b":
                raise PermissionError("synthetic write denial")
            return open_file(path, *args, **kwargs)

        for args in (self.command(), self.key_command()):
            with self.subTest(auth=args[1]), mock.patch.object(Path, "open", deny_output), \
                    mock.patch.object(foundry, "read_api_key") as read_key:
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertIn("Nothing was requested", err)
                read_key.assert_not_called()
                self.assert_no_requests()
                self.assertFalse(self.output.exists())

    def test_partial_output_write_is_removed_without_retry(self):
        open_file = Path.open

        class ShortWriter:
            def __init__(self, file):
                self.file = file

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.file.close()

            def fileno(self):
                return self.file.fileno()

            def write(self, data):
                return self.file.write(data[:4])

        def shorten_output(path, *args, **kwargs):
            file = open_file(path, *args, **kwargs)
            return ShortWriter(file) if path == self.output and args and args[0] == "x+b" else file

        with mock.patch.object(Path, "open", shorten_output):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("usage", err)
        self.assertEqual(self.run.call_count, 3)
        self.build_opener.return_value.open.assert_called_once()
        self.assertFalse(self.output.exists())

    def test_write_failure_preserves_a_competing_writers_content(self):
        open_file = Path.open
        destination = self.output
        replacement = b"another writer"

        class FailingWriter:
            def __init__(self, file):
                self.file = file

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.file.close()

            def fileno(self):
                return self.file.fileno()

            def write(self, data):
                self.file.write(data[:4])
                destination.write_bytes(replacement)
                raise OSError("synthetic write failure")

        def intercept_output(path, *args, **kwargs):
            file = open_file(path, *args, **kwargs)
            return FailingWriter(file) if path == destination and args and args[0] == "x+b" else file

        with mock.patch.object(Path, "open", intercept_output):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("usage", err)
        self.assertEqual(destination.read_bytes(), replacement)
        self.build_opener.return_value.open.assert_called_once()

    def test_output_modified_during_write_is_not_reported_as_success(self):
        open_file = Path.open
        destination = self.output
        replacement = b""

        class InterferingWriter:
            def __init__(self, file):
                self.file = file

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.file.close()

            def fileno(self):
                return self.file.fileno()

            def seek(self, offset):
                return self.file.seek(offset)

            def read(self, size=-1):
                return self.file.read(size)

            def write(self, data):
                count = self.file.write(data)
                destination.write_bytes(replacement)
                return count

        def intercept_output(path, *args, **kwargs):
            file = open_file(path, *args, **kwargs)
            return InterferingWriter(file) if path == destination and args and args[0] == "x+b" else file

        large_wav = wav_bytes(20000)
        cases = (
            (wav_bytes(), b"another writer"),
            (wav_bytes(), b"x" * len(wav_bytes())),
            (large_wav, large_wav[:-1] + b"X"),
        )
        for data, replacement in cases:
            with self.subTest(length=len(replacement), response_length=len(data)):
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.build_opener.reset_mock()
                self.response.read.return_value = data
                with mock.patch.object(Path, "open", intercept_output):
                    code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("changed", err)
                self.assertEqual(self.output.read_bytes(), replacement)
                self.build_opener.return_value.open.assert_called_once()
                self.output.unlink()

    def test_synthesis_saves_wav_larger_than_a_readback_chunk(self):
        data = wav_bytes(20000)
        self.response.read.return_value = data
        code, _, err = self.invoke(self.command())
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.output.read_bytes(), data)
        self.build_opener.return_value.open.assert_called_once()

    def test_missing_cli_and_denied_access_refer_setup_to_operator(self):
        self.which.return_value = None
        code, out, _ = self.invoke(["doctor"])
        self.assertEqual(code, 1)
        self.assertIn("operator", json.loads(out)["azure_cli"]["action"].lower())
        self.assert_no_requests()

        for auth in ("entra", "key"):
            for status in (401, 403):
                with self.subTest(auth=auth, status=status):
                    message = foundry.http_failure(status, auth)
                    self.assertNotRegex(message, r"(?i)run az login|use microsoft entra id|changing account settings")
                    if status == 403:
                        self.assertIn("operator", message.lower())

    def test_denied_account_read_does_not_try_setup_or_key_fallback(self):
        self.run.side_effect = [completed(code=1, stdout=SECRET)]
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("account", err.lower())
        self.assertEqual(self.run.call_count, 1)
        self.assertEqual(self.run.call_args.args[0][1:4], ["rest", "--method", "GET"])
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_synthesis_sends_bearer_exact_text_and_preserves_complete_wav(self):
        code, out, err = self.invoke(self.command(extra=("--api-version", "2025-04-01-preview")))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Saved validated WAV", out)
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.assertEqual(self.run.call_count, 3)
        token_args = self.run.call_args.args[0]
        self.assertEqual(token_args[1:], [
            "account", "get-access-token", "--subscription", SUBSCRIPTION,
            "--resource", "https://cognitiveservices.azure.com", "--query", "accessToken",
            "-o", "tsv", "--only-show-errors",
        ])
        self.assertNotIn(SECRET, repr(self.run.call_args_list))
        request = self.build_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, ENDPOINT + "/openai/deployments/" + DEPLOYMENT
                         + "/audio/speech?api-version=2025-04-01-preview")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + SECRET)
        self.assertEqual(json.loads(request.data), {
            "model": DEPLOYMENT, "voice": "alloy", "input": self.text, "response_format": "wav",
        })
        self.assertIsInstance(self.build_opener.call_args.args[0], foundry.NoRedirect)
        self.build_opener.return_value.open.assert_called_once()

    def key_command(self, endpoint=ENDPOINT, extra=()):
        args = ["synthesize", "--auth", "key", "--deployment", DEPLOYMENT, "--voice", "alloy",
                "--text-file", str(self.text_file), "--out", str(self.output), "--approve-synthesis"]
        if endpoint is not None:
            args += ["--endpoint", endpoint]
        return args + list(extra)

    def test_key_auth_sends_environment_key_to_trusted_endpoint_without_azure_cli(self):
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, out, err = self.invoke(self.key_command())
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Saved validated WAV", out)
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.run.assert_not_called()
        request = self.build_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, ENDPOINT + "/openai/deployments/" + DEPLOYMENT
                         + "/audio/speech?api-version=" + foundry.SPEECH_VERSION)
        self.assertEqual(request.get_header("Api-key"), SECRET)
        self.assertIsNone(request.get_header("Authorization"))
        self.assertEqual(json.loads(request.data)["input"], self.text)
        self.assertIsInstance(self.build_opener.call_args.args[0], foundry.NoRedirect)

    def test_key_auth_rejects_missing_key_untrusted_endpoint_and_mixed_auth_before_requests(self):
        cases = [
            ({}, self.key_command()),
            ({foundry.KEY_ENV: "too-short"}, self.key_command()),
            ({foundry.KEY_ENV: SECRET + "\nheader"}, self.key_command()),
            ({foundry.KEY_ENV: SECRET}, self.key_command(endpoint="https://evil.example")),
            ({foundry.KEY_ENV: SECRET}, self.key_command(endpoint=None)),
            ({foundry.KEY_ENV: SECRET}, self.key_command(extra=("--account-id", ACCOUNT))),
            ({foundry.KEY_ENV: SECRET}, self.key_command(extra=("--api-key-env", "BAD-NAME"))),
            ({foundry.KEY_ENV: SECRET}, self.command(extra=("--endpoint", ENDPOINT))),
        ]
        for index, (env, args) in enumerate(cases):
            with self.subTest(case=index), mock.patch.dict(foundry.os.environ, env):
                if not env:
                    foundry.os.environ.pop(foundry.KEY_ENV, None)
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertTrue(err)
                self.assert_no_requests()
                self.assertFalse(self.output.exists())

    def test_key_auth_http_errors_explain_key_auth_without_leaking(self):
        for status, hint in ((401, "API key"), (403, "Key authentication")):
            with self.subTest(status=status), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
                    ENDPOINT, status, SECRET, {}, io.BytesIO(SECRET.encode())
                )
                code, _, err = self.invoke(self.key_command())
                self.assertEqual(code, 1)
                self.assertIn(hint, err)
                self.run.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_doctor_key_auth_reports_variable_presence_without_value_or_cli_session(self):
        for present in (True, False):
            with self.subTest(present=present), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                if not present:
                    foundry.os.environ.pop(foundry.KEY_ENV)
                code, out, _ = self.invoke(["doctor", "--auth", "key"])
                report = json.loads(out)
                self.assertEqual(code, 0 if present else 1)
                self.assertEqual(report["api_key"]["present"], present)
                self.assertFalse(report["azure_cli"]["required_for_key_auth"])
                self.assert_no_requests()

    def test_wrong_model_or_unsuccessful_deployment_never_requests_inference_token(self):
        for field, value in (("name", "tts"), ("version", ""), ("state", "Creating")):
            with self.subTest(field=field):
                target = deployment()
                if field == "state":
                    target["properties"]["provisioningState"] = value
                else:
                    target["properties"]["model"][field] = value
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [completed(account()), completed(target)]
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("Setup needed", err)
                self.assertEqual(self.run.call_count, 2)
                self.build_opener.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_untrusted_endpoints_are_rejected_before_deployment_or_token(self):
        endpoints = [
            "https://evil.example", "http://test-account.openai.azure.com",
            ENDPOINT + ".evil.example", ENDPOINT + ":443", ENDPOINT + "/openai",
            ENDPOINT + "?token=1", ENDPOINT + "#fragment",
            "https://user:password@test-account.openai.azure.com", ENDPOINT + "\n",
        ]
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                metadata = account()
                metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = endpoint
                metadata["properties"]["customSubDomainName"] = "test-account"
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [completed(metadata)]
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("untrusted", err)
                self.assertEqual(self.run.call_count, 1)
                self.build_opener.assert_not_called()

    def test_endpoint_can_be_derived_from_validated_arm_custom_subdomain(self):
        metadata = account()
        metadata["properties"].pop("endpoints")
        metadata["properties"]["customSubDomainName"] = "test-account"
        self.run.side_effect = [completed(metadata), completed(deployment())]
        code, out, _ = self.invoke(self.command("check"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["account"]["endpoint"], ENDPOINT)
        self.build_opener.assert_not_called()

    def test_malformed_account_ids_and_wrong_returned_resource_fail_closed(self):
        for bad_id in (ACCOUNT + "/deployments/other", ACCOUNT + "?x=y",
                       ACCOUNT.replace(SUBSCRIPTION, "not-a-uuid"), "https://evil.example"):
            with self.subTest(account=bad_id):
                code, _, _ = self.invoke(self.command("check", extra=("--account-id", bad_id)))
                self.assertEqual(code, 1)
                self.assert_no_requests()
        metadata = account()
        metadata["id"] = ACCOUNT + "-other"
        self.run.side_effect = [completed(metadata)]
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("different", err)
        self.assertEqual(self.run.call_count, 1)
        self.build_opener.assert_not_called()

    def test_token_failures_never_expose_captured_output_or_exception_text(self):
        errors = [
            completed(code=1, stdout=SECRET),
            subprocess.CalledProcessError(1, ["az", SECRET], output=SECRET, stderr=SECRET),
            subprocess.TimeoutExpired(["az", SECRET], 90, output=SECRET, stderr=SECRET),
            completed(stdout=""),
            completed(stdout=SECRET + "\ninvalid-header"),
        ]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.run.side_effect = [completed(account()), completed(deployment()), error]
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("operator", err)
                self.build_opener.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_entra_failure_never_falls_back_to_available_key(self):
        self.run.side_effect = [
            completed(account()), completed(deployment()), completed(code=1, stdout=SECRET)
        ]
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, out, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("operator", err)
        self.assertNotIn(SECRET, out + err + repr(self.run.call_args_list))
        self.assertEqual(self.run.call_count, 3)
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_entra_inference_denial_does_not_fall_back_to_available_key(self):
        self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
            ENDPOINT, 403, "denied", {}, io.BytesIO()
        )
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("operator", err)
        self.assertEqual(self.run.call_count, 3)
        self.build_opener.return_value.open.assert_called_once()
        request = self.build_opener.return_value.open.call_args.args[0]
        self.assertIsNotNone(request.get_header("Authorization"))
        self.assertIsNone(request.get_header("Api-key"))
        self.assertFalse(self.output.exists())

    def test_key_http_error_does_not_read_or_expose_response_body(self):
        body = io.BytesIO(SECRET.encode())
        body.read = mock.Mock(wraps=body.read)
        self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
            ENDPOINT, 401, SECRET, {"api-key": SECRET}, body
        )
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, out, err = self.invoke(self.key_command())
        self.assertEqual(code, 1)
        self.assertNotIn(SECRET, out + err)
        body.read.assert_not_called()
        self.assertTrue(body.closed)
        self.run.assert_not_called()
        self.build_opener.return_value.open.assert_called_once()
        self.assertFalse(self.output.exists())

    def test_http_and_connection_errors_are_actionable_and_do_not_leak_or_retry(self):
        for status, hint in ((401, "audience"), (403, "role"), (404, "deployment"),
                             (429, "quota"), (500, "availability"), (302, "redirect")):
            with self.subTest(status=status):
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.build_opener.return_value.open.reset_mock()
                body = io.BytesIO(SECRET.encode())
                body.read = mock.Mock(wraps=body.read)
                self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
                    ENDPOINT, status, SECRET, {}, body
                )
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn(hint, err)
                body.read.assert_not_called()
                self.assertTrue(body.closed)
                self.build_opener.return_value.open.assert_called_once()
                self.assertFalse(self.output.exists())
        self.run.side_effect = [completed(account()), completed(deployment()), completed(stdout=SECRET)]
        self.build_opener.return_value.open.side_effect = urllib.error.URLError(SECRET)
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("connectivity", err)

    def test_redirect_handler_does_not_create_followup_request(self):
        handler = foundry.NoRedirect()
        request = urllib.request.Request(ENDPOINT, headers={"Authorization": "Bearer " + SECRET})
        for code in (301, 302, 303, 307, 308):
            response = mock.Mock()
            with self.subTest(code=code), self.assertRaisesRegex(foundry.FoundryError, "redirect"):
                handler.redirect_request(request, response, code, SECRET, {}, "https://evil.example")
            response.close.assert_called_once()
        self.assert_no_requests()

    def test_invalid_empty_and_truncated_wav_never_create_output(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
        partial = wav_bytes()[:50]
        partial = partial[:4] + (len(partial) - 8).to_bytes(4, "little") + partial[8:]
        oversized_chunk = b"RIFF\x0c\x00\x00\x00WAVEJUNK\xff\xff\xff\x7f"
        for data in (SECRET.encode(), b"RIFFxxxxWAVE", buffer.getvalue(),
                     wav_bytes()[:-2], partial, oversized_chunk):
            with self.subTest(length=len(data)):
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.response.read.return_value = data
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("WAV", err)
                self.assertFalse(self.output.exists())

    def test_exclusive_output_creation_preserves_file_created_during_request(self):
        def finish_response():
            self.output.write_bytes(b"another writer")
            return wav_bytes()

        self.response.read.side_effect = finish_response
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("overwriting", err)
        self.assertEqual(self.output.read_bytes(), b"another writer")


if __name__ == "__main__":
    unittest.main()
