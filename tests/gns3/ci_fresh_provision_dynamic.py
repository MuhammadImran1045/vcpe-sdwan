#!/usr/bin/env python3
"""Safe preflight for automatic provisioning of newly created CI CPEs."""

import argparse
import json
import os
import re
import sys
import uuid
from urllib.parse import urlsplit

import requests
import gns3_safe_builder as topology

PROTECTED_IDS = {
    "59ddf821-311d-412e-8081-f41c5658afd1",
    "4ea2b705-8c46-4baf-a39c-414446e8af1e",
    "deaf3bcb-d5c5-438c-ad8c-0be98307dc86",
    "1254ec15-32b9-4ad1-bb6d-bb748f3c3164",
    "adc42d95-32bb-4b9f-857b-f9381205251a",
    "ca98b51a-b784-4af8-aaac-2f056ed44f6e",
    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
}

CPE_CONFIG = {
    "CPE-1": {
        "lan": "10.0.1.1/24",
        "underlay": "10.200.0.1/30",
        "remote": "10.0.2.0/24",
        "peer": "10.200.0.2",
        "namespace": "ci-ns1",
    },
    "CPE-2": {
        "lan": "10.0.2.1/24",
        "underlay": "10.200.0.2/30",
        "remote": "10.0.1.0/24",
        "peer": "10.200.0.1",
        "namespace": "ci-ns2",
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-name", required=True)
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name,
    ):
        raise RuntimeError("Invalid dedicated CI project name")

    try:
        if str(uuid.UUID(args.project_id)) != args.project_id:
            raise RuntimeError("Non-canonical project UUID")
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if args.project_id in PROTECTED_IDS:
        raise RuntimeError("Protected project ID")

    server = os.environ.get("GNS3_URL", "").rstrip("/")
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

    print("=== DYNAMIC CPE PROVISIONING PREFLIGHT ===")
    print("Project:", args.project_name)
    print("Mode: READ ONLY")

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

    names = [node.get("name") for node in nodes]

    if len(set(names)) != 8 or set(names) != set(topology.NODE_TYPES):
        raise RuntimeError("Unexpected topology nodes")

    for node in nodes:
        name = node["name"]
        if node.get("node_type") != topology.NODE_TYPES[name]:
            raise RuntimeError(f"Unexpected node type: {name}")

    if (
        topology.signatures(links, nodes, "provisioning")
        != topology.EXPECTED_ENDPOINTS
    ):
        raise RuntimeError("Topology links mismatch")

    for name, cfg in CPE_CONFIG.items():
        node = next(node for node in nodes if node["name"] == name)
        props = node.get("properties") or {}

        for key, expected in topology.EXPECTED_QEMU.items():
            if props.get(key) != expected:
                raise RuntimeError(f"{name}: hardware mismatch: {key}")

        for key in ("hda_disk_interface", "hdb_disk_interface"):
            if props.get(key) != "virtio":
                raise RuntimeError(f"{name}: {key} must be virtio")

        if node.get("console_type") != "telnet":
            raise RuntimeError(f"{name}: Telnet console required")

        port = node.get("console")
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise RuntimeError(f"{name}: invalid console port")

        runtime_url = (
            f"{server}/v2/compute/projects/"
            f"{args.project_id}/qemu/nodes/{node['node_id']}"
        )

        runtime = get(runtime_url)

        if runtime.get("status") not in ("started", "running"):
            raise RuntimeError(f"{name}: VM is not started")

        print(f"PASS: {name}, console {port}")
        print(f"  LAN: {cfg['lan']}")
        print(f"  Underlay: {cfg['underlay']}")
        print(f"  Remote LAN: {cfg['remote']} via {cfg['peer']}")

    print("PASS: Project, topology, hardware and runtime checks")

    verified_consoles = {
        "project_id": args.project_id,
        "project_name": args.project_name,
        "nodes": [
            {
                "name": node["name"],
                "node_type": node["node_type"],
                "console_type": node["console_type"],
                "console": node["console"],
            }
            for node in nodes
            if node["name"] in CPE_CONFIG
        ],
    }

    print(
        "CI_VERIFIED_CONSOLES_JSON:",
        json.dumps(verified_consoles, sort_keys=True),
    )
    print("RESULT: PROVISIONING PREFLIGHT PASS")
    print("NO GUEST COMMANDS OR CONFIGURATION CHANGES")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, requests.RequestException) as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
