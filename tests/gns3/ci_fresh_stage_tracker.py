#!/usr/bin/env python3
"""Track individual SD-WAN CI pipeline stage outcomes."""

STAGES = (
    "create",
    "open",
    "topology",
    "startup",
    "provision",
    "connectivity",
)


class StageTracker:
    def __init__(self):
        self.completed = {
            stage: False for stage in STAGES
        }

    def mark_completed(self, stage):
        if stage not in self.completed:
            raise RuntimeError(
                f"Unknown CI stage: {stage}"
            )

        index = STAGES.index(stage)

        for previous in STAGES[:index]:
            if not self.completed[previous]:
                raise RuntimeError(
                    f"Cannot complete {stage} before {previous}"
                )

        if self.completed[stage]:
            raise RuntimeError(
                f"Stage already completed: {stage}"
            )

        self.completed[stage] = True

    def results(self):
        return dict(self.completed)


if __name__ == "__main__":
    tracker = StageTracker()

    print("=== SD-WAN CI STAGE TRACKER ===")
    print("Stages:", ", ".join(STAGES))
    print("PASS: Stage tracker ready")
    print("NO GNS3 REQUESTS MADE")
