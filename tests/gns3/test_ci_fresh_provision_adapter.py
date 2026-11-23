import unittest
from unittest.mock import MagicMock, patch

import ci_fresh_provision_adapter as adapter


class ProvisionAdapterTests(unittest.TestCase):

    def setUp(self):
        self.nodes = [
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
        self.server = "http://10.79.26.54:3080"

    def test_both_cpes_use_correct_consoles(self):
        with patch.object(
            adapter.console, "connect_console"
        ) as connect, patch.object(
            adapter, "provision_guest", return_value=True
        ) as provision:

            result = adapter.provision_validated_cpes(
                self.server, self.nodes
            )

            self.assertEqual(
                result,
                {"CPE-1": True, "CPE-2": True},
            )
            self.assertEqual(connect.call_count, 2)

            self.assertEqual(
                connect.call_args_list[0].args,
                ("10.79.26.54", 5004),
            )
            self.assertEqual(
                connect.call_args_list[1].args,
                ("10.79.26.54", 5012),
            )

            self.assertEqual(provision.call_count, 2)
            self.assertEqual(
                [call.args[0] for call in provision.call_args_list],
                ["CPE-1", "CPE-2"],
            )

    def test_first_cpe_failure_stops_second(self):
        with patch.object(
            adapter.console, "connect_console"
        ) as connect, patch.object(
            adapter,
            "provision_guest",
            side_effect=RuntimeError("Simulated provisioning failure"),
        ) as provision:

            with self.assertRaisesRegex(
                RuntimeError, "Simulated provisioning failure"
            ):
                adapter.provision_validated_cpes(
                    self.server, self.nodes
                )

            self.assertEqual(connect.call_count, 1)
            self.assertEqual(provision.call_count, 1)

    def test_invalid_console_rejected_before_connect(self):
        nodes = [dict(node) for node in self.nodes]
        nodes[1]["console_type"] = "vnc"

        with patch.object(
            adapter.console, "connect_console"
        ) as connect:
            with self.assertRaises(RuntimeError):
                adapter.provision_validated_cpes(
                    self.server, nodes
                )

            connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
