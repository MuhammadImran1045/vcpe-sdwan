import os
import sys
import unittest
from unittest.mock import Mock, patch

import ci_fresh_create_dynamic as creator


class DynamicProjectCreationTests(unittest.TestCase):

    def run_main(self, name, create=False):
        args = ["ci_fresh_create_dynamic.py", "--project-name", name]
        if create:
            args.append("--create")

        with patch.object(sys, "argv", args):
            return creator.main()

    def test_invalid_project_name(self):
        with self.assertRaises(RuntimeError):
            self.run_main("SD-WAN", create=True)

    def test_unauthorized_creation_blocked(self):
        with patch.dict(
            os.environ,
            {"GNS3_URL": "http://127.0.0.1:3080",
             "GNS3_FRESH_CREATE_ACK": ""},
        ), patch.object(creator.requests, "Session") as session:
            with self.assertRaises(RuntimeError):
                self.run_main("sdwan-ci-run-unit-001", create=True)
            session.assert_not_called()

    def test_preview_never_creates(self):
        response = Mock()
        response.json.return_value = []

        with patch.dict(
            os.environ,
            {"GNS3_URL": "http://127.0.0.1:3080"},
        ), patch.object(creator.requests, "Session") as session:
            session.return_value.get.return_value = response

            self.assertEqual(
                self.run_main("sdwan-ci-run-unit-002"), 0
            )
            session.return_value.post.assert_not_called()

    def test_duplicate_name_rejected(self):
        response = Mock()
        response.json.return_value = [
            {"name": "sdwan-ci-run-unit-003",
             "project_id": "dummy-id"}
        ]

        with patch.dict(
            os.environ,
            {"GNS3_URL": "http://127.0.0.1:3080"},
        ), patch.object(creator.requests, "Session") as session:
            session.return_value.get.return_value = response

            with self.assertRaises(RuntimeError):
                self.run_main("sdwan-ci-run-unit-003")

            session.return_value.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
