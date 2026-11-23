#!/usr/bin/env python3
"""Resolve Telnet consoles from an already validated CI topology.

No network requests or guest commands are performed here.
The caller must first verify project identity, topology and runtime state.
"""

from urllib.parse import urlsplit


def discover_ci_consoles(server, nodes):
    parsed = urlsplit(server)

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise RuntimeError("Invalid GNS3 server URL")

    if not isinstance(nodes, list):
        raise RuntimeError("Invalid node data")

    consoles = {}

    for name in ("CPE-1", "CPE-2"):
        matches = [
            node for node in nodes
            if node.get("name") == name
        ]

        if len(matches) != 1:
            raise RuntimeError(
                f"Expected exactly one {name}"
            )

        node = matches[0]

        if node.get("node_type") != "qemu":
            raise RuntimeError(
                f"Unexpected node type for {name}"
            )

        if node.get("console_type") != "telnet":
            raise RuntimeError(
                f"Telnet console required for {name}"
            )

        port = node.get("console")

        if (
            type(port) is not int
            or not 1 <= port <= 65535
        ):
            raise RuntimeError(
                f"Invalid console port for {name}"
            )

        consoles[name] = (parsed.hostname, port)

    if consoles["CPE-1"] == consoles["CPE-2"]:
        raise RuntimeError(
            "Both CPEs have the same console endpoint"
        )

    return consoles


if __name__ == "__main__":
    print("Dynamic console discovery module ready")
    print("No GNS3 requests or guest commands executed")
