#!/usr/bin/env python3
"""Declarative command plan for isolated GNS3 CI CPE provisioning.

Planning only. This module does not execute guest commands.
"""

from dataclasses import dataclass

@dataclass(frozen=True)
class Step:
    name: str
    command: str
    timeout: int = 30


CONFIG = {
    "CPE-1": {
        "lan": "10.0.1.1/24",
        "subnet": "10.0.1",
        "underlay": "10.200.0.1/30",
        "remote": "10.0.2.0/24",
        "peer": "10.200.0.2",
    },
    "CPE-2": {
        "lan": "10.0.2.1/24",
        "subnet": "10.0.2",
        "underlay": "10.200.0.2/30",
        "remote": "10.0.1.0/24",
        "peer": "10.200.0.1",
    },
}


def build_plan(name):
    if name not in CONFIG:
        raise ValueError("Unknown CPE")

    c = CONFIG[name]
    subnet = c["subnet"]

    return [
        Step("Confirm Linux", "uname -s"),
        Step("Confirm root", "id -u"),
        Step(
            "Enable WAN DHCP when required",
            "grep -q '^iface eth0 inet manual$' "
            "/etc/network/interfaces && "
            "sed -i 's/^iface eth0 inet manual$/"
            "iface eth0 inet dhcp/' "
            "/etc/network/interfaces || "
            "grep -q '^iface eth0 inet dhcp$' "
            "/etc/network/interfaces",
        ),
        Step(
            "Obtain WAN lease",
            "udhcpc -i eth0 -n -q -t 5 -T 3",
            40,
        ),
        Step(
            "Install networking packages",
            "apk add --no-cache iproute2 dnsmasq",
            180,
        ),
        Step(
            "Create LAN bridge if missing",
            "ip link show br-lan >/dev/null 2>&1 || "
            "ip link add name br-lan type bridge",
        ),
        Step(
            "Assign LAN gateway if missing",
            f"ip -4 -o addr show dev br-lan | "
            f"grep -Fq 'inet {c['lan']}' || "
            f"ip addr add {c['lan']} dev br-lan",
        ),
        Step("Activate bridge", "ip link set br-lan up"),
        Step(
            "Attach LAN interface",
            "ip link set eth2 master br-lan",
        ),
        Step("Activate LAN interface", "ip link set eth2 up"),
        Step(
            "Assign inter-CPE address if missing",
            f"ip -4 -o addr show dev eth1 | "
            f"grep -Fq 'inet {c['underlay']}' || "
            f"ip addr add {c['underlay']} dev eth1",
        ),
        Step("Activate inter-CPE link", "ip link set eth1 up"),
        Step(
            "Enable forwarding",
            "sysctl -w net.ipv4.ip_forward=1",
        ),
        Step(
            "Configure remote LAN route",
            f"ip route replace {c['remote']} "
            f"via {c['peer']} dev eth1",
        ),
        Step(
            "Verify remote LAN route",
            f"ip -4 route show {c['remote']}",
        ),
    ]


if __name__ == "__main__":
    for name in CONFIG:
        print(f"\n=== {name} PROVISIONING PLAN ===")
        for index, step in enumerate(build_plan(name), 1):
            print(f"{index:02d}. {step.name}")
            print(f"    {step.command}")
    print("\nPLAN GENERATED — NO GNS3 OR GUEST CHANGES")
