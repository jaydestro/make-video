import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/video-delivery.yml"
DELIVERY = ROOT / ".github/skills/make-video/references/delivery.md"


class VideoDeliveryWorkflow(unittest.TestCase):
    def test_pull_request_target_uploads_only_the_staged_bundle(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for required in (
            "pull_request_target:",
            "'artifacts/video-delivery.zip'",
            "'artifacts/video-delivery.json'",
            "pull-requests: write",
            "group: video-delivery-pr-${{ github.event.pull_request.number }}",
            "cancel-in-progress: true",
            "github.event.pull_request.head.repo.full_name == github.repository",
            "ref: ${{ github.event.pull_request.head.sha }}",
            "path: pr",
            "persist-credentials: false",
            "pr/artifacts/video-delivery.zip",
            "pr/artifacts/video-delivery.json",
            "Detect the staged bundle",
            "steps.bundle.outputs.present == 'true'",
            "Both the video ZIP and its output summary must be present",
            "actions/upload-artifact@",
            "archive: false",
            "retention-days: 90",
            "steps.upload.outputs.artifact-url",
            "<!-- make-video-delivery-bundle -->",
            "### ZIP file locations",
            "transcript.txt",
            "thumbnail.jpg",
            "captions.srt",
            "Editable handoff",
            "import re",
            '"gh", "api"',
            "OUTPUT_DETAILS:",
        ):
            with self.subTest(required=required):
                self.assertIn(required, workflow)
        self.assertNotIn("\n  pull_request:\n", workflow)
        self.assertNotIn("python3 pr/", workflow)
        comment_step = workflow.index("- name: Add or update the PR delivery comment")
        ready_job = workflow.index("\n  ready:\n")
        ready_step = workflow.index("- name: Mark delivered PR ready for review")
        self.assertGreater(ready_job, comment_step)
        self.assertGreater(ready_step, ready_job)
        self.assertIn("contents: read", workflow[workflow.index("\n  publish:\n"):ready_job])
        self.assertIn("needs: publish", workflow[ready_job:ready_step])
        self.assertIn("needs.publish.outputs.bundle-present == 'true'", workflow[ready_job:ready_step])
        self.assertIn("contents: write", workflow[ready_job:ready_step])
        self.assertNotIn("actions/checkout", workflow[ready_job:])
        self.assertIn("gh pr view", workflow[ready_step:])
        self.assertIn("--json isDraft --jq .isDraft", workflow[ready_step:])
        self.assertIn("gh pr ready", workflow[ready_step:])

    def test_ready_step_requires_the_delivered_revision(self):
        import os
        import subprocess
        import textwrap

        workflow = WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("- name: Mark delivered PR ready for review", 1)[1]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        fake_gh = """\
gh() {
    case "$*" in
        *headRefOid*) echo "$HEAD_SHA" ;;
        *isDraft*) echo "$IS_DRAFT" ;;
        "pr ready $PR_NUMBER --repo $REPOSITORY") echo called-ready ;;
        *) return 1 ;;
    esac
}
"""
        bash = "bash"
        if os.name == "nt":
            # WSL's bash.exe does not inherit the Windows fixture environment.
            git_exec = subprocess.check_output(["git", "--exec-path"], text=True).strip()
            bash = Path(git_exec).parents[2] / "bin" / "bash.exe"
        for head, draft, status, ready in (
            ("verified", "true", 0, True),
            ("verified", "false", 0, False),
            ("changed", "true", 1, False),
        ):
            with self.subTest(head=head, draft=draft):
                result = subprocess.run(
                    [bash, "-c", fake_gh + script], capture_output=True, text=True,
                    env={**os.environ, "HEAD_SHA": head, "IS_DRAFT": draft,
                         "PR_NUMBER": "66", "REPOSITORY": "owner/repo", "DELIVERED_SHA": "verified"},
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines().count("called-ready"), int(ready))
                if head != "verified":
                    self.assertIn("PR head changed after delivery", result.stderr)

    def test_validator_accepts_narrated_and_no_narration_bundles(self):
        import json
        import os
        import subprocess
        import sys
        import tempfile
        import textwrap

        sys.path.insert(0, str(ROOT / ".github/skills/make-video/scripts"))
        import package_delivery

        workflow = WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("- name: Validate bundle and generated output summary", 1)[1]
        script = textwrap.dedent(step.split("<<'PY'\n", 1)[1].split("\n          PY\n", 1)[0])

        def run(mode):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                completed = root / "completed/v1"
                variant = completed / "portrait/burned"
                variant.mkdir(parents=True)
                shared = ["HANDOFF.md", "poster.jpg", "alt-text.txt",
                          "transcript.txt" if mode == "narrated" else "text-alternative.txt"]
                files = ["video.mp4", "thumbnail.jpg"]
                if mode == "narrated":
                    files += ["captions.srt", "captions.vtt"]
                for name in shared:
                    (completed / name).write_text(f"{name}\n", encoding="utf-8")
                for name in files:
                    (variant / name).write_text(f"{name}\n", encoding="utf-8")
                qa = root / "qa-report.json"
                qa.write_text(json.dumps({"status": "Needs review", "audio_mode": mode}), encoding="utf-8")
                package_delivery.build_bundle(completed, qa, pr_copy=root / "pr/artifacts/video-delivery.zip")
                output = root / "github-output.txt"
                result = subprocess.run([sys.executable, "-c", script], cwd=root, capture_output=True,
                                        text=True, env={**os.environ, "GITHUB_OUTPUT": str(output)})
                return result, output.read_text(encoding="utf-8") if output.exists() else ""

        result, output = run("narrated")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("portrait/burned/captions.vtt", output)
        result, output = run("music-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Audio mode: `music-only`", output)
        self.assertIn("Text alternative: `text-alternative.txt`", output)
        self.assertNotIn("captions.srt", output)

    def test_delivery_instructions_keep_video_data_off_main(self):
        delivery = DELIVERY.read_text(encoding="utf-8")
        self.assertIn("--pr-copy artifacts/video-delivery.zip", delivery)
        self.assertIn("Keep the staged files on the delivery branch", delivery)
        self.assertIn("Never merge a video delivery PR", delivery)
        self.assertIn("must not be merged into `main`", delivery)
        self.assertIn("pull_request_target", delivery)
        self.assertIn("requester may delete the branch", delivery)
        self.assertIn("Do not create a cleanup PR", delivery)
        self.assertIn("automatically marks a draft delivery PR ready for review", delivery)

        skill = (ROOT / ".github/skills/make-video/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("video paths, and ZIP contents such as transcript and thumbnails", skill)
        self.assertIn("the requester may delete the branch", skill)
        self.assertIn("must not be merged into `main`", skill)
        self.assertIn("automatically marks the draft PR ready for review", skill)


if __name__ == "__main__":
    unittest.main()
