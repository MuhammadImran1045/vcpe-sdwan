#!/usr/bin/env python3
"""Conservative GNS3 CI topology builder: read-only by default.

Uses the current-topology.json snapshot taken from the dedicated sdwan-ci project.
Does NOT create projects, delete nodes, overwrite disks, start/stop VMs, or change
any existing node or link. An optional guarded mode can create missing *simple*
nodes and links only when both existing CPE QEMU VMs remain intact.

Dependencies: pip install requests
Environment: GNS3_URL, GNS3_PROJECT_ID
Optional create-only mode: --apply-missing and GNS3_CI_WRITE_ACK=YES_CREATE_ONLY
"""

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

import requests

PROJECT_NAME = "sdwan-ci"
NODE_TYPES = {
    "CPE-1": "qemu", "CPE-2": "qemu",
    "NAT1": "nat", "NAT2": "nat",
    "Switch1": "ethernet_switch", "Switch2": "ethernet_switch",
    "PC1": "vpcs", "PC2": "vpcs",
}
# Known circuit from the successfully verified 8-node / 7-link lab.
EXPECTED_ENDPOINTS = {
    frozenset({("CPE-1", 0, 0), ("NAT1", 0, 0)}),
    frozenset({("CPE-2", 0, 0), ("NAT2", 0, 0)}),
    frozenset({("CPE-1", 1, 0), ("CPE-2", 1, 0)}),
    frozenset({("CPE-1", 2, 0), ("Switch1", 0, 0)}),
    frozenset({("CPE-2", 2, 0), ("Switch2", 0, 0)}),
    frozenset({("PC1", 0, 0), ("Switch1", 0, 1)}),
    frozenset({("PC2", 0, 0), ("Switch2", 0, 1)}),
}
EXPECTED_QEMU = {
    "hda_disk_image": "alpine-virt-3.18.4.qcow2",
    "hdb_disk_image": "empty20G.qcow2",
    "hda_disk_interface": "virtio",
    "hdb_disk_interface": "virtio",
    "linked_clone": True,
    "ram": 2048,
    "cpus": 2,
    "adapters": 3,
}


def fail(message):
    raise RuntimeError(message)


def require_dict(data, description):
    if not isinstance(data, dict):
        fail(f"{description} must be an object")
    return data


def names_index(nodes, description):
    if not isinstance(nodes, list):
        fail(f"{description} must be a list")
    names = [n.get("name") for n in nodes]
    if len(names) != len(set(names)):
        fail(f"Duplicate node names in {description}")
    if None in names:
        fail(f"Unnamed node in {description}")
    return {n["name"]: n for n in nodes}


def signature(link, by_id):
    endpoints = link.get("nodes", [])
    if len(endpoints) != 2:
        fail("Every link must have exactly two endpoints")
    result = []
    for endpoint in endpoints:
        node_id = endpoint.get("node_id")
        if node_id not in by_id:
            fail(f"Link references unknown node ID: {node_id}")
        result.append((by_id[node_id]["name"], endpoint["adapter_number"], endpoint["port_number"]))
    key = frozenset(result)
    if len(key) != 2:
        fail(f"Self-connected or repeated port in link: {result}")
    return key


def signatures(links, nodes, description):
    ids = {n["node_id"]: n for n in nodes}
    if len(ids) != len(nodes):
        fail(f"Duplicate node IDs in {description}")
    keys = [signature(link, ids) for link in links]
    if len(keys) != len(set(keys)):
        fail(f"Duplicate links in {description}")
    return set(keys)


def format_link(link):
    return " <--> ".join(f"{name}[{a}/{p}]" for name, a, p in sorted(link))


