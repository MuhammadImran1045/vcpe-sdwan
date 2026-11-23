#!/usr/bin/env python3
"""Create-only GNS3 topology deployment for the dedicated fresh CI project."""

import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import requests
import gns3_safe_builder as topo

SOURCE_ID = "adc42d95-32bb-4b9f-857b-f9381205251a"
ACK = "YES_DEPLOY_FRESH_TOPOLOGY"

PROTECTED_IDS = {
    SOURCE_ID,
    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
    "59ddf821-311d-412e-8081-f41c5658afd1",
    "4ea2b705-8c46-4baf-a39c-414446e8af1e",
    "deaf3bcb-d5c5-438c-ad8c-0be98307dc86",
    "1254ec15-32b9-4ad1-bb6d-bb748f3c3164",
    "ca98b51a-b784-4af8-aaac-2f056ed44f6e",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name
    ):
        raise RuntimeError("Invalid dedicated CI project name")

    try:
        parsed_id = uuid.UUID(args.project_id)
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if str(parsed_id) != args.project_id:
        raise RuntimeError("Project UUID must be canonical")

    if args.apply and os.getenv("GNS3_TOPOLOGY_WRITE_ACK") != ACK:
        raise RuntimeError("Write authorization missing")

    if args.project_id in PROTECTED_IDS:
        raise RuntimeError("Target ID is protected")

    url = os.getenv("GNS3_URL", "").rstrip("/")
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https")
            or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment
            or parsed.path not in ("", "/")):
        raise RuntimeError("Invalid GNS3_URL")

    snapshot = json.loads(
        (Path.home() / "sdwan-ci" / "current-topology.json")
        .read_text(encoding="utf-8-sig")
    )
    topo.validate_snapshot(snapshot, SOURCE_ID)

    session = requests.Session()
    base = f"{url}/v2/projects/{args.project_id}"

    def get(path):
        response = session.get(base + path, timeout=15)
        response.raise_for_status()
        return response.json()

    project = get("")
    if (project.get("project_id") != args.project_id
            or project.get("name") != args.project_name
            or project.get("status") != "opened"):
        raise RuntimeError("Target identity or status mismatch")

    nodes = get("/nodes")
    links = get("/links")
    if not isinstance(nodes, list) or not isinstance(links, list):
        raise RuntimeError("Unexpected GNS3 API response")
    if nodes or links:
        raise RuntimeError(
            "Target is no longer empty. Stop and inspect manually."
        )

    plan = []
    for n in snapshot["nodes"]:
        name = n["name"]
        kind = n["node_type"]
        props = n.get("properties", {})
        body = {
            "name": name,
            "node_type": kind,
            "compute_id": n.get("compute_id", "local"),
            "x": n.get("x", 0),
            "y": n.get("y", 0),
        }
        if kind == "qemu":
            body["console_type"] = "telnet"
            keys = (
                "ram", "cpus", "adapters", "adapter_type",
                "hda_disk_image", "hdb_disk_image",
                "hda_disk_interface", "hdb_disk_interface",
                "linked_clone", "qemu_path", "platform"
            )
            body["properties"] = {k: props[k] for k in keys}
        elif kind == "ethernet_switch":
            body["properties"] = {
                "ports_mapping": props["ports_mapping"]
            }
        elif kind == "vpcs":
            if props.get("startup_script"):
                raise RuntimeError("Unexpected VPCS startup script")
        elif kind != "nat":
            raise RuntimeError("Unsupported node type: " + kind)
        plan.append(body)

    planned_links = sorted(
        topo.signatures(
            snapshot["links"], snapshot["nodes"], "snapshot"
        ),
        key=topo.format_link,
    )

    print("=== GUARDED FRESH TOPOLOGY DEPLOYMENT ===")
    print("Target:", args.project_name)
    print("Mode:", "APPLY" if args.apply else "DRY RUN")
    print("Nodes:", len(plan), "Links:", len(planned_links))

    if len(plan) != 8 or len(planned_links) != 7:
        raise RuntimeError("Unexpected topology dimensions")

    if not args.apply:
        print("RESULT: DRY-RUN PASS — NO CHANGES")
        return 0

    # Revalidate before the first write.
    if get("/nodes") or get("/links"):
        raise RuntimeError("Target changed during preflight")

    created = {}
    for body in plan:
        name = body["name"]
        print("CREATING:", name, flush=True)
        response = session.post(
            base + "/nodes", json=body, timeout=45
        )
        response.raise_for_status()
        node = response.json()
        if (node.get("name") != name
                or node.get("node_type") != body["node_type"]
                or not node.get("node_id")):
            raise RuntimeError(
                "Unexpected node response; inspect partial deployment"
            )
        created[name] = node["node_id"]

    for link in planned_links:
        endpoints = [
            {
                "node_id": created[name],
                "adapter_number": adapter,
                "port_number": port,
            }
            for name, adapter, port in sorted(link)
        ]
        print("CONNECTING:", topo.format_link(link), flush=True)
        response = session.post(
            base + "/links",
            json={"nodes": endpoints},
            timeout=30,
        )
        response.raise_for_status()

    actual_nodes = get("/nodes")
    actual_links = get("/links")
    if len(actual_nodes) != 8 or len(actual_links) != 7:
        raise RuntimeError(
            "Incomplete deployment; inspect manually, do not rerun"
        )

    if (set(n["name"] for n in actual_nodes)
            != set(topo.NODE_TYPES)):
        raise RuntimeError("Created node names differ from plan")

    if (topo.signatures(actual_links, actual_nodes, "created")
            != topo.EXPECTED_ENDPOINTS):
        raise RuntimeError("Created links differ from plan")

    actual_by_name = {n["name"]: n for n in actual_nodes}

    for name in ("CPE-1", "CPE-2"):
        cpe = actual_by_name[name]
        if cpe.get("node_type") != "qemu":
            raise RuntimeError(f"{name} is not a QEMU VM")

        properties = cpe.get("properties", {})
        expected_hardware = {
            **topo.EXPECTED_QEMU,
            "hda_disk_interface": "virtio",
            "hdb_disk_interface": "virtio",
        }
        for key, expected in expected_hardware.items():
            if properties.get(key) != expected:
                raise RuntimeError(
                    f"{name} hardware mismatch: {key}"
                )

    print("RESULT: TOPOLOGY DEPLOYMENT PASS")
    print("NOTE: Guest provisioning and VM startup not performed")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        RuntimeError, ValueError, KeyError, OSError,
        requests.RequestException
    ) as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
