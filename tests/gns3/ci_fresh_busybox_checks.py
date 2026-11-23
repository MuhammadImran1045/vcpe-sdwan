#!/usr/bin/env python3
"""Read-only BusyBox-compatible network safety preflight."""

import re
from ci_fresh_guest_plan import CONFIG


def validate_busybox_network(name, run):
    if name not in CONFIG:
        raise ValueError("Unknown CPE")

    cfg = CONFIG[name]

    if run("uname -s").strip() != "Linux":
        raise RuntimeError("Unexpected operating system")

    if run("id -u").strip() != "0":
        raise RuntimeError("Root privileges required")

    addresses = run("ip addr show")
    routes = run("ip route show")

    # Extract interfaces and IPv4 addresses from BusyBox output.
    interface_addresses = {}
    current = None

    for line in addresses.splitlines():
        header = re.match(
            r"^\d+:\s+([^:@\s]+)(?:@[^:]+)?:",
            line,
        )

        if header:
            current = header.group(1)
            interface_addresses.setdefault(current, [])
            continue

        ipv4 = re.search(
            r"\binet\s+(\d+\.\d+\.\d+\.\d+/\d+)",
            line,
        )

        if ipv4 and current:
            interface_addresses[current].append(ipv4.group(1))

    for required in ("eth0", "eth1", "eth2"):
        if required not in interface_addresses:
            raise RuntimeError(
                f"Required interface missing: {required}"
            )

    expected_addresses = {
        "eth1": cfg["underlay"],
        "br-lan": cfg["lan"],
    }

    for iface, expected in expected_addresses.items():
        existing = interface_addresses.get(iface, [])

        if existing and existing != [expected]:
            raise RuntimeError(
                f"Conflicting {iface} addresses: {existing}"
            )

    if interface_addresses["eth2"]:
        raise RuntimeError(
            "eth2 has an unexpected IPv4 address"
        )

    remote = cfg["remote"]
    peer = cfg["peer"]

    for route in routes.splitlines():
        if route.startswith(remote + " "):
            expected = (
                f"{remote} via {peer} dev eth1"
            )

            if not (
                route == expected
                or route.startswith(expected + " ")
            ):
                raise RuntimeError(
                    f"Conflicting remote LAN route: {route}"
                )

    master = run(
        "readlink /sys/class/net/eth2/master || true"
    ).strip()

    if master and master.rsplit("/", 1)[-1] != "br-lan":
        raise RuntimeError(
            f"eth2 belongs to unexpected bridge: {master}"
        )

    print(f"PASS: {name} BusyBox network safety preflight")
    return True
