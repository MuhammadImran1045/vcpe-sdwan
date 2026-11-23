#!/usr/bin/env python3
"""Entry point for a fresh, isolated SD-WAN CI pipeline."""

import argparse
import os
import re
import sys

ACK = "YES_RUN_NEW_ISOLATED_CI_PIPELINE"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name,
    ):
        raise RuntimeError("Invalid dedicated CI project name")

    print("=== FRESH SD-WAN CI PIPELINE ===")
    print("Project:", args.project_name)
    print("Mode:", "EXECUTE" if args.execute else "PREVIEW")

    if not args.execute:
        for stage in (
            "Create new isolated project",
            "Open project",
            "Deploy topology",
            "Start CPEs",
            "Provision Alpine CPEs",
            "Verify bidirectional connectivity",
            "Generate JSON/JUnit reports",
        ):
            print("PLAN:", stage)

        print("RESULT: PREVIEW ONLY")
        print("NO GNS3 REQUESTS MADE")
        return 0

    if os.environ.get("GNS3_CI_PIPELINE_ACK") != ACK:
        raise RuntimeError(
            "Explicit live pipeline authorization missing"
        )

    if not os.environ.get("GNS3_URL"):
        raise RuntimeError("GNS3_URL is not configured")

    from ci_fresh_pipeline_core import execute_pipeline

    report = execute_pipeline(
        args.project_name,
        authorized=True,
    )

    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("CI PIPELINE ERROR:", exc, file=sys.stderr)
        sys.exit(1)
