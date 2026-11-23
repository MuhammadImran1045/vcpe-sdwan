import unittest
from unittest.mock import Mock

from ci_fresh_wan_ready import validate_wan_readiness


class WANReadinessTests(unittest.TestCase):

    def make_runner(
        self,
        address="inet 192.168.122.100/24",
        route="default via 192.168.122.1 dev eth0",
        dns="nameserver 192.168.122.1",
        lookup="Server: 192.168.122.1",
    ):
        def run(command, timeout=30):
            if command == "ip -4 addr show dev eth0":
                return address
            if command == "ip -4 route show default":
                return route
            if command == "cat /etc/resolv.conf":
                return dns
            if command == "nslookup dl-cdn.alpinelinux.org":
                if lookup is None:
                    raise RuntimeError("DNS resolution failed")
                return lookup
            raise AssertionError(
                f"Unexpected command: {command}"
            )

        return Mock(side_effect=run)

    def test_valid_wan(self):
        run = self.make_runner()

        self.assertTrue(validate_wan_readiness(run))
        self.assertEqual(run.call_count, 4)

    def test_missing_ipv4_rejected(self):
        run = self.make_runner(address="")

        with self.assertRaisesRegex(
            RuntimeError, "IPv4"
        ):
            validate_wan_readiness(run)

    def test_missing_default_route_rejected(self):
        run = self.make_runner(route="")

        with self.assertRaisesRegex(
            RuntimeError, "default route"
        ):
            validate_wan_readiness(run)

    def test_wrong_default_interface_rejected(self):
        run = self.make_runner(
            route="default via 10.0.1.1 dev eth2"
        )

        with self.assertRaisesRegex(
            RuntimeError, "default route"
        ):
            validate_wan_readiness(run)

    def test_missing_dns_rejected(self):
        run = self.make_runner(dns="")

        with self.assertRaisesRegex(
            RuntimeError, "nameserver"
        ):
            validate_wan_readiness(run)

    def test_dns_lookup_failure_rejected(self):
        run = self.make_runner(lookup=None)

        with self.assertRaisesRegex(
            RuntimeError, "DNS resolution failed"
        ):
            validate_wan_readiness(run)


if __name__ == "__main__":
    unittest.main()
