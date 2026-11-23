import sys
import unittest
from unittest.mock import patch, MagicMock

import ci_fresh_open_dynamic as target


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"
SERVER = "http://10.79.26.54:3080"


class ProjectOpeningTests(unittest.TestCase):

    def invoke(self, project_id=PROJECT_ID, do_open=False):
        argv = [
            "ci_fresh_open_dynamic.py",
            "--project-id", project_id,
            "--project-name", PROJECT_NAME,
        ]
        if do_open:
            argv.append("--open")

        with patch.object(sys, "argv", argv):
            return target.main()

    def test_protected_project_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Protected"):
            self.invoke(
                "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee"
            )

    def test_open_requires_authorization(self):
        with patch.dict(
            "os.environ",
            {
                "GNS3_URL": SERVER,
                "GNS3_PROJECT_OPEN_ACK": "",
            },
        ):
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                self.invoke(do_open=True)

    @patch.object(target.requests, "Session")
    def test_nonempty_project_rejected(self, session_class):
        session = session_class.return_value

        responses = [
            {
                "project_id": PROJECT_ID,
                "name": PROJECT_NAME,
                "status": "closed",
            },
            [{"name": "ExistingNode"}],
            [],
        ]

        session.get.side_effect = [
            self.response(data) for data in responses
        ]

        with patch.dict("os.environ", {"GNS3_URL": SERVER}):
            with self.assertRaisesRegex(RuntimeError, "not empty"):
                self.invoke()

        session.post.assert_not_called()

    @patch.object(target.requests, "Session")
    def test_empty_project_preview(self, session_class):
        session = session_class.return_value
        session.get.side_effect = [
            self.response({
                "project_id": PROJECT_ID,
                "name": PROJECT_NAME,
                "status": "closed",
            }),
            self.response([]),
            self.response([]),
        ]

        with patch.dict("os.environ", {"GNS3_URL": SERVER}):
            self.assertEqual(self.invoke(), 0)

        session.post.assert_not_called()

    @patch.object(target.requests, "Session")
    def test_authorized_open(self, session_class):
        session = session_class.return_value
        session.get.side_effect = [
            self.response({
                "project_id": PROJECT_ID,
                "name": PROJECT_NAME,
                "status": "closed",
            }),
            self.response([]),
            self.response([]),
            self.response({
                "project_id": PROJECT_ID,
                "name": PROJECT_NAME,
                "status": "opened",
            }),
        ]

        with patch.dict(
            "os.environ",
            {
                "GNS3_URL": SERVER,
                "GNS3_PROJECT_OPEN_ACK":
                    "YES_OPEN_NEW_CI_PROJECT",
            },
        ):
            self.assertEqual(self.invoke(do_open=True), 0)

        self.assertEqual(session.post.call_count, 1)
        self.assertTrue(
            session.post.call_args.args[0].endswith(
                f"/v2/projects/{PROJECT_ID}/open"
            )
        )

    @staticmethod
    def response(data):
        response = MagicMock()
        response.json.return_value = data
        return response


if __name__ == "__main__":
    unittest.main()
