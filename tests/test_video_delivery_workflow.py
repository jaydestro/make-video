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
        ready_step = workflow.index("- name: Mark delivered PR ready for review")
        self.assertGreater(ready_step, comment_step)
        self.assertIn('if: steps.bundle.outputs.present == \'true\'', workflow[ready_step:])
        self.assertIn("gh pr view", workflow[ready_step:])
        self.assertIn("--json isDraft --jq .isDraft", workflow[ready_step:])
        self.assertIn("gh pr ready", workflow[ready_step:])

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
