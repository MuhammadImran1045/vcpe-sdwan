#!/usr/bin/env python3
"""Reusable Alpine CPE provisioning engine.

No GNS3 connection or CLI entry point.
Requires a validated guest command runner supplied by the caller.
"""

from ci_fresh_guest_plan import CONFIG, build_plan
from ci_fresh_guest_checks import validate_guest_network
from ci_fresh_busybox_checks import validate_busybox_network
from ci_fresh_dhcp_plan import dhcp_command
from ci_fresh_wan_ready import validate_wan_readiness


def provision_guest(name, run, recover_namespace):
    if name not in CONFIG:
        raise ValueError("Unknown CPE")

    cfg = CONFIG[name]

    print(f"=== PROVISIONING {name} ===", flush=True)

    # Identify the guest before changing anything.
    if run("uname -s").strip() != "Linux":
        raise RuntimeError("Unexpected guest operating system")

    if run("id -u").strip() != "0":
        raise RuntimeError("Root shell required")

    # Check current WAN configuration.
    interfaces = run("cat /etc/network/interfaces")

    active_eth0 = [
        line.strip()
        for line in interfaces.splitlines()
        if line.strip().startswith("iface eth0 ")
        and not line.lstrip().startswith("#")
    ]

    if active_eth0 not in (
        ["iface eth0 inet manual"],
        ["iface eth0 inet dhcp"],
    ):
        raise RuntimeError(
            f"Unexpected active WAN configuration: {active_eth0}"
        )

    wan_is_dhcp = (
        active_eth0 == ["iface eth0 inet dhcp"]
    )

    # Use BusyBox-compatible commands before installing iproute2.
    # This must complete before any guest configuration changes.
    validate_busybox_network(name, run)

    # Enable WAN DHCP only when necessary.
    if not wan_is_dhcp:
        run(
            "cp /etc/network/interfaces "
            "/etc/network/interfaces.ci-backup"
        )
        run(
            "sed -i "
            "'s/^iface eth0 inet manual$/"
            "iface eth0 inet dhcp/' "
            "/etc/network/interfaces"
        )

    # BusyBox-compatible WAN IPv4 inspection.
    import re

    def wan_ipv4():
        output = run("ip addr show dev eth0")
        return re.findall(
            r"inet +([0-9.]+/[0-9]+)",
            output,
        )

    if not wan_ipv4():
        print("Requesting WAN DHCP lease...", flush=True)
        run("udhcpc -i eth0 -n -q -t 5 -T 3", timeout=40)

    if len(wan_ipv4()) != 1:
        raise RuntimeError("WAN IPv4 assignment failed or ambiguous")

    # Verify WAN routing and DNS before downloading packages.
    print("Checking WAN readiness...", flush=True)
    validate_wan_readiness(run)

    # Install required tools after the initial safety checks.
    print("Installing/verifying networking tools...", flush=True)
    run("apk add --no-cache iproute2 dnsmasq", timeout=180)

    # Recheck after package installation.
    validate_guest_network(name, run)

    # Execute network configuration after independent conflict checks.
    plan = build_plan(name)

    networking_steps = plan[5:14]

    for step in networking_steps:
        print("CONFIGURE:", step.name, flush=True)
        run(step.command, timeout=step.timeout)

    # Recheck configuration after changes.
    validate_guest_network(name, run)

    # Confirm that DHCP is not already running.
    processes = run("ps | grep '[d]nsmasq' || true")

    if processes.strip():
        raise RuntimeError(
            "Existing dnsmasq process detected; "
            "refusing duplicate DHCP service"
        )

    print("Starting LAN DHCP server...", flush=True)
    run(dhcp_command(name), timeout=30)
    run("test -s /run/dnsmasq-ci.pid")

    print("Installing and verifying namespace...", flush=True)
    recover_namespace(name)

    print(f"PASS: {name} PROVISIONING COMPLETE")
    return True
