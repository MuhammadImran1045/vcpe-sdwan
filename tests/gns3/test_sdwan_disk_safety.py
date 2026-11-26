import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "ci"
    / "sdwan_blank_disk_check.sh"
)


class TestDiskSafety(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")

    def test_script_exists(self):
        self.assertTrue(SCRIPT.is_file())

    def test_system_disk_protection(self):
        self.assertIn('system_parent=', self.script)
        self.assertIn('exit 12', self.script)

    def test_disk_size_protection(self):
        self.assertIn('21474836480', self.script)
        self.assertIn('exit 14', self.script)

    def test_existing_filesystem(self):
        self.assertIn('Existing filesystem detected', self.script)
        self.assertIn('exit 20', self.script)

    def test_existing_partitions(self):
        self.assertIn('Existing partitions detected', self.script)
        self.assertIn('exit 21', self.script)

    def test_mounted_disk(self):
        self.assertIn('Mounted disk detected', self.script)
        self.assertIn('exit 22', self.script)

    def test_wipefs_signature(self):
        self.assertIn('wipefs -n', self.script)
        self.assertIn('exit 23', self.script)

    def test_blkid_signature(self):
        self.assertIn('blkid -p', self.script)
        self.assertIn('exit 24', self.script)

    def test_success_only_after_checks(self):
        success = self.script.index('BLANK-DISK-CHECK-PASSED')
        for exit_code in (20, 21, 22, 23, 24):
            self.assertLess(
                self.script.index(f'exit {exit_code}'),
                success
            )


if __name__ == "__main__":
    unittest.main()
