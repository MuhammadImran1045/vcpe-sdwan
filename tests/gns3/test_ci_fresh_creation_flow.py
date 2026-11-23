import sys
import unittest
from unittest.mock import Mock, patch

import ci_fresh_project_create as creator


class FreshProjectCreationTests(unittest.TestCase):

    def run_create(self, returned_id, verified_name):
        client = Mock()

        project_list = [
            {
                "name": "Mohammad",
                "project_id":
                    "59ddf821-311d-412e-8081-f41c5658afd1"
            }
        ]

        get_response = Mock()
        get_response.raise_for_status.return_value = None

        def read_response(url, **kwargs):
            response = Mock()
            response.raise_for_status.return_value = None

            if url.endswith("/v2/projects"):
                response.json.return_value = project_list
            elif url.endswith("/v2/projects/" + returned_id):
                response.json.return_value = {
                    "name": verified_name,
                    "project_id": returned_id
                }
            else:
                raise AssertionError("Unexpected URL: " + url)

            return response

        client.get.side_effect = read_response

        post_response = Mock()
        post_response.raise_for_status.return_value = None
        post_response.json.return_value = {
            "name": creator.TARGET_NAME,
            "project_id": returned_id
        }
        client.post.return_value = post_response

        with patch.object(
            creator.preflight, "main", return_value=0
        ), patch.object(
            creator.requests, "Session", return_value=client
        ), patch.object(
            sys, "argv",
            ["ci_fresh_project_create.py", "--create"]
        ), patch.dict(
            creator.os.environ,
            {
                "GNS3_URL": "http://127.0.0.1:3080",
                "GNS3_FRESH_CREATE_ACK":
                    "YES_CREATE_EMPTY_PROJECT"
            }
        ):
            if returned_id in creator.PROTECTED_IDS:
                with self.assertRaises(RuntimeError):
                    creator.main()
            elif verified_name != creator.TARGET_NAME:
                with self.assertRaises(RuntimeError):
                    creator.main()
            else:
                self.assertEqual(creator.main(), 0)

        self.assertEqual(client.post.call_count, 1)
        self.assertEqual(
            client.post.call_args.kwargs["json"],
            {"name": creator.TARGET_NAME}
        )

    def test_protected_id_rejected(self):
        self.run_create(
            "59ddf821-311d-412e-8081-f41c5658afd1",
            creator.TARGET_NAME
        )

    def test_wrong_created_name_rejected(self):
        self.run_create(
            "11111111-2222-4333-8444-555555555555",
            "SD-WAN"
        )

    def test_valid_new_project_accepted(self):
        self.run_create(
            "11111111-2222-4333-8444-555555555555",
            creator.TARGET_NAME
        )


if __name__ == "__main__":
    unittest.main()
