import unittest
from unittest.mock import patch

import ci_fresh_pipeline_stages as pipeline


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"
ACK = "YES_RUN_NEW_ISOLATED_CI_PIPELINE"


class DeploymentTests(unittest.TestCase):

    def test_requires_authorization(self):
        with patch.object(pipeline, "run_stage") as runner:
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                pipeline.deploy_and_start(
                    PROJECT_ID, PROJECT_NAME
                )
            runner.assert_not_called()

    def test_rejects_protected_project(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(pipeline, "run_stage") as runner:
                with self.assertRaisesRegex(
                    RuntimeError, "Protected"
                ):
                    pipeline.deploy_and_start(
                        "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
                        PROJECT_NAME,
                        authorized=True,
                    )
                runner.assert_not_called()

    def test_deploys_before_startup(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=[
                    "RESULT: TOPOLOGY DEPLOYMENT PASS",
                    "RESULT: CPE STARTUP PASS",
                ],
            ) as runner:
                result = pipeline.deploy_and_start(
                    PROJECT_ID,
                    PROJECT_NAME,
                    authorized=True,
                )

        self.assertTrue(result)
        self.assertEqual(runner.call_count, 2)

        self.assertEqual(
            runner.call_args_list[0].args[0],
            "ci_fresh_topology_dynamic.py",
        )
        self.assertEqual(
            runner.call_args_list[1].args[0],
            "ci_fresh_start_dynamic.py",
        )

        for call in runner.call_args_list:
            self.assertEqual(
                call.args[1][:4],
                [
                    "--project-id", PROJECT_ID,
                    "--project-name", PROJECT_NAME,
                ],
            )

    def test_topology_failure_stops_startup(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=RuntimeError(
                    "Simulated topology failure"
                ),
            ) as runner:
                with self.assertRaisesRegex(
                    RuntimeError, "Simulated topology failure"
                ):
                    pipeline.deploy_and_start(
                        PROJECT_ID,
                        PROJECT_NAME,
                        authorized=True,
                    )

                self.assertEqual(runner.call_count, 1)

    def test_startup_failure_is_reported(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=[
                    "RESULT: TOPOLOGY DEPLOYMENT PASS",
                    RuntimeError("Simulated startup failure"),
                ],
            ) as runner:
                with self.assertRaisesRegex(
                    RuntimeError, "Simulated startup failure"
                ):
                    pipeline.deploy_and_start(
                        PROJECT_ID,
                        PROJECT_NAME,
                        authorized=True,
                    )

                self.assertEqual(runner.call_count, 2)


if __name__ == "__main__":
    unittest.main()
