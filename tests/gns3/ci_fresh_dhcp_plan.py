#!/usr/bin/env python3
"""DHCP configuration plan for isolated GNS3 CI CPEs.

This module generates commands only; it does not execute them.
"""

from ci_fresh_guest_plan import CONFIG


def dhcp_config(name):
    if name not in CONFIG:
        raise ValueError("Unknown CPE")

    subnet = CONFIG[name]["subnet"]
    gateway = CONFIG[name]["lan"].split("/")[0]

    return {
        "name": name,
        "interface": "br-lan",
        "gateway": gateway,
        "range_start": f"{subnet}.100",
        "range_end": f"{subnet}.199",
        "lease": "1h",
        "pid_file": "/run/dnsmasq-ci.pid",
    }


def dhcp_command(name):
    cfg = dhcp_config(name)

    return (
        "dnsmasq --conf-file=/dev/null "
        "--interface=br-lan --bind-interfaces "
        "--port=0 "
        f"--dhcp-range={cfg['range_start']},"
        f"{cfg['range_end']},255.255.255.0,1h "
        f"--dhcp-option=3,{cfg['gateway']} "
        "--dhcp-option=6,1.1.1.1 "
        "--pid-file=/run/dnsmasq-ci.pid "
        "--dhcp-leasefile=/tmp/dnsmasq-ci.leases"
    )


def dhcp_preflight_commands():
    return [
        "ip -4 -o addr show dev br-lan",
        "ip -o link show dev eth2",
        "ps | grep '[d]nsmasq' || true",
        "test -e /run/dnsmasq-ci.pid; echo $?",
    ]


if __name__ == "__main__":
    for name in ("CPE-1", "CPE-2"):
        cfg = dhcp_config(name)

        print(f"\n=== {name} DHCP CONFIGURATION ===")
        print("Interface:", cfg["interface"])
        print("Gateway:", cfg["gateway"])
        print(
            "Range:",
            cfg["range_start"],
            "to",
            cfg["range_end"],
        )
        print("Lease:", cfg["lease"])
        print("Command:", dhcp_command(name))

    print("\nPLAN GENERATED — NO GNS3 OR GUEST CHANGES")
