import base64
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import types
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
ARM_SECRET = "private-management-token-must-not-leak"
TENANT = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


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


def context():
    return {"id": SUBSCRIPTION, "tenantId": TENANT, "environmentName": "AzureCloud"}


def token(credential=SECRET, subscription=SUBSCRIPTION, tenant=TENANT):
    return completed({"token": credential, "subscription": subscription, "tenant": tenant})


def arm_json(value):
    return json.dumps(value).encode("utf-8")


def wav_bytes(blocks=30):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x01\x00\x02\x00" * blocks)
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
        "url-mixed": urllib.parse.quote(credential, safe="").replace("%2F", "%2f").encode("ascii"),
        "url-all": "".join(f"%{byte:02X}" for byte in raw).encode("ascii"),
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


def capturing_requests_session(requests, status, content):
    class Adapter(requests.adapters.BaseAdapter):
        def __init__(self):
            self.calls = []

        def send(self, request, **kwargs):
            self.calls.append((request, kwargs))
            response = requests.Response()
            response.status_code = status
            response._content = content
            response._content_consumed = True
            response.url = request.url
            response.request = request
            if 300 <= status < 400:
                response.headers["Location"] = "https://evil.example/"
            return response

        def close(self):
            pass

    session = requests.Session()
    adapter = Adapter()
    session.mount("https://", adapter)
    return session, adapter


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


