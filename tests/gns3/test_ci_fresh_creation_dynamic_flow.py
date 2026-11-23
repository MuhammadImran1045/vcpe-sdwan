import sys
import unittest
from unittest.mock import Mock, patch

import ci_fresh_create_dynamic as creator


class DynamicCreationFlowTests(unittest.TestCase):

    def run_creation(self, created_id):
        name = "sdwan-ci-run-unit-004"

        projects = Mock()
        projects.json.return_value = []

        created = Mock()
        created.json.return_value = {"project_id": created_id}

        verified = Mock()
        verified.json.return_value = {
            "project_id": created_id,
            "name": name,
        }

        with patch.object(
            sys, "argv",
            ["creator", "--project-name", name, "--create"]
        ), patch.dict(
            creator.os.environ,
            {
                "GNS3_URL": "http://127.0.0.1:3080",
                "GNS3_FRESH_CREATE_ACK": "YES_CREATE_EMPTY_PROJECT",
            }
        ), patch.object(
            creator.requests, "Session"
        ) as session:

            session.return_value.get.side_effect = [
                projects, projects, verified
            ]
            session.return_value.post.return_value = created

            if created_id in creator.PROTECTED_IDS:
                with self.assertRaises(RuntimeError):
                    creator.main()
            else:
                self.assertEqual(creator.main(), 0)

            self.assertEqual(session.return_value.post.call_count, 1)

    def test_successful_creation(self):
        self.run_creation("11111111-2222-4333-8444-555555555555")

    def test_protected_created_id_rejected(self):
        self.run_creation(
            "4ea2b705-8c46-4baf-a39c-414446e8af1e"
        )


if __name__ == "__main__":
    unittest.main()
