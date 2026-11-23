#!/usr/bin/env python3
"""Fresh SD-WAN CI execution engine.

Importable for offline testing.
Direct execution is disabled until the live-readiness checks pass.
"""

import os

from ci_fresh_pipeline_stages import (
    create_and_open,
    deploy_and_start,
    preflight_and_provision,
    run_stage,
)
from ci_fresh_verified_consoles import parse_verified_consoles
from ci_fresh_connectivity_dynamic import verify_dynamic_connectivity
from ci_fresh_report_dynamic import write_ci_report
from ci_fresh_stage_tracker import StageTracker


PIPELINE_ACK = "YES_RUN_NEW_ISOLATED_CI_PIPELINE"


def execute_pipeline(project_name, authorized=False):
    """Execute all stages using the UUID created in this invocation."""

    if not authorized:
        raise RuntimeError("Pipeline execution authorization required")

    if os.environ.get("GNS3_CI_PIPELINE_ACK") != PIPELINE_ACK:
        raise RuntimeError("Pipeline authorization missing")

    tracker = StageTracker()

    project_id = None
    connectivity = None
    failure = None
    log = []

    try:
        log.append("Creating and opening fresh CI project")

        project_id = create_and_open(
            project_name,
            authorized=True,
            on_complete=tracker.mark_completed,
        )

        log.append(f"Created project UUID: {project_id}")

        deploy_and_start(
            project_id,
            project_name,
            authorized=True,
            on_complete=tracker.mark_completed,
        )

        log.append("Topology deployed; CPE startup completed")

        preflight_and_provision(
            project_id,
            project_name,
            authorized=True,
        )

        tracker.mark_completed("provision")
        log.append("Both CPE provisioning operations completed")

        # Recheck the full GNS3 project identity and topology
        # before accessing its consoles for connectivity testing.
        preflight = run_stage(
            "ci_fresh_provision_dynamic.py",
            [
                "--project-id", project_id,
                "--project-name", project_name,
            ],
        )

        nodes = parse_verified_consoles(
            preflight,
            project_id,
            project_name,
        )

        server = os.environ.get("GNS3_URL", "").rstrip("/")

        connectivity = verify_dynamic_connectivity(
            server,
            nodes,
        )

        if (
            connectivity.get("result") != "PASS"
            or connectivity.get("directions_passed") != 2
        ):
            raise RuntimeError(
                "Bidirectional connectivity was not verified"
            )

        tracker.mark_completed("connectivity")
        log.append("Bidirectional connectivity verified")

    except Exception as exc:
        failure = str(exc)
        log.append("PIPELINE FAILED: " + failure)

    report = write_ci_report(
        project_id=project_id,
        project_name=project_name,
        stages=tracker.results(),
        connectivity=connectivity,
        error=failure,
        log="\n".join(log),
    )

    if report["result"] != "PASS":
        raise RuntimeError(
            "CI pipeline failed; inspect generated JSON/JUnit reports. "
            + str(failure or "")
        )

    return report


if __name__ == "__main__":
    print("=== FRESH SD-WAN CI EXECUTION ENGINE ===")
    print("PASS: Execution engine module available")
    print("LIVE EXECUTION DISABLED")
    print("NO GNS3 REQUESTS OR CONFIGURATION CHANGES")
