import unittest
from unittest.mock import patch

import ci_fresh_pipeline_stages as pipeline
import ci_fresh_provision_adapter as adapter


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


class ProvisioningIntegrationTests(unittest.TestCase):

    def setUp(self):
        # Prevent all real Alpine console connections in these tests.
        patcher = patch(
            "ci_fresh_boot_ready.wait_for_both_cpes",
            return_value=True,
        )
        self.wait_mock = patcher.start()
        self.addCleanup(patcher.stop)


    def test_authorization_required(self):
        with patch.object(pipeline, "run_stage") as runner:
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                pipeline.preflight_and_provision(
                    PROJECT_ID, PROJECT_NAME
                )
            runner.assert_not_called()

    def test_pipeline_ack_required(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ""},
        ):
            with patch.object(pipeline, "run_stage") as runner:
                with self.assertRaisesRegex(RuntimeError, "authorization"):
                    pipeline.preflight_and_provision(
                        PROJECT_ID,
                        PROJECT_NAME,
                        authorized=True,
                    )
                runner.assert_not_called()

    def test_successful_provisioning(self):
        with patch.dict(
            "os.environ",
            {
                "GNS3_CI_PIPELINE_ACK": ACK,
                "GNS3_URL": SERVER,
            },
        ):
            with patch.object(
                pipeline,
                "run_stage",
                return_value="SIMULATED PREFLIGHT",
            ) as runner, patch(
                "ci_fresh_verified_consoles.parse_verified_consoles",
                return_value=NODES,
            ) as parser, patch.object(
                adapter,
                "provision_validated_cpes",
                return_value={"CPE-1": True, "CPE-2": True},
            ) as provision:

                result = pipeline.preflight_and_provision(
                    PROJECT_ID,
                    PROJECT_NAME,
                    authorized=True,
                )

        self.assertTrue(result)
        runner.assert_called_once_with(
            "ci_fresh_provision_dynamic.py",
            [
                "--project-id", PROJECT_ID,
                "--project-name", PROJECT_NAME,
            ],
        )
        parser.assert_called_once_with(
            "SIMULATED PREFLIGHT",
            PROJECT_ID,
            PROJECT_NAME,
        )
        provision.assert_called_once_with(SERVER, NODES)

    def test_failed_preflight_stops_provisioning(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=RuntimeError("Preflight failed"),
            ), patch.object(
                adapter,
                "provision_validated_cpes",
            ) as provision:

                with self.assertRaisesRegex(
                    RuntimeError, "Preflight failed"
                ):
                    pipeline.preflight_and_provision(
                        PROJECT_ID,
                        PROJECT_NAME,
                        authorized=True,
                    )

                provision.assert_not_called()

    def test_boot_failure_prevents_provisioning(self):
        with patch.dict(
            "os.environ",
            {
                "GNS3_CI_PIPELINE_ACK": ACK,
                "GNS3_URL": SERVER,
            },
        ), patch.object(
            pipeline,
            "run_stage",
            return_value="SIMULATED PREFLIGHT",
        ), patch(
            "ci_fresh_verified_consoles.parse_verified_consoles",
            return_value=NODES,
        ), patch.object(
            adapter,
            "provision_validated_cpes",
        ) as provision:

            self.wait_mock.side_effect = RuntimeError(
                "Simulated Alpine boot timeout"
            )

            with self.assertRaisesRegex(
                RuntimeError, "Simulated Alpine boot timeout"
            ):
                pipeline.preflight_and_provision(
                    PROJECT_ID,
                    PROJECT_NAME,
                    authorized=True,
                )

            self.wait_mock.assert_called_once_with(
                SERVER, NODES
            )
            provision.assert_not_called()

    def test_guest_provisioning_failure(self):
        with patch.dict(
            "os.environ",
            {
                "GNS3_CI_PIPELINE_ACK": ACK,
                "GNS3_URL": SERVER,
            },
        ):
            with patch.object(
                pipeline,
                "run_stage",
                return_value="SIMULATED PREFLIGHT",
            ), patch(
                "ci_fresh_verified_consoles.parse_verified_consoles",
                return_value=NODES,
            ), patch.object(
                adapter,
                "provision_validated_cpes",
                side_effect=RuntimeError("CPE provisioning failed"),
            ):

                with self.assertRaisesRegex(
                    RuntimeError, "CPE provisioning failed"
                ):
                    pipeline.preflight_and_provision(
                        PROJECT_ID,
                        PROJECT_NAME,
                        authorized=True,
                    )


if __name__ == "__main__":
    unittest.main()
