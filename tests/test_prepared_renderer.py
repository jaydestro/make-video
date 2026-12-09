import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".github/skills/make-video"
RENDERER = SKILL / "renderer"


class PreparedRenderer(unittest.TestCase):
    def setUp(self):
        (ROOT / ".local").mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / ".local")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def test_receipt_rejects_missing_or_changed_daemon_and_image(self):
        fake = self.work / "docker"
        fake.write_text("""#!/usr/bin/env bash
case "$1" in
  info) echo "${FAKE_DAEMON:-daemon-one}" ;;
  image)
    if [[ "${FAIL_KOKORO:-}" == yes && "$*" == *make-video-kokoro:local* ]]; then exit 1; fi
    echo "${FAKE_IMAGE:-sha256:one}" ;;
  compose)
    if [[ "$2 $3" == "run --help" ]]; then echo '--pull'; exit; fi
    echo called >> "$FAKE_LOG"
    ;;
  *) exit 1 ;;
esac
""")
        fake.chmod(0o755)
        receipt = self.work / "receipt.txt"
        env = dict(os.environ, PATH=f"{self.work}:{os.environ['PATH']}",
                   MAKE_VIDEO_RECEIPT=str(receipt), FAKE_LOG=str(self.work / "calls"))
        script = str(RENDERER / "receipt.sh")

        def run(*args, **changes):
            return subprocess.run(["bash", script, *args], env=dict(env, **changes),
                                  text=True, capture_output=True)

        self.assertIn("receipt missing", run("verify", "encode").stderr)
        self.assertEqual(run("record").returncode, 0)
        if os.getuid() != 0:
            self.assertEqual(run("verify", "encode").returncode, 0)
            self.assertEqual(run("verify", "kokoro").returncode, 0)
        log = self.work / "calls"
        prior = log.read_text() if log.exists() else ""
        self.assertIn("daemon differs", run("verify", "encode", FAKE_DAEMON="other").stderr)
        self.assertIn("image ID differs", run("verify", "encode", FAKE_IMAGE="sha256:other").stderr)
        self.assertEqual(log.read_text() if log.exists() else "", prior)
        self.assertEqual(run("record", "encode", FAIL_KOKORO="yes").returncode, 0)
        self.assertNotIn("kokoro ", receipt.read_text())
        if os.getuid() != 0:
            self.assertEqual(run("verify", "encode", FAIL_KOKORO="yes").returncode, 0)
        self.assertNotEqual(run("verify", "kokoro", FAIL_KOKORO="yes").returncode, 0)

    @unittest.skipUnless(shutil.which("docker"), "Docker Compose unavailable")
    def test_installed_skill_compose_has_no_runtime_build_or_credentials(self):
        installed = self.work / "installed" / "make-video"
        shutil.copytree(RENDERER, installed / "renderer")
        shutil.copytree(SKILL / "scripts", installed / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        env = dict(os.environ, MAKE_VIDEO_INPUT=str(self.work), MAKE_VIDEO_OUTPUT=str(self.work))
        compose = ["docker", "compose", "-f", str(installed / "renderer/compose.yaml")]
        result = subprocess.run(compose + ["config", "--format", "json"], env=env,
                                text=True, capture_output=True, check=True)
        services = json.loads(result.stdout)["services"]
        for service in ("encode", "kokoro"):
            config = services[service]
            self.assertNotIn("build", config)
            self.assertEqual(config["pull_policy"], "never")
            self.assertEqual(config["user"], "10001:10001")
            self.assertTrue(config["read_only"])
            self.assertNotIn("environment", config)
            volumes = {v["target"]: v for v in config["volumes"]}
            self.assertTrue(volumes["/input"]["read_only"])
            self.assertFalse(volumes["/output"].get("read_only", False))
            self.assertEqual(set(volumes), {"/input", "/output"})
        result = subprocess.run(compose + ["-f", str(installed / "renderer/build.yaml"),
                                           "config", "--format", "json"], env=env,
                                text=True, capture_output=True, check=True)
        services = json.loads(result.stdout)["services"]
        self.assertEqual(services["kokoro"]["build"]["context"], str(installed))
        self.assertEqual(services["encode"]["build"]["target"], "encode")
        self.assertEqual(services["kokoro"]["build"]["target"], "kokoro")

    def test_workflow_records_receipt_after_smoke_and_retains_entra(self):
        workflow = (ROOT / ".github/workflows/copilot-setup-steps.yml").read_text()
        self.assertLess(workflow.index("build encode kokoro"), workflow.index("renderer/smoke.sh"))
        self.assertLess(workflow.index("renderer/smoke.sh"), workflow.index("renderer/receipt.sh record"))
        self.assertIn("id-token: write", workflow)
        self.assertIn("Sign in to Azure with GitHub OIDC", workflow)
        self.assertIn("Verify the Azure CLI session", workflow)


if __name__ == "__main__":
    unittest.main()