def validate_snapshot(data, project_id):
    project = require_dict(data.get("project"), "Snapshot project")
    if project.get("name") != PROJECT_NAME or project.get("project_id") != project_id:
        fail("Snapshot project name or ID does not match required sdwan-ci project")
    nodes = data.get("nodes")
    links = data.get("links")
    index = names_index(nodes, "snapshot")
    if set(index) != set(NODE_TYPES):
        fail(f"Snapshot node names differ: {set(index) ^ set(NODE_TYPES)}")
    for name, node in index.items():
        if node.get("node_type") != NODE_TYPES[name]:
            fail(f"Snapshot node type mismatch: {name}")
        if NODE_TYPES[name] == "qemu":
            for key, val in EXPECTED_QEMU.items():
                if node.get("properties", {}).get(key) != val:
                    fail(f"Unexpected snapshot QEMU {name} property {key}")
    if not isinstance(links, list) or len(links) != 7:
        fail("Snapshot must contain exactly seven links")
    if signatures(links, nodes, "snapshot") != EXPECTED_ENDPOINTS:
        fail("Snapshot links do not match approved CI topology")
    return index


def compare_live(saved_index, saved_links, live_nodes, live_links):
    live_index = names_index(live_nodes, "live GNS3")
    extras = set(live_index) - set(NODE_TYPES)
    if extras:
        fail(f"Extra nodes in dedicated project (no changes permitted): {sorted(extras)}")
    for name, node in live_index.items():
        if node.get("node_type") != NODE_TYPES[name]:
            fail(f"Node type drift: {name}")
        if NODE_TYPES[name] == "qemu":
            for key, val in EXPECTED_QEMU.items():
                if node.get("properties", {}).get(key) != val:
                    fail(f"CPE hardware differs: {name} property {key}")
    # Fail before writes if a CPE is missing. The base qcow2 is not a
    # proven substitute for the configured CPE linked-clone disks.
    missing_cpes = {"CPE-1", "CPE-2"} - set(live_index)
    if missing_cpes:
        fail(f"CPE QEMU VM missing: {sorted(missing_cpes)}; REFUSING to create it")
    current_links = signatures(live_links, live_nodes, "live GNS3")
    extra_links = current_links - saved_links
    if extra_links:
        fail("Unexpected links in live project: " + ", ".join(map(format_link, extra_links)))
    all_ports = Counter(endpoint for link in current_links for endpoint in link)
    if any(n > 1 for n in all_ports.values()):
        fail("Some existing GNS3 adapter/port endpoints are used more than once")
    missing_nodes = sorted(set(NODE_TYPES) - set(live_index))
    missing_links = sorted(saved_links - current_links, key=format_link)
    return live_index, missing_nodes, missing_links, all_ports


def create_simple_node(session, base, node):
    kind = node["node_type"]
    if kind not in {"nat", "vpcs", "ethernet_switch"}:
        fail(f"Refusing to create unsupported or QEMU node: {kind}")
    # Avoid copying opaque paths, identifiers, console allocations and VM data.
    body = {
        "name": node["name"],
        "node_type": kind,
        "compute_id": node.get("compute_id", "local"),
        "x": node.get("x", 0), "y": node.get("y", 0),
    }
    props = node.get("properties", {})
    if kind == "vpcs":
        body["properties"] = {"startup_script": props.get("startup_script")}
    elif kind == "ethernet_switch" and "ports_mapping" in props:
        body["properties"] = {"ports_mapping": props["ports_mapping"]}
    response = session.post(f"{base}/nodes", json=body, timeout=20)
    response.raise_for_status()
    return response.json()


