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
            "import re",
            '"gh", "api"',
            "OUTPUT_DETAILS:",
        ):
            with self.subTest(required=required):
                self.assertIn(required, workflow)

    def test_delivery_instructions_require_link_and_output_comment(self):
        delivery = DELIVERY.read_text(encoding="utf-8")
        self.assertIn("--pr-copy artifacts/video-delivery.zip", delivery)
        self.assertIn("use the alternative staging command below instead", delivery)
        self.assertIn("in one invocation, instead of the command above", delivery)
        self.assertIn("creates or updates one PR comment", delivery)
        self.assertIn("confirm the comment URL and artifact checksum", delivery)
        self.assertIn("remove the temporary `artifacts/` staging files", delivery)


if __name__ == "__main__":
    unittest.main()