class ArgumentParserSafety(unittest.TestCase):
    def test_invalid_arguments_never_echo_supplied_values(self):
        cases = (
            ["doctor", "--auth", SECRET],
            ["doctor", "--auth=" + SECRET],
            ["doctor", "--unrecognized", SECRET],
            [SECRET],
            ["check", "--deployment", SECRET],
        )
        env = dict(os.environ, AZURE_OPENAI_API_KEY=SECRET)
        for args in cases:
            with self.subTest(arguments=args):
                result = subprocess.run(
                    [sys.executable, str(HELPER), *args],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(SECRET, result.stdout + result.stderr)
                self.assertIn("usage:", result.stderr.lower())
                self.assertIn("--help", result.stderr)

    def test_program_name_is_not_taken_from_untrusted_argv(self):
        error = io.StringIO()
        with mock.patch.object(sys, "argv", [SECRET]), contextlib.redirect_stderr(error):
            with self.assertRaises(SystemExit) as result:
                foundry.main(["doctor", "--auth", SECRET])
        self.assertEqual(result.exception.code, 2)
        self.assertNotIn(SECRET, error.getvalue())

    def test_usage_withholds_a_key_that_matches_a_static_option(self):
        secret = "--approve-synthesis"
        for option, name in (([], "AZURE_OPENAI_API_KEY"),
                             (["--api-key-e", "CUSTOM_KEY"], "CUSTOM_KEY")):
            with self.subTest(name=name):
                env = dict(os.environ, **{name: secret})
                result = subprocess.run(
                    [sys.executable, str(HELPER), "synthesize", *option, "--auth", secret],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(secret, result.stdout + result.stderr)
                self.assertIn("usage:", result.stderr.lower())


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
        mock.patch.object(foundry, "credential_executable", side_effect=lambda name: foundry.shutil.which(name)).start()
        self.run = mock.patch.object(foundry.subprocess, "run").start()
        self.build_opener = mock.patch.object(foundry.urllib.request, "build_opener").start()
        self.proxies = mock.patch.object(foundry.urllib.request, "getproxies", return_value={}).start()
        self.proxy_bypass = mock.patch.object(foundry.urllib.request, "proxy_bypass", return_value=False).start()
        self.arm_request = mock.patch.object(foundry, "arm_request").start()
        self.addCleanup(mock.patch.stopall)
        self.configure_management()
        self.response = self.build_opener.return_value.open.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = wav_bytes()

    def configure_management(self, metadata=None, target=None, management=ARM_SECRET, inference=SECRET):
        self.run.reset_mock(side_effect=True)
        self.run.side_effect = [completed(context()), token(management), token(inference)]
        self.arm_request.reset_mock(side_effect=True)
        self.arm_request.side_effect = [
            arm_json(account() if metadata is None else metadata),
            arm_json(deployment() if target is None else target),
        ]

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
        for credential in (SECRET, ARM_SECRET):
            self.assertNotIn(credential, out.getvalue() + err.getvalue(),
                             "stdout or stderr reflected a synthetic credential")
        return code, out.getvalue(), err.getvalue()

    def assert_no_requests(self):
        self.run.assert_not_called()
        self.arm_request.assert_not_called()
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
            "location": "eastus2", "disableLocalAuth": True,
            "endpoint_check_passed": True, "endpoint_public_cloud": True,
        })
        self.assertNotIn(ENDPOINT, out)
        self.assertEqual(report["deployment"], {
            "name": DEPLOYMENT, "model": "gpt-4o-mini-tts",
            "version": "2025-03-20", "state": "Succeeded",
        })
        self.assertTrue(report["management_checks_passed"])
        self.assertFalse(report["inference_tested"])
        self.assertEqual(self.run.call_count, 2)
        for call in self.run.call_args_list:
            args = call.args[0]
            self.assertEqual(args[args.index("--subscription") + 1], SUBSCRIPTION)
            self.assertNotIn(ARM_SECRET, repr(args))
        token_args = self.run.call_args_list[1].args[0]
        self.assertEqual(token_args[token_args.index("--resource-type") + 1], "arm")
        for call, resource in zip(
            self.arm_request.call_args_list, [ACCOUNT, ACCOUNT + "/deployments/" + DEPLOYMENT]
        ):
            url, credential, _ = call.args
            self.assertEqual(url, "https://management.azure.com" + resource + "?api-version=2024-10-01")
            self.assertEqual(credential, ARM_SECRET)
        self.assertEqual(self.arm_request.call_count, 2)
        self.build_opener.assert_not_called()

    def test_missing_deployment_keeps_account_inspection_and_reports_setup_needed(self):
        self.arm_request.side_effect = [
            arm_json(account()), foundry.FoundryError("Setup needed: could not read the intended deployment.")
        ]
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual(code, 1)
        self.assertTrue(json.loads(out)["account"]["endpoint_check_passed"])
        self.assertTrue(json.loads(out)["account"]["endpoint_public_cloud"])
        self.assertNotIn(ENDPOINT, out + err)
        self.assertIn("Setup needed", err)
        self.assertIn("deployment", err)
        self.assertEqual(self.run.call_count, 2)
        self.build_opener.assert_not_called()

    def test_keyless_yolo_skips_onboarding_and_runs_with_standing_authorization(self):
        policy_spec = importlib.util.spec_from_file_location(
            "onboarding_policy", HELPER.with_name("onboarding_policy.py"))
        policy = importlib.util.module_from_spec(policy_spec)
        policy_spec.loader.exec_module(policy)
        selected = {"speechRoute": "foundry", "speechModel": "gpt-4o-mini-tts", "voice": "alloy"}
        actions = ["resume-video", "sendText", "spend", "synthesize"]
        consent = ["sendText", "spend", "synthesize"]
        narration = {"target": "verified-entra-deployment", "publicSourceOnly": True,
                     "requests": 1, "alreadyAttempted": False,
                     "characters": len(self.text), "estimatedCostUsdMicros": 200}
        grant = {**selected, "target": narration["target"],
                 "maxCharacters": 250, "maxCostUsdMicros": 5000}

        def plan(*, ready=False, permissions=(), approval=None):
            result = policy.plan_video(
                "yolo", "https://example.com/article", selected,
                requested_actions=actions, per_project_consent=permissions,
                yolo_speech_ready=ready, yolo_narration=narration,
                yolo_narration_approval=approval)
            self.assertTrue(result["urlOnlyYolo"])
            self.assertEqual({k: result["resolvedPreferences"][k] for k in selected}, selected)
            return result

        def synthesize_script_if_allowed(result):
            if set(consent) <= set(result["protectedActions"]):
                self.configure_management()
                code, _, err = self.invoke(self.command())
                self.assertEqual((code, err), (0, ""))

        pending = plan(permissions=consent)
        self.assertFalse(pending["setupInvoked"])
        self.assertCountEqual(pending["blockedActions"], actions)
        synthesize_script_if_allowed(pending)
        self.assert_no_requests()

        self.run.side_effect = [completed(code=1)]
        code, out, err = self.invoke(["doctor"])
        self.assertEqual((code, err), (1, ""))
        self.assertFalse(json.loads(out)["azure_cli"]["session_present"])
        self.arm_request.assert_not_called()
        self.build_opener.assert_not_called()

        # The operator signs in; the intended deployment is still missing.
        self.configure_management()
        self.arm_request.side_effect = [
            arm_json(account()), foundry.FoundryError("Setup needed: could not read the intended deployment.")
        ]
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual(code, 1)
        self.assertTrue(json.loads(out)["account"]["disableLocalAuth"])
        self.assertIn("deployment", err)
        self.assertNotIn("resume-video", plan()["actions"])
        self.assertFalse(self.output.exists())
        self.build_opener.assert_not_called()

        # Simulate the operator adding the exact deployment; the check is still read-only.
        self.configure_management()
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(report["deployment"]["model"], selected["speechModel"])
        self.assertFalse(report["inference_tested"])
        self.build_opener.assert_not_called()
        self.assertEqual(self.run.call_count, 2)

        greeting_file = self.folder / "greeting.txt"
        greeting_file.write_text("Hello, world!", encoding="utf-8")
        greeting = self.folder / "greeting.wav"
        self.configure_management()
        cmd = self.command()
        cmd[cmd.index("--text-file") + 1] = str(greeting_file)
        cmd[cmd.index("--out") + 1] = str(greeting)
        code, _, err = self.invoke(cmd)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(greeting.read_bytes(), wav_bytes())
        opened = self.build_opener.return_value.open
        self.assertEqual(json.loads(opened.call_args.args[0].data)["input"], "Hello, world!")
        for permissions in ([], consent[:-1]):
            with self.subTest(permissions=permissions):
                blocked = plan(ready=True, permissions=permissions)
                self.assertIn("resume-video", blocked["actions"])
                self.assertIn("synthesize", blocked["blockedActions"])
                self.assertCountEqual(
                    blocked["permissionsRequired"], set(consent) - set(permissions))
                synthesize_script_if_allowed(blocked)
                self.assertEqual(opened.call_count, 1)
                self.assertFalse(self.output.exists())

        approved = plan(ready=True, approval=grant)
        self.assertEqual(approved["perProjectConsent"], [])
        self.assertCountEqual(approved["automaticAuthorizations"], consent)
        self.assertCountEqual(approved["protectedActions"], consent)
        self.assertIn("resume-video", approved["actions"])
        self.assertEqual(approved["blockedActions"], [])
        synthesize_script_if_allowed(approved)
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.assertEqual(opened.call_count, 2)
        request = opened.call_args.args[0]
        self.assertEqual(json.loads(request.data)["input"], self.text)
        self.assertEqual(request.get_header("Authorization"), "Bearer " + SECRET)
        self.assertIsNone(request.get_header("Api-key"))

    def test_management_metadata_cannot_echo_credentials(self):
        cases = (
            ("location", "check", 1),
            ("disableLocalAuth", "check", 1),
            ("endpoint", "check", 1),
            ("model", "check", 1),
            ("version", "check", 1),
            ("version_object", "check", 1),
            ("state", "check", 1),
            ("version", "synthesize", 1),
        )
        for field, command, expected in cases:
            with self.subTest(field=field, command=command), mock.patch.dict(foundry.os.environ):
                foundry.os.environ.pop(foundry.KEY_ENV, None)
                metadata, target = account(), deployment()
                if field == "location":
                    metadata["location"] = ARM_SECRET
                elif field == "disableLocalAuth":
                    metadata["properties"][field] = ARM_SECRET
                elif field == "endpoint":
                    metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = (
                        f"https://{ARM_SECRET}.openai.azure.com"
                    )
                elif field == "model":
                    target["properties"]["model"]["name"] = ARM_SECRET
                elif field in ("version", "version_object"):
                    target["properties"]["model"]["version"] = (
                        {"credential": ARM_SECRET} if field == "version_object" else ARM_SECRET
                    )
                else:
                    target["properties"]["provisioningState"] = ARM_SECRET
                self.configure_management(metadata, target)
                self.build_opener.reset_mock()
                if self.output.exists():
                    self.output.unlink()
                code, _, _ = self.invoke(self.command(command))
                self.assertEqual(code, expected)
                self.assertNotIn(ARM_SECRET, repr(self.run.call_args_list))
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_nested_management_metadata_is_rejected_before_output_or_inference(self):
        unknown = "synthetic-unrelated-private-metadata"
        for field in ("location", "model", "version", "state"):
            for command in ("check", "synthesize"):
                with self.subTest(field=field, command=command):
                    if self.output.exists():
                        self.output.unlink()
                    metadata, target = account(), deployment()
                    if field == "location":
                        metadata["location"] = {"unrelated": unknown}
                    elif field == "state":
                        target["properties"]["provisioningState"] = [unknown]
                    else:
                        key = "name" if field == "model" else "version"
                        target["properties"]["model"][key] = {"unrelated": unknown}
                    self.configure_management(metadata, target)
                    self.build_opener.reset_mock()
                    code, out, err = self.invoke(self.command(command))
                    self.assertEqual(code, 1)
                    self.assertNotIn(unknown, out + err)
                    self.assertIn("invalid", err.lower())
                    self.assertFalse(self.output.exists())
                    self.build_opener.assert_not_called()

    def test_management_report_rejects_unexpected_fields_at_output_boundary(self):
        invalid = (
            {"account": {"location": "eastus2", "credential": "unrelated-private-data"}},
            {"account": {"endpoint": "https://private.openai.azure.com"}},
            {"account": {"endpoint_check_passed": "true"}},
            {"account": {"endpoint_public_cloud": {"unexpected": True}}},
        )
        for report in invalid:
            with self.subTest(report=report), self.assertRaises(foundry.FoundryError):
                foundry.report_json(report, foundry.credential_markers(ARM_SECRET))

    def test_management_endpoint_casefolded_credential_is_rejected_before_deployment(self):
        credential = "SyntheticMiXedCaseKey123"
        metadata = account()
        metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = (
            f"https://{credential.lower()}.openai.azure.com"
        )
        for command in ("check", "synthesize"):
            with self.subTest(command=command):
                self.configure_management(metadata, management=credential)
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.command(command))
                self.assertEqual((code, out), (1, ""))
                self.assertIn("credential", err.lower())
                self.assertNotIn(credential.lower(), err.lower())
                self.assertEqual(self.arm_request.call_count, 1)
                self.assertEqual(self.run.call_count, 2)
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_endpoint_is_private_in_reports_but_used_for_synthesis(self):
        label = "synthetic-unrelated-private-endpoint-987654"
        endpoint = f"https://{label}.openai.azure.com"
        metadata = account()
        metadata["properties"]["endpoints"]["OpenAI Language Model Instance API"] = endpoint + "/"
        for command in ("check", "synthesize"):
            with self.subTest(command=command):
                self.configure_management(metadata)
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.command(command))
                self.assertEqual((code, err), (0, ""))
                self.assertNotIn(label, out + err)
                report, _ = json.JSONDecoder().raw_decode(out)
                self.assertTrue(report["account"]["endpoint_check_passed"])
                self.assertTrue(report["account"]["endpoint_public_cloud"])
                self.assertNotIn("endpoint", report["account"])
                if command == "synthesize":
                    request = self.build_opener.return_value.open.call_args.args[0]
                    self.assertTrue(request.full_url.startswith(endpoint + "/openai/deployments/"))
                    self.assertEqual(request.get_header("Authorization"), "Bearer " + SECRET)
                    self.assertNotIn(label.encode(), self.output.read_bytes())
                    self.assertEqual(self.output.read_bytes(), wav_bytes())
                    self.output.unlink()
                else:
                    self.build_opener.assert_not_called()

    def test_check_rejects_benign_shaped_values_matching_the_management_credential(self):
        metadata, target = account(), deployment()
        original_values = {
            "location": metadata["location"],
            "model": target["properties"]["model"]["name"],
            "version": target["properties"]["model"]["version"],
            "state": target["properties"]["provisioningState"],
        }
        for field, credential in original_values.items():
            with self.subTest(field=field):
                self.assertIn(credential, json.dumps([metadata, target]))
                self.configure_management(metadata, target, management=credential)
                code, out, err = self.invoke(self.command("check"))
                self.assertEqual(code, 1)
                self.assertNotIn(credential, out + err)
                self.assertNotIn(credential, repr(self.run.call_args_list))
                self.assertEqual(self.run.call_count, 2)
                self.build_opener.assert_not_called()

    def test_management_reflections_are_rejected_before_output_or_audio(self):
        credential = "management+token/with~punctuation"
        variants = {
            "raw": credential.encode(),
            "base64": base64.b64encode(credential.encode()),
            "hex": credential.encode().hex().encode(),
            "url": urllib.parse.quote(credential, safe="").encode(),
            "url-mixed": urllib.parse.quote(credential, safe="").replace("%2F", "%2f").encode(),
            "url-all": "".join(f"%{byte:02X}" for byte in credential.encode()).encode(),
            "json-unicode": "".join(f"\\u{ord(char):04x}" for char in credential).encode(),
        }
        for encoding, value in variants.items():
            for command in ("check", "synthesize"):
                with self.subTest(encoding=encoding, command=command):
                    metadata = account()
                    metadata["location"] = "REPLACE-ME"
                    self.configure_management(management=credential)
                    self.arm_request.side_effect = [
                        arm_json(metadata).replace(b"REPLACE-ME", value),
                    ]
                    self.build_opener.reset_mock()
                    code, out, err = self.invoke(self.command(command))
                    self.assertEqual(code, 1)
                    self.assertIn("credential", err.lower())
                    self.assertNotIn(credential, out + err + repr(self.run.call_args_list))
                    self.assertNotIn(value.decode(), out + err)
                    self.assertFalse(self.output.exists())
                    self.build_opener.assert_not_called()

    def test_inference_reflections_in_management_metadata_are_never_printed(self):
        for field in ("location", "model", "version", "state"):
            with self.subTest(field=field):
                metadata, target = account(), deployment()
                if field == "location":
                    metadata["location"] = SECRET
                    credential = SECRET
                elif field == "model":
                    credential = target["properties"]["model"]["name"]
                elif field == "version":
                    metadata_version = target["properties"]["model"]
                    metadata_version["version"] = SECRET
                    credential = SECRET
                elif field == "state":
                    credential = target["properties"]["provisioningState"]
                self.configure_management(metadata, target, inference=credential)
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertNotIn(credential, out + err)
                self.assertEqual(out, "")
                self.assertEqual(self.run.call_count, 3)
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_management_token_is_checked_in_speech_audio_and_output_path(self):
        for encoding in ("raw", "base64", "utf16le", "utf16be", "hex"):
            with self.subTest(encoding=encoding):
                self.configure_management()
                self.build_opener.reset_mock()
                self.response.read.return_value = wav_with_credential(
                    False, credential=ARM_SECRET, encoding=encoding
                )
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertFalse(self.output.exists())
        self.configure_management()
        self.build_opener.reset_mock()
        self.output = self.folder / (ARM_SECRET + ".wav")
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("credential", err.lower())
        self.assertFalse(self.output.exists())
        self.build_opener.assert_not_called()

    def test_management_context_and_token_mismatches_fail_before_arm_requests(self):
        bad_contexts = [
            completed(code=1, stdout=ARM_SECRET),
            completed(stdout="invalid JSON " + ARM_SECRET),
            completed({"id": "different", "tenantId": TENANT, "environmentName": "AzureCloud"}),
            completed({"id": SUBSCRIPTION, "tenantId": "", "environmentName": "AzureCloud"}),
            completed({"id": SUBSCRIPTION, "tenantId": TENANT, "environmentName": "AzureUSGovernment"}),
        ]
        bad_tokens = [
            completed(code=1, stdout=ARM_SECRET),
            completed(stdout="invalid JSON " + ARM_SECRET),
            token(ARM_SECRET, subscription="different"),
            token(ARM_SECRET, tenant="different"),
            token(ARM_SECRET + "\ninvalid-header"),
        ]
        for response in bad_contexts:
            with self.subTest(stage="context", response=response.returncode):
                self.configure_management()
                self.run.side_effect = [response]
                code, out, _ = self.invoke(self.command("check"))
                self.assertEqual((code, out), (1, ""))
                self.arm_request.assert_not_called()
        for response in bad_tokens:
            with self.subTest(stage="token", response=response.returncode):
                self.configure_management()
                self.run.side_effect = [completed(context()), response]
                code, out, _ = self.invoke(self.command("check"))
                self.assertEqual((code, out), (1, ""))
                self.arm_request.assert_not_called()
        self.build_opener.assert_not_called()

    def test_management_bad_json_and_deployment_id_fail_without_leaking(self):
        target = deployment()
        target["id"] += "-other"
        for result in (b"not JSON", arm_json(target), foundry.FoundryError("Unavailable.")):
            with self.subTest(result=type(result).__name__):
                self.configure_management()
                self.arm_request.side_effect = [arm_json(account()), result]
                code, out, _ = self.invoke(self.command("check"))
                self.assertEqual(code, 1)
                self.assertTrue(json.loads(out)["account"]["endpoint_check_passed"])
                self.assertTrue(json.loads(out)["account"]["endpoint_public_cloud"])
                self.assertNotIn(ENDPOINT, out)
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_known_credentials_are_not_echoed_by_fixed_error_messages(self):
        management = "Azure"
        metadata = account()
        metadata["location"] = management
        self.configure_management(metadata, management=management)
        code, out, err = self.invoke(self.command("check"))
        self.assertEqual(code, 1)
        self.assertNotIn(management, out + err)

        inference = "cognitiveservices.azure.com"
        self.configure_management(inference=inference)
        self.build_opener.return_value.open.side_effect = urllib.error.HTTPError(
            ENDPOINT, 401, inference, {}, io.BytesIO(inference.encode())
        )
        code, out, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertNotIn(inference, out + err)
        self.assertFalse(self.output.exists())

        key = "SHORT"
        with mock.patch.dict(foundry.os.environ, {key: key}):
            code, out, err = self.invoke(self.key_command(extra=("--api-key-env", key)))
        self.assertEqual(code, 1)
        self.assertNotIn(key, out + err)

    def test_known_credential_matching_success_message_is_not_echoed(self):
        credential = "validated"
        self.configure_management(inference=credential)
        code, out, err = self.invoke(self.command())
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn(credential, out)
        self.assertIn("Saved output.", out)
        self.assertEqual(self.output.read_bytes(), wav_bytes())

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
                self.configure_management(metadata, inference=credential)
                self.build_opener.reset_mock()
                code, out, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                self.assertIn("management metadata reflected an active credential", err.lower())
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

        self.text_file.write_text(credential, encoding="utf-8")
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: credential}):
            code, out, err = self.invoke(self.key_command(endpoint=endpoint))
        self.assertEqual(code, 1)
        self.assertIn("narration text", err.lower())
        self.assertNotIn(credential, out + err)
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

    def test_reflected_audio_does_not_remove_a_competing_writers_output(self):
        replacement = b"another writer"

        def finish_response():
            self.output.write_bytes(replacement)
            return wav_with_credential(False)

        self.response.read.side_effect = finish_response
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("credential", err.lower())
        self.assertEqual(self.output.read_bytes(), replacement)

    def test_changed_output_identity_is_neither_written_nor_deleted(self):
        replacement = self.folder / "competing.wav"
        replacement.write_bytes(b"another writer")
        real_stat = foundry.os.stat
        changed = False

        def change_identity(path, *args, **kwargs):
            if changed and str(path) == str(self.output) and kwargs.get("follow_symlinks") is False:
                return real_stat(replacement, follow_symlinks=False)
            return real_stat(path, *args, **kwargs)

        def finish_response():
            nonlocal changed
            changed = True
            return wav_bytes()

        self.response.read.side_effect = finish_response
        with mock.patch.object(foundry.os, "stat", side_effect=change_identity):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("changed", err)
        self.assertEqual(self.output.read_bytes(), b"")
        self.assertEqual(replacement.read_bytes(), b"another writer")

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
                self.configure_management()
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
        self.arm_request.side_effect = foundry.FoundryError(
            "Could not read the account; refer setup to the operator."
        )
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("account", err.lower())
        self.assertIn("operator", err.lower())
        self.assertEqual(self.run.call_count, 2)
        self.arm_request.assert_called_once()
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_synthesis_sends_bearer_exact_text_and_preserves_complete_wav(self):
        code, out, err = self.invoke(self.command(extra=("--api-version", "2025-04-01-preview")))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Saved validated WAV", out)
        report, _ = json.JSONDecoder().raw_decode(out)
        self.assertTrue(report["account"]["endpoint_check_passed"])
        self.assertTrue(report["account"]["endpoint_public_cloud"])
        self.assertNotIn(ENDPOINT, out)
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.assertEqual(self.run.call_count, 3)
        token_args = self.run.call_args.args[0]
        self.assertEqual(token_args[1:], [
            "account", "get-access-token", "--subscription", SUBSCRIPTION,
            "--resource", "https://cognitiveservices.azure.com",
            "--query", "{token:accessToken,subscription:subscription,tenant:tenant}",
            "-o", "json", "--only-show-errors",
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

    def fake_proxy_speech(self, status=200):
        response = mock.MagicMock()
        response.status_code = status
        response.content = wav_bytes()
        session = mock.MagicMock()
        session.post.return_value.__enter__.return_value = response
        library = types.SimpleNamespace(auth=types.SimpleNamespace(AuthBase=object), Session=mock.MagicMock())
        library.Session.return_value.__enter__.return_value = session
        return library, session, response

    def test_https_and_socks_proxy_synthesis_preserves_both_auth_modes(self):
        for scheme in ("https", "socks5"):
            for auth in ("entra", "key"):
                with self.subTest(scheme=scheme, auth=auth), mock.patch.dict(
                    foundry.os.environ, {foundry.KEY_ENV: SECRET}
                ):
                    if self.output.exists():
                        self.output.unlink()
                    self.configure_management()
                    self.proxies.return_value = {"https": scheme + "://proxy.example:8080"}
                    self.build_opener.reset_mock()
                    library, session, _ = self.fake_proxy_speech()
                    with mock.patch.dict(
                        foundry.sys.modules, {"requests": library, "socks": types.ModuleType("socks")}
                    ):
                        code, out, err = self.invoke(self.command() if auth == "entra" else self.key_command())
                    self.assertEqual((code, err), (0, ""))
                    self.assertIn("Saved validated WAV", out)
                    self.assertEqual(self.output.read_bytes(), wav_bytes())
                    self.assertEqual(session.post.call_count, 1)
                    kwargs = session.post.call_args.kwargs
                    self.assertIs(kwargs["allow_redirects"], False)
                    self.assertEqual(kwargs["timeout"], 120)
                    self.assertEqual(json.loads(kwargs["data"])["input"], self.text)
                    prepared = types.SimpleNamespace(headers={})
                    kwargs["auth"](prepared)
                    self.assertEqual(
                        prepared.headers,
                        {"Authorization": "Bearer " + SECRET} if auth == "entra" else {"api-key": SECRET},
                    )
                    self.assertNotIn(SECRET, repr(self.run.call_args_list))
                    self.build_opener.assert_not_called()
                    if auth == "key":
                        self.run.assert_not_called()

    def test_real_requests_proxy_key_auth_does_not_use_netrc(self):
        try:
            import requests
        except ImportError:
            self.skipTest("requests is optional")
        session, adapter = capturing_requests_session(requests, 200, wav_bytes())
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        env = {
            foundry.KEY_ENV: SECRET, "HTTPS_PROXY": "https://proxy.example:8080",
            "REQUESTS_CA_BUNDLE": "synthetic-ca.pem",
        }
        with mock.patch.dict(foundry.os.environ, env, clear=True), \
             mock.patch.object(requests, "Session", return_value=session), \
             mock.patch.object(requests.sessions, "get_netrc_auth", return_value=("other", "secret")) as netrc:
            code, _, err = self.invoke(self.key_command())
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(len(adapter.calls), 1)
        request, settings = adapter.calls[0]
        self.assertEqual(request.headers["api-key"], SECRET)
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(settings["proxies"]["https"], env["HTTPS_PROXY"])
        self.assertEqual(settings["verify"], env["REQUESTS_CA_BUNDLE"])
        netrc.assert_not_called()
        self.assertEqual(self.output.read_bytes(), wav_bytes())
        self.run.assert_not_called()

    def test_proxy_synthesis_refuses_redirects_and_missing_dependencies_without_retry(self):
        for auth in ("entra", "key"):
            for status in (302, 401, 403):
                with self.subTest(auth=auth, status=status), mock.patch.dict(
                    foundry.os.environ, {foundry.KEY_ENV: SECRET}
                ):
                    self.configure_management()
                    self.proxies.return_value = {"https": "https://proxy.example:8080"}
                    self.build_opener.reset_mock()
                    library, session, response = self.fake_proxy_speech(status)
                    response.content = SECRET.encode()
                    with mock.patch.dict(foundry.sys.modules, {"requests": library}):
                        code, _, err = self.invoke(self.command() if auth == "entra" else self.key_command())
                    self.assertEqual(code, 1)
                    if status == 302:
                        self.assertIn("redirect", err)
                    session.post.assert_called_once()
                    self.build_opener.assert_not_called()
                    self.assertFalse(self.output.exists())

            with self.subTest(auth=auth, missing="requests"), mock.patch.dict(
                foundry.os.environ, {foundry.KEY_ENV: SECRET}
            ), mock.patch.dict(foundry.sys.modules, {"requests": None}):
                self.configure_management()
                self.proxies.return_value = {"https": "https://proxy.example:8080"}
                self.build_opener.reset_mock()
                code, _, err = self.invoke(self.command() if auth == "entra" else self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("optional requests", err)
                self.build_opener.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_proxy_speech_wav_reflecting_a_known_credential_is_never_saved(self):
        for auth, credential in (("entra", ARM_SECRET), ("entra", SECRET), ("key", SECRET)):
            with self.subTest(auth=auth, credential=credential), mock.patch.dict(
                foundry.os.environ, {foundry.KEY_ENV: SECRET}
            ):
                self.configure_management()
                self.proxies.return_value = {"https": "https://proxy.example:8080"}
                library, session, response = self.fake_proxy_speech()
                response.content = wav_with_credential(False, credential=credential, encoding="base64")
                with mock.patch.dict(foundry.sys.modules, {"requests": library}):
                    code, _, err = self.invoke(self.command() if auth == "entra" else self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err)
                session.post.assert_called_once()
                self.assertFalse(self.output.exists())

    def test_speech_honors_bypass_and_all_proxy_for_standard_transport(self):
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            self.proxies.return_value = {"https": "https://proxy.example:8080"}
            self.proxy_bypass.return_value = True
            with mock.patch.dict(foundry.sys.modules, {"requests": None}):
                code, _, err = self.invoke(self.key_command())
            self.assertEqual((code, err), (0, ""))
            self.output.unlink()
            self.build_opener.reset_mock()
            self.proxy_bypass.return_value = False
            self.proxies.return_value = {"all": "http://proxy.example:8080"}
            code, _, err = self.invoke(self.key_command())
            self.assertEqual((code, err), (0, ""))
            proxy_handler = next(
                handler for handler in self.build_opener.call_args.args
                if isinstance(handler, urllib.request.ProxyHandler)
            )
            self.assertEqual(proxy_handler.proxies["https"], "http://proxy.example:8080")

    def test_speech_proxy_cannot_embed_the_active_key_or_token(self):
        for auth, credential in (("entra", ARM_SECRET), ("entra", SECRET), ("key", SECRET)):
            with self.subTest(auth=auth, credential=credential), mock.patch.dict(
                foundry.os.environ, {foundry.KEY_ENV: SECRET}
            ):
                self.configure_management()
                self.proxies.return_value = {"https": "http://user:" + credential + "@proxy.example"}
                self.build_opener.reset_mock()
                code, _, err = self.invoke(self.command() if auth == "entra" else self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err)
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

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
        self.assertNotIn(variable, err)
        self.assertIn("selected", err)
        self.assert_no_requests()
        self.assertFalse(self.output.exists())

    def test_key_auth_failures_do_not_echo_custom_variable_names(self):
        synthetic = "SYNTHETIC_KEY_VALUE_0123456789"
        for value in (None, "short"):
            with self.subTest(present=value is not None), \
                 mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: synthetic}):
                foundry.os.environ.pop(synthetic, None)
                if value is not None:
                    foundry.os.environ[synthetic] = value
                code, out, err = self.invoke(self.key_command(extra=("--api-key-env", synthetic)))
                self.assertEqual(code, 1)
                self.assertNotIn(synthetic, out + err)
                self.assertIn("selected", err)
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
                self.assertEqual(report["api_key"]["selection"], "default")
                self.assertNotIn("environment_variable", report["api_key"])
                self.assertNotIn(foundry.KEY_ENV, out)
                self.assertEqual(report["local_prerequisites_ready"], present)
                if not present:
                    self.assertIn("selected", report["api_key"]["action"])
                self.assertFalse(report["azure_cli"]["required_for_key_auth"])
                self.assert_no_requests()

    def test_doctor_reports_custom_selection_without_the_variable_name(self):
        variable = "CUSTOM_TTS_KEY"
        with mock.patch.dict(foundry.os.environ, {variable: SECRET}):
            code, out, err = self.invoke(["doctor", "--auth", "key", "--api-key-env", variable])
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(report["api_key"]["selection"], "custom")
        self.assertTrue(report["api_key"]["present"])
        self.assertTrue(report["local_prerequisites_ready"])
        self.assertNotIn(variable, out + err)
        self.assert_no_requests()

    def test_doctor_does_not_inspect_or_echo_an_unrelated_secret_as_the_custom_name(self):
        variable = "SYNTHETIC_UNRELATED_SECRET_1029"
        selected = "synthetic-different-selected-key-837465"
        values = {variable: selected, "UNRELATED_SECRET": variable}
        environment = mock.MagicMock()
        environment.get.side_effect = values.get
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(foundry.os, "environ", environment), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = foundry.doctor(auth="key", key_env=variable)
        out, err = stdout.getvalue(), stderr.getvalue()
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn(variable, out + err)
        self.assertNotIn(selected, out + err)
        report = json.loads(out)
        self.assertEqual(report["api_key"]["selection"], "custom")
        self.assertTrue(report["api_key"]["present"])
        self.assertTrue(report["local_prerequisites_ready"])
        environment.get.assert_called_once_with(variable, "")
        environment.values.assert_not_called()
        environment.items.assert_not_called()
        environment.__iter__.assert_not_called()
        self.assert_no_requests()

    def test_doctor_does_not_echo_an_unset_custom_variable_name(self):
        synthetic = "SYNTHETIC_KEY_VALUE_0123456789"
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: synthetic}):
            foundry.os.environ.pop(synthetic, None)
            code, out, err = self.invoke(["doctor", "--auth", "key", "--api-key-env", synthetic])
        self.assertEqual(code, 1)
        self.assertNotIn(synthetic, out + err)
        report = json.loads(out)
        self.assertFalse(report["api_key"]["present"])
        self.assertEqual(report["api_key"]["selection"], "custom")
        self.assertFalse(report["local_prerequisites_ready"])
        self.assertIn("selected", report["api_key"]["action"])
        self.assert_no_requests()

    def test_doctor_does_not_echo_environment_name_or_selected_key(self):
        credential = "SYNTHETIC_KEY_VALUE_12345"
        encoded = base64.b64encode(credential.encode()).decode().rstrip("=")
        for name in (credential, "PREFIX_" + credential + "_SUFFIX", "PREFIX_" + encoded):
            with self.subTest(name_kind=len(name)), mock.patch.dict(foundry.os.environ, {name: credential}):
                code, out, err = self.invoke(["doctor", "--auth", "key", "--api-key-env", name])
                self.assertEqual((code, err), (0, ""))
                report = json.loads(out)
                self.assertTrue(report["api_key"]["present"])
                self.assertEqual(report["api_key"]["selection"], "custom")
                self.assertTrue(report["local_prerequisites_ready"])
                self.assertNotIn(name, out + err)
                self.assertNotIn(credential, out + err)
                self.assertNotIn(encoded, out + err)
                self.assert_no_requests()

    def test_doctor_does_not_echo_key_matching_other_report_metadata(self):
        credential = "local_prerequisites_ready"
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: credential}):
            code, out, err = self.invoke(["doctor", "--auth", "key"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertNotIn(credential, out + err)
        self.assert_no_requests()

    def test_doctor_still_checks_presence_of_non_ascii_values_without_exposing_them(self):
        credential = "synthetic-café-value"
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: credential}):
            code, out, err = self.invoke(["doctor", "--auth", "key"])
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(json.loads(out)["api_key"]["present"])
        self.assertNotIn(credential, out + err)
        self.assert_no_requests()

    def test_wrong_model_or_unsuccessful_deployment_never_requests_inference_token(self):
        for field, value in (("name", "tts"), ("version", ""), ("state", "Creating")):
            with self.subTest(field=field):
                target = deployment()
                if field == "state":
                    target["properties"]["provisioningState"] = value
                else:
                    target["properties"]["model"][field] = value
                self.configure_management(target=target)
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
                self.configure_management(metadata)
                code, out, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("untrusted", err)
                self.assertNotIn(endpoint, out + err)
                self.assertNotIn("endpoint_check_passed", json.loads(out)["account"])
                self.assertNotIn("endpoint_public_cloud", json.loads(out)["account"])
                self.assertEqual(self.run.call_count, 2)
                self.assertEqual(self.arm_request.call_count, 1)
                self.build_opener.assert_not_called()

    def test_endpoint_can_be_derived_from_validated_arm_custom_subdomain(self):
        metadata = account()
        metadata["properties"].pop("endpoints")
        metadata["properties"]["customSubDomainName"] = "test-account"
        self.configure_management(metadata)
        code, out, _ = self.invoke(self.command("check"))
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["account"]["endpoint_check_passed"])
        self.assertTrue(json.loads(out)["account"]["endpoint_public_cloud"])
        self.assertNotIn(ENDPOINT, out)
        self.assertEqual(foundry.openai_endpoint(metadata["properties"]), ENDPOINT)
        self.build_opener.assert_not_called()

    def test_malformed_account_ids_and_wrong_returned_resource_fail_closed(self):
        for bad_id in (ACCOUNT + "/deployments/other", ACCOUNT + "?x=y",
                       ACCOUNT.replace(SUBSCRIPTION, "not-a-uuid"),
                       ACCOUNT.replace("resourceGroups/test-rg", "resourceGroups/."),
                       ACCOUNT.replace("resourceGroups/test-rg", "resourceGroups/.."),
                       "https://evil.example"):
            with self.subTest(account=bad_id):
                code, _, _ = self.invoke(self.command("check", extra=("--account-id", bad_id)))
                self.assertEqual(code, 1)
                self.assert_no_requests()
        metadata = account()
        metadata["id"] = ACCOUNT + "-other"
        self.configure_management(metadata)
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("different", err)
        self.assertEqual(self.run.call_count, 2)
        self.assertEqual(self.arm_request.call_count, 1)
        self.build_opener.assert_not_called()

    def test_token_failures_never_expose_captured_output_or_exception_text(self):
        errors = [
            completed(code=1, stdout=SECRET),
            subprocess.CalledProcessError(1, ["az", SECRET], output=SECRET, stderr=SECRET),
            subprocess.TimeoutExpired(["az", SECRET], 90, output=SECRET, stderr=SECRET),
            completed(stdout=""),
            token(SECRET + "\ninvalid-header"),
        ]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.configure_management()
                self.run.side_effect = [completed(context()), token(ARM_SECRET), error]
                code, _, err = self.invoke(self.command())
                self.assertEqual(code, 1)
                self.assertIn("operator", err)
                self.build_opener.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_entra_failure_never_falls_back_to_available_key(self):
        self.run.side_effect = [
            completed(context()), token(ARM_SECRET), completed(code=1, stdout=SECRET)
        ]
        with mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
            code, out, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("operator", err)
        self.assertNotIn(SECRET, out + err + repr(self.run.call_args_list))
        self.assertEqual(self.run.call_count, 3)
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_entra_http_auth_failure_never_falls_back_to_available_key(self):
        for status in (401, 403):
            with self.subTest(status=status), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.configure_management()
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
                        self.configure_management()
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
        for encoding in ("url", "url-mixed", "url-all", "json"):
            with self.subTest(encoding=encoding), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: key}):
                if self.output.exists():
                    self.output.unlink()
                self.build_opener.reset_mock()
                self.response.read.return_value = wav_with_credential(False, key, encoding)
                code, out, err = self.invoke(self.key_command())
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertNotIn(key, out + err)
                escaped = urllib.parse.quote(key, safe="") if encoding.startswith("url") else json.dumps(key)[1:-1]
                if encoding == "url-mixed":
                    escaped = escaped.replace("%2F", "%2f")
                elif encoding == "url-all":
                    escaped = "".join(f"%{byte:02X}" for byte in key.encode())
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
                    self.configure_management()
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
                self.configure_management()
                self.build_opener.reset_mock()
                args = self.command() if auth == "entra" else self.key_command()
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertIn("credential", err.lower())
                self.assertFalse(self.output.exists())
                self.build_opener.assert_not_called()

    def test_unexpected_cli_and_http_exceptions_do_not_expose_credentials(self):
        self.run.side_effect = [
            completed(context()), token(ARM_SECRET), RuntimeError(SECRET)
        ]
        code, _, err = self.invoke(self.command())
        self.assertEqual(code, 1)
        self.assertIn("operator", err)
        self.build_opener.assert_not_called()
        self.assertFalse(self.output.exists())

        for auth in ("entra", "key"):
            with self.subTest(auth=auth), mock.patch.dict(foundry.os.environ, {foundry.KEY_ENV: SECRET}):
                self.configure_management()
                self.build_opener.reset_mock(side_effect=True)
                self.build_opener.return_value.open.side_effect = RuntimeError(SECRET)
                args = self.command() if auth == "entra" else self.key_command()
                code, _, err = self.invoke(args)
                self.assertEqual(code, 1)
                self.assertIn("connectivity", err)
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
                self.configure_management()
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
        self.configure_management()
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
                self.configure_management()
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
                self.configure_management()

                def open_with_failure(path, *args, **kwargs):
                    handle = original_open(path, *args, **kwargs)
                    mode = args[0] if args else kwargs.get("mode", "r")
                    if path != self.output or mode != "x+b":
                        return handle

                    class PartialWriter:
                        def __enter__(self):
                            return self

                        def __exit__(self, *exc):
                            handle.close()

                        def fileno(self):
                            return handle.fileno()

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


