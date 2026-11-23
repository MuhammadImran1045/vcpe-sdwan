import unittest
from ci_fresh_dhcp_plan import dhcp_config, dhcp_command

class DHCPPlanTests(unittest.TestCase):

    def test_cpe1(self):
        cfg = dhcp_config("CPE-1")
        cmd = dhcp_command("CPE-1")
        self.assertEqual(cfg["gateway"], "10.0.1.1")
        self.assertEqual(cfg["range_start"], "10.0.1.100")
        self.assertEqual(cfg["range_end"], "10.0.1.199")
        self.assertIn("--interface=br-lan", cmd)
        self.assertIn("--dhcp-option=3,10.0.1.1", cmd)
        self.assertNotIn("10.0.2.", cmd)

    def test_cpe2(self):
        cfg = dhcp_config("CPE-2")
        cmd = dhcp_command("CPE-2")
        self.assertEqual(cfg["gateway"], "10.0.2.1")
        self.assertEqual(cfg["range_start"], "10.0.2.100")
        self.assertEqual(cfg["range_end"], "10.0.2.199")
        self.assertIn("--interface=br-lan", cmd)
        self.assertIn("--dhcp-option=3,10.0.2.1", cmd)
        self.assertNotIn("10.0.1.", cmd)

    def test_invalid_device_rejected(self):
        with self.assertRaises(ValueError):
            dhcp_command("CPE-3")

    def test_pid_and_lease_paths(self):
        for name in ("CPE-1", "CPE-2"):
            cmd = dhcp_command(name)
            self.assertIn("--pid-file=/run/dnsmasq-ci.pid", cmd)
            self.assertIn("--dhcp-leasefile=/tmp/dnsmasq-ci.leases", cmd)

if __name__ == "__main__":
    unittest.main()
