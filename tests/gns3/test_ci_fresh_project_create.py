import importlib.util
import pathlib
import sys
import unittest
from unittest.mock import patch, Mock

SOURCE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))

import ci_fresh_project_create as creator


class FreshProjectSafetyTests(unittest.TestCase):

    def test_protected_project_ids(self):
        self.assertEqual(len(creator.PROTECTED_IDS), 6)

        self.assertIn(
            "59ddf821-311d-412e-8081-f41c5658afd1",
            creator.PROTECTED_IDS
        )

        self.assertIn(
            "4ea2b705-8c46-4baf-a39c-414446e8af1e",
            creator.PROTECTED_IDS
        )

    def test_target_is_not_protected(self):
        self.assertEqual(
            creator.TARGET_NAME,
            "sdwan-ci-fresh-test"
        )

    @patch.object(creator.preflight, "main")
    def test_unauthorized_create_blocked(self, preflight):
        with patch.object(
            sys, "argv",
            ["ci_fresh_project_create.py", "--create"]
        ):
            with patch.dict(
                creator.os.environ,
                {"GNS3_FRESH_CREATE_ACK": ""},
            ):
                with self.assertRaises(RuntimeError):
                    creator.main()

        preflight.assert_not_called()

    @patch.object(creator.preflight, "main", return_value=1)
    def test_failed_preflight_blocks_creation(self, preflight):
        with patch.object(
            sys, "argv",
            ["ci_fresh_project_create.py"]
        ):
            with self.assertRaises(RuntimeError):
                creator.main()

    @patch.object(creator.preflight, "main", return_value=0)
    @patch.object(creator.requests, "Session")
    def test_existing_target_name_blocked(self, session, preflight):
        response = Mock()
        response.json.return_value = [
            {
                "name": "sdwan-ci-fresh-test",
                "project_id": "existing-project-id"
            }
        ]

        client = session.return_value
        client.get.return_value = response

        with patch.object(
            sys, "argv",
            ["ci_fresh_project_create.py"]
        ):
            with patch.dict(
                creator.os.environ,
                {"GNS3_URL": "http://127.0.0.1:3080"},
            ):
                with self.assertRaises(RuntimeError):
                    creator.main()

        client.post.assert_not_called()

    @patch.object(creator.preflight, "main", return_value=0)
    @patch.object(creator.requests, "Session")
    def test_dry_run_never_posts(self, session, preflight):
        client = session.return_value
        client.get.return_value.json.side_effect = [
            [],
        ]

        with patch.object(
            sys, "argv",
            ["ci_fresh_project_create.py"]
        ):
            with patch.dict(
                creator.os.environ,
                {"GNS3_URL": "http://127.0.0.1:3080"},
            ):
                result = creator.main()

        self.assertEqual(result, 0)
        client.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
