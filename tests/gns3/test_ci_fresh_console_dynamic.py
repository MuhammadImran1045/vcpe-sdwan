import unittest

from ci_fresh_console_dynamic import discover_ci_consoles


class DynamicConsoleTests(unittest.TestCase):

    def nodes(self):
        return [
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

    def test_valid_consoles(self):
        result = discover_ci_consoles(
            "http://10.79.26.54:3080",
            self.nodes(),
        )
        self.assertEqual(
            result["CPE-1"],
            ("10.79.26.54", 5004),
        )
        self.assertEqual(
            result["CPE-2"],
            ("10.79.26.54", 5012),
        )

    def test_duplicate_ports_rejected(self):
        nodes = self.nodes()
        nodes[1]["console"] = 5004
        with self.assertRaisesRegex(RuntimeError, "same console"):
            discover_ci_consoles(
                "http://10.79.26.54:3080", nodes
            )

    def test_wrong_console_type_rejected(self):
        nodes = self.nodes()
        nodes[0]["console_type"] = "vnc"
        with self.assertRaisesRegex(RuntimeError, "Telnet"):
            discover_ci_consoles(
                "http://10.79.26.54:3080", nodes
            )

    def test_missing_cpe_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            discover_ci_consoles(
                "http://10.79.26.54:3080",
                self.nodes()[:1],
            )

    def test_invalid_port_rejected(self):
        nodes = self.nodes()
        nodes[0]["console"] = 70000
        with self.assertRaisesRegex(RuntimeError, "Invalid console port"):
            discover_ci_consoles(
                "http://10.79.26.54:3080", nodes
            )

    def test_invalid_server_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Invalid GNS3"):
            discover_ci_consoles(
                "not-a-url", self.nodes()
            )


if __name__ == "__main__":
    unittest.main()
