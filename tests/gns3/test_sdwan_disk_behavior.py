import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ci" / "sdwan_blank_disk_check.sh"
BASH = r"C:\Program Files\Git\bin\bash.exe"

MOCKS = r"""
findmnt() { echo /dev/mockroot1; }
readlink() { echo /dev/mockdata; }

lsblk() {
    case " $* " in
        *" PKNAME "*)
            if [ "$SCENARIO" = system ]; then
                echo mockdata
            else
                echo mockroot
            fi ;;
        *" TYPE "*) echo disk ;;
        *" FSTYPE "*)
            [ "$SCENARIO" = filesystem ] && echo ext4
            return 0 ;;
        *" NAME "*)
            echo mockdata
            [ "$SCENARIO" = partitions ] && echo mockdata1
            return 0 ;;
        *" MOUNTPOINTS "*)
            [ "$SCENARIO" = mounted ] && echo /data
            return 0 ;;
    esac
}

blockdev() {
    if [ "$SCENARIO" = wrong_size ]; then
        echo 100
    else
        echo 21474836480
    fi
}

wipefs() {
    if [ "$SCENARIO" = wipefs ]; then
        echo "ext4 signature"
    fi
    return 0
}

blkid() {
    if [ "$SCENARIO" = blkid ]; then
        return 0
    fi
    return 2
}
"""

class TestDiskBehavior(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        source = SCRIPT.read_text(encoding="utf-8")

        guard = '[ -b "$candidate" ] || exit 11'
        if source.count(guard) != 1:
            raise RuntimeError("Unexpected block-device guard")

        # Replace the block-device check only in memory.
        # No real device is accessed.
        source = source.replace(guard, ': # simulated device')
        cls.program = MOCKS + "\n" + source

    def run_scenario(self, scenario):
        env = os.environ.copy()
        env["SCENARIO"] = scenario

        return subprocess.run(
            [BASH, "-s"],
            input=self.program,
            text=True,
            capture_output=True,
            env=env,
            timeout=10
        )

    def check_refusal(self, scenario, code):
        result = self.run_scenario(scenario)
        self.assertEqual(
            result.returncode, code,
            f"{scenario}: stdout={result.stdout!r}, stderr={result.stderr!r}"
        )
        self.assertIn("REFUSED", result.stdout)
        self.assertNotIn("BLANK-DISK-CHECK-PASSED", result.stdout)

    def test_filesystem(self):
        self.check_refusal("filesystem", 20)

    def test_partitions(self):
        self.check_refusal("partitions", 21)

    def test_mounted(self):
        self.check_refusal("mounted", 22)

    def test_wipefs(self):
        self.check_refusal("wipefs", 23)

    def test_blkid(self):
        self.check_refusal("blkid", 24)

    def test_system_disk(self):
        result = self.run_scenario("system")
        self.assertEqual(result.returncode, 12)

    def test_wrong_size(self):
        result = self.run_scenario("wrong_size")
        self.assertEqual(result.returncode, 14)

    def test_blank_disk(self):
        result = self.run_scenario("blank")
        self.assertEqual(
            result.returncode, 0,
            f"stdout={result.stdout!r}, stderr={result.stderr!r}"
        )
        self.assertIn("BLANK-DISK-CHECK-PASSED", result.stdout)
        self.assertIn("NO DISK MODIFICATIONS", result.stdout)


if __name__ == "__main__":
    unittest.main()
