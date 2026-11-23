import unittest
from unittest.mock import Mock, patch

import ci_fresh_guest_engine as engine


class GuestEngineSafetyTests(unittest.TestCase):

    def test_network_conflict_stops_all_changes(self):
        commands = []
        namespace = Mock()

        def fake_run(command, timeout=30):
            commands.append(command)

            if command == "uname -s":
                return "Linux"

            if command == "id -u":
                return "0"

            if command == "cat /etc/network/interfaces":
                return (
                    "auto eth0\n"
                    "iface eth0 inet manual\n"
                )

            raise AssertionError(
                "Unexpected guest command: " + command
            )

        with patch.object(
            engine,
            "validate_busybox_network",
            side_effect=RuntimeError(
                "Conflicting br-lan address"
            ),
        ) as validate:

            with self.assertRaisesRegex(
                RuntimeError,
                "Conflicting br-lan address",
            ):
                engine.provision_guest(
                    "CPE-1",
                    fake_run,
                    namespace,
                )

        self.assertEqual(validate.call_count, 1)

        self.assertEqual(
            commands,
            [
                "uname -s",
                "id -u",
                "cat /etc/network/interfaces",
            ],
        )

        namespace.assert_not_called()

        print(
            "\nPASS: Conflict detected before any "
            "configuration changes"
        )
        print("PASS: No package installation")
        print("PASS: No DHCP server started")
        print("PASS: No namespace setup executed")
        print("NO LIVE GNS3 REQUESTS MADE")

    def test_unknown_device_rejected(self):
        run = Mock()
        namespace = Mock()

        with self.assertRaises(ValueError):
            engine.provision_guest(
                "CPE-3", run, namespace
            )

        run.assert_not_called()
        namespace.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class WANFailureSafetyTests(unittest.TestCase):

    def test_wan_failure_stops_guest_configuration(self):
        from unittest.mock import Mock, patch
        import ci_fresh_guest_engine as engine

        commands = []

        def run(command, timeout=30):
            commands.append(command)

            if command == "uname -s":
                return "Linux"

            if command == "id -u":
                return "0"

            if command == "cat /etc/network/interfaces":
                return "iface eth0 inet dhcp"

            if command == "ip addr show dev eth0":
                return "inet 192.168.122.100/24"

            raise AssertionError(
                f"Unexpected guest command: {command}"
            )

        recover = Mock()

        with patch.object(
            engine,
            "validate_busybox_network",
            return_value=True,
        ), patch.object(
            engine,
            "validate_wan_readiness",
            side_effect=RuntimeError(
                "Simulated WAN readiness failure"
            ),
        ), patch.object(
            engine,
            "validate_guest_network",
        ) as guest_check:

            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated WAN readiness failure",
            ):
                engine.provision_guest(
                    "CPE-1",
                    run,
                    recover,
                )

            guest_check.assert_not_called()

        self.assertFalse(
            any("apk add" in command for command in commands)
        )
        self.assertFalse(
            any("dnsmasq" in command for command in commands)
        )
        self.assertFalse(
            any("ip link add" in command for command in commands)
        )

        recover.assert_not_called()
