import unittest
from unittest.mock import patch

import ci_fresh_boot_ready as target


class BootReadinessTests(unittest.TestCase):

    @patch.object(target.console, "probe")
    @patch.object(target.console, "connect_console")
    def test_immediate_success(self, connect, probe):
        result = target.wait_for_cpe(
            "CPE-1", "10.79.26.54", 5004,
            timeout=1, interval=0.01,
        )

        self.assertTrue(result)
        connect.assert_called_once_with(
            "10.79.26.54", 5004
        )
        probe.assert_called_once()

    @patch.object(target.time, "sleep")
    @patch.object(target.console, "probe")
    @patch.object(target.console, "connect_console")
    def test_recovers_after_temporary_failure(
        self, connect, probe, sleep
    ):
        connect.side_effect = [
            OSError("Connection refused"),
            unittest.mock.MagicMock(),
        ]

        result = target.wait_for_cpe(
            "CPE-1", "10.79.26.54", 5004,
            timeout=5, interval=0.01,
        )

        self.assertTrue(result)
        self.assertEqual(connect.call_count, 2)
        probe.assert_called_once()

    @patch.object(target.time, "sleep")
    @patch.object(target.console, "connect_console")
    def test_timeout(self, connect, sleep):
        connect.side_effect = OSError(
            "Simulated CPE not ready"
        )

        with patch.object(
            target.time,
            "monotonic",
            side_effect=[0, 0.5, 1.1, 1.2],
        ):
            with self.assertRaisesRegex(
                RuntimeError, "timed out"
            ):
                target.wait_for_cpe(
                    "CPE-1", "10.79.26.54", 5004,
                    timeout=1, interval=0.1,
                )

    @patch.object(target.console, "connect_console")
    def test_invalid_device_rejected(self, connect):
        with self.assertRaisesRegex(
            RuntimeError, "Unexpected CPE identity"
        ):
            target.wait_for_cpe(
                "Unknown-CPE", "10.79.26.54", 5004
            )

        connect.assert_not_called()

    @patch.object(target, "wait_for_cpe")
    def test_both_cpes_checked(self, wait):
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

        self.assertTrue(
            target.wait_for_both_cpes(
                "http://10.79.26.54:3080",
                nodes,
            )
        )

        self.assertEqual(wait.call_count, 2)
        self.assertEqual(
            wait.call_args_list[0].args[:3],
            ("CPE-1", "10.79.26.54", 5004),
        )
        self.assertEqual(
            wait.call_args_list[1].args[:3],
            ("CPE-2", "10.79.26.54", 5012),
        )


if __name__ == "__main__":
    unittest.main()
