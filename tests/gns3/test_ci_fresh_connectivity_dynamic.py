import unittest
from unittest.mock import patch, call

import ci_fresh_connectivity_dynamic as target


SERVER = "http://10.79.26.54:3080"

NODES = [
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


class DynamicConnectivityTests(unittest.TestCase):

    @patch.object(target.console, "check_cross_ping")
    @patch.object(target.console, "verify_cross_route")
    @patch.object(target.console, "read_namespace_ip")
    @patch.object(target.console, "namespace_test")
    @patch.object(target.console, "connect_console")
    def test_bidirectional_success(
        self, connect, namespace, read_ip, route, ping
    ):
        read_ip.side_effect = ["10.0.1.150", "10.0.2.160"]

        result = target.verify_dynamic_connectivity(
            SERVER, NODES
        )

        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["directions_passed"], 2)
        self.assertEqual(result["cpe1_ip"], "10.0.1.150")
        self.assertEqual(result["cpe2_ip"], "10.0.2.160")

        self.assertEqual(connect.call_count, 4)
        self.assertEqual(namespace.call_count, 2)
        self.assertEqual(route.call_count, 2)
        self.assertEqual(ping.call_count, 2)

        ping.assert_has_calls(
            [
                call(
                    connect.return_value.__enter__.return_value,
                    "CPE-1",
                    "10.0.2.160",
                ),
                call(
                    connect.return_value.__enter__.return_value,
                    "CPE-2",
                    "10.0.1.150",
                ),
            ]
        )

    @patch.object(target.console, "check_cross_ping")
    @patch.object(target.console, "verify_cross_route")
    @patch.object(target.console, "read_namespace_ip")
    @patch.object(target.console, "namespace_test")
    @patch.object(target.console, "connect_console")
    def test_failed_preflight_skips_pings(
        self, connect, namespace, read_ip, route, ping
    ):
        namespace.side_effect = RuntimeError(
            "Simulated namespace failure"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Simulated namespace failure"
        ):
            target.verify_dynamic_connectivity(
                SERVER, NODES
            )

        ping.assert_not_called()

    @patch.object(target.console, "check_cross_ping")
    @patch.object(target.console, "verify_cross_route")
    @patch.object(target.console, "read_namespace_ip")
    @patch.object(target.console, "namespace_test")
    @patch.object(target.console, "connect_console")
    def test_ping_failure_prevents_pass(
        self, connect, namespace, read_ip, route, ping
    ):
        read_ip.side_effect = ["10.0.1.150", "10.0.2.160"]
        ping.side_effect = RuntimeError(
            "Simulated packet loss"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Simulated packet loss"
        ):
            target.verify_dynamic_connectivity(
                SERVER, NODES
            )

    @patch.object(target.console, "connect_console")
    def test_invalid_console_rejected(self, connect):
        nodes = [dict(node) for node in NODES]
        nodes[1]["console"] = 70000

        with self.assertRaises(RuntimeError):
            target.verify_dynamic_connectivity(
                SERVER, nodes
            )

        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
