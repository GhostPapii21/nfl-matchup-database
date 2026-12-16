"""Check the hosted research workflow's repository-write boundary."""
import re
import unittest
from pathlib import Path


class ResearchWorkflowGuardTests(unittest.TestCase):
    def test_repository_access_is_read_only_and_credentials_are_not_persisted(self):
        path = Path(__file__).resolve().parents[3] / ".github/workflows/nfl-matchup12-loop.yml"
        workflow = path.read_text()
        self.assertRegex(workflow, r"(?m)^permissions:\n  contents: read$")
        self.assertNotRegex(workflow, r"(?m)^\s+contents:\s+write\b")
        self.assertRegex(workflow, r"(?m)^\s+persist-credentials: false$")
        self.assertNotRegex(workflow, r"\bgit\s+(add|commit|push|pull)\b")
        self.assertNotIn("github.token", workflow)

    def test_default_branch_schedule_and_artifact_only_output(self):
        path = Path(__file__).resolve().parents[3] / ".github/workflows/nfl-matchup12-loop.yml"
        workflow = path.read_text()
        self.assertIn("github.ref_name == github.event.repository.default_branch", workflow)
        self.assertIn("actions/upload-artifact@v4", workflow)
        self.assertIn("retention-days: 14", workflow)
        output = workflow.split("actions/upload-artifact@v4", 1)[1]
        self.assertNotRegex(output, r"(?m)^\s+data/")
