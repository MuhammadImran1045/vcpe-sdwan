import sys
import unittest
from unittest.mock import Mock, patch

import ci_fresh_topology_apply as builder


class FreshTopologySafetyTests(unittest.TestCase):

    def test_protected_project_ids(self):
        self.assertEqual(len(builder.PROTECTED_IDS), 6)
        self.assertNotIn(builder.TARGET_ID, builder.PROTECTED_IDS)

    def test_unauthorized_apply_blocked(self):
        with patch.object(
            sys, "argv", ["ci_fresh_topology_apply.py", "--apply"]
        ), patch.dict(
            builder.os.environ,
            {"GNS3_TOPOLOGY_WRITE_ACK": ""}
        ), patch.object(
            builder.requests, "Session"
        ) as session:
            with self.assertRaises(RuntimeError):
                builder.main()

            session.assert_not_called()

    def test_incorrect_project_identity_rejected(self):
        with patch.object(
            sys, "argv", ["ci_fresh_topology_apply.py"]
        ), patch.object(
            builder, "TARGET_NAME", "SD-WAN"
        ), patch.dict(
            builder.os.environ,
            {"GNS3_URL": "http://127.0.0.1:3080"}
        ), patch.object(
            builder.requests, "Session"
        ) as session, patch.object(
            builder.Path, "home"
        ) as home:
            import tempfile
            from pathlib import Path

            with tempfile.TemporaryDirectory() as tmp:
                home.return_value = Path(tmp)
                snapshot = Path(tmp) / "sdwan-ci" / "current-topology.json"
                snapshot.parent.mkdir()
                snapshot.write_text('{"project":{},"nodes":[],"links":[]}')
                with self.assertRaises(RuntimeError):
                    builder.main()

            session.return_value.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
