import base64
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
import urllib.parse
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


def wav_bytes():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x01\x00\x02\x00" * 30)
    data = buffer.getvalue() + b"JUNK\x04\x00\x00\x00test"
    return data[:4] + (len(data) - 8).to_bytes(4, "little") + data[8:]


def wav_with_credential(in_samples, credential=SECRET, encoding="raw"):
    buffer = io.BytesIO()
    raw = credential.encode("ascii")
    value = {
        "raw": raw,
        "base64": base64.b64encode(raw).rstrip(b"="),
        "utf16le": credential.encode("utf-16le"),
        "utf16be": credential.encode("utf-16be"),
        "hex": raw.hex().encode("ascii"),
        "url": urllib.parse.quote(credential, safe="").encode("ascii"),
        "json": json.dumps(credential)[1:-1].encode("ascii"),
    }[encoding]
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(1)
        audio.setframerate(24000)
        audio.writeframes(value if in_samples else b"\x80" * 24)
    data = buffer.getvalue()
    if not in_samples:
        chunk = value + (b"\x00" if len(value) % 2 else b"")
        data += b"JUNK" + len(value).to_bytes(4, "little") + chunk
        data = data[:4] + (len(data) - 8).to_bytes(4, "little") + data[8:]
    return data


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
        self.assertFalse(SECRET in out.getvalue() + err.getvalue(),
                         "stdout or stderr reflected a synthetic credential")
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
        self.assertIn("az login", report["azure_cli"]["action"])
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
                self.assertEqual(self.run.call_count, 1)
                self.build_opener.assert_not_called()

    def test_check_reads_only_exact_account_and_intended_deployment(self):
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(report["account"], {
            "disableLocalAuth": True, "endpoint_validated": True,
        })
        self.assertEqual(report["deployment"], {
            "model_matches": True, "version_present": True, "ready": True,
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
        self.assertTrue(json.loads(out)["account"]["endpoint_validated"])
        self.assertIn("Setup needed", err)
        self.assertIn("deployment", err)
        self.assertEqual(self.run.call_count, 2)
        self.build_opener.assert_not_called()

    def test_management_metadata_cannot_echo_credentials(self):
        cases = (
            ("location", "check", 0),
            ("disableLocalAuth", "check", 1),
            ("endpoint", "check", 0),
            ("model", "check", 1),
            ("version", "check", 0),
            ("version_object", "check", 1),
            ("state", "check", 1),
            ("version", "synthesize", 0),
        )
        for field, command, expected in cases:
            with self.subTest(field=field, command=command), mock.patch.dict(foundry.os.environ):
                foundry.os.environ.pop(foundry.KEY_ENV, None)
                metadata, target = account(), deployment()
                if field == "location":
                    metadata["location"] = SECRET
                elif field == "disableLocalAuth":
                    metadata["properties"][field] = SECRET
                elif field == "endpoint":
                    metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = (
                        f"https://{SECRET}.openai.azure.com"
                    )
                elif field == "model":
                    target["properties"]["model"]["name"] = SECRET
                elif field in ("version", "version_object"):
                    target["properties"]["model"]["version"] = (
                        {"credential": SECRET} if field == "version_object" else SECRET
                    )
                else:
                    target["properties"]["provisioningState"] = SECRET
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(metadata), completed(target), completed(stdout=SECRET)
                ]
                self.build_opener.reset_mock()
                if self.output.exists():
                    self.output.unlink()
                code, _, _ = self.invoke(self.command(command))
                self.assertEqual(code, expected)
                self.assertNotIn(SECRET, repr(self.run.call_args_list))
                if code == 0 and command == "synthesize":
                    self.assertNotIn(SECRET.encode("ascii"), self.output.read_bytes())
                else:
                    self.assertFalse(self.output.exists())

    def test_check_does_not_echo_metadata_matching_an_opaque_management_credential(self):
        metadata, target = account(), deployment()
        original_values = {
            "location": metadata["location"],
            "endpoint": ENDPOINT,
            "model": target["properties"]["model"]["name"],
            "version": target["properties"]["model"]["version"],
            "state": target["properties"]["provisioningState"],
        }

        class OpaqueAz:
            def __init__(self, credential):
                self.credential = credential
                self.responses = iter((metadata, target))

            def __call__(self, args, **kwargs):
                assert self.credential
                return subprocess.CompletedProcess(args, 0, json.dumps(next(self.responses)), "")

        observed = None
        for field, hidden_credential in original_values.items():
            with self.subTest(field=field):
                self.assertIn(hidden_credential, json.dumps([metadata, target]))
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = OpaqueAz(hidden_credential)
                code, out, err = self.invoke(self.command("check"))
                self.assertEqual((code, err), (0, ""))
                self.assertNotIn(hidden_credential, out)
                self.assertNotIn(hidden_credential, repr(self.run.call_args_list))
                self.assertEqual(self.run.call_count, 2)
                self.build_opener.assert_not_called()
                if observed is None:
                    observed = (out, err, self.run.call_args_list)
                else:
                    self.assertEqual((out, err, self.run.call_args_list), observed)

    def test_reflected_inference_credential_is_never_used_as_an_endpoint(self):
        encoded = base64.urlsafe_b64encode(SECRET.encode()).decode().rstrip("=")
        cases = (
            ("endpoint", SECRET, SECRET),
            ("endpoint", "SyntheticMiXedCaseKey123", "SyntheticMiXedCaseKey123"),
            ("endpoint", SECRET, encoded),
            ("custom_subdomain", SECRET, SECRET),
        )
        for field, credential, label in cases:
            with self.subTest(field=field, encoded=label != credential):
                metadata = account()
                if field == "endpoint":
                    metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = (
                        f"https://{label}.openai.azure.com"
                    )
                else:
                    metadata["properties"].pop("endpoints")
                    metadata["properties"]["customSubDomainName"] = label
                if self.output.exists():
                    self.output.unlink()
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(metadata), completed(deployment()), completed(stdout=credential)
                ]
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("request url", err.lower())
                self.assertNotIn(credential, out + err + repr(self.run.call_args_list))
                self.assertNotIn(label.lower(), (out + err).lower())
                self.assertFalse(self.output.exists())
                self.assertEqual(self.run.call_count, 3)
                self.build_opener.assert_not_called()

    def test_key_credential_casefolded_in_endpoint_is_not_used(self):
        credential = "SyntheticMiXedCaseKey123"
        endpoint = f"https://{credential.lower()}.openai.azure.com"
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: credential}):
            code, out, err = self.invoke(self.key_command(endpoint=endpoint))
        self.assertEqual(code, 1)
        self.assertIn("request url", err.lower())
        self.assertNotIn(credential.lower(), (out + err).lower())
        self.assertFalse(self.output.exists())
        self.assert_no_requests()

    def test_key_credential_in_generated_request_url_is_not_used(self):
        for index, credential in enumerate(("azure.com/openai", "audio/speech?api-version=")):
            with self.subTest(case=index), mock.patch.dict(
                foundry.os.environ, {foundry.KEY_ENV: credential}
            ):
                if self.output.exists():
                    self.output.unlink()
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("request url", err.lower())
                self.assertNotIn(credential, out + err)
                self.assertFalse(self.output.exists())
                self.assert_no_requests()

    def test_key_differing_in_case_from_static_url_path_still_synthesizes(self):
        credential = "AUDIO/SPEECH?API-VERSION="
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: credential}):
            code, out, err = self.invoke(self.key_command())
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn(credential, out)
        request = self.build_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.get_header("Api-key"), credential)
        self.assertNotIn(credential, request.full_url)
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.run.assert_not_called()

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

    def test_key_auth_uses_only_the_explicit_environment_variable(self):
        variable = "CUSTOM_TTS_KEY"
        selected = "synthetic-other-api-key-2480"
        args = self.key_command(extra=("--api-key-env", variable))
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET, variable: selected}):
            code, out, err = self.invoke(args)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn(selected, out)
        request = self.build_opener.return_value.open.call_args.args[0]
        self.assertEqual(request.get_header("Api-key"), selected)
        self.assertIsNone(request.get_header("Authorization"))
        self.assertNotIn(selected.encode(), self.output.read_bytes())
        self.run.assert_not_called()

        self.output.unlink()
        self.build_opener.reset_mock()
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            foundry.os.environ.pop(variable, None)
            code, _, err = self.invoke(args)
        self.assertEqual(code, 1)
        self.assertIn(variable, err)
        self.assert_no_requests()
        self.assertFalse(self.output.exists())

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
        self.assertTrue(json.loads(out)["account"]["endpoint_validated"])
        self.assertEqual(foundry.openai_endpoint(metadata["properties"]), ENDPOINT)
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
                self.assertIn("az login", err)
                self.build_opener.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_entra_failure_never_falls_back_to_available_key(self):
        self.run.side_effect = [
            completed(account()), completed(deployment()), completed(code=1, stdout=SECRET)
        ]
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, out, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("az login", err)
        self.assertNotIn(SECRET, out + err + repr(self.run.call_args_list))
        self.assertEqual(self.run.call_count, 3)
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_entra_http_auth_failure_never_falls_back_to_available_key(self):
        for status in (401, 403):
            with self.subTest(status=status), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.build_opener.reset_mock()
                self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
                    ENDPOINT, status, SECRET, {}, io.BytesIO(SECRET.encode())
                )
                code, _, _ = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertEqual(self.run.call_count, 3)
                self.build_opener.return_value.open.assert_called_once()
                request = self.build_opener.return_value.open.call_args.args[0]
                self.assertEqual(request.get_header("Authorization"), "Bearer " + SECRET)
                self.assertIsNone(request.get_header("Api-key"))
                self.assertFalse(self.output.exists())

    def test_valid_audio_reflecting_credentials_is_never_saved(self):
        for auth in ("entra", "key"):
            for encoding in ("raw", "base64", "utf16le", "utf16be", "hex"):
                for in_samples in (False, True):
                    with self.subTest(auth=auth, encoding=encoding, in_samples=in_samples), mock.patch.dict(
                        foundry.os.environ, {foundry.KEY_ENV: SECRET}
                    ):
                        if self.output.exists():
                            self.output.unlink()
                        data = wav_with_credential(in_samples, encoding=encoding)
                        self.assertGreater(foundry.validate_wav(data), 0)
                        self.run.reset_mock(side_effect=True)
                        self.run.side_effect = [
                            completed(account()), completed(deployment()), completed(stdout=SECRET)
                        ]
                        self.build_opener.reset_mock()
                        self.response.read.return_value = data
                        args = self.command() if auth == "entra" else self.key_command()
                        code, _, err = self.invoke(args)
                        self.assertEqual(code, 1)
                        self.assertIn("credential", err.lower())
                        self.assertFalse(self.output.exists())
                        self.build_opener.return_value.open.assert_called_once()
                        if auth == "key":
                            self.run.assert_not_called()

    def test_key_escaped_in_valid_wav_is_never_saved(self):
        key = 'synthetic+key/with?escaped="characters'
        for encoding in ("url", "json"):
            with self.subTest(encoding=encoding), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: key}):
                if self.output.exists():
                    self.output.unlink()
                self.build_opener.reset_mock()
                self.response.read.return_value = wav_with_credential(False, key, encoding)
                code, out, err = self.invoke(self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertNotIn(key, out + err)
                escaped = urllib.parse.quote(key, safe="") if encoding == "url" else json.dumps(key)[1:-1]
                self.assertNotIn(escaped, out + err)
                self.assertFalse(self.output.exists())
                self.run.assert_not_called()

    def test_narration_containing_selected_credential_is_never_sent(self):
        for auth in ("entra", "key"):
            for value in (SECRET, base64.b64encode(SECRET.encode()).decode()):
                with self.subTest(auth=auth, encoded=value != SECRET), mock.patch.dict(
                    foundry.os.environ, {foundry.KEY_ENV: SECRET}
                ):
                    self.text_file.write_text("Exact text with " + value, encoding="utf-8")
                    if self.output.exists():
                        self.output.unlink()
                    self.run.reset_mock(side_effect=True)
                    self.run.side_effect = [
                        completed(account()), completed(deployment()), completed(stdout=SECRET)
                    ]
                    self.build_opener.reset_mock()
                    args = self.command() if auth == "entra" else self.key_command()
                    code, _, err = self.invoke(args)
                    self.assertEqual(code, 1)
                    self.assertIn("credential", err.lower())
                    self.assertFalse(self.output.exists())
                    self.build_opener.assert_not_called()
                    if auth == "key":
                        self.run.assert_not_called()

    def test_selected_credential_in_output_path_is_never_echoed_or_used(self):
        self.output = self.folder / (SECRET + ".wav")
        for auth in ("entra", "key"):
            with self.subTest(auth=auth), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.build_opener.reset_mock()
                args = self.command() if auth == "entra" else self.key_command()
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_unexpected_cli_and_http_exceptions_do_not_expose_credentials(self):
        self.run.side_effect = [
            completed(account()), completed(deployment()), RuntimeError(SECRET)
        ]
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("az login", err)
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

        for auth in ("entra", "key"):
            with self.subTest(auth=auth), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]
                self.build_opener.reset_mock(side_effect=True)
                self.build_opener.return_value.open.side_effect = RuntimeError(SECRET)
                args = self.command() if auth == "entra" else self.key_command()
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertIn("connectivity", err)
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

    def test_partial_writes_are_removed_even_after_unexpected_errors_or_interrupt(self):
        original_open = type(self.output).open
        for failure in ("short", "exception", "interrupt"):
            with self.subTest(failure=failure):
                if self.output.exists():
                    self.output.unlink()
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [
                    completed(account()), completed(deployment()), completed(stdout=SECRET)
                ]

                def open_with_failure(path, *args, **kwargs):
                    handle = original_open(path, *args, **kwargs)
                    mode = args[0] if args else kwargs.get("mode", "r")
                    if path != self.output or mode != "xb":
                        return handle

                    class PartialWriter:
                        def __enter__(self):
                            return self

                        def __exit__(self, *exc):
                            handle.close()

                        def write(self, data):
                            written = handle.write(data[:4])
                            if failure == "exception":
                                raise RuntimeError(SECRET)
                            if failure == "interrupt":
                                raise KeyboardInterrupt
                            return written

                    return PartialWriter()

                with mock.patch.object(type(self.output), "open", autospec=True,
                                       side_effect=open_with_failure):
                    if failure == "interrupt":
                        with self.assertRaises(KeyboardInterrupt):
                            self.invoke(self.command())
                    else:
                        code, _, _ = self.invoke(self.command())
                        self.assertEqual(code, 1)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
