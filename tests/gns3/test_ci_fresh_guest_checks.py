import unittest

from ci_fresh_guest_checks import validate_guest_network


class GuestNetworkChecksTests(unittest.TestCase):

    def make_runner(self, overrides=None):
        outputs = {
            "uname -s": "Linux",
            "id -u": "0",
            "ip -o link show": (
                "2: eth0: <UP>\n"
                "3: eth1: <UP>\n"
                "4: eth2: <UP>\n"
                "5: br-lan: <UP>\n"
            ),
            "ip -4 -o addr show": (
                "2: eth0 inet 192.168.122.100/24\n"
                "3: eth1 inet 10.200.0.1/30\n"
                "5: br-lan inet 10.0.1.1/24\n"
            ),
            "ip -4 route show 10.0.2.0/24": (
                "10.0.2.0/24 via 10.200.0.2 dev eth1"
            ),
            "ip -o link show dev eth2": (
                "4: eth2: <UP> master br-lan"
            ),
        }

        if overrides:
            outputs.update(overrides)

        def run(command):
            if command not in outputs:
                raise AssertionError(
                    "Unexpected guest command: " + command
                )
            return outputs[command]

        return run

    def test_valid_cpe1_network(self):
        self.assertTrue(
            validate_guest_network(
                "CPE-1",
                self.make_runner(),
            )
        )

    def test_conflicting_bridge_ip_rejected(self):
        run = self.make_runner({
            "ip -4 -o addr show": (
                "3: eth1 inet 10.200.0.1/30\n"
                "5: br-lan inet 172.16.1.1/24\n"
            )
        })

        with self.assertRaisesRegex(
            RuntimeError, "Conflicting br-lan"
        ):
            validate_guest_network("CPE-1", run)

    def test_conflicting_underlay_ip_rejected(self):
        run = self.make_runner({
            "ip -4 -o addr show": (
                "3: eth1 inet 10.200.0.99/30\n"
                "5: br-lan inet 10.0.1.1/24\n"
            )
        })

        with self.assertRaisesRegex(
            RuntimeError, "Conflicting eth1"
        ):
            validate_guest_network("CPE-1", run)

    def test_conflicting_route_rejected(self):
        run = self.make_runner({
            "ip -4 route show 10.0.2.0/24": (
                "10.0.2.0/24 via 192.168.122.1 dev eth0"
            )
        })

        with self.assertRaisesRegex(
            RuntimeError, "Conflicting remote LAN route"
        ):
            validate_guest_network("CPE-1", run)

    def test_wrong_bridge_attachment_rejected(self):
        run = self.make_runner({
            "ip -o link show dev eth2": (
                "4: eth2: <UP> master other-bridge"
            )
        })

        with self.assertRaisesRegex(
            RuntimeError, "unexpected bridge"
        ):
            validate_guest_network("CPE-1", run)

    def test_unknown_cpe_rejected(self):
        with self.assertRaises(ValueError):
            validate_guest_network(
                "CPE-3",
                self.make_runner(),
            )


if __name__ == "__main__":
    unittest.main()
