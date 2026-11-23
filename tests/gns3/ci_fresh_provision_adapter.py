#!/usr/bin/env python3
"""Connect validated CPE console endpoints to the guest provisioning engine.

The caller must independently validate project identity, topology, hardware
and runtime status before invoking this adapter.
"""

import gns3_console as console
from ci_fresh_console_dynamic import discover_ci_consoles
from ci_fresh_guest_engine import provision_guest


def provision_validated_cpes(server, nodes):
    endpoints = discover_ci_consoles(server, nodes)

    results = {}

    for name in ("CPE-1", "CPE-2"):
        host, port = endpoints[name]

        print(f"=== CONNECTING TO {name}: {host}:{port} ===")

        with console.connect_console(host, port) as session:

            def run(command, timeout=30):
                return console.run_command(
                    session,
                    command,
                    timeout=timeout,
                )

            def recover(device):
                if device != name:
                    raise RuntimeError(
                        "Namespace device identity mismatch"
                    )

                digest = console.local_script_sha256()
                console.recover_namespace(
                    session,
                    device,
                    digest,
                )

            results[name] = provision_guest(
                name,
                run,
                recover,
            )

    if results != {
        "CPE-1": True,
        "CPE-2": True,
    }:
        raise RuntimeError(
            "Both CPE provisioning operations did not succeed"
        )

    print("PASS: BOTH CPEs PROVISIONED")
    return results
