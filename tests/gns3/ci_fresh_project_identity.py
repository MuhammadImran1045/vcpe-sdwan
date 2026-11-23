#!/usr/bin/env python3
"""Validate a newly created GNS3 CI project's UUID."""

import re
import uuid

from ci_fresh_create_dynamic import PROTECTED_IDS


def parse_created_project_id(output):
    matches = re.findall(
        r"^CREATED PROJECT ID:\s*([0-9a-fA-F-]{36})\s*$",
        output,
        re.MULTILINE,
    )

    if len(matches) != 1:
        raise RuntimeError(
            "Expected exactly one created project UUID"
        )

    project_id = matches[0]

    try:
        if str(uuid.UUID(project_id)) != project_id:
            raise RuntimeError("Non-canonical project UUID")
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if project_id in PROTECTED_IDS:
        raise RuntimeError(
            "Created project UUID is protected"
        )

    if "RESULT: EMPTY CI PROJECT CREATED" not in output:
        raise RuntimeError(
            "Project creation did not report success"
        )

    return project_id


if __name__ == "__main__":
    print("Dynamic project UUID helper ready")
    print("NO GNS3 REQUESTS MADE")
