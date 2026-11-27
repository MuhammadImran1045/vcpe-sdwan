"""Alpine CI extension of the approved SD-WAN reference topology.

The original 13 nodes and eight links remain intact.
PC2 and two client links are CI-only additions.
"""

import json
from pathlib import Path

PLAN = Path(__file__).with_name("alpine-ci-topology-plan.json")

def build_reference_ci(runner, project_id):
    data = json.loads(PLAN.read_text(encoding="utf-8"))
    definitions = data["nodes"]
    links = data["links"]

    names = [item["name"] for item in definitions]

    if len(definitions) != 13 or len(set(names)) != 13:
        raise RuntimeError("Invalid reference node count")

    if len(links) != 8:
        raise RuntimeError("Invalid reference link count")

    required = {
        "CPE-1", "CPE-2", "PC1", "PC-1",
        "AlpineLinuxVirt-1", "Controller",
        "Switch1", "Switch2",
        "NAT1", "NAT2", "NAT3", "NAT5", "NAT6",
    }

    if set(names) != required:
        raise RuntimeError("Reference node names differ")

    if any(
        {e["name"] for e in link} == {"CPE-1", "CPE-2"}
        for link in links
    ):
        raise RuntimeError("Direct CPE connection forbidden")

    by_name = {n["name"]: n for n in definitions}

    for cpe in ("CPE-1", "CPE-2"):
        props = by_name[cpe]["properties"]
        if (
            props["adapters"] != 4
            or props["hda_disk_image"] != "alpine-virt-3.18.4.qcow2"
            or props["hdb_disk_image"] != "empty8G.qcow2"
        ):
            raise RuntimeError("Unexpected Alpine CPE configuration")

    expected_wan = {
        ("CPE-1", 0, "NAT2"),
        ("CPE-1", 1, "NAT3"),
        ("CPE-2", 0, "NAT1"),
        ("CPE-2", 1, "NAT5"),
    }

    observed_wan = set()
    used_ports = set()

    for link in links:
        if len(link) != 2:
            raise RuntimeError("Invalid reference link")

        a, b = link

        for endpoint in link:
            if endpoint["name"] not in by_name:
                raise RuntimeError("Unknown link endpoint")
            key = (
                endpoint["name"],
                endpoint["adapter"],
                endpoint["port"],
            )
            if key in used_ports:
                raise RuntimeError("Duplicate reference port")
            used_ports.add(key)

        for cpe, peer in ((a, b), (b, a)):
            if cpe["name"] in ("CPE-1", "CPE-2"):
                if cpe["adapter"] in (0, 1):
                    observed_wan.add((
                        cpe["name"],
                        cpe["adapter"],
                        peer["name"],
                    ))

    if observed_wan != expected_wan:
        raise RuntimeError("WAN interface mapping mismatch")

    # Validate CI-only switch ports before creating any nodes.
    for switch in ("Switch1", "Switch2"):
        ports = by_name[switch]["properties"]["ports_mapping"]
        available = {p["port_number"] for p in ports}
        if 2 not in available or (switch, 0, 2) in used_ports:
            raise RuntimeError("CI client switch port 2 unavailable")

    created = {}

    # Create each reference node using new GNS3-generated IDs.
    for index, item in enumerate(definitions):
        name = item["name"]
        kind = item["node_type"]
        props = dict(item.get("properties", {}))

        extra = (
            {"console_type": "telnet"}
            if kind == "qemu"
            else {}
        )

        created[name] = runner.gns3.create_node(
            project_id,
            name,
            kind,
            (index % 5) * 200,
            (index // 5) * 180,
            properties=props or None,
            **extra,
        )

    # Recreate exactly the eight approved links.
    for link in links:
        a, b = link
        runner.gns3.link(
            project_id,
            created[a["name"]],
            a["adapter"],
            a["port"],
            created[b["name"]],
            b["adapter"],
            b["port"],
        )

    # PC1 exists in the reference but is disconnected.
    # Connect it only for automated CI testing.
    runner.gns3.link(
        project_id, created["PC1"], 0, 0,
        created["Switch1"], 0, 2,
    )

    # The existing runner expects a VPCS client named PC2.
    created["PC2"] = runner.gns3.create_node(
        project_id, "PC2", "vpcs", 1050, 300
    )

    runner.gns3.link(
        project_id, created["PC2"], 0, 0,
        created["Switch2"], 0, 2,
    )

    for site in runner.sites:
        site.nodes = {
            "cpe": created[site.name],
            "pc": created[f"PC{site.index}"],
        }

    print(
        "REFERENCE CI TOPOLOGY CREATED: "
        "13 reference nodes + 1 test node; "
        "8 reference links + 2 test links",
        flush=True,
    )
