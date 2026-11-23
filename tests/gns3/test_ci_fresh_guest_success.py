import unittest
from unittest.mock import patch

import ci_fresh_guest_engine as engine
from ci_fresh_dhcp_plan import dhcp_command


class GuestProvisioningSuccessTests(unittest.TestCase):

    def setUp(self):
        from unittest.mock import patch
        patcher = patch.object(
            engine,
            "validate_wan_readiness",
            return_value=True,
        )
        self.wan_mock = patcher.start()
        self.addCleanup(patcher.stop)


    def test_both_cpes_provision_successfully(self):
        for name in ("CPE-1", "CPE-2"):
            with self.subTest(cpe=name):
                commands = []
                namespaces = []
                state = {"wan": False}

                def run(command, timeout=30):
                    commands.append(command)

                    if command == "uname -s":
                        return "Linux"
                    if command == "id -u":
                        return "0"
                    if command == "cat /etc/network/interfaces":
                        return (
                            "auto eth0\n"
                            "iface eth0 inet manual\n"
                            "#iface eth0 inet dhcp\n"
                        )
                    if command == "ip addr show dev eth0":
                        if state["wan"]:
                            return (
                                "2: eth0: <UP>\n"
                                "    inet 192.168.122.100/24 "
                                "scope global eth0\n"
                            )
                        return "2: eth0: <UP>\n"
                    if command.startswith("udhcpc -i eth0 "):
                        state["wan"] = True
                        return "lease obtained"
                    if command == "ps | grep '[d]nsmasq' || true":
                        return ""
                    return ""

                def recover(device):
                    namespaces.append(device)

                with patch.object(
                    engine, "validate_busybox_network",
                    return_value=True,
                ) as busybox, patch.object(
                    engine, "validate_guest_network",
                    return_value=True,
                ) as strict:

                    result = engine.provision_guest(
                        name, run, recover
                    )

                self.assertTrue(result)
                self.assertEqual(namespaces, [name])
                self.assertEqual(busybox.call_count, 1)
                self.assertEqual(strict.call_count, 2)

                def position(fragment):
                    return next(
                        i for i, command in enumerate(commands)
                        if fragment in command
                    )

                self.assertLess(
                    position("udhcpc -i eth0"),
                    position("apk add --no-cache"),
                )
                self.assertLess(
                    position("apk add --no-cache"),
                    position("ip link show br-lan"),
                )
                self.assertLess(
                    position("ip route replace"),
                    position("dnsmasq --conf-file="),
                )

                self.assertIn(dhcp_command(name), commands)
                self.assertIn(
                    "test -s /run/dnsmasq-ci.pid",
                    commands,
                )

                print(f"PASS: {name} simulated provisioning")

        print("PASS: Both CPE provisioning paths completed")
        print("NO LIVE GNS3 REQUESTS MADE")


if __name__ == "__main__":
    unittest.main()
