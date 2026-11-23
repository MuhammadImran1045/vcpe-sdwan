import os
import sys
import unittest
from unittest.mock import patch

import ci_fresh_start_dynamic as startup


class DynamicStartupSafetyTests(unittest.TestCase):

    def run_startup(self, project_id, project_name, start=False):
        arguments = [
            "ci_fresh_start_dynamic.py",
            "--project-id", project_id,
            "--project-name", project_name,
        ]
        if start:
            arguments.append("--start")

        with patch.object(sys, "argv", arguments):
            return startup.main()

    def test_protected_project_rejected(self):
        with patch.object(startup.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Protected"):
                self.run_startup(
                    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
                    "sdwan-ci-run-unit-001",
                )
            session.assert_not_called()

    def test_missing_authorization_rejected(self):
        with patch.dict(os.environ, {
            "GNS3_URL": "http://127.0.0.1:3080",
            "GNS3_CPE_START_ACK": "",
        }), patch.object(startup.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                self.run_startup(
                    "11111111-2222-4333-8444-555555555555",
                    "sdwan-ci-run-unit-002",
                    start=True,
                )
            session.assert_not_called()

    def test_invalid_project_name_rejected(self):
        with patch.object(startup.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Invalid"):
                self.run_startup(
                    "11111111-2222-4333-8444-555555555555",
                    "SD-WAN",
                )
            session.assert_not_called()

    def test_invalid_project_uuid_rejected(self):
        with patch.object(startup.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "UUID"):
                self.run_startup(
                    "not-a-uuid",
                    "sdwan-ci-run-unit-003",
                )
            session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
