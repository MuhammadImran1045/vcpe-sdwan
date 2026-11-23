#!/usr/bin/env python3
"""JSON, JUnit and text reporting for fresh SD-WAN CI runs."""

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "test-results"

STAGES = (
    "create",
    "open",
    "topology",
    "startup",
    "provision",
    "connectivity",
)


def write_ci_report(
    project_id=None,
    project_name=None,
    stages=None,
    connectivity=None,
    error=None,
    log="",
):
    """Always record the actual pipeline state, including failures."""

    stages = dict(stages or {})
    connectivity = connectivity or {}

    if set(stages) - set(STAGES):
        raise RuntimeError("Unexpected CI stage names")

    for value in stages.values():
        if type(value) is not bool:
            raise RuntimeError("CI stage outcomes must be booleans")

    if project_id is not None:
        try:
            if str(uuid.UUID(project_id)) != project_id:
                raise ValueError("Non-canonical UUID")
        except (ValueError, TypeError) as exc:
            raise RuntimeError("Invalid report project UUID") from exc

    success = (
        error is None
        and all(stages.get(stage) is True for stage in STAGES)
        and connectivity.get("result") == "PASS"
        and connectivity.get("directions_passed") == 2
    )

    timestamp = datetime.now(timezone.utc)
    run_id = uuid.uuid4().hex[:12]

    RESULTS.mkdir(parents=True, exist_ok=True)
    prefix = RESULTS / (
        f"fresh_pipeline_{timestamp:%Y%m%d_%H%M%S}_{run_id}"
    )

    report = {
        "timestamp_utc": timestamp.isoformat(),
        "project_id": project_id,
        "project_name": project_name,
        "mode": "fresh-project-pipeline",
        "stages": {
            stage: stages.get(stage, False)
            for stage in STAGES
        },
        "connectivity": connectivity,
        "error": str(error) if error is not None else None,
        "result": "PASS" if success else "FAIL",
    }

    json_path = prefix.with_suffix(".json")
    xml_path = prefix.with_suffix(".xml")
    log_path = prefix.with_suffix(".txt")

    json_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    log_path.write_text(str(log), encoding="utf-8")

    suite = ET.Element(
        "testsuite",
        name="fresh-sdwan-pipeline",
        tests=str(len(STAGES)),
        failures=str(
            sum(
                stages.get(stage) is not True
                for stage in STAGES
            )
            + int(
                all(stages.get(stage) is True for stage in STAGES)
                and not success
            )
        ),
    )

    for stage in STAGES:
        passed = stages.get(stage) is True

        if stage == "connectivity":
            passed = passed and success

        case = ET.SubElement(
            suite,
            "testcase",
            name=stage,
        )

        if not passed:
            failure = ET.SubElement(
                case,
                "failure",
                message=str(error or f"{stage} incomplete or failed"),
            )
            failure.text = str(log)[-4000:]

    ET.SubElement(suite, "system-out").text = str(log)

    ET.ElementTree(suite).write(
        xml_path,
        encoding="utf-8",
        xml_declaration=True,
    )

    print("=== FRESH SD-WAN CI REPORT ===")
    print("Project:", project_name)
    print("Project ID:", project_id)
    print("JSON :", json_path)
    print("JUnit:", xml_path)
    print("Log  :", log_path)
    print("CI RESULT:", report["result"])

    return report


if __name__ == "__main__":
    print("Dynamic CI reporter ready")
    print("NO REPORTS CREATED OR GNS3 REQUESTS MADE")
