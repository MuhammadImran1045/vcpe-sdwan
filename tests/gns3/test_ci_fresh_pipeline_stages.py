import unittest
from unittest.mock import patch

import ci_fresh_pipeline_stages as pipeline


PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-test-001"
ACK = "YES_RUN_NEW_ISOLATED_CI_PIPELINE"


class PipelineStageTests(unittest.TestCase):

    def test_rejects_unauthorized_execution(self):
        with patch.object(pipeline, "run_stage") as runner:
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                pipeline.create_and_open(PROJECT_NAME)

            runner.assert_not_called()

    def test_requires_pipeline_acknowledgment(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ""},
        ):
            with patch.object(pipeline, "run_stage") as runner:
                with self.assertRaisesRegex(
                    RuntimeError, "authorization"
                ):
                    pipeline.create_and_open(
                        PROJECT_NAME, authorized=True
                    )

                runner.assert_not_called()

    def test_passes_created_uuid_to_opening_stage(self):
        creation = (
            f"CREATED PROJECT ID: {PROJECT_ID}\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )
        opening = "RESULT: NEW CI PROJECT OPENED\n"

        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=[creation, opening],
            ) as runner:
                result = pipeline.create_and_open(
                    PROJECT_NAME, authorized=True
                )

        self.assertEqual(result, PROJECT_ID)
        self.assertEqual(runner.call_count, 2)

        self.assertEqual(
            runner.call_args_list[0].args[0],
            "ci_fresh_create_dynamic.py",
        )

        self.assertEqual(
            runner.call_args_list[1].args[0],
            "ci_fresh_open_dynamic.py",
        )

        self.assertEqual(
            runner.call_args_list[1].args[1],
            [
                "--project-id", PROJECT_ID,
                "--project-name", PROJECT_NAME,
                "--open",
            ],
        )

    def test_invalid_creation_stops_before_opening(self):
        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                return_value="RESULT: EMPTY CI PROJECT CREATED\n",
            ) as runner:
                with self.assertRaises(RuntimeError):
                    pipeline.create_and_open(
                        PROJECT_NAME, authorized=True
                    )

                self.assertEqual(runner.call_count, 1)

    def test_opening_failure_is_reported(self):
        creation = (
            f"CREATED PROJECT ID: {PROJECT_ID}\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )

        with patch.dict(
            "os.environ",
            {"GNS3_CI_PIPELINE_ACK": ACK},
        ):
            with patch.object(
                pipeline,
                "run_stage",
                side_effect=[
                    creation,
                    RuntimeError("Simulated opening failure"),
                ],
            ) as runner:
                with self.assertRaisesRegex(
                    RuntimeError, "Simulated opening failure"
                ):
                    pipeline.create_and_open(
                        PROJECT_NAME, authorized=True
                    )

                self.assertEqual(runner.call_count, 2)


if __name__ == "__main__":
    unittest.main()
