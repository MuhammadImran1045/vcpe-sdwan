#!/usr/bin/env python3
"""Verify bidirectional connectivity using dynamically verified CPE consoles."""

import gns3_console as console
from ci_fresh_console_dynamic import discover_ci_consoles


def verify_dynamic_connectivity(server, nodes):
    endpoints = discover_ci_consoles(server, nodes)
    names = ("CPE-1", "CPE-2")
    addresses = {}

    # Phase 1: verify both CPEs before attempting cross-network pings.
    for name in names:
        peer = "CPE-2" if name == "CPE-1" else "CPE-1"
        host, port = endpoints[name]

        print(f"=== VERIFY {name}: {host}:{port} ===")

        with console.connect_console(host, port) as session:
            console.namespace_test(session, name)

            addresses[name] = console.read_namespace_ip(
                session, name
            )

            console.verify_cross_route(
                session, name, peer
            )

        print(
            f"PASS: {name} namespace IP: {addresses[name]}"
        )

    # Phase 2: test routed connectivity in both directions.
    for name in names:
        peer = "CPE-2" if name == "CPE-1" else "CPE-1"
        host, port = endpoints[name]

        print(f"=== PING {name} -> {peer} ===")

        with console.connect_console(host, port) as session:
            console.check_cross_ping(
                session,
                name,
                addresses[peer],
            )

        print(f"PASS: {name} -> {peer}")

    print(
        "CI RESULT: PASS "
        "(bidirectional routed namespace connectivity)"
    )

    return {
        "result": "PASS",
        "cpe1_ip": addresses["CPE-1"],
        "cpe2_ip": addresses["CPE-2"],
        "directions_passed": 2,
    }


if __name__ == "__main__":
    print("Dynamic connectivity verification module ready")
    print("NO GNS3 REQUESTS MADE")
