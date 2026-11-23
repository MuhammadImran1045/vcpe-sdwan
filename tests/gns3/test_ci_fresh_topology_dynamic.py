import os
import sys
import unittest
from unittest.mock import patch

import ci_fresh_topology_dynamic as builder


class DynamicTopologySafetyTests(unittest.TestCase):

    def run_builder(self, project_id, name, apply=False):
        args = [
            "ci_fresh_topology_dynamic.py",
            "--project-id", project_id,
            "--project-name", name,
        ]
        if apply:
            args.append("--apply")

        with patch.object(sys, "argv", args):
            return builder.main()

    def test_protected_project_rejected(self):
        with patch.dict(os.environ, {
            "GNS3_URL": "http://127.0.0.1:3080"
        }), patch.object(builder.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "protected"):
                self.run_builder(
                    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
                    "sdwan-ci-run-unit-001",
                )
            session.assert_not_called()

    def test_missing_authorization_rejected(self):
        with patch.dict(os.environ, {
            "GNS3_URL": "http://127.0.0.1:3080",
            "GNS3_TOPOLOGY_WRITE_ACK": "",
        }), patch.object(builder.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                self.run_builder(
                    "11111111-2222-4333-8444-555555555555",
                    "sdwan-ci-run-unit-002",
                    apply=True,
                )
            session.assert_not_called()

    def test_invalid_project_name_rejected(self):
        with patch.object(builder.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "Invalid"):
                self.run_builder(
                    "11111111-2222-4333-8444-555555555555",
                    "SD-WAN",
                )
            session.assert_not_called()

    def test_invalid_project_id_rejected(self):
        with patch.object(builder.requests, "Session") as session:
            with self.assertRaisesRegex(RuntimeError, "UUID"):
                self.run_builder(
                    "not-a-uuid",
                    "sdwan-ci-run-unit-003",
                )
            session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
