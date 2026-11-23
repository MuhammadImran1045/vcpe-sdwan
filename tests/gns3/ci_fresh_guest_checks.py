#!/usr/bin/env python3
"""Read-only guest network conflict validation for fresh CI CPEs."""

import re
from ci_fresh_guest_plan import CONFIG


def validate_guest_network(name, run):
    """Validate guest state using an injected read-only command runner."""
    if name not in CONFIG:
        raise ValueError("Unknown CPE")

    cfg = CONFIG[name]

    if run("uname -s").strip() != "Linux":
        raise RuntimeError("Not a Linux guest")

    if run("id -u").strip() != "0":
        raise RuntimeError("Root shell required")

    interfaces = run("ip -o link show")

    for iface in ("eth0", "eth1", "eth2"):
        if not re.search(
            rf"^\d+:\s+{iface}(?:@[^:]+)?:",
            interfaces,
            re.MULTILINE,
        ):
            raise RuntimeError(f"Missing interface: {iface}")

    addresses = run("ip -4 -o addr show")

    for iface, expected in [
        ("br-lan", cfg["lan"]),
        ("eth1", cfg["underlay"]),
    ]:
        found = []

        for line in addresses.splitlines():
            match = re.match(
                r"^\d+:\s+(\S+)\s+inet\s+(\S+)",
                line,
            )
            if match and match.group(1) == iface:
                found.append(match.group(2))

        if found and found != [expected]:
            raise RuntimeError(
                f"Conflicting {iface} addresses: {found}"
            )

    route = run(f"ip -4 route show {cfg['remote']}")

    if route.strip():
        expected_route = (
            f"{cfg['remote']} via {cfg['peer']} dev eth1"
        )
        if not route.strip().startswith(expected_route):
            raise RuntimeError(
                f"Conflicting remote LAN route: {route}"
            )

    eth2 = run("ip -o link show dev eth2")

    masters = re.findall(r"\bmaster\s+(\S+)", eth2)

    if masters and masters != ["br-lan"]:
        raise RuntimeError(
            f"eth2 attached to unexpected bridge: {masters}"
        )

    print(f"PASS: {name} network conflict preflight")
    return True
