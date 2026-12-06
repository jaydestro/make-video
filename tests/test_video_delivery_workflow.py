import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/video-delivery.yml"
DELIVERY = ROOT / ".github/skills/make-video/references/delivery.md"


class VideoDeliveryWorkflow(unittest.TestCase):
    def test_pull_request_bundle_is_uploaded_and_reported(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for required in (
            "pull_request:",
            "'artifacts/video-delivery.zip'",
            "'artifacts/video-delivery.json'",
            "pull-requests: write",
            "group: video-delivery-pr-${{ github.event.pull_request.number }}",
            "cancel-in-progress: true",
            "github.event.pull_request.head.repo.full_name == github.repository",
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

    def test_delivery_instructions_stage_and_keep_issue_video_artifacts(self):
        delivery = DELIVERY.read_text(encoding="utf-8")
        self.assertIn("--pr-copy artifacts/video-delivery.zip", delivery)
        self.assertIn("Keep the staged files on the delivery branch", delivery)
        self.assertIn("the requester may delete the branch after downloading", delivery)
        self.assertIn("Do not create a cleanup PR", delivery)

        skill = (ROOT / ".github/skills/make-video/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("video paths, and ZIP contents such as transcript and thumbnails", skill)
        self.assertIn("the requester may delete the branch", skill)


if __name__ == "__main__":
    unittest.main()
