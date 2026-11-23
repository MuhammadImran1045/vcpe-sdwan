import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

import ci_fresh_report_dynamic as reporter


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"


class DynamicReportTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        patcher = patch.object(
            reporter,
            "RESULTS",
            Path(self.temp.name),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.stages = {
            stage: True
            for stage in reporter.STAGES
        }

        self.connectivity = {
            "result": "PASS",
            "cpe1_ip": "10.0.1.150",
            "cpe2_ip": "10.0.2.160",
            "directions_passed": 2,
        }

    def report(self, **changes):
        arguments = {
            "project_id": PROJECT_ID,
            "project_name": PROJECT_NAME,
            "stages": self.stages,
            "connectivity": self.connectivity,
            "log": "Simulated CI execution",
        }
        arguments.update(changes)
        return reporter.write_ci_report(**arguments)

    def test_success_creates_three_files(self):
        result = self.report()

        self.assertEqual(result["result"], "PASS")

        files = list(Path(self.temp.name).iterdir())
        self.assertEqual(len(files), 3)

        self.assertEqual(
            {file.suffix for file in files},
            {".json", ".xml", ".txt"},
        )

        xml_file = next(
            file for file in files if file.suffix == ".xml"
        )
        suite = ET.parse(xml_file).getroot()

        self.assertEqual(suite.attrib["tests"], "6")
        self.assertEqual(suite.attrib["failures"], "0")

    def test_failed_connectivity_reports_fail(self):
        result = self.report(
            connectivity={
                "result": "FAIL",
                "directions_passed": 1,
            },
            error="Simulated packet loss",
        )

        self.assertEqual(result["result"], "FAIL")

        xml_file = next(
            Path(self.temp.name).glob("*.xml")
        )
        suite = ET.parse(xml_file).getroot()

        self.assertGreater(
            int(suite.attrib["failures"]),
            0,
        )

    def test_missing_stage_reports_fail(self):
        stages = dict(self.stages)
        stages["provision"] = False

        result = self.report(stages=stages)

        self.assertEqual(result["result"], "FAIL")

    def test_invalid_uuid_rejected(self):
        with self.assertRaisesRegex(
            RuntimeError, "Invalid report project UUID"
        ):
            self.report(project_id="not-a-uuid")

        self.assertEqual(
            list(Path(self.temp.name).iterdir()),
            [],
        )


if __name__ == "__main__":
    unittest.main()
