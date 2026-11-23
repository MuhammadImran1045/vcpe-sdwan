import json
import unittest

from ci_fresh_verified_consoles import parse_verified_consoles


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"


def make_output(project_id=PROJECT_ID, nodes=None, success=True):
    if nodes is None:
        nodes = [
            {
                "name": "CPE-1",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5004,
            },
            {
                "name": "CPE-2",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5012,
            },
        ]

    data = {
        "project_id": project_id,
        "project_name": PROJECT_NAME,
        "nodes": nodes,
    }

    output = (
        "CI_VERIFIED_CONSOLES_JSON: "
        + json.dumps(data)
        + "\n"
    )

    if success:
        output += "RESULT: PROVISIONING PREFLIGHT PASS\n"

    return output


class VerifiedConsoleTests(unittest.TestCase):

    def test_valid_two_cpes(self):
        nodes = parse_verified_consoles(
            make_output(),
            PROJECT_ID,
            PROJECT_NAME,
        )

        self.assertEqual(
            {node["name"] for node in nodes},
            {"CPE-1", "CPE-2"},
        )

    def test_wrong_project_id_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "identity"):
            parse_verified_consoles(
                make_output(
                    project_id="22222222-3333-4444-8555-666666666666"
                ),
                PROJECT_ID,
                PROJECT_NAME,
            )

    def test_missing_preflight_success_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "did not pass"):
            parse_verified_consoles(
                make_output(success=False),
                PROJECT_ID,
                PROJECT_NAME,
            )

    def test_duplicate_cpe_name_rejected(self):
        nodes = [
            {
                "name": "CPE-1",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5004,
            },
            {
                "name": "CPE-1",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5012,
            },
        ]

        with self.assertRaisesRegex(RuntimeError, "identities"):
            parse_verified_consoles(
                make_output(nodes=nodes),
                PROJECT_ID,
                PROJECT_NAME,
            )

    def test_duplicate_console_port_rejected(self):
        nodes = [
            {
                "name": "CPE-1",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5004,
            },
            {
                "name": "CPE-2",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5004,
            },
        ]

        with self.assertRaisesRegex(RuntimeError, "Duplicate"):
            parse_verified_consoles(
                make_output(nodes=nodes),
                PROJECT_ID,
                PROJECT_NAME,
            )

    def test_protected_project_rejected(self):
        protected_id = "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee"

        with self.assertRaisesRegex(RuntimeError, "Protected"):
            parse_verified_consoles(
                make_output(project_id=protected_id),
                protected_id,
                PROJECT_NAME,
            )

    def test_invalid_console_type_rejected(self):
        nodes = [
            {
                "name": "CPE-1",
                "node_type": "qemu",
                "console_type": "vnc",
                "console": 5004,
            },
            {
                "name": "CPE-2",
                "node_type": "qemu",
                "console_type": "telnet",
                "console": 5012,
            },
        ]

        with self.assertRaisesRegex(RuntimeError, "console type"):
            parse_verified_consoles(
                make_output(nodes=nodes),
                PROJECT_ID,
                PROJECT_NAME,
            )


if __name__ == "__main__":
    unittest.main()
