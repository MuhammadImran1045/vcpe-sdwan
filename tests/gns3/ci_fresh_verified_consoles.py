#!/usr/bin/env python3
"""Parse and verify console details returned by the CI preflight."""

import json
import re
import uuid

from ci_fresh_create_dynamic import PROTECTED_IDS


PREFIX = "CI_VERIFIED_CONSOLES_JSON:"


def parse_verified_consoles(output, project_id, project_name):
    if project_id in PROTECTED_IDS:
        raise RuntimeError("Protected project ID")

    try:
        if str(uuid.UUID(project_id)) != project_id:
            raise RuntimeError("Invalid project UUID")
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        project_name,
    ):
        raise RuntimeError("Invalid CI project name")

    if "RESULT: PROVISIONING PREFLIGHT PASS" not in output:
        raise RuntimeError("Provisioning preflight did not pass")

    lines = [
        line.partition(PREFIX)[2].strip()
        for line in output.splitlines()
        if line.startswith(PREFIX)
    ]

    if len(lines) != 1:
        raise RuntimeError(
            "Expected exactly one verified console JSON record"
        )

    try:
        data = json.loads(lines[0])
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid preflight JSON") from exc

    if (
        not isinstance(data, dict)
        or data.get("project_id") != project_id
        or data.get("project_name") != project_name
    ):
        raise RuntimeError("Preflight project identity mismatch")

    nodes = data.get("nodes")

    if not isinstance(nodes, list) or len(nodes) != 2:
        raise RuntimeError("Expected exactly two verified CPEs")

    expected = {"CPE-1", "CPE-2"}
    names = [node.get("name") for node in nodes if isinstance(node, dict)]

    if len(names) != 2 or set(names) != expected:
        raise RuntimeError("Unexpected or duplicate CPE identities")

    ports = []

    for node in nodes:
        if (
            node.get("node_type") != "qemu"
            or node.get("console_type") != "telnet"
        ):
            raise RuntimeError("Invalid CPE console type")

        port = node.get("console")

        if type(port) is not int or not 1 <= port <= 65535:
            raise RuntimeError("Invalid CPE console port")

        ports.append(port)

    if len(set(ports)) != 2:
        raise RuntimeError("Duplicate CPE console ports")

    return nodes


if __name__ == "__main__":
    print("PASS: Verified-console parser ready")
    print("NO GNS3 REQUESTS MADE")
