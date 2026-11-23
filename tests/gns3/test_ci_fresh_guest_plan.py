import unittest

import ci_fresh_guest_plan as guest


class GuestProvisioningPlanTests(unittest.TestCase):

    def test_both_cpes_have_plans(self):
        self.assertEqual(
            set(guest.CONFIG),
            {"CPE-1", "CPE-2"}
        )

        for name in guest.CONFIG:
            plan = guest.build_plan(name)
            self.assertEqual(len(plan), 15)
            self.assertTrue(all(step.command for step in plan))

    def test_cpe1_addresses(self):
        commands = "\n".join(
            step.command for step in guest.build_plan("CPE-1")
        )

        self.assertIn("10.0.1.1/24", commands)
        self.assertIn("10.200.0.1/30", commands)
        self.assertIn("10.0.2.0/24", commands)
        self.assertIn("via 10.200.0.2 dev eth1", commands)

    def test_cpe2_addresses(self):
        commands = "\n".join(
            step.command for step in guest.build_plan("CPE-2")
        )

        self.assertIn("10.0.2.1/24", commands)
        self.assertIn("10.200.0.2/30", commands)
        self.assertIn("10.0.1.0/24", commands)
        self.assertIn("via 10.200.0.1 dev eth1", commands)

    def test_no_project_mutation_commands(self):
        for name in guest.CONFIG:
            for step in guest.build_plan(name):
                self.assertNotIn("gns3", step.command.lower())
                self.assertNotIn("reboot", step.command.lower())
                self.assertNotIn("poweroff", step.command.lower())

    def test_unknown_cpe_rejected(self):
        with self.assertRaises(ValueError):
            guest.build_plan("CPE-3")


if __name__ == "__main__":
    unittest.main()
