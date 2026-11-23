import os
import sys
import unittest
from unittest.mock import patch

import ci_fresh_provision_dynamic as provision


class DynamicProvisionSafetyTests(unittest.TestCase):

    def invoke(self, project_id, project_name):
        args = [
            "ci_fresh_provision_dynamic.py",
            "--project-id", project_id,
            "--project-name", project_name,
        ]
        with patch.object(sys, "argv", args):
            return provision.main()

    def test_protected_project_rejected(self):
        with patch.object(provision.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Protected"):
                self.invoke(
                    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
                    "sdwan-ci-run-unit-001",
                )
            session.assert_not_called()

    def test_invalid_project_name_rejected(self):
        with patch.object(provision.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Invalid"):
                self.invoke(
                    "11111111-2222-4333-8444-555555555555",
                    "SD-WAN",
                )
            session.assert_not_called()

    def test_invalid_uuid_rejected(self):
        with patch.object(provision.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "UUID"):
                self.invoke(
                    "not-a-uuid",
                    "sdwan-ci-run-unit-002",
                )
            session.assert_not_called()

    def test_missing_server_rejected(self):
        with patch.dict(
            os.environ, {"GNS3_URL": ""},
        ), patch.object(provision.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Invalid GNS3_URL"):
                self.invoke(
                    "11111111-2222-4333-8444-555555555555",
                    "sdwan-ci-run-unit-003",
                )
            session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
