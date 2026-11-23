import unittest

from ci_fresh_busybox_checks import validate_busybox_network


class BusyBoxNetworkTests(unittest.TestCase):

    def make_runner(self, overrides=None):
        outputs = {
            "uname -s": "Linux",
            "id -u": "0",
            "ip addr show": (
                "1: lo: <LOOPBACK,UP>\n"
                "    inet 127.0.0.1/8 scope host lo\n"
                "2: eth0: <BROADCAST,UP>\n"
                "    inet 192.168.122.100/24 scope global eth0\n"
                "3: eth1: <BROADCAST>\n"
                "4: eth2: <BROADCAST>\n"
            ),
            "ip route show": (
                "default via 192.168.122.1 dev eth0\n"
                "192.168.122.0/24 dev eth0 scope link\n"
            ),
            "readlink /sys/class/net/eth2/master || true": "",
        }

        if overrides:
            outputs.update(overrides)

        def run(command):
            if command not in outputs:
                raise AssertionError("Unexpected command: " + command)
            return outputs[command]

        return run

    def test_fresh_cpe1_accepted(self):
        self.assertTrue(
            validate_busybox_network("CPE-1", self.make_runner())
        )

    def test_fresh_cpe2_accepted(self):
        self.assertTrue(
            validate_busybox_network("CPE-2", self.make_runner())
        )

    def test_wrong_lan_address_rejected(self):
        addresses = (
            "1: lo: <LOOPBACK,UP>\n"
            "    inet 127.0.0.1/8\n"
            "2: eth0: <UP>\n"
            "3: eth1: <UP>\n"
            "4: eth2: <UP>\n"
            "5: br-lan: <UP>\n"
            "    inet 172.16.1.1/24\n"
        )
        run = self.make_runner({"ip addr show": addresses})

        with self.assertRaisesRegex(RuntimeError, "Conflicting br-lan"):
            validate_busybox_network("CPE-1", run)

    def test_wrong_underlay_rejected(self):
        addresses = (
            "1: lo: <UP>\n"
            "2: eth0: <UP>\n"
            "3: eth1: <UP>\n"
            "    inet 10.200.0.99/30\n"
            "4: eth2: <UP>\n"
        )
        run = self.make_runner({"ip addr show": addresses})

        with self.assertRaisesRegex(RuntimeError, "Conflicting eth1"):
            validate_busybox_network("CPE-1", run)

    def test_wrong_route_rejected(self):
        run = self.make_runner({
            "ip route show": (
                "10.0.2.0/24 via 192.168.122.1 dev eth0"
            )
        })

        with self.assertRaisesRegex(RuntimeError, "Conflicting remote"):
            validate_busybox_network("CPE-1", run)

    def test_wrong_bridge_rejected(self):
        run = self.make_runner({
            "readlink /sys/class/net/eth2/master || true":
                "../../virtual/net/unexpected-bridge"
        })

        with self.assertRaisesRegex(RuntimeError, "unexpected bridge"):
            validate_busybox_network("CPE-1", run)

    def test_unknown_device_rejected(self):
        with self.assertRaises(ValueError):
            validate_busybox_network("CPE-3", self.make_runner())


if __name__ == "__main__":
    unittest.main()
