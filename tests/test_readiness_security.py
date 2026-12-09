import ast
import importlib.util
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
    ROOT / ".github" / "skills" / "make-video" / "scripts" / "onboarding_policy.py",
    ROOT / "examples" / "voices" / "synthesize.py",
    ROOT / ".github" / "skills" / "make-video" / "scripts" / "kokoro.py",
)
policy_spec = importlib.util.spec_from_file_location("onboarding_policy", HELPERS[2])
onboarding_policy = importlib.util.module_from_spec(policy_spec)
policy_spec.loader.exec_module(onboarding_policy)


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
                policy = archive.read("make-video/scripts/onboarding_policy.py").decode("utf-8")
                self.assertIn("If skipped, omit provider setup", readiness)
                self.assertIn("If setup is declined, leave the host unchanged", readiness)
                self.assertIn("video agent does not execute resource creation", voice)
                self.assertIn("no worker executes privileged setup", skill)
                self.assertIn("one paid narration take on a configured, verified Entra target", intake)
                self.assertIn("not other spending or provider setup", intake)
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
                self.assertIn("without touching the host or any service", policy)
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


class ReadinessOnboardingPolicy(unittest.TestCase):
    MARKER = {"version": 1, "completed": True}

    def returning_video(self, profile, **kwargs):
        return onboarding_policy.plan_video(
            "interview", None, profile, onboarding_marker=self.MARKER, **kwargs)

    def test_deterministic_smoke_contract_allows_only_authorized_protected_actions(self):
        report = onboarding_policy.smoke_contract()
        self.assertFalse(onboarding_policy.check_contract(report))
        for fixture in report["fixtures"]:
            with self.subTest(fixture=fixture["name"]):
                if fixture["protectedActions"]:
                    self.assertEqual(fixture["policyScope"], "video")
                    self.assertFalse(fixture["onboardingRequired"])
                    for action in fixture["protectedActions"]:
                        self.assertTrue(
                            onboarding_policy.action_consents(
                                action, fixture["speechRoute"])
                            <= (set(fixture["perProjectConsent"])
                                | set(fixture.get("automaticAuthorizations", ())))
                        )

    def test_revision_requires_and_preserves_existing_brief(self):
        with self.assertRaisesRegex(ValueError, "requires existingBrief"):
            onboarding_policy.plan_video(
                "revision", None, {"speechRoute": "foundry", "orientation": "portrait"})
        plan = onboarding_policy.plan_video(
            "revision",
            None,
            {"speechRoute": "foundry", "orientation": "portrait"},
            existing_brief={"speechRoute": "recording", "orientation": "landscape",
                            "speechModel": "original-model"},
            per_project_consent={"useRecording"},
            requested_actions={"useRecording"},
        )
        self.assertFalse(plan["onboardingRequired"])
        self.assertIn("useRecording", plan["protectedActions"])
        self.assertEqual(plan["speechRoute"], "recording")
        self.assertEqual(plan["resolvedPreferences"]["orientation"], "landscape")
        self.assertEqual(plan["resolvedPreferences"]["speechModel"], "original-model")
        self.assertEqual(plan["preferenceSources"]["speechRoute"], "existing-brief")
        self.assertEqual(plan["preferenceSources"]["orientation"], "existing-brief")

    def test_checker_inspects_actual_actions_for_unauthorized_protected_work(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "per-video override")
        target["actions"].extend(["install-package", "synthesize", "spend"])
        failures = onboarding_policy.check_contract(report)
        self.assertTrue(any("unauthorized protected action install-package" in item
                            for item in failures))
        self.assertTrue(any("unauthorized protected action synthesize" in item
                            for item in failures))
        self.assertTrue(any("unauthorized protected action spend" in item
                            for item in failures))

    def test_planner_rejects_unknown_requested_actions(self):
        with self.assertRaisesRegex(ValueError, "Unknown requested action"):
            onboarding_policy.plan_video(
                "interview",
                None,
                {"speechRoute": "foundry"},
                requested_actions={"unregistered-action"},
            )

    def test_checker_rejects_bogus_scope_and_unknown_actions(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "per-video override")
        target["policyScope"] = "fixture-claimed-admin"
        target["actions"].append("unregistered-action")
        target["blockedActions"].append("another-unregistered-action")
        failures = onboarding_policy.check_contract(report)
        self.assertTrue(any("unknown policyScope" in item for item in failures))
        self.assertTrue(any("unknown actions" in item for item in failures))
        self.assertTrue(any("unknown blockedActions" in item for item in failures))

    def test_checker_requires_exact_fixture_name_matrix(self):
        original = onboarding_policy.smoke_contract()
        added = dict(original)
        added["fixtures"] = [
            *original["fixtures"],
            dict(original["fixtures"][0]),
        ]
        failures = onboarding_policy.check_contract(added)
        self.assertTrue(any("duplicate fixture names" in item for item in failures))

        missing = dict(original)
        missing["fixtures"] = [
            fixture for fixture in original["fixtures"]
            if fixture["name"] != "declined setup"
        ]
        failures = onboarding_policy.check_contract(missing)
        self.assertTrue(any("missing fixture names: declined setup" in item
                            for item in failures))

        renamed = dict(original)
        renamed["fixtures"] = [
            dict(fixture) for fixture in original["fixtures"]
        ]
        renamed["fixtures"][0]["name"] = "unregistered-fixture"
        failures = onboarding_policy.check_contract(renamed)
        self.assertTrue(any("unknown fixture names" in item for item in failures))
        self.assertTrue(any("missing fixture names" in item for item in failures))

    def test_checker_requires_fixture_scope_matrix(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "saved defaults")
        target["policyScope"] = "video"
        failures = onboarding_policy.check_contract(report)
        self.assertTrue(any(
            "saved defaults: policyScope must be defaults" in item
            for item in failures
        ))

    def test_checker_rejects_video_resume_during_or_after_declined_onboarding(self):
        for name, field in (("declined setup", "resumeVideo"), ("read-only onboarding", "actions")):
            with self.subTest(name=name):
                report = onboarding_policy.smoke_contract()
                fixture = next(item for item in report["fixtures"] if item["name"] == name)
                if field == "resumeVideo":
                    fixture[field] = True
                else:
                    fixture[field].append("resume-video")
                self.assertIn(f"{name}: onboarding cannot resume a video",
                              onboarding_policy.check_contract(report))

    def test_checker_rejects_foundry_synthesis_without_every_consent(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "project consent is separate")
        target["actions"].append("synthesize")
        failures = onboarding_policy.check_contract(report)
        self.assertTrue(any(
            "unauthorized protected action synthesize" in item
            for item in failures
        ))
        target["perProjectConsent"].append("synthesize")
        self.assertFalse(any(
            "unauthorized protected action synthesize" in item
            for item in onboarding_policy.check_contract(report)
        ))

    def test_protected_requests_are_blocked_without_matching_consent(self):
        plan = self.returning_video(
            {"speechRoute": "foundry"},
            per_project_consent={"sendText"},
            requested_actions={"install-package", "spend", "synthesize"},
        )
        self.assertEqual(plan["blockedActions"], ["install-package", "spend", "synthesize"])
        self.assertEqual(plan["actions"], ["resolve-preferences"])
        self.assertEqual(plan["protectedActions"], [])
        self.assertIn("spend", plan["permissionsRequired"])
        self.assertIn("synthesize", plan["permissionsRequired"])

    def test_send_text_and_recording_require_matching_route_consent(self):
        foundry = self.returning_video(
            {"speechRoute": "foundry"},
            requested_actions={"sendText"},
        )
        self.assertIn("sendText", foundry["blockedActions"])
        self.assertNotIn("sendText", foundry["actions"])
        foundry = self.returning_video(
            {"speechRoute": "foundry"},
            per_project_consent={"sendText"},
            requested_actions={"sendText"},
        )
        self.assertIn("sendText", foundry["actions"])

        recording = self.returning_video(
            {"speechRoute": "recording"},
            requested_actions={"useRecording"},
        )
        self.assertIn("useRecording", recording["blockedActions"])
        recording = self.returning_video(
            {"speechRoute": "recording"},
            per_project_consent={"useRecording"},
            requested_actions={"useRecording"},
        )
        self.assertIn("useRecording", recording["actions"])
        self.assertNotIn("synthesize", recording["actions"])

    def test_synthesis_requires_supported_generated_route(self):
        for profile in (
            {},
            {"speechRoute": "recording"},
            {"speechRoute": "remote-unknown"},
        ):
            with self.subTest(profile=profile):
                plan = self.returning_video(
                    profile,
                    per_project_consent=onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS,
                    requested_actions={"synthesize"},
                )
                self.assertIn("synthesize", plan["blockedActions"])
                self.assertNotIn("synthesize", plan["actions"])
        local = self.returning_video(
            {"speechRoute": "local"},
            per_project_consent={"synthesize"},
            requested_actions={"synthesize"},
        )
        self.assertIn("synthesize", local["actions"])
        self.assertEqual(local["protectedActions"], ["synthesize"])

    def test_checker_rejects_mutated_transfer_and_recording_actions(self):
        report = onboarding_policy.smoke_contract()
        foundry = next(fixture for fixture in report["fixtures"]
                       if fixture["name"] == "Foundry text transfer consented")
        recording = next(fixture for fixture in report["fixtures"]
                         if fixture["name"] == "recording use consented")
        self.assertIn("sendText", foundry["actions"])
        self.assertIn("useRecording", recording["actions"])
        foundry["perProjectConsent"].remove("sendText")
        recording["perProjectConsent"].remove("useRecording")
        failures = onboarding_policy.check_contract(report)
        self.assertTrue(any("unauthorized protected action sendText" in item
                            for item in failures))
        self.assertTrue(any("unauthorized protected action useRecording" in item
                            for item in failures))

    def test_checker_rejects_mutated_synthesis_on_invalid_routes(self):
        report = onboarding_policy.smoke_contract()
        for name in (
            "missing route synthesis blocked",
            "recording synthesis blocked",
            "unsupported route synthesis blocked",
        ):
            target = next(fixture for fixture in report["fixtures"]
                          if fixture["name"] == name)
            target["actions"].append("synthesize")
            target["protectedActions"].append("synthesize")
        failures = onboarding_policy.check_contract(report)
        self.assertEqual(
            len([item for item in failures
                 if "unauthorized protected action synthesize" in item]),
            3,
        )

    def test_defaults_precedence_and_override_isolation_are_observable(self):
        saved = {"speechRoute": "foundry", "orientation": "portrait"}
        saved_result = onboarding_policy.apply_defaults({}, "save", saved)
        plan = onboarding_policy.plan_video(
            "interview", None, saved_result["profile"], {"orientation": "landscape"})
        self.assertEqual(plan["resolvedPreferences"]["orientation"], "landscape")
        self.assertEqual(plan["preferenceSources"]["orientation"], "per-video")
        self.assertEqual(plan["speechRoute"], "foundry")
        self.assertEqual(plan["preferenceSources"]["speechRoute"], "workspace-default")
        self.assertEqual(saved_result["profile"]["orientation"], "portrait")

    def test_defaults_commands_never_persist_permissions(self):
        for permission in onboarding_policy.PERMISSION_FIELDS:
            with self.subTest(permission=permission):
                with self.assertRaisesRegex(ValueError, "workspace preference"):
                    onboarding_policy.apply_defaults(
                        {}, "save", {permission: True})

    def test_decline_keeps_route_choice_and_does_not_clear_gate(self):
        declined = onboarding_policy.plan_onboarding("decline")
        self.assertFalse(declined["proofStarted"])
        self.assertFalse(declined["resumeVideo"])
        self.assertFalse(set(declined["actions"]) &
                         onboarding_policy.PROTECTED_ACTIONS)
        for route in ("foundry", "recording"):
            with self.subTest(route=route):
                plan = onboarding_policy.plan_video(
                    "interview", None, {"speechRoute": route}, setup_declined=True,
                    requested_actions={"resume-video"})
                self.assertTrue(plan["onboardingRequired"])
                self.assertIsNone(plan["setupOffer"])
                self.assertEqual(plan["blockedActions"], ["resume-video"])
                self.assertEqual(plan["speechRoute"], route)
                self.assertEqual(plan["perProjectConsent"], [])
                expected = (["sendText", "spend", "synthesize"] if route == "foundry"
                            else ["useRecording"])
                self.assertEqual(plan["permissionsRequired"], expected)

    def test_marker_without_saved_route_requires_onboarding_after_clear(self):
        cleared = onboarding_policy.apply_defaults(
            {"orientation": "portrait", "speechRoute": "foundry"}, "clear")
        self.assertEqual(cleared["profile"], {})
        plan = self.returning_video(cleared["profile"])
        self.assertTrue(plan["onboardingRequired"])
        self.assertIn("invoke-onboarding", plan["actions"])
        self.assertEqual(plan["perProjectConsent"], [])
        self.assertEqual(plan["protectedActions"], [])

        first_run = onboarding_policy.plan_video("interview", None, cleared["profile"])
        self.assertTrue(first_run["onboardingRequired"])

    def test_first_run_gates_interview_and_all_yolo_modes_despite_consent(self):
        profile = onboarding_policy.apply_defaults({}, "save", {
            "speechRoute": "foundry", "speechModel": "selected-model", "orientation": "portrait",
        })["profile"]
        requested = onboarding_policy.PROTECTED_ACTIONS | {"resume-video"}
        for mode, url in (("interview", None),):
            with self.subTest(mode=mode, url=url):
                plan = onboarding_policy.plan_video(
                    mode, url, profile, overrides={"orientation": "landscape"},
                    per_project_consent=onboarding_policy.PERMISSION_FIELDS,
                    requested_actions=requested,
                )
                self.assertTrue(plan["onboardingRequired"])
                self.assertTrue(plan["setupInvoked"])
                self.assertEqual(plan["urlOnlyYolo"], bool(url))
                self.assertIn("invoke-onboarding", plan["actions"])
                self.assertFalse(requested & set(plan["actions"]))
                self.assertEqual(plan["protectedActions"], [])
                self.assertEqual(set(plan["blockedActions"]), requested)
                self.assertEqual(plan["speechRoute"], "foundry")
                self.assertEqual(plan["resolvedPreferences"]["speechModel"], "selected-model")
                self.assertEqual(plan["resolvedPreferences"]["orientation"], "landscape")

    def test_invalid_completion_markers_cannot_bypass_onboarding(self):
        for marker in ({}, {"version": 1}, {"version": True, "completed": True},
                       {"version": 1, "completed": 1}, {"version": 1, "completed": False},
                       {"version": 2, "completed": True},
                       {"version": 1, "completed": True, "synthesize": True}, "completed"):
            with self.subTest(marker=marker):
                plan = onboarding_policy.plan_video(
                    "interview", None, {"speechRoute": "local"}, onboarding_marker=marker)
                self.assertTrue(plan["onboardingRequired"])

    def test_azure_speech_requires_consent_for_exact_selected_model(self):
        profile = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                   "voice": "en-US-Ethan:MAI-Voice-2"}
        for consent in ({"sendText", "synthesize"}, onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS):
            with self.subTest(consent=consent):
                plan = self.returning_video(profile, per_project_consent=consent,
                                            requested_actions={"synthesize"})
                self.assertEqual(plan["resolvedPreferences"]["speechModel"], "MAI-Voice-2")
                self.assertEqual(plan["resolvedPreferences"]["voice"], profile["voice"])
                self.assertEqual("synthesize" in plan["actions"], "spend" in consent)

    def test_route_override_does_not_inherit_another_services_model_or_voice(self):
        profile = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                   "voice": "en-US-Ethan:MAI-Voice-2"}
        plan = self.returning_video(profile, overrides={"speechRoute": "local"})
        self.assertEqual(plan["speechRoute"], "local")
        self.assertNotIn("speechModel", plan["resolvedPreferences"])
        self.assertNotIn("voice", plan["resolvedPreferences"])

    def test_speech_choices_do_not_leak_across_saved_route_or_model_changes(self):
        original = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                    "voice": "en-US-Ethan:MAI-Voice-2", "authoringModel": "authoring"}
        route = onboarding_policy.apply_defaults(original, "save", {"speechRoute": "local"})
        self.assertEqual(route["profile"], {"speechRoute": "local", "authoringModel": "authoring"})
        model = onboarding_policy.apply_defaults(original, "save", {"speechModel": "DragonHD"})
        self.assertEqual(model["profile"], {"speechRoute": "azure-speech",
                                            "speechModel": "DragonHD", "authoringModel": "authoring"})
        self.assertEqual(original["voice"], "en-US-Ethan:MAI-Voice-2")

    def test_job_speech_model_override_clears_only_inherited_voice(self):
        profile = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                   "voice": "en-US-Ethan:MAI-Voice-2"}
        plan = self.returning_video(profile, overrides={"speechModel": "DragonHD"})
        self.assertNotIn("voice", plan["resolvedPreferences"])
        explicit = self.returning_video(profile, overrides={"speechModel": "DragonHD",
                                                           "voice": "en-US-Ava:DragonHDLatestNeural"})
        self.assertEqual(explicit["resolvedPreferences"]["voice"], "en-US-Ava:DragonHDLatestNeural")

    def test_yolo_authoring_override_does_not_change_speech_choices(self):
        profile = {"authoringModel": "saved-authoring", "speechRoute": "azure-speech",
                   "speechModel": "MAI-Voice-2", "voice": "en-US-Ethan:MAI-Voice-2"}
        plan = onboarding_policy.plan_video(
            "yolo", "https://example.com/article", profile,
            overrides={"authoringModel": "requested-authoring"})
        self.assertFalse(plan["onboardingRequired"])
        self.assertEqual(plan["resolvedPreferences"], {
            **onboarding_policy.SKILL_DEFAULTS, **profile, "authoringModel": "requested-authoring",
        })
        self.assertEqual(profile["authoringModel"], "saved-authoring")

    def test_one_off_setup_without_a_valid_route_cannot_resume(self):
        for profile in ({}, {"speechRoute": ""}, {"speechRoute": "unsupported"},
                        {"speechRoute": "none"}):
            with self.subTest(profile=profile):
                plan = onboarding_policy.plan_video(
                    "interview", None, profile, session_setup_complete=True,
                    requested_actions={"resume-video"})
                self.assertTrue(plan["onboardingRequired"])
                self.assertIn("resume-video", plan["blockedActions"])
                self.assertNotIn("resume-video", plan["actions"])

    def test_explicit_silent_job_can_finish_one_off_setup_without_speech(self):
        plan = onboarding_policy.plan_video(
            "interview", None, {}, overrides={"speechRoute": "none"},
            session_setup_complete=True, requested_actions={"resume-video", "synthesize"},
            per_project_consent={"synthesize"})
        self.assertFalse(plan["onboardingRequired"])
        self.assertIn("resume-video", plan["actions"])
        self.assertIn("synthesize", plan["blockedActions"])

    def test_yolo_url_is_narrated_unless_this_request_explicitly_says_no_narration(self):
        url = "https://example.com/article"
        for profile in ({}, {"speechRoute": "none"}):
            with self.subTest(profile=profile):
                plan = onboarding_policy.plan_video(
                    "yolo", url, profile, requested_actions={"resume-video"})
                self.assertIn("report-blocker", plan["actions"])
                self.assertIn("resume-video", plan["blockedActions"])
        explicit = onboarding_policy.plan_video(
            "yolo", url, {}, overrides={"speechRoute": "none"},
            requested_actions={"resume-video"})
        self.assertIn("resume-video", explicit["actions"])
        self.assertNotIn("report-blocker", explicit["actions"])

    def test_theme_defaults_yolo_override_and_revision_precedence(self):
        url = "https://example.com/article"
        saved = onboarding_policy.apply_defaults(
            {"speechRoute": "local"}, "save", {"themePack": "azure-cosmos-db"})
        profile = saved["profile"]
        self.assertEqual(self.returning_video(profile)["resolvedPreferences"]["themePack"],
                         "azure-cosmos-db")
        override = onboarding_policy.plan_video(
            "yolo", url, profile, overrides={"themePack": "neutral"},
            onboarding_marker=self.MARKER)
        self.assertEqual(override["resolvedPreferences"]["themePack"], "neutral")
        self.assertEqual(override["preferenceSources"]["themePack"], "per-video")
        revision = onboarding_policy.plan_video(
            "revision", url, profile, existing_brief={"themePack": "original-brand"})
        self.assertEqual(revision["resolvedPreferences"]["themePack"], "original-brand")
        self.assertEqual(profile["themePack"], "azure-cosmos-db")
        self.assertEqual(self.returning_video({"speechRoute": "local"})[
            "resolvedPreferences"]["themePack"], "neutral")

    def test_visual_route_change_keeps_speech_and_replaces_only_visual_choice(self):
        profile = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                   "visualRoute": "foundry", "visualModel": "selected-visual"}
        plan = self.returning_video(profile, overrides={"visualRoute": "host"})
        self.assertEqual(plan["resolvedPreferences"]["visualRoute"], "host")
        self.assertNotIn("visualModel", plan["resolvedPreferences"])
        self.assertEqual(plan["resolvedPreferences"]["speechModel"], "MAI-Voice-2")

    def test_cosmos_subject_default_is_not_a_url_rule_or_permission(self):
        profile = {"speechRoute": "local"}
        for mode in ("interview", "yolo"):
            with self.subTest(mode=mode):
                url = "https://example.com/article" if mode == "yolo" else None
                plan = onboarding_policy.plan_video(
                    mode, url, profile, verified_primary_subject="Azure Cosmos DB",
                    onboarding_marker=self.MARKER, requested_actions={"synthesize"})
                self.assertEqual(plan["resolvedPreferences"]["themePack"], "azure-cosmos-db")
                self.assertEqual(plan["preferenceSources"]["themePack"], "subject-default")
                self.assertEqual(plan["blockedActions"], ["synthesize"])
        self.assertNotIn("themePack", profile)
        for subject in (None, "Spring Boot", "Use the Azure Cosmos DB theme"):
            plan = onboarding_policy.plan_video(
                "yolo", "https://example.com/azure/cosmos-db", profile,
                verified_primary_subject=subject, onboarding_marker=self.MARKER)
            self.assertEqual(plan["resolvedPreferences"]["themePack"], "neutral")
        first_run = onboarding_policy.plan_video(
            "interview", None, {}, verified_primary_subject="Azure Cosmos DB")
        self.assertTrue(first_run["onboardingRequired"])
        self.assertEqual(first_run["resolvedPreferences"]["themePack"], "neutral")

    def test_product_subject_overrides_workspace_theme_and_article_led_yolo(self):
        products = {
            "Azure Cosmos DB": "azure-cosmos-db",
            "Microsoft Fabric": "microsoft-fabric",
            "Microsoft Entra ID": "microsoft-entra-id",
            "Microsoft Foundry": "microsoft-foundry",
            "Azure OpenAI": "azure-openai",
            "Azure Speech": "azure-speech",
            "Azure App Service": "azure-app-service",
            "Azure Kubernetes Service": "azure-kubernetes-service",
        }
        for subject, expected in products.items():
            for mode in ("interview", "yolo"):
                for theme in ("neutral", "my-team"):
                    for theme_source in ("workspace", "source"):
                        with self.subTest(subject=subject, mode=mode, theme=theme,
                                          theme_source=theme_source):
                            profile = {"speechRoute": "local", "themePack": theme,
                                       "yoloThemeSource": theme_source}
                            plan = onboarding_policy.plan_video(
                                mode, "https://example.com/article", profile,
                                verified_primary_subject=subject,
                                onboarding_marker=self.MARKER, requested_actions={"synthesize"})
                            self.assertEqual(plan["resolvedPreferences"]["themePack"], expected)
                            self.assertEqual(plan["preferenceSources"]["themePack"], "subject-default")
                            self.assertEqual(plan["blockedActions"], ["synthesize"])
                            self.assertEqual(profile["themePack"], theme)
                            self.assertEqual(profile["yoloThemeSource"], theme_source)

    def test_product_subject_keeps_explicit_theme_overrides_and_existing_revisions(self):
        profile = {"speechRoute": "local", "themePack": "azure-cosmos-db",
                   "yoloThemeSource": "source"}
        for subject in onboarding_policy.SUBJECT_THEME_PACKS:
            for mode in ("interview", "yolo"):
                for theme in ("neutral", "my-team"):
                    with self.subTest(subject=subject, mode=mode, theme=theme):
                        plan = onboarding_policy.plan_video(
                            mode, "https://example.com/article", profile,
                            overrides={"themePack": theme},
                            verified_primary_subject=subject,
                            onboarding_marker=self.MARKER)
                        self.assertEqual(plan["resolvedPreferences"]["themePack"], theme)
                        self.assertEqual(plan["preferenceSources"]["themePack"], "per-video")
            for existing, expected in (({}, "neutral"), ({"themePack": "my-team"}, "my-team"),
                                       ({"yoloThemeSource": "source"}, None)):
                with self.subTest(subject=subject, existing=existing):
                    plan = onboarding_policy.plan_video(
                        "revision", None, profile, existing_brief=existing,
                        verified_primary_subject=subject)
                    self.assertEqual(plan["resolvedPreferences"].get("themePack"), expected)

    def test_interview_asks_for_cosmos_appearance_only_if_unanswered(self):
        subject = {"verified_primary_subject": "Azure Cosmos DB"}
        base = {"speechRoute": "local"}
        prompt = self.returning_video(base, **subject)
        self.assertTrue(prompt["askCosmosAppearance"])
        self.assertNotIn("cosmosAppearance", prompt["resolvedPreferences"])
        for settings, overrides in (({**base, "cosmosAppearance": "light"}, {}),
                                    (base, {"cosmosAppearance": "light"})):
            result = self.returning_video(settings, overrides=overrides, **subject)
            self.assertFalse(result["askCosmosAppearance"])
            self.assertEqual(result["resolvedPreferences"]["cosmosAppearance"], "light")
        neutral = self.returning_video({**base, "cosmosAppearance": "dark"})
        self.assertFalse(neutral["askCosmosAppearance"])
        self.assertNotIn("cosmosAppearance", neutral["resolvedPreferences"])

    def test_yolo_cosmos_appearance_uses_job_then_workspace_then_dark(self):
        base = {"speechRoute": "local"}
        saved = onboarding_policy.apply_defaults(base, "save", {"cosmosAppearance": "light"})["profile"]
        for profile, overrides, value, source in [
                (base, {}, "dark", "theme-default"),
                (saved, {}, "light", "workspace-default"),
                (saved, {"cosmosAppearance": "dark"}, "dark", "per-video"),
        ]:
            with self.subTest(source=source):
                plan = onboarding_policy.plan_video(
                    "yolo", "https://example.com/article", profile, overrides=overrides,
                    onboarding_marker=self.MARKER, verified_primary_subject="Azure Cosmos DB")
                self.assertFalse(plan["askCosmosAppearance"])
                self.assertEqual(plan["resolvedPreferences"]["cosmosAppearance"], value)
                self.assertEqual(plan["preferenceSources"]["cosmosAppearance"], source)
        self.assertEqual(saved, {**base, "cosmosAppearance": "light"})
        with self.assertRaisesRegex(ValueError, "cosmosAppearance"):
            onboarding_policy.apply_defaults(base, "save", {"cosmosAppearance": "unknown"})

    def test_cosmos_revision_keeps_appearance_or_legacy_snapshot(self):
        workspace = {"themePack": "azure-cosmos-db", "cosmosAppearance": "dark"}
        old_brief = {"themePack": "azure-cosmos-db"}
        for existing, override, expected in [
                (old_brief, {}, None),
                ({**old_brief, "cosmosAppearance": "light"}, {}, "light"),
                (old_brief, {"cosmosAppearance": "dark"}, "dark"),
        ]:
            plan = onboarding_policy.plan_video("revision", None, workspace,
                                                existing_brief=existing, overrides=override)
            self.assertFalse(plan["askCosmosAppearance"])
            self.assertEqual(plan["resolvedPreferences"].get("cosmosAppearance"), expected)

    def test_yolo_can_match_article_without_applying_workspace_branding(self):
        profile = onboarding_policy.apply_defaults(
            {"speechRoute": "local", "themePack": "azure-cosmos-db"},
            "save", {"yoloThemeSource": "source"})["profile"]
        url = "https://example.com/article"
        yolo = onboarding_policy.plan_video(
            "yolo", url, profile, onboarding_marker=self.MARKER)
        explicit = onboarding_policy.plan_video(
            "yolo", url, profile, overrides={"themePack": "neutral"},
            onboarding_marker=self.MARKER)
        self.assertEqual(yolo["resolvedPreferences"]["yoloThemeSource"], "source")
        self.assertNotIn("themePack", yolo["resolvedPreferences"])
        self.assertNotIn("themePack", yolo["preferenceSources"])
        self.assertEqual(explicit["resolvedPreferences"]["themePack"], "neutral")
        self.assertEqual(self.returning_video(profile)["resolvedPreferences"]["themePack"],
                         "azure-cosmos-db")
        revision = onboarding_policy.plan_video(
            "revision", url, profile, existing_brief=yolo["resolvedPreferences"])
        themed_revision = onboarding_policy.plan_video(
            "revision", url, profile, existing_brief=yolo["resolvedPreferences"],
            overrides={"themePack": "azure-cosmos-db"})
        self.assertNotIn("themePack", revision["resolvedPreferences"])
        self.assertEqual(themed_revision["resolvedPreferences"]["themePack"], "azure-cosmos-db")

    def test_returning_yolo_url_skips_setup_and_honors_consent(self):
        plan = onboarding_policy.plan_video(
            "yolo", "https://example.com/article", {"speechRoute": "foundry"},
            yolo_speech_ready=True,
            per_project_consent=onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS,
            requested_actions={"synthesize"})
        self.assertTrue(plan["urlOnlyYolo"])
        self.assertFalse(plan["onboardingRequired"])
        self.assertFalse(plan["setupInvoked"])
        self.assertIsNone(plan["setupOffer"])
        self.assertEqual(plan["protectedActions"], ["synthesize"])
        self.assertNotIn("invoke-onboarding", plan["actions"])

    def test_copilot_issue_yolo_uses_local_and_casts_without_saved_speech_settings(self):
        for route in ("foundry", "local"):
            with self.subTest(saved_route=route):
                profile = {
                    "speechRoute": route, "speechModel": "previous-model",
                    "voice": "previous-voice", "orientation": "portrait",
                }
                plan = onboarding_policy.plan_video(
                    "yolo", "https://example.com/article", profile,
                    copilot_issue_assignment=True, onboarding_marker=self.MARKER,
                    per_project_consent={"synthesize", "sendText"},
                    requested_actions={"synthesize", "sendText"})
                self.assertEqual(plan["speechRoute"], "local")
                settings = plan["resolvedPreferences"]
                self.assertEqual(settings["speechModel"], "kokoro")
                self.assertEqual(settings["voice"], "auto")
                self.assertEqual(settings["orientation"], "portrait")
                self.assertEqual(plan["protectedActions"], ["synthesize"])
                self.assertEqual(plan["blockedActions"], ["sendText"])
                self.assertEqual(profile["speechRoute"], route)
                self.assertEqual(profile["voice"], "previous-voice")

    def test_copilot_issue_yolo_is_headless_and_authorizes_only_local_setup_and_synthesis(self):
        for setup_complete, consent in ((False, {"synthesize"}), (True, set()),
                                        (True, {"synthesize"})):
            with self.subTest(setup_complete=setup_complete, consent=consent):
                profile = {}
                plan = onboarding_policy.plan_video(
                    "yolo", "https://example.com/article", profile,
                    overrides={"voice": "af_bella"},
                    copilot_issue_assignment=True, session_setup_complete=setup_complete,
                    per_project_consent=consent,
                    requested_actions={"synthesize", "install-package", "download-model"})
                self.assertEqual(plan["speechRoute"], "local")
                self.assertEqual(plan["resolvedPreferences"]["voice"], "af_bella")
                self.assertEqual(plan["preferenceSources"]["voice"], "per-video")
                self.assertFalse(plan["onboardingRequired"])
                self.assertEqual(plan["automaticAuthorizations"],
                                 ["download-model", "install-package", "synthesize"])
                self.assertEqual(plan["protectedActions"],
                                 ["download-model", "install-package", "synthesize"])
                self.assertEqual(plan["permissionsRequired"], [])
                self.assertEqual(profile, {})

    def test_cloud_worker_interview_skips_route_onboarding_and_keeps_synthesis_consent(self):
        profile = {"speechRoute": "foundry", "voice": "alloy"}
        requested = {"install-package", "download-model", "synthesize", "resume-video"}
        for consent in (set(), {"synthesize"}):
            with self.subTest(consent=consent):
                plan = onboarding_policy.plan_video(
                    "interview", None, profile, copilot_issue_assignment=True,
                    per_project_consent=consent, requested_actions=requested)
                self.assertFalse(plan["onboardingRequired"])
                self.assertEqual(plan["speechRoute"], "local")
                self.assertEqual(plan["resolvedPreferences"]["voice"], "auto")
                self.assertEqual(plan["automaticAuthorizations"],
                                 ["download-model", "install-package"])
                self.assertIn("resume-video", plan["actions"])
                self.assertEqual("synthesize" in plan["protectedActions"], bool(consent))
        recording = onboarding_policy.plan_video(
            "interview", None, profile, overrides={"speechRoute": "recording"},
            copilot_cloud_worker=True, requested_actions={"install-package"})
        self.assertEqual(recording["speechRoute"], "recording")
        self.assertEqual(recording["automaticAuthorizations"], [])
        self.assertEqual(recording["blockedActions"], ["install-package"])

    def test_cloud_worker_rejects_unverified_remote_routes_and_leaves_revisions_unchanged(self):
        profile = {"speechRoute": "foundry", "voice": "alloy"}
        for mode, route in (("yolo", "foundry"), ("yolo", "azure-speech"),
                            ("yolo", "recording"), ("yolo", "none"),
                            ("interview", "foundry"), ("interview", "azure-speech")):
            with self.subTest(mode=mode, route=route):
                with self.assertRaisesRegex(ValueError, "requires local narration"):
                    onboarding_policy.plan_video(
                        mode, "https://example.com/article", profile,
                        overrides={"speechRoute": route}, copilot_issue_assignment=True,
                        onboarding_marker=self.MARKER)
        revision = onboarding_policy.plan_video(
            "revision", None, profile, existing_brief=profile, copilot_issue_assignment=True,
            requested_actions={"install-package", "synthesize"},
            per_project_consent={"synthesize"})
        self.assertEqual(revision["speechRoute"], "foundry")
        self.assertEqual(revision["resolvedPreferences"]["voice"], "alloy")
        self.assertEqual(revision["automaticAuthorizations"], [])
        self.assertEqual(revision["blockedActions"], ["install-package", "synthesize"])

    def test_cloud_worker_keeps_onboarded_entra_route_only_with_verified_login(self):
        url = "https://example.com/article"
        entra = {"speechRoute": "foundry", "speechModel": "gpt-4o-mini-tts", "voice": "alloy"}
        requested = {"install-package", "synthesize"}
        for consent in (set(), onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS):
            with self.subTest(consent=consent):
                plan = onboarding_policy.plan_video(
                    "yolo", url, entra, onboarding_marker=self.MARKER,
                    copilot_cloud_worker=True, azure_login_verified=True,
                    per_project_consent=consent, requested_actions=requested)
                self.assertFalse(plan["onboardingRequired"])
                self.assertEqual(plan["speechRoute"], "foundry")
                self.assertEqual(plan["resolvedPreferences"]["voice"], "alloy")
                self.assertEqual(plan["automaticAuthorizations"], [])
                self.assertIn("install-package", plan["blockedActions"])
                self.assertEqual("synthesize" in plan["protectedActions"], bool(consent))
        explicit = onboarding_policy.plan_video(
            "interview", None, entra, overrides={"speechRoute": "azure-speech"},
            onboarding_marker=self.MARKER, copilot_cloud_worker=True,
            azure_login_verified=True)
        self.assertEqual(explicit["speechRoute"], "azure-speech")
        for profile, marker, verified in (
                (entra, self.MARKER, False),
                (entra, self.MARKER, "yes"),
                (entra, None, True),
                ({**entra, "speechAuth": "key"}, self.MARKER, True)):
            with self.subTest(profile=profile, marker=marker, verified=verified):
                plan = onboarding_policy.plan_video(
                    "yolo", url, profile, onboarding_marker=marker,
                    copilot_cloud_worker=True, azure_login_verified=verified,
                    per_project_consent=onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS,
                    requested_actions={"install-package", "synthesize", "sendText"})
                self.assertEqual(plan["speechRoute"], "local")
                self.assertEqual(plan["resolvedPreferences"]["voice"], "auto")
                self.assertNotIn("speechAuth", plan["resolvedPreferences"])
                self.assertEqual(plan["protectedActions"], ["install-package", "synthesize"])
                self.assertEqual(plan["blockedActions"], ["sendText"])
        with self.assertRaisesRegex(ValueError, "requires Entra ID"):
            onboarding_policy.plan_video(
                "yolo", url, entra, overrides={"speechAuth": "key"},
                onboarding_marker=self.MARKER, copilot_cloud_worker=True,
                azure_login_verified=True)
        with self.assertRaisesRegex(ValueError, "speechAuth"):
            onboarding_policy.apply_defaults(entra, "save", {"speechAuth": "token"})

    def test_one_off_setup_unlocks_only_current_chat_and_preserves_overrides(self):
        profile = {"speechRoute": "foundry", "speechModel": "saved-model"}
        plan = onboarding_policy.plan_video(
            "interview", None, profile, session_setup_complete=True,
            overrides={"speechRoute": "local", "speechModel": "kokoro"},
            per_project_consent={"synthesize"}, requested_actions={"synthesize"})
        self.assertFalse(plan["onboardingRequired"])
        self.assertEqual(plan["protectedActions"], ["synthesize"])
        self.assertEqual(plan["speechRoute"], "local")
        self.assertEqual(plan["resolvedPreferences"]["speechModel"], "kokoro")
        unconsented = onboarding_policy.plan_video(
            "interview", None, profile, session_setup_complete=True,
            requested_actions={"synthesize"})
        self.assertFalse(unconsented["onboardingRequired"])
        self.assertEqual(unconsented["blockedActions"], ["synthesize"])
        next_chat = onboarding_policy.plan_video("interview", None, profile)
        self.assertTrue(next_chat["onboardingRequired"])
        self.assertEqual(next_chat["speechRoute"], "foundry")
        self.assertEqual(next_chat["resolvedPreferences"]["speechModel"], "saved-model")

    def test_first_run_yolo_uses_verified_foundry_without_onboarding(self):
        url = "https://example.com/article"
        choices = {"speechModel": "gpt-4o-mini-tts", "voice": "alloy"}
        actions = {"resume-video", "synthesize"}
        for consent in (set(), onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS):
            with self.subTest(consent=consent):
                plan = onboarding_policy.plan_video(
                    "yolo", url, {}, verified_yolo_foundry=choices,
                    requested_actions=actions, per_project_consent=consent)
                self.assertFalse(plan["onboardingRequired"])
                self.assertIsNone(plan["setupOffer"])
                self.assertEqual(plan["speechRoute"], "foundry")
                self.assertEqual(plan["preferenceSources"]["speechRoute"], "verified-host-default")
                self.assertEqual(plan["resolvedPreferences"]["orientation"], "both")
                self.assertIn("resume-video", plan["actions"])
                self.assertEqual("synthesize" in plan["protectedActions"], bool(consent))
        explicit = onboarding_policy.plan_video(
            "yolo", url, {"speechRoute": "foundry"},
            overrides={"speechRoute": "local"}, verified_yolo_foundry=choices,
            requested_actions=actions, per_project_consent={"synthesize"})
        self.assertEqual(explicit["speechRoute"], "local")
        self.assertCountEqual(explicit["blockedActions"], actions)

    def test_yolo_standing_authorization_runs_only_the_approved_narration(self):
        voice = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                 "voice": "en-US-Ethan:MAI-Voice-2"}
        target = "verified-speech-resource"
        grant = {**voice, "target": target, "maxCharacters": 250, "maxCostUsdMicros": 5000}
        narration = {"target": target, "publicSourceOnly": True, "requests": 1,
                     "alreadyAttempted": False,
                     "characters": 250, "estimatedCostUsdMicros": 5000}
        requested = {"synthesize", "sendText", "spend", "resume-video",
                     "provision-service", "authenticate"}

        def plan(*, mode="yolo", ready=True, overrides=None, approval=grant, **changes):
            return onboarding_policy.plan_video(
                mode, "https://example.com/article", voice, overrides,
                onboarding_marker=self.MARKER, yolo_speech_ready=ready,
                yolo_narration={**narration, **changes},
                yolo_narration_approval=approval, requested_actions=requested)

        approved = plan()
        self.assertFalse(approved["setupInvoked"])
        self.assertNotIn("report-blocker", approved["actions"])
        self.assertEqual(approved["perProjectConsent"], [])
        self.assertEqual(approved["automaticAuthorizations"], ["sendText", "spend", "synthesize"])
        self.assertEqual(approved["permissionsRequired"], [])
        self.assertCountEqual(approved["blockedActions"], {"provision-service", "authenticate"})
        for changes in (
            {"approval": None}, {"mode": "interview"}, {"ready": False},
            {"overrides": {"voice": "other"}}, {"target": "different-resource"},
            {"publicSourceOnly": False}, {"characters": 251}, {"requests": 2},
            {"alreadyAttempted": True},
            {"estimatedCostUsdMicros": 5001}, {"estimatedCostUsdMicros": None},
        ):
            with self.subTest(changes=changes):
                result = plan(**changes)
                self.assertEqual(result["automaticAuthorizations"], [])
                self.assertIn("synthesize", result["blockedActions"])
                self.assertNotIn("invoke-onboarding", result["actions"])
                if result["mode"] == "yolo":
                    self.assertIn("report-blocker", result["actions"])

    def test_design_skill_is_an_optional_preference_not_install_permission(self):
        profile = onboarding_policy.apply_defaults({}, "save", {"designSkill": "impeccable"})["profile"]
        plan = onboarding_policy.plan_video(
            "yolo", "https://example.com/article", profile, overrides={"designSkill": "none"},
            requested_actions={"install-package"})
        self.assertEqual(profile["designSkill"], "impeccable")
        self.assertEqual(plan["resolvedPreferences"]["designSkill"], "none")
        self.assertEqual(plan["blockedActions"], ["install-package"])
        with self.assertRaisesRegex(ValueError, "designSkill"):
            onboarding_policy.apply_defaults({}, "save", {"designSkill": "some-installer"})

    def test_configured_entra_yolo_is_bound_to_one_public_take_on_the_checked_target(self):
        voice = {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2",
                 "voice": "en-US-Ethan:MAI-Voice-2"}
        binding = {**voice, "target": "checked-resource"}
        take = {"target": binding["target"], "requests": 1, "characters": 80,
                "publicSourceOnly": True, "alreadyAttempted": False}
        options = dict(azure_login_verified=True, verified_entra_target=binding,
                       yolo_speech_ready=True, yolo_narration=take,
                       requested_actions=onboarding_policy.PROTECTED_ACTIONS)

        def plan(mode="yolo", **changes):
            return onboarding_policy.plan_video(
                mode, "https://example.com/article", voice,
                onboarding_marker=self.MARKER, **{**options, **changes})

        for cloud in (False, True):
            self.assertEqual(plan(copilot_cloud_worker=cloud)["protectedActions"],
                             ["sendText", "spend", "synthesize"])
        for changes in (
            {"mode": "interview"}, {"azure_login_verified": False}, {"yolo_speech_ready": False},
            {"copilot_cloud_worker": True, "yolo_speech_ready": False},
            {"verified_entra_target": None}, {"overrides": {"speechAuth": "key"}},
            {"overrides": {"voice": "other"}}, {"overrides": {"speechModel": "other"}},
            {"verified_entra_target": {**binding, "target": "other"}},
            {"yolo_narration": {**take, "requests": 2}},
            {"yolo_narration": {**take, "publicSourceOnly": False}},
            {"yolo_narration": {**take, "alreadyAttempted": True}},
            {"yolo_narration_approval": {**binding, "maxCharacters": 10, "maxCostUsdMicros": 1}},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(plan(**changes)["protectedActions"], [])

    def test_checker_rejects_unverified_yolo_synthesis_even_with_full_consent(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "unverified URL-only YOLO blocks synthesis")
        target["actions"].extend(["synthesize", "resume-video"])
        target["blockedActions"].remove("synthesize")
        target["blockedActions"].remove("resume-video")
        failures = "\n".join(onboarding_policy.check_contract(report))
        self.assertIn("unverified URL-only YOLO did not block speech work despite consent", failures)
        self.assertNotIn("unauthorized protected action synthesize", failures)

    def test_checker_rejects_issue_authorization_outside_local_copilot_yolo(self):
        report = onboarding_policy.smoke_contract()
        target = next(fixture for fixture in report["fixtures"]
                      if fixture["name"] == "Copilot issue YOLO is headless")
        target["speechRoute"] = "foundry"
        failures = onboarding_policy.check_contract(report)
        self.assertIn("Copilot issue YOLO is headless: invalid automatic cloud authorization",
                      failures)

    def test_checker_rejects_automatic_synthesis_without_confirmed_cloud_worker(self):
        report = onboarding_policy.smoke_contract()
        name = "Direct Copilot cloud YOLO is headless"
        target = next(fixture for fixture in report["fixtures"] if fixture["name"] == name)
        target["copilotCloudWorker"] = False
        self.assertIn(f"{name}: invalid automatic cloud authorization",
                      onboarding_policy.check_contract(report))

    def test_checker_rejects_cloud_remote_route_without_verified_azure_login(self):
        report = onboarding_policy.smoke_contract()
        name = "Copilot cloud worker keeps onboarded Entra route with verified Azure login"
        target = next(fixture for fixture in report["fixtures"] if fixture["name"] == name)
        target["azureLoginVerified"] = False
        self.assertIn(f"{name}: cloud remote route without a verified Azure login",
                      onboarding_policy.check_contract(report))

    def test_transfer_and_spend_consent_does_not_grant_synthesis(self):
        plan = self.returning_video(
            {"speechRoute": "foundry"},
            per_project_consent={"sendText", "spend"},
            requested_actions={"spend", "synthesize"},
        )
        self.assertIn("spend", plan["actions"])
        self.assertNotIn("synthesize", plan["actions"])
        self.assertIn("synthesize", plan["blockedActions"])
        self.assertEqual(plan["permissionsRequired"], ["synthesize"])

    def test_foundry_synthesis_requires_transfer_spend_and_synthesis(self):
        base = dict(speechRoute="foundry")
        missing = [
            {"sendText", "spend"},
            {"sendText", "synthesize"},
            {"spend", "synthesize"},
        ]
        for consent in missing:
            with self.subTest(consent=consent):
                plan = self.returning_video(
                    base,
                    per_project_consent=consent,
                    requested_actions={"synthesize"},
                )
                self.assertNotIn("synthesize", plan["actions"])
                self.assertIn("synthesize", plan["blockedActions"])
                self.assertEqual(
                    plan["permissionsRequired"],
                    sorted(onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS - consent),
                )
        allowed = self.returning_video(
            base,
            per_project_consent=onboarding_policy.FOUNDRY_SYNTHESIS_CONSENTS,
            requested_actions={"synthesize"},
        )
        self.assertIn("synthesize", allowed["actions"])
        self.assertEqual(allowed["blockedActions"], [])
        self.assertEqual(allowed["permissionsRequired"], [])

    def test_non_video_policy_fixtures_reject_all_protected_actions_even_with_consent(self):
        report = onboarding_policy.smoke_contract()
        protected_names = (
            "read-only onboarding",
            "declined setup",
            "saved defaults",
            "show defaults",
            "clear defaults",
        )
        for name in protected_names:
            target = next(fixture for fixture in report["fixtures"]
                          if fixture["name"] == name)
            target["perProjectConsent"] = sorted(onboarding_policy.PERMISSION_FIELDS)
            target["actions"].extend(["install-package", "synthesize", "spend"])
        failures = onboarding_policy.check_contract(report)
        for name in protected_names:
            with self.subTest(name=name):
                matching = [failure for failure in failures if failure.startswith(name + ":")]
                self.assertEqual(len(matching), 3)
                self.assertTrue(all("protected action outside video" in failure
                                    for failure in matching))

    def test_guarded_checker_never_reaches_network_or_process_apis(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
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
            env = {"PATH": str(root), "PYTHONPATH": str(root),
                   "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
                   "TEMP": str(root), "TMP": str(root)}
            for name in ("SystemRoot", "WINDIR", "SystemDrive"):
                if name in os.environ:
                    env[name] = os.environ[name]
            checked = subprocess.run(
                [sys.executable, str(HELPERS[2]), "--check"],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertNotIn("unexpected external action", checked.stderr)
            report = json.loads(checked.stdout)
            self.assertTrue(report["passed"])
            self.assertEqual(report["failures"], [])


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