class ArmTransport(unittest.TestCase):
    def setUp(self):
        self.workspace_root = ROOT / "out" / ("curl-workspaces-" + uuid.uuid4().hex)
        self.workspace_root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.workspace_root)
        mock.patch.dict(foundry.os.environ, {}, clear=True).start()
        mock.patch.object(foundry.tempfile, "tempdir", str(self.workspace_root)).start()
        mock.patch.object(foundry, "credential_executable", side_effect=lambda name: foundry.shutil.which(name)).start()
        self.proxies = mock.patch.object(foundry.urllib.request, "getproxies", return_value={}).start()
        self.bypass = mock.patch.object(foundry.urllib.request, "proxy_bypass", return_value=False).start()
        self.context = mock.patch.object(foundry.ssl, "create_default_context", return_value=mock.sentinel.tls).start()
        self.build = mock.patch.object(foundry.urllib.request, "build_opener").start()
        self.addCleanup(mock.patch.stopall)
        self.response = self.build.return_value.open.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"ok": true}'
        self.url = foundry.ARM_ORIGIN + ACCOUNT + "?api-version=2024-10-01"

    def request(self, url=None):
        return foundry.arm_request(url or self.url, ARM_SECRET, "Management read failed.")

    def test_direct_get_uses_fixed_origin_bearer_and_redirect_guard(self):
        self.assertEqual(self.request(), b'{"ok": true}')
        self.context.assert_called_once_with(cafile=None)
        request = self.build.return_value.open.call_args.args[0]
        self.assertEqual((request.full_url, request.get_method()), (self.url, "GET"))
        self.assertEqual(request.get_header("Authorization"), "Bearer " + ARM_SECRET)
        self.assertEqual(request.get_header("Accept"), "application/json")
        self.assertEqual(self.build.return_value.open.call_args.kwargs["timeout"], 90)
        handlers = self.build.call_args.args
        self.assertTrue(any(isinstance(handler, foundry.NoRedirect) for handler in handlers))
        self.assertTrue(any(isinstance(handler, urllib.request.HTTPSHandler) for handler in handlers))

    def test_wrong_origins_and_proxy_schemes_never_send_a_token(self):
        urls = [
            "http://management.azure.com/resource",
            "https://management.azure.com.evil.example/resource",
            "https://management.azure.com@evil.example/resource",
            "https://management.azure.com:443/resource",
            "https://management.azure.com/resource#fragment",
        ]
        for url in urls:
            with self.subTest(url=url), self.assertRaises(foundry.FoundryError):
                self.request(url)
        self.proxies.assert_not_called()
        self.build.assert_not_called()

        self.proxies.return_value = {"https": "file://evil.example"}
        with self.assertRaisesRegex(foundry.FoundryError, "Unsupported proxy"):
            self.request()
        self.build.assert_not_called()

    def test_http_proxy_and_custom_ca_use_verified_tls(self):
        self.proxies.return_value = {"https": "proxy.example:8080"}
        for variable, is_directory in (("REQUESTS_CA_BUNDLE", False), ("CURL_CA_BUNDLE", True)):
            with self.subTest(variable=variable), mock.patch.dict(
                foundry.os.environ, {variable: "test-ca-bundle"}, clear=True
            ), mock.patch.object(foundry.os.path, "isdir", return_value=is_directory):
                self.context.reset_mock()
                self.build.reset_mock()
                self.assertEqual(self.request(), b'{"ok": true}')
                expected = {"capath" if is_directory else "cafile": "test-ca-bundle"}
                self.context.assert_called_once_with(**expected)
                proxy_handler = next(
                    handler for handler in self.build.call_args.args
                    if isinstance(handler, urllib.request.ProxyHandler)
                )
                self.assertEqual(proxy_handler.proxies["https"], "http://proxy.example:8080")
                https_handler = next(
                    handler for handler in self.build.call_args.args
                    if isinstance(handler, urllib.request.HTTPSHandler)
                )
                self.assertIs(https_handler._context, mock.sentinel.tls)

    def test_proxy_containing_active_credential_is_never_used(self):
        self.proxies.return_value = {"https": "http://user:" + ARM_SECRET + "@proxy.example"}
        with self.assertRaises(foundry.FoundryError) as error:
            self.request()
        self.assertNotIn(ARM_SECRET, str(error.exception))
        self.build.assert_not_called()

    def test_all_proxy_is_used_for_an_https_management_request(self):
        self.proxies.return_value = {"all": "http://proxy.example:8080"}
        self.assertEqual(self.request(), b'{"ok": true}')
        proxy_handler = next(
            handler for handler in self.build.call_args.args
            if isinstance(handler, urllib.request.ProxyHandler)
        )
        self.assertEqual(proxy_handler.proxies["https"], "http://proxy.example:8080")

    def fake_requests(self, status=200):
        response = mock.MagicMock()
        response.status_code = status
        response.content = b'{"ok": true}'
        session = mock.MagicMock()
        session.get.return_value.__enter__.return_value = response
        library = types.SimpleNamespace(auth=types.SimpleNamespace(AuthBase=object), Session=mock.MagicMock())
        library.Session.return_value.__enter__.return_value = session
        return library, session, response

    def test_https_and_socks_proxies_never_use_plain_urllib_tunneling(self):
        for scheme in ("https", "socks5", "socks5h"):
            with self.subTest(scheme=scheme):
                self.proxies.return_value = {"https": scheme + "://proxy.example:8080"}
                library, session, _ = self.fake_requests()
                with mock.patch.dict(foundry.sys.modules, {"requests": library, "socks": types.ModuleType("socks")}):
                    self.assertEqual(self.request(), b'{"ok": true}')
                kwargs = session.get.call_args.kwargs
                self.assertEqual(session.get.call_args.args, (self.url,))
                self.assertEqual(kwargs["timeout"], 90)
                self.assertIs(kwargs["allow_redirects"], False)
                prepared = types.SimpleNamespace(headers={})
                self.assertIs(kwargs["auth"](prepared), prepared)
                self.assertEqual(prepared.headers["Authorization"], "Bearer " + ARM_SECRET)
                self.build.assert_not_called()

    def test_no_proxy_bypasses_the_https_proxy_path(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        self.bypass.return_value = True
        with mock.patch.dict(foundry.sys.modules, {"requests": None}):
            self.assertEqual(self.request(), b'{"ok": true}')
        self.bypass.assert_called_once_with("management.azure.com")
        self.build.assert_called_once()

    def test_missing_optional_proxy_transport_fails_closed(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value=None):
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertIn("optional requests", str(error.exception))
        self.assertIn("curl", str(error.exception))
        self.assertNotIn(ARM_SECRET, str(error.exception))
        self.build.assert_not_called()

    def test_missing_socks_dependency_fails_closed(self):
        self.proxies.return_value = {"https": "socks5://proxy.example:8080"}
        library, session, _ = self.fake_requests()
        with mock.patch.dict(foundry.sys.modules, {"requests": library, "socks": None}), \
             mock.patch.object(foundry.shutil, "which", return_value=None):
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertIn("SOCKS dependencies", str(error.exception))
        self.assertIn("curl", str(error.exception))
        self.assertNotIn(ARM_SECRET, str(error.exception))
        session.get.assert_not_called()
        self.build.assert_not_called()

    def curl_version(self, features=b"SSL HTTPS-proxy"):
        return subprocess.CompletedProcess(
            ["curl"], 0,
            b"curl 8.21.0 (test) libcurl/8.21.0\nProtocols: http https\nFeatures: " + features + b"\n",
            b"",
        )

    def test_missing_proxy_dependencies_use_stdin_only_curl(self):
        proxy_user = "synthetic-proxy-user"
        proxy_password = "synthetic-proxy-password"
        for scheme in ("https", "socks4", "socks4a", "socks5", "socks5h"):
            with self.subTest(scheme=scheme):
                proxy = f"{scheme}://{proxy_user}:{proxy_password}@proxy.example:8443"
                self.proxies.return_value = {"https": proxy}
                responses = [
                    self.curl_version(),
                    subprocess.CompletedProcess(["curl"], 0, b'{"ok": true}\n200', b""),
                ]
                with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                     mock.patch.dict(foundry.os.environ, {
                         "HTTPS_PROXY": proxy, "AZURE_OPENAI_API_KEY": SECRET,
                         "REQUESTS_CA_BUNDLE": "synthetic-ca.pem",
                     }), \
                     mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                     mock.patch.object(foundry.subprocess, "run", side_effect=responses) as run:
                    self.assertEqual(self.request(), b'{"ok": true}')
                self.assertEqual(run.call_count, 2)
                version, request = run.call_args_list
                self.assertEqual(version.args[0][1:], ["--disable", "--version"])
                args = request.args[0]
                self.assertEqual(args[1:4], ["--disable", "--config", "-"])
                self.assertIn("--proto", args)
                self.assertIn("=https", args)
                self.assertNotIn("--location", args)
                self.assertNotIn("--insecure", args)
                self.assertNotIn("--proxy-insecure", args)
                self.assertIn("--no-insecure", args)
                self.assertIn("--no-proxy-insecure", args)
                self.assertEqual(args[args.index("--retry") + 1], "0")
                self.assertEqual(args[args.index("--max-redirs") + 1], "0")
                self.assertEqual(args[args.index("--url") + 1], self.url)
                self.assertFalse(request.kwargs.get("shell", False))
                self.assertTrue(request.kwargs["capture_output"])
                self.assertEqual(request.kwargs["timeout"], 95)
                payload = request.kwargs["input"]
                self.assertIn(b"Authorization: Bearer " + ARM_SECRET.encode(), payload)
                self.assertIn(proxy.encode(), payload)
                expected_ca = str(Path.cwd() / "synthetic-ca.pem").replace("\\", "\\\\").replace('"', '\\"')
                self.assertIn(f'cacert = "{expected_ca}"'.encode(), payload)
                if scheme == "https":
                    self.assertIn(f'proxy-cacert = "{expected_ca}"'.encode(), payload)
                for call in run.call_args_list:
                    exposed = repr(call.args) + repr(call.kwargs.get("env"))
                    for secret in (ARM_SECRET, SECRET, proxy_user, proxy_password):
                        self.assertNotIn(secret, exposed)
                    self.assertNotIn("AZURE_OPENAI_API_KEY", call.kwargs.get("env", {}))
                self.build.assert_not_called()

    def test_curl_uses_unique_cleaned_workspaces_on_success_and_redirect(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        workspaces = []
        for status in (200, 302):
            calls = []

            def invoke(command, **kwargs):
                cwd = Path(kwargs["cwd"])
                self.assertTrue(cwd.is_dir())
                self.assertEqual(list(cwd.iterdir()), [])
                self.assertEqual(cwd.parent, self.workspace_root)
                self.assertNotEqual(cwd, Path.cwd())
                self.assertNotIn(ARM_SECRET, str(cwd))
                calls.append(cwd)
                if "--version" in command:
                    return self.curl_version()
                return subprocess.CompletedProcess(command, 0, f"{{}}\n{status}".encode(), b"")

            with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.subprocess, "run", side_effect=invoke):
                if status == 200:
                    self.assertEqual(self.request(), b"{}")
                else:
                    with self.assertRaises(foundry.FoundryError):
                        self.request()
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0], calls[1])
            self.assertFalse(calls[0].exists())
            workspaces.append(calls[0])
        self.assertNotEqual(workspaces[0], workspaces[1])

    def test_curl_preserves_windows_paths_and_rejects_token_reflections(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        variables = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PROGRAMDATA", "LOCALAPPDATA",
                     "APPDATA", "USERPROFILE", "HOME", "ALLUSERSPROFILE", "TEMP", "TMP", "TMPDIR")
        values = {name: str(ROOT / "out" / name.lower()) for name in variables}
        responses = [self.curl_version(), subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")]
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.dict(foundry.os.environ, values), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run", side_effect=responses) as run:
            self.assertEqual(self.request(), b"{}")
        for call in run.call_args_list:
            for name, value in values.items():
                self.assertEqual(call.kwargs["env"][name], value)
        for name in variables:
            with self.subTest(variable=name), mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.dict(foundry.os.environ, {name: ARM_SECRET}, clear=True), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.subprocess, "run") as run:
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                run.assert_not_called()

    def test_curl_workspace_errors_are_safe_and_stop_requests(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        for workspace in (OSError(ARM_SECRET), mock.MagicMock()):
            if not isinstance(workspace, Exception):
                workspace.__enter__.return_value = ARM_SECRET
            with self.subTest(workspace=type(workspace).__name__), \
                 mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.tempfile, "TemporaryDirectory",
                                   side_effect=workspace if isinstance(workspace, Exception) else None,
                                   return_value=workspace), \
                 mock.patch.object(foundry.subprocess, "run") as run:
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                run.assert_not_called()

    def test_curl_workspace_cleanup_failure_is_not_reported_as_success(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        workspace = mock.MagicMock()
        workspace.__enter__.return_value = str(ROOT / "out" / "mock-curl-workspace")
        workspace.__exit__.side_effect = OSError(ARM_SECRET)
        responses = [self.curl_version(), subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")]
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.tempfile, "TemporaryDirectory", return_value=workspace), \
             mock.patch.object(foundry.subprocess, "run", side_effect=responses):
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertNotIn(ARM_SECRET, str(error.exception))
        workspace.__exit__.assert_called_once()

    def test_missing_socks_module_falls_back_without_using_requests(self):
        self.proxies.return_value = {"https": "socks5://proxy.example:8080"}
        library, session, _ = self.fake_requests()
        responses = [self.curl_version(), subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")]
        with mock.patch.dict(foundry.sys.modules, {"requests": library, "socks": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run", side_effect=responses):
            self.assertEqual(self.request(), b"{}")
        session.get.assert_not_called()

    def test_curl_config_escapes_proxy_values_without_creating_options(self):
        proxy = 'https://user:pass"\\segment@proxy.example:8443'
        self.proxies.return_value = {"https": proxy}
        responses = [self.curl_version(), subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")]
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run", side_effect=responses) as run:
            self.assertEqual(self.request(), b"{}")
        lines = run.call_args.kwargs["input"].decode().splitlines()
        self.assertIn('proxy = "https://user:pass\\"\\\\segment@proxy.example:8443"', lines)
        self.assertEqual(len(lines), 3)

    def test_curl_refuses_unsafe_or_unsupported_configuration_before_sending_token(self):
        cases = (
            (b"curl 7.41.0\nProtocols: https\nFeatures: SSL HTTPS-proxy\n", "old"),
            (b"curl 8.21.0\nProtocols: http\nFeatures: SSL HTTPS-proxy\n", "no HTTPS"),
            (b"curl 8.21.0\nProtocols: https\nFeatures: SSL\n", "no HTTPS proxy"),
            (b"not curl", "invalid version"),
        )
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        for version, label in cases:
            with self.subTest(reason=label), mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.subprocess, "run", return_value=subprocess.CompletedProcess(
                     ["curl"], 0, version, ARM_SECRET.encode()
                 )) as run:
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                run.assert_called_once()
                self.assertNotIn("input", run.call_args.kwargs)

    def test_curl_rejects_token_in_ca_path_or_proxy_before_starting(self):
        cases = (
            ({"https": "https://proxy.example:8080"}, {"REQUESTS_CA_BUNDLE": ARM_SECRET + ".pem"}),
            ({"https": "https://user:" + ARM_SECRET + "@proxy.example"}, {}),
            ({"https": "https://proxy.example:8080"}, {"PATH": ARM_SECRET}),
            ({"https": "https://proxy.example:8080\nheader = injected"}, {}),
        )
        for proxies, environment in cases:
            with self.subTest(proxies=proxies), mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.dict(foundry.os.environ, environment, clear=True), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.subprocess, "run") as run:
                self.proxies.return_value = proxies
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                run.assert_not_called()

    def test_curl_rejects_ca_directories_instead_of_ignoring_trust(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.dict(foundry.os.environ, {"REQUESTS_CA_BUNDLE": "ca-directory"}), \
             mock.patch.object(foundry.os.path, "isdir", return_value=True), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run") as run:
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertIn("directory", str(error.exception).lower())
        run.assert_not_called()

    def test_curl_rejects_token_introduced_by_resolving_relative_ca_path(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.dict(foundry.os.environ, {"REQUESTS_CA_BUNDLE": "ca.pem"}), \
             mock.patch.object(foundry.os.path, "abspath", return_value=ARM_SECRET + "\\ca.pem"), \
             mock.patch.object(foundry.subprocess, "run") as run:
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertNotIn(ARM_SECRET, str(error.exception))
        run.assert_not_called()

    def test_curl_rejects_token_matching_its_static_version_arguments(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run") as run:
            with self.assertRaises(foundry.FoundryError):
                foundry.arm_request(self.url, "--disable", "Management read failed.")
        run.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows batch-file handling only")
    def test_curl_refuses_windows_batch_wrappers(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.cmd"), \
             mock.patch.object(foundry.subprocess, "run") as run:
            with self.assertRaises(foundry.FoundryError):
                self.request()
        run.assert_not_called()

    def test_curl_redirects_failures_and_malformed_status_are_sanitized(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        results = tuple(
            subprocess.CompletedProcess(["curl"], 0, ARM_SECRET.encode() + f"\n{status}".encode(), ARM_SECRET.encode())
            for status in (301, 302, 303, 307, 308, 401, 403, 500)
        ) + (
            subprocess.CompletedProcess(["curl"], 0, ARM_SECRET.encode() + b"\nXYZ", ARM_SECRET.encode()),
            subprocess.CompletedProcess(["curl"], 7, ARM_SECRET.encode(), ARM_SECRET.encode()),
            subprocess.TimeoutExpired(["curl"], 95, output=ARM_SECRET, stderr=ARM_SECRET),
        )
        for response in results:
            with self.subTest(response=type(response).__name__), \
                 mock.patch.dict(foundry.sys.modules, {"requests": None}), \
                 mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
                 mock.patch.object(foundry.subprocess, "run", side_effect=[self.curl_version(), response]) as run:
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                self.assertEqual(run.call_count, 2)
                if (isinstance(response, subprocess.CompletedProcess)
                        and response.stdout[-3:].isdigit() and 300 <= int(response.stdout[-3:]) < 400):
                    self.assertIn("redirect", str(error.exception).lower())

    def test_curl_management_body_is_checked_for_reflected_token(self):
        self.proxies.return_value = {"https": "socks5://proxy.example:8080"}
        response = subprocess.CompletedProcess(["curl"], 0, arm_json(account()).replace(
            b"eastus2", ARM_SECRET.encode()
        ) + b"\n200", b"")
        with mock.patch.dict(foundry.sys.modules, {"requests": None}), \
             mock.patch.object(foundry.shutil, "which", return_value="C:\\tools\\curl.exe"), \
             mock.patch.object(foundry.subprocess, "run", side_effect=[self.curl_version(), response]):
            with self.assertRaises(foundry.FoundryError) as error:
                foundry.arm_get(ACCOUNT, ARM_SECRET, "Management read failed.")
        self.assertNotIn(ARM_SECRET, str(error.exception))
        self.assertIn("credential", str(error.exception).lower())

    def test_https_proxy_refuses_redirect_and_sanitizes_errors(self):
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        for status in (301, 302, 307, 308, 401, 500):
            with self.subTest(status=status):
                library, session, _ = self.fake_requests(status)
                with mock.patch.dict(foundry.sys.modules, {"requests": library}):
                    with self.assertRaises(foundry.FoundryError) as error:
                        self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                if status < 400:
                    self.assertIn("redirect", str(error.exception))
                session.get.assert_called_once()
                self.build.assert_not_called()

        library, session, _ = self.fake_requests()
        session.get.side_effect = RuntimeError(ARM_SECRET)
        with mock.patch.dict(foundry.sys.modules, {"requests": library}):
            with self.assertRaises(foundry.FoundryError) as error:
                self.request()
        self.assertNotIn(ARM_SECRET, str(error.exception))

    def test_real_requests_uses_proxy_ca_and_does_not_follow_redirects(self):
        try:
            import requests
        except ImportError:
            self.skipTest("requests is optional")
        self.proxies.return_value = {"https": "https://proxy.example:8080"}
        env = {"HTTPS_PROXY": "https://proxy.example:8080", "REQUESTS_CA_BUNDLE": "synthetic-ca.pem"}
        for status in (200, 302):
            with self.subTest(status=status):
                session, adapter = capturing_requests_session(requests, status, b'{"ok": true}')
                with mock.patch.dict(foundry.os.environ, env, clear=True), \
                     mock.patch.object(requests, "Session", return_value=session), \
                     mock.patch.object(requests.sessions, "get_netrc_auth", return_value=("other", "secret")) as netrc:
                    if status == 200:
                        self.assertEqual(self.request(), b'{"ok": true}')
                    else:
                        with self.assertRaisesRegex(foundry.FoundryError, "redirect"):
                            self.request()
                self.assertEqual(len(adapter.calls), 1)
                request, settings = adapter.calls[0]
                self.assertEqual(request.headers["Authorization"], "Bearer " + ARM_SECRET)
                self.assertEqual(settings["proxies"]["https"], env["HTTPS_PROXY"])
                self.assertEqual(settings["verify"], env["REQUESTS_CA_BUNDLE"])
                if status == 200:
                    netrc.assert_not_called()

    def test_urllib_redirects_and_http_errors_are_not_followed_or_echoed(self):
        for status in (301, 302, 303, 307, 308, 401, 500):
            with self.subTest(status=status):
                body = io.BytesIO(ARM_SECRET.encode())
                body.read = mock.Mock(wraps=body.read)
                self.build.return_value.open.side_effect = urllib.error.HTTPError(
                    self.url, status, ARM_SECRET, {"Location": "https://evil.example"}, body
                )
                with self.assertRaises(foundry.FoundryError) as error:
                    self.request()
                self.assertNotIn(ARM_SECRET, str(error.exception))
                if status < 400:
                    self.assertIn("redirect", str(error.exception))
                body.read.assert_not_called()
                self.assertTrue(body.closed)
        self.build.return_value.open.side_effect = None
        self.response.status = 302
        with self.assertRaisesRegex(foundry.FoundryError, "redirect"):
            self.request()


@unittest.skipUnless(os.name == "posix", "POSIX executable discovery")
class PosixExecutableDiscovery(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "out" / ("posix-executable-search-" + uuid.uuid4().hex)
        self.project = self.root / "project"
        self.cwd = self.project / "nested"
        self.relative_tools = self.cwd / "bin"
        self.relative_virtualenv = self.cwd / ".venv" / "bin"
        self.project_tools = self.project / ".venv" / "bin"
        self.first = self.root / "first"
        self.second = self.root / "second"
        self.scratch = self.root / "scratch"
        for directory in (self.cwd, self.relative_tools, self.relative_virtualenv,
                          self.project_tools, self.first, self.second, self.scratch):
            directory.mkdir(parents=True)
        for directory in (self.cwd, self.project, self.relative_tools, self.relative_virtualenv,
                          self.project_tools, self.first, self.second):
            for name in ("az", "curl"):
                fixture = directory / name
                fixture.write_bytes(b"inert executable fixture")
                fixture.chmod(0o755)
        original_cwd = Path.cwd()
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(os.chdir, original_cwd)
        os.chdir(self.cwd)
        self.environment = {
            "PATH": os.pathsep.join(("", ".", "bin/..", str(self.cwd), str(self.first), str(self.second))),
        }

    def test_unsafe_entries_are_skipped_and_first_absolute_path_is_used(self):
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True), \
             mock.patch.object(foundry.tempfile, "tempdir", str(self.scratch)):
            for name in ("az", "curl"):
                self.assertEqual(Path(shutil.which(name)).resolve(), (self.cwd / name).resolve())
                self.assertEqual(foundry.credential_executable(name), str((self.first / name).resolve()))
            with mock.patch.object(foundry.subprocess, "run", return_value=completed({"token": "synthetic"})) as run:
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                self.assertEqual(run.call_args.args[0][0], str((self.first / "az").resolve()))
            version = subprocess.CompletedProcess(
                ["curl"], 0, b"curl 8.21.0\nProtocols: https\nFeatures: SSL HTTPS-proxy\n", b""
            )
            response = subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")
            with mock.patch.object(foundry.subprocess, "run", side_effect=[version, response]) as run:
                self.assertEqual(foundry._curl_arm_get(
                    foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                    "https://proxy.example:8443", "https", "requests unavailable",
                ), b"{}")
                for call in run.call_args_list:
                    self.assertEqual(call.args[0][0], str((self.first / "curl").resolve()))
                    self.assertNotIn(ARM_SECRET, repr(call.args) + repr(call.kwargs.get("env")))
                self.assertIn(ARM_SECRET.encode(), run.call_args.kwargs["input"])

    def test_unsafe_entries_only_fail_closed(self):
        for path in (os.pathsep.join(("", ".", "bin/..", str(self.cwd))), ""):
            with self.subTest(path=path), \
                 mock.patch.dict(foundry.os.environ, {"PATH": path}, clear=True), \
                 mock.patch.object(foundry.subprocess, "run") as run:
                self.assertIsNone(foundry.credential_executable("az"))
                self.assertIsNone(foundry.credential_executable("curl"))
                with self.assertRaises(foundry.FoundryError):
                    foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                with self.assertRaises(foundry.FoundryError) as error:
                    foundry._curl_arm_get(
                        foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                        "https://proxy.example:8443", "https", "requests unavailable",
                    )
                self.assertNotIn(ARM_SECRET, str(error.exception))
                run.assert_not_called()

    def test_unset_path_uses_safe_absolute_default_directories(self):
        unsafe = ("", ".", "bin", str(self.cwd))
        with mock.patch.dict(foundry.os.environ, {}, clear=True), \
             mock.patch.object(foundry.os, "defpath", os.pathsep.join((*unsafe, str(self.first), str(self.second)))):
            for name in ("az", "curl"):
                self.assertEqual(foundry.credential_executable(name), str(self.first / name))
            with mock.patch.object(foundry.subprocess, "run", return_value=completed({"token": "synthetic"})) as run:
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                self.assertEqual(run.call_args.args[0][0], str(self.first / "az"))
        with mock.patch.dict(foundry.os.environ, {}, clear=True), \
             mock.patch.object(foundry.os, "defpath", os.pathsep.join(unsafe)):
            for name in ("az", "curl"):
                self.assertIsNone(foundry.credential_executable(name))

    def test_each_unsafe_entry_is_ignored_before_a_trusted_directory(self):
        for entry, fixture in (("", self.cwd), (".", self.cwd), ("bin/..", self.cwd), (str(self.cwd), self.cwd)):
            with self.subTest(entry=entry), \
                 mock.patch.dict(foundry.os.environ, {"PATH": os.pathsep.join((entry, str(self.first)))}, clear=True):
                for name in ("az", "curl"):
                    self.assertEqual(Path(shutil.which(name)).resolve(), (fixture / name).resolve())
                    self.assertEqual(foundry.credential_executable(name), str((self.first / name).resolve()))

    def test_explicit_project_virtualenv_path_is_usable(self):
        self.environment["PATH"] = os.pathsep.join(("", ".", str(self.cwd), str(self.project_tools), str(self.first)))
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True):
            for name in ("az", "curl"):
                self.assertEqual(foundry.credential_executable(name),
                                 str((self.project_tools / name).resolve()))

    def test_explicit_relative_non_cwd_paths_are_usable_in_configured_order(self):
        for entry, directory in (("bin", self.relative_tools), ("./.venv/bin", self.relative_virtualenv),
                                 ("..", self.project)):
            with self.subTest(entry=entry), \
                 mock.patch.dict(foundry.os.environ, {"PATH": os.pathsep.join((entry, str(self.first)))}, clear=True):
                for name in ("az", "curl"):
                    executable = foundry.credential_executable(name)
                    self.assertTrue(Path(executable).is_absolute())
                    self.assertEqual(Path(executable).resolve(), (directory / name).resolve())
                with mock.patch.object(foundry.subprocess, "run",
                                       return_value=completed({"token": "synthetic"})) as run:
                    foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                    self.assertEqual(Path(run.call_args.args[0][0]).resolve(), (directory / "az").resolve())
                if entry == "./.venv/bin":
                    version = subprocess.CompletedProcess(
                        ["curl"], 0, b"curl 8.21.0\nProtocols: https\nFeatures: SSL HTTPS-proxy\n", b""
                    )
                    response = subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")
                    with mock.patch.object(foundry.tempfile, "tempdir", str(self.scratch)), \
                         mock.patch.object(foundry.subprocess, "run", side_effect=[version, response]) as run:
                        self.assertEqual(foundry._curl_arm_get(
                            foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                            "https://proxy.example:8443", "https", "requests unavailable",
                        ), b"{}")
                        for call in run.call_args_list:
                            executable = Path(call.args[0][0])
                            self.assertTrue(executable.is_absolute())
                            self.assertEqual(executable.resolve(), (directory / "curl").resolve())
                            self.assertNotIn(ARM_SECRET, repr(call.args) + repr(call.kwargs.get("env")))
                        self.assertIn(ARM_SECRET.encode(), run.call_args.kwargs["input"])

    def test_directory_alias_to_current_directory_is_rejected(self):
        alias = self.root / "cwd-alias"
        try:
            os.symlink(self.cwd, alias, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks are unavailable")
        for entry in (str(alias), os.path.relpath(alias, self.cwd)):
            with self.subTest(entry=entry), \
                 mock.patch.dict(foundry.os.environ, {"PATH": os.pathsep.join((entry, str(self.first)))}, clear=True):
                for name in ("az", "curl"):
                    self.assertEqual(foundry.credential_executable(name), str((self.first / name).resolve()))

    def test_explicit_executable_alias_preserves_the_posix_invocation_path(self):
        alias = self.root / "tools-alias"
        try:
            os.symlink(self.first, alias, target_is_directory=True)
            for name in ("az", "curl"):
                (self.first / name).unlink()
                os.symlink(self.project_tools / name, self.first / name)
        except OSError:
            self.skipTest("symlinks are unavailable")
        with mock.patch.dict(foundry.os.environ, {"PATH": str(alias)}, clear=True):
            for name in ("az", "curl"):
                self.assertEqual(foundry.credential_executable(name), str(alias / name))
            with mock.patch.object(foundry.subprocess, "run", return_value=completed({"token": "synthetic"})) as run:
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                self.assertEqual(run.call_args.args[0][0], str(alias / "az"))


@unittest.skipUnless(os.name == "nt", "Windows executable discovery")
class WindowsExecutableDiscovery(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "out" / ("executable-search-" + uuid.uuid4().hex)
        self.project = self.root / "project"
        self.cwd = self.project / "nested"
        self.project_tools = self.project / ".venv" / "Scripts"
        self.first = self.root / "first"
        self.second = self.root / "second"
        self.scratch = self.root / "scratch"
        for directory in (self.cwd, self.project_tools, self.first, self.second, self.scratch):
            directory.mkdir(parents=True)
        (self.project / ".git").mkdir()
        for directory in (self.cwd, self.project_tools, self.first, self.second):
            for name in ("az.cmd", "curl.exe"):
                (directory / name).write_bytes(b"inert executable fixture")
        original_cwd = Path.cwd()
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(os.chdir, original_cwd)
        os.chdir(self.cwd)
        self.environment = {
            "PATH": os.pathsep.join(("", ".", "..", str(self.cwd), str(self.first), str(self.second))),
            "PATHEXT": ".COM;.EXE;.BAT;.CMD",
        }

    def test_implicit_cwd_is_rejected_and_first_trusted_path_is_passed_to_subprocess(self):
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True), \
             mock.patch.object(foundry.tempfile, "tempdir", str(self.scratch)):
            self.assertNotIn("NoDefaultCurrentDirectoryInExePath", os.environ)
            for name, suffix in (("az", ".cmd"), ("curl", ".exe")):
                self.assertEqual(Path(shutil.which(name)).resolve(), (self.cwd / (name + suffix)).resolve())
                self.assertEqual(foundry.credential_executable(name), str((self.first / (name + suffix)).resolve()))
            with mock.patch.object(foundry.shutil, "which", side_effect=AssertionError("implicit cwd search")), \
                 mock.patch.object(foundry.subprocess, "run", return_value=completed({"token": "synthetic"})) as run:
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                self.assertEqual(run.call_args.args[0][0], str((self.first / "az.cmd").resolve()))
            version = subprocess.CompletedProcess(
                ["curl"], 0, b"curl 8.21.0\nProtocols: https\nFeatures: SSL HTTPS-proxy\n", b""
            )
            response = subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")
            with mock.patch.object(foundry.shutil, "which", side_effect=AssertionError("implicit cwd search")), \
                 mock.patch.object(foundry.subprocess, "run", side_effect=[version, response]) as run:
                self.assertEqual(foundry._curl_arm_get(
                    foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                    "https://proxy.example:8443", "https", "requests unavailable",
                ), b"{}")
                for call in run.call_args_list:
                    self.assertEqual(call.args[0][0], str((self.first / "curl.exe").resolve()))
                    self.assertNotIn(ARM_SECRET, repr(call.args) + repr(call.kwargs.get("env")))
                self.assertIn(ARM_SECRET.encode(), run.call_args.kwargs["input"])

    def test_unsafe_path_entries_only_fail_closed(self):
        self.environment["PATH"] = os.pathsep.join(("", ".", "..", "\\rooted", "C:relative", str(self.cwd)))
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True), \
             mock.patch.object(foundry.shutil, "which", side_effect=AssertionError("implicit cwd search")), \
             mock.patch.object(foundry.subprocess, "run") as run:
            self.assertIsNone(foundry.credential_executable("az"))
            self.assertIsNone(foundry.credential_executable("curl"))
            with self.assertRaises(foundry.FoundryError):
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
            with self.assertRaises(foundry.FoundryError) as error:
                foundry._curl_arm_get(
                    foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                    "https://proxy.example:8443", "https", "requests unavailable",
                )
            self.assertNotIn(ARM_SECRET, str(error.exception))
            run.assert_not_called()

    def test_explicit_project_virtualenv_path_is_usable(self):
        self.environment["PATH"] = os.pathsep.join(("", ".", str(self.cwd), str(self.project_tools), str(self.first)))
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True), \
             mock.patch.object(foundry.tempfile, "tempdir", str(self.scratch)):
            for name, suffix in (("az", ".cmd"), ("curl", ".exe")):
                self.assertEqual(foundry.credential_executable(name),
                                 str((self.project_tools / (name + suffix)).resolve()))
            with mock.patch.object(foundry.subprocess, "run", return_value=completed({"token": "synthetic"})) as run:
                foundry.run_az(["account", "get-access-token"], "Azure CLI failed.")
                self.assertEqual(run.call_args.args[0][0], str((self.project_tools / "az.cmd").resolve()))
            version = subprocess.CompletedProcess(
                ["curl"], 0, b"curl 8.21.0\nProtocols: https\nFeatures: SSL HTTPS-proxy\n", b""
            )
            response = subprocess.CompletedProcess(["curl"], 0, b"{}\n200", b"")
            with mock.patch.object(foundry.subprocess, "run", side_effect=[version, response]) as run:
                self.assertEqual(foundry._curl_arm_get(
                    foundry.ARM_ORIGIN + "/synthetic", ARM_SECRET, "failed",
                    "https://proxy.example:8443", "https", "requests unavailable",
                ), b"{}")
                for call in run.call_args_list:
                    self.assertEqual(call.args[0][0], str((self.project_tools / "curl.exe").resolve()))
                self.assertIn(ARM_SECRET.encode(), run.call_args.kwargs["input"])

    def test_azure_cli_respects_configured_extension_order(self):
        (self.first / "az.exe").write_bytes(b"inert executable fixture")
        for extensions, expected in ((".CMD;.EXE", "az.cmd"), (".EXE;.CMD", "az.exe")):
            with self.subTest(pathext=extensions), \
                 mock.patch.dict(foundry.os.environ, dict(self.environment, PATHEXT=extensions), clear=True):
                self.assertEqual(foundry.credential_executable("az"), str((self.first / expected).resolve()))

    def test_directory_alias_to_current_directory_is_rejected(self):
        alias = self.root / "cwd-alias"
        try:
            os.symlink(self.cwd, alias, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks are unavailable")
        self.environment["PATH"] = os.pathsep.join((str(alias), str(self.first)))
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True):
            self.assertEqual(foundry.credential_executable("az"), str((self.first / "az.cmd").resolve()))
            self.assertEqual(foundry.credential_executable("curl"), str((self.first / "curl.exe").resolve()))

    def test_explicit_trusted_executable_alias_is_resolved(self):
        for name in ("az.cmd", "curl.exe"):
            (self.first / name).unlink()
            try:
                os.symlink(self.project_tools / name, self.first / name)
            except OSError:
                self.skipTest("file symlinks are unavailable")
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True):
            self.assertEqual(foundry.credential_executable("az"), str((self.project_tools / "az.cmd").resolve()))
            self.assertEqual(foundry.credential_executable("curl"), str((self.project_tools / "curl.exe").resolve()))

    def test_explicit_absolute_project_parent_is_usable(self):
        for name in ("az.cmd", "curl.exe"):
            (self.project / name).write_bytes(b"inert executable fixture")
        self.environment["PATH"] = os.pathsep.join((str(self.project), str(self.cwd), str(self.first)))
        with mock.patch.dict(foundry.os.environ, self.environment, clear=True):
            self.assertEqual(foundry.credential_executable("az"), str((self.project / "az.cmd").resolve()))
            self.assertEqual(foundry.credential_executable("curl"), str((self.project / "curl.exe").resolve()))


if __name__ == "__main__":
    unittest.main()
