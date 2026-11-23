import unittest
from unittest.mock import patch, ANY

import ci_fresh_pipeline_core as core


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"
SERVER = "http://10.79.26.54:3080"
ACK = "YES_RUN_NEW_ISOLATED_CI_PIPELINE"

NODES = [
    {
        "name": "CPE-1",
        "node_type": "qemu",
        "console_type": "telnet",
        "console": 5004,
    },
    {
        "name": "CPE-2",
        "node_type": "qemu",
        "console_type": "telnet",
        "console": 5012,
    },
]

CONNECTIVITY = {
    "result": "PASS",
    "cpe1_ip": "10.0.1.150",
    "cpe2_ip": "10.0.2.160",
    "directions_passed": 2,
}


class PipelineCoreTests(unittest.TestCase):

    def execute_mocked(self, **changes):
        def create_effect(*args, **kwargs):
            if changes.get("creation_error"):
                raise changes["creation_error"]

            kwargs["on_complete"]("create")
            kwargs["on_complete"]("open")
            return PROJECT_ID

        def deploy_effect(*args, **kwargs):
            kwargs["on_complete"]("topology")

            if changes.get("deploy_error"):
                raise changes["deploy_error"]

            kwargs["on_complete"]("startup")

        with patch.dict(
            "os.environ",
            {
                "GNS3_CI_PIPELINE_ACK": ACK,
                "GNS3_URL": SERVER,
            },
        ), patch.object(
            core,
            "create_and_open",
            side_effect=create_effect,
        ) as create, patch.object(
            core,
            "deploy_and_start",
            side_effect=deploy_effect,
        ) as deploy, patch.object(
            core,
            "preflight_and_provision",
            side_effect=changes.get("provision_error"),
        ) as provision, patch.object(
            core,
            "run_stage",
            return_value="SIMULATED PREFLIGHT",
        ) as preflight, patch.object(
            core,
            "parse_verified_consoles",
            return_value=NODES,
        ), patch.object(
            core,
            "verify_dynamic_connectivity",
            return_value=changes.get(
                "connectivity", CONNECTIVITY
            ),
        ) as verify, patch.object(
            core,
            "write_ci_report",
            side_effect=lambda **kwargs: {
                "result": (
                    "PASS"
                    if kwargs["error"] is None
                    and all(kwargs["stages"].values())
                    and kwargs["connectivity"] == CONNECTIVITY
                    else "FAIL"
                ),
                "details": kwargs,
            },
        ) as report:

            try:
                result = core.execute_pipeline(
                    PROJECT_NAME,
                    authorized=True,
                )
                error = None
            except RuntimeError as exc:
                result = None
                error = str(exc)

            return {
                "result": result,
                "error": error,
                "create": create,
                "deploy": deploy,
                "provision": provision,
                "preflight": preflight,
                "verify": verify,
                "report": report,
            }

    def test_successful_pipeline(self):
        outcome = self.execute_mocked()

        self.assertIsNone(outcome["error"])
        self.assertEqual(outcome["result"]["result"], "PASS")

        outcome["create"].assert_called_once_with(
            PROJECT_NAME,
            authorized=True,
            on_complete=ANY,
        )
        outcome["deploy"].assert_called_once_with(
            PROJECT_ID,
            PROJECT_NAME,
            authorized=True,
            on_complete=ANY,
        )
        outcome["provision"].assert_called_once_with(
            PROJECT_ID, PROJECT_NAME, authorized=True
        )
        outcome["verify"].assert_called_once_with(
            SERVER, NODES
        )

    def test_creation_failure_stops_pipeline(self):
        outcome = self.execute_mocked(
            creation_error=RuntimeError("Simulated creation failure")
        )

        self.assertIsNotNone(outcome["error"])
        outcome["deploy"].assert_not_called()
        outcome["provision"].assert_not_called()
        outcome["verify"].assert_not_called()
        outcome["report"].assert_called_once()

    def test_provision_failure_skips_connectivity(self):
        outcome = self.execute_mocked(
            provision_error=RuntimeError(
                "Simulated provisioning failure"
            )
        )

        self.assertIsNotNone(outcome["error"])
        outcome["verify"].assert_not_called()
        outcome["report"].assert_called_once()

    def test_connectivity_failure_reports_fail(self):
        outcome = self.execute_mocked(
            connectivity={
                "result": "FAIL",
                "directions_passed": 1,
            }
        )

        self.assertIsNotNone(outcome["error"])
        self.assertIn("CI pipeline failed", outcome["error"])
        outcome["report"].assert_called_once()

    def test_startup_failure_preserves_completed_stages(self):
        outcome = self.execute_mocked(
            deploy_error=RuntimeError(
                "Simulated CPE startup failure"
            )
        )

        self.assertIsNotNone(outcome["error"])

        outcome["provision"].assert_not_called()
        outcome["verify"].assert_not_called()
        outcome["report"].assert_called_once()

        stages = outcome["report"].call_args.kwargs["stages"]

        self.assertEqual(
            stages,
            {
                "create": True,
                "open": True,
                "topology": True,
                "startup": False,
                "provision": False,
                "connectivity": False,
            },
        )

    def test_authorization_required(self):
        with patch.object(core, "create_and_open") as create:
            with self.assertRaisesRegex(
                RuntimeError, "authorization"
            ):
                core.execute_pipeline(PROJECT_NAME)

            create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
