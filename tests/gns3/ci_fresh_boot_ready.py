#!/usr/bin/env python3
"""Wait for a newly started Alpine CPE console to become ready."""

import time

import gns3_console as console
from ci_fresh_console_dynamic import discover_ci_consoles


def wait_for_cpe(
    name,
    host,
    port,
    timeout=120,
    interval=5,
):
    """Wait until the guest accepts shell commands."""

    if name not in ("CPE-1", "CPE-2"):
        raise RuntimeError("Unexpected CPE identity")

    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise RuntimeError("Invalid readiness timeout")

    if not isinstance(interval, (int, float)) or interval <= 0:
        raise RuntimeError("Invalid readiness interval")

    deadline = time.monotonic() + timeout
    attempt = 0
    last_error = None

    while time.monotonic() < deadline:
        attempt += 1

        try:
            with console.connect_console(host, port) as session:
                console.probe(session)

            print(
                f"PASS: {name} Alpine shell ready "
                f"(attempt {attempt})"
            )
            return True

        except (RuntimeError, OSError, EOFError) as exc:
            last_error = str(exc)
            print(
                f"WAIT: {name} console not ready "
                f"(attempt {attempt}): {last_error}"
            )

        remaining = deadline - time.monotonic()

        if remaining > 0:
            time.sleep(min(interval, remaining))

    raise RuntimeError(
        f"{name} Alpine shell readiness timed out: {last_error}"
    )


def wait_for_both_cpes(server, nodes):
    """Check only the two validated CPE console endpoints."""

    endpoints = discover_ci_consoles(server, nodes)

    for name in ("CPE-1", "CPE-2"):
        host, port = endpoints[name]

        wait_for_cpe(
            name,
            host,
            port,
        )

    print("PASS: Both Alpine CPE consoles ready")
    return True


if __name__ == "__main__":
    print("Alpine boot-readiness module ready")
    print("NO GNS3 REQUESTS MADE")
