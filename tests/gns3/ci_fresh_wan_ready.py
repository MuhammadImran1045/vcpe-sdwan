#!/usr/bin/env python3
"""Validate Alpine WAN prerequisites before package installation."""

import ipaddress
import re


def validate_wan_readiness(run):
    addresses = run("ip -4 addr show dev eth0")

    matches = re.findall(
        r"\binet\s+(\d+\.\d+\.\d+\.\d+/\d+)",
        addresses,
    )

    valid = []

    for candidate in matches:
        address = ipaddress.ip_interface(candidate)
        if not (
            address.ip.is_unspecified
            or address.ip.is_loopback
            or address.ip.is_link_local
            or address.ip.is_multicast
        ):
            valid.append(address)

    if len(valid) != 1:
        raise RuntimeError(
            "WAN must have exactly one valid IPv4 address"
        )

    routes = run("ip -4 route show default")

    if not any(
        re.match(
            r"^default\s+via\s+\d+\.\d+\.\d+\.\d+"
            r"\s+dev\s+eth0(?:\s|$)",
            line,
        )
        for line in routes.splitlines()
    ):
        raise RuntimeError(
            "WAN default route through eth0 is missing"
        )

    resolv = run("cat /etc/resolv.conf")

    if not any(
        line.strip().startswith("nameserver ")
        for line in resolv.splitlines()
        if not line.lstrip().startswith("#")
    ):
        raise RuntimeError("DNS nameserver is missing")

    run(
        "nslookup dl-cdn.alpinelinux.org",
        timeout=20,
    )

    print("PASS: WAN IPv4, default route and DNS verified")
    return True


if __name__ == "__main__":
    print("WAN readiness validator ready")
    print("NO GNS3 REQUESTS MADE")
