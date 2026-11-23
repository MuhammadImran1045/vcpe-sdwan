#!/usr/bin/env python3
"""Guarded CPE startup for dynamically created GNS3 CI projects."""

import argparse
import os
import re
import sys
import uuid
from urllib.parse import urlsplit

import requests
import gns3_safe_builder as topo

PROTECTED_IDS = {
    "59ddf821-311d-412e-8081-f41c5658afd1",
    "4ea2b705-8c46-4baf-a39c-414446e8af1e",
    "deaf3bcb-d5c5-438c-ad8c-0be98307dc86",
    "1254ec15-32b9-4ad1-bb6d-bb748f3c3164",
    "adc42d95-32bb-4b9f-857b-f9381205251a",
    "ca98b51a-b784-4af8-aaac-2f056ed44f6e",
    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--start", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name
    ):
        raise RuntimeError("Invalid CI project name")

    try:
        if str(uuid.UUID(args.project_id)) != args.project_id:
            raise RuntimeError("Non-canonical project UUID")
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if args.project_id in PROTECTED_IDS:
        raise RuntimeError("Protected project ID")

    if args.start and os.getenv("GNS3_CPE_START_ACK") != "YES_START_NEW_CI_CPES":
        raise RuntimeError("Startup authorization missing")

    server = os.getenv("GNS3_URL", "").rstrip("/")
    parsed = urlsplit(server)

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query or parsed.fragment
    ):
        raise RuntimeError("Invalid GNS3_URL")

    session = requests.Session()
    base = f"{server}/v2/projects/{args.project_id}"

    def get(url):
        response = session.get(url, timeout=15)
        response.raise_for_status()
        return response.json()

    project = get(base)

    if (
        project.get("project_id") != args.project_id
        or project.get("name") != args.project_name
        or project.get("status") != "opened"
    ):
        raise RuntimeError("Project identity/status mismatch")

    nodes = get(base + "/nodes")
    links = get(base + "/links")

    if len(nodes) != 8 or len(links) != 7:
        raise RuntimeError("Unexpected topology dimensions")

    names = [n.get("name") for n in nodes]

    if len(set(names)) != 8 or set(names) != set(topo.NODE_TYPES):
        raise RuntimeError("Unexpected node names")

    for node in nodes:
        name = node["name"]

        if node.get("node_type") != topo.NODE_TYPES[name]:
            raise RuntimeError(
                f"Unexpected node type for {name}"
            )

    if (
        topo.signatures(links, nodes, "startup preflight")
        != topo.EXPECTED_ENDPOINTS
    ):
        raise RuntimeError("Topology link endpoints mismatch")

    for name in ("CPE-1", "CPE-2"):
        node = next(n for n in nodes if n["name"] == name)

        props = node.get("properties") or {}

        for key, expected in topo.EXPECTED_QEMU.items():
            if props.get(key) != expected:
                raise RuntimeError(
                    f"{name} hardware mismatch: {key}"
                )

        for key in ("hda_disk_interface", "hdb_disk_interface"):
            if props.get(key) != "virtio":
                raise RuntimeError(
                    f"{name} must use virtio for {key}"
                )

        if node.get("console_type") != "telnet":
            raise RuntimeError(
                f"{name} must use Telnet console"
            )

    print("PASS: Exact topology and QEMU hardware verified")

    targets = []

    for name in ("CPE-1", "CPE-2"):
        matches = [n for n in nodes if n.get("name") == name]

        if len(matches) != 1:
            raise RuntimeError(f"Missing or duplicate {name}")

        node = matches[0]

        if (
            node.get("node_type") != "qemu"
            or node.get("console_type") != "telnet"
            or not node.get("node_id")
        ):
            raise RuntimeError(f"Unexpected {name} configuration")

        runtime_url = (
            f"{server}/v2/compute/projects/"
            f"{args.project_id}/qemu/nodes/{node['node_id']}"
        )

        runtime = get(runtime_url)
        status = runtime.get("status")

        if status not in ("stopped", "started", "running"):
            raise RuntimeError(f"Unexpected {name} state: {status}")

        targets.append((name, node, status))

    print("=== DYNAMIC FRESH CPE STARTUP ===")
    print("Project:", args.project_name)
    print("Mode:", "START" if args.start else "PREVIEW")

    for name, node, status in targets:
        print(f"{name}: {status}, console {node.get('console')}")

    if not args.start:
        print("RESULT: STARTUP PREVIEW PASS — NO CHANGES")
        return 0

    # Start only the two verified target CPEs.
    for name, node, status in targets:
        if status in ("started", "running"):
            print(f"PASS: {name} already started")
            continue

        response = session.post(
            base + f"/nodes/{node['node_id']}/start",
            json={},
            timeout=45,
        )
        response.raise_for_status()
        print(f"START REQUEST SENT: {name}")

    for name, node, _ in targets:
        runtime = get(
            f"{server}/v2/compute/projects/"
            f"{args.project_id}/qemu/nodes/{node['node_id']}"
        )
        if runtime.get("status") not in ("started", "running"):
            raise RuntimeError(f"{name} did not start")

        print(f"PASS: {name} VM started")

    print("RESULT: CPE STARTUP PASS")
    print("NOTE: Linux shell readiness not yet verified")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, requests.RequestException) as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
