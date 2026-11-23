#!/usr/bin/env python3
"""Run CI stages with an exact newly created project identity."""

import os
import subprocess
import sys
from pathlib import Path

from ci_fresh_project_identity import parse_created_project_id


BASE = Path(__file__).resolve().parent


def run_stage(filename, arguments, extra_env=None):
    """Execute a CI stage, failing on any error."""
    script = BASE / filename

    if not script.is_file():
        raise RuntimeError(f"Missing CI stage: {filename}")

    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)

    result = subprocess.run(
        [sys.executable, str(script), *arguments],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env=env,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{filename} failed:\n"
            f"{result.stdout}\n{result.stderr}"
        )

    return result.stdout


def create_and_open(project_name, authorized=False, on_complete=None):
    """Create and open only a project created in this invocation."""
    if not authorized:
        raise RuntimeError(
            "Explicit fresh-project execution authorization required"
        )

    if os.environ.get("GNS3_CI_PIPELINE_ACK") != (
        "YES_RUN_NEW_ISOLATED_CI_PIPELINE"
    ):
        raise RuntimeError("Pipeline authorization missing")

    creation = run_stage(
        "ci_fresh_create_dynamic.py",
        ["--project-name", project_name, "--create"],
        {
            "GNS3_FRESH_CREATE_ACK":
                "YES_CREATE_EMPTY_PROJECT"
        },
    )

    project_id = parse_created_project_id(creation)

    if on_complete:
        on_complete("create")
    print("PASS: Fresh project created:", project_id)

    opening = run_stage(
        "ci_fresh_open_dynamic.py",
        [
            "--project-id", project_id,
            "--project-name", project_name,
            "--open",
        ],
        {
            "GNS3_PROJECT_OPEN_ACK":
                "YES_OPEN_NEW_CI_PROJECT"
        },
    )

    if "RESULT: NEW CI PROJECT OPENED" not in opening:
        raise RuntimeError(
            "Project-opening confirmation missing"
        )

    if on_complete:
        on_complete("open")
    print("PASS: Newly created project opened:", project_id)

    return project_id


def deploy_and_start(project_id, project_name, authorized=False, on_complete=None):
    """Deploy and start only a newly created, verified CI project."""
    import re
    import uuid

    from ci_fresh_create_dynamic import PROTECTED_IDS

    if not authorized:
        raise RuntimeError(
            "Explicit deployment authorization required"
        )

    if os.environ.get("GNS3_CI_PIPELINE_ACK") != (
        "YES_RUN_NEW_ISOLATED_CI_PIPELINE"
    ):
        raise RuntimeError("Pipeline authorization missing")

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        project_name,
    ):
        raise RuntimeError("Invalid dedicated CI project name")

    try:
        if str(uuid.UUID(project_id)) != project_id:
            raise RuntimeError("Invalid project UUID")
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if project_id in PROTECTED_IDS:
        raise RuntimeError("Protected project ID")

    identity = [
        "--project-id", project_id,
        "--project-name", project_name,
    ]

    deployment = run_stage(
        "ci_fresh_topology_dynamic.py",
        identity + ["--apply"],
        {
            "GNS3_TOPOLOGY_WRITE_ACK":
                "YES_DEPLOY_FRESH_TOPOLOGY"
        },
    )

    if "RESULT: TOPOLOGY DEPLOYMENT PASS" not in deployment:
        raise RuntimeError(
            "Topology deployment confirmation missing"
        )

    if on_complete:
        on_complete("topology")
    print("PASS: Fresh topology deployed")

    startup = run_stage(
        "ci_fresh_start_dynamic.py",
        identity + ["--start"],
        {
            "GNS3_CPE_START_ACK":
                "YES_START_NEW_CI_CPES"
        },
    )

    if "RESULT: CPE STARTUP PASS" not in startup:
        raise RuntimeError(
            "CPE startup confirmation missing"
        )

    if on_complete:
        on_complete("startup")
    print("PASS: Both CPE startup checks completed")
    return True


def preflight_and_provision(
    project_id, project_name, authorized=False
):
    """Run strict preflight before modifying either CI CPE."""
    from ci_fresh_verified_consoles import parse_verified_consoles
    from ci_fresh_provision_adapter import provision_validated_cpes
    from ci_fresh_boot_ready import wait_for_both_cpes

    if not authorized:
        raise RuntimeError(
            "Explicit provisioning authorization required"
        )

    if os.environ.get("GNS3_CI_PIPELINE_ACK") != (
        "YES_RUN_NEW_ISOLATED_CI_PIPELINE"
    ):
        raise RuntimeError("Pipeline authorization missing")

    identity = [
        "--project-id", project_id,
        "--project-name", project_name,
    ]

    preflight = run_stage(
        "ci_fresh_provision_dynamic.py",
        identity,
    )

    nodes = parse_verified_consoles(
        preflight, project_id, project_name
    )

    server = os.environ.get("GNS3_URL", "").rstrip("/")
    if not server:
        raise RuntimeError("GNS3_URL is missing")

    print("PASS: Provisioning preflight verified")

    print("Waiting for both Alpine CPE consoles")
    wait_for_both_cpes(server, nodes)

    print("Starting guest provisioning on both CPEs")
    results = provision_validated_cpes(server, nodes)

    if results != {"CPE-1": True, "CPE-2": True}:
        raise RuntimeError(
            "Both CPEs did not complete provisioning"
        )

    print("PASS: Both CPEs provisioned")
    return True
