import unittest

from ci_fresh_stage_tracker import StageTracker, STAGES


class StageTrackerTests(unittest.TestCase):

    def test_initial_state(self):
        tracker = StageTracker()

        self.assertEqual(
            tracker.results(),
            {stage: False for stage in STAGES},
        )

    def test_all_stages_complete_in_order(self):
        tracker = StageTracker()

        for stage in STAGES:
            tracker.mark_completed(stage)

        self.assertTrue(all(tracker.results().values()))

    def test_cannot_skip_stage(self):
        tracker = StageTracker()

        with self.assertRaisesRegex(
            RuntimeError, "before create"
        ):
            tracker.mark_completed("topology")

    def test_duplicate_completion_rejected(self):
        tracker = StageTracker()
        tracker.mark_completed("create")

        with self.assertRaisesRegex(
            RuntimeError, "already completed"
        ):
            tracker.mark_completed("create")

    def test_unknown_stage_rejected(self):
        tracker = StageTracker()

        with self.assertRaisesRegex(
            RuntimeError, "Unknown CI stage"
        ):
            tracker.mark_completed("unknown")

    def test_partial_failure_preserves_progress(self):
        tracker = StageTracker()

        tracker.mark_completed("create")
        tracker.mark_completed("open")
        tracker.mark_completed("topology")

        results = tracker.results()

        self.assertTrue(results["create"])
        self.assertTrue(results["open"])
        self.assertTrue(results["topology"])
        self.assertFalse(results["startup"])
        self.assertFalse(results["provision"])
        self.assertFalse(results["connectivity"])


if __name__ == "__main__":
    unittest.main()