def main():
    parser = argparse.ArgumentParser(description="Conservative GNS3 topology builder (read-only by default)")
    parser.add_argument("--snapshot", type=Path,
                        default=Path.home() / "sdwan-ci" / "current-topology.json")
    parser.add_argument("--apply-missing", action="store_true",
                        help="EXPERIMENTAL: create missing simple nodes/links; never CPEs or deletes")
    args = parser.parse_args()

    project_id = os.environ.get("GNS3_PROJECT_ID")
    url = os.environ.get("GNS3_URL")
    if not project_id or not url:
        fail("Both GNS3_PROJECT_ID and GNS3_URL environment variables are required")
    if not url.startswith("http://") and not url.startswith("https://"):
        fail("GNS3_URL must start with http:// or https://")
    url = url.rstrip("/")
    if any(c in project_id for c in "/? #"):
        fail("Invalid project ID format")
    if args.apply_missing and os.environ.get("GNS3_CI_WRITE_ACK") != "YES_CREATE_ONLY":
        fail("Apply blocked; requires GNS3_CI_WRITE_ACK=YES_CREATE_ONLY")

    import json
    saved = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
    saved_index = validate_snapshot(saved, project_id)
    saved_links = signatures(saved["links"], saved["nodes"], "snapshot")
    base = f"{url}/v2/projects/{project_id}"
    session = requests.Session()

    def get(path):
        response = session.get(base + path, timeout=12)
        response.raise_for_status()
        return response.json()

    project = get("")
    if project.get("project_id") != project_id or project.get("name") != PROJECT_NAME:
        fail("Wrong live GNS3 project; refusing to proceed")
    live_nodes, live_links = get("/nodes"), get("/links")
    index, missing_nodes, missing_links, occupied_ports = compare_live(
        saved_index, saved_links, live_nodes, live_links)
    print("=== GNS3 SAFE TOPOLOGY BUILDER ===")
    print(f"Project: {PROJECT_NAME} (ID verified)")
    print(f"Saved: {len(saved['nodes'])} nodes / {len(saved['links'])} links")
    print(f"Live : {len(live_nodes)} nodes / {len(live_links)} links")
    print(f"Missing simple nodes: {len(missing_nodes)}")
    for name in missing_nodes:
        print(f"  PLAN: Create {name} ({NODE_TYPES[name]})")
    print(f"Missing links: {len(missing_links)}")
    for link in missing_links:
        print(f"  PLAN: Connect {format_link(link)}")

    # An existing port can never be repurposed for a different link.
    for key in missing_links:
        if any(endpoint in occupied_ports for endpoint in key):
            fail(f"Port conflict: {format_link(key)}")

    if not args.apply_missing:
        print("RESULT: DRY-RUN PASS — NO NODES OR LINKS CHANGED")
        if not missing_nodes and not missing_links:
            print("Topology already complete. No creation operations needed.")
        print("NOTE: CPE disk and guest provisioning remain outside this builder.")
        return 0

    # Recheck state immediately before any write. Shared CI projects may change.
    latest_nodes, latest_links = get("/nodes"), get("/links")
    if latest_nodes != live_nodes or latest_links != live_links:
        fail("Live project changed during preflight; no writes performed")
    if project.get("status") not in {"opened", "closed"}:
        fail("Unexpected GNS3 project status")
    if not missing_nodes and not missing_links:
        print("RESULT: APPLY MODE — NOTHING TO CREATE; NO CHANGES")
        return 0
    print("APPLY MODE: create-only operations; never deletes/resets/reboots")
    for name in missing_nodes:
        print(f"CREATING: {name}")
        created = create_simple_node(session, base, saved_index[name])
        if created.get("name") != name or created.get("node_type") != NODE_TYPES[name]:
            fail(f"New node result unexpected for {name}; stop and inspect")
    # Re-read assigned IDs after the simple node creations.
    current_nodes, current_links = get("/nodes"), get("/links")
    current_index, _, _, current_ports = compare_live(
        saved_index, saved_links, current_nodes, current_links)
    id_by_name = {name: n["node_id"] for name, n in current_index.items()}
    current_keys = signatures(current_links, current_nodes, "current GNS3")
    for key in missing_links:
        if key in current_keys:
            continue
        if any(endpoint in current_ports for endpoint in key):
            fail(f"Port occupied; refusing link: {format_link(key)}")
        body = {"nodes": [
            {"node_id": id_by_name[name], "adapter_number": adapter, "port_number": port}
            for name, adapter, port in sorted(key)
        ]}
        print(f"CREATING LINK: {format_link(key)}")
        response = session.post(f"{base}/links", json=body, timeout=20)
        response.raise_for_status()
        current_ports.update(key)
    final_nodes, final_links = get("/nodes"), get("/links")
    _, still_missing_nodes, still_missing_links, _ = compare_live(
        saved_index, saved_links, final_nodes, final_links)
    if still_missing_nodes or still_missing_links:
        fail("Creation partially completed; do NOT reset — inspect current project")
    print("RESULT: CREATE-ONLY COMPLETE — CPEs, disks and runtime not changed")
    print("NOTE: Does NOT start VMs or provision Docker/Forwarder/guest networking.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError, KeyError, requests.RequestException) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
