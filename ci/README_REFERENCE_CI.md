# Alpine Reference-Topology SD-WAN CI

## Purpose

This CI workflow deploys a disposable GNS3 project and validates
the open-source vCPE SD-WAN implementation using Alpine Linux CPEs.

The reference-ci mode follows the existing laboratory SD-WAN
topology while adding dedicated CI-only LAN test connections.

## Implementation

Main files:

- ci/gns3_ci.py
- ci/alpine_reference_topology.py
- ci/alpine-ci-topology-plan.json

Git branch: feature/gns3-reference-topology

## Topology

- 13 nodes and 8 links in the reference topology plan
- 14 nodes and 10 links in the deployed CI topology
- Alpine Linux CPE-1 and CPE-2
- Separate LAN networks for the two sites
- Linux bridge and DHCP configuration
- Docker-based Forwarder
- WireGuard tunnel testing

The reference-ci topology includes CI-only nodes and connections
to allow automated LAN connectivity verification.

## Example execution

Use a NEW disposable project name. The specified project may be
deleted and rebuilt automatically by the CI runner.

    python ci/gns3_ci.py --gns3-url http://10.79.26.54:3080 --topology reference-ci --project-name sdwan-ci-reference-new-run --after stop --reboot-check

Do not use the original laboratory SD-WAN project name.

## Verification results

Successful run: 27 November 2026

Project: sdwan-ci-reference-alpine-20261127-211308

JUnit result:

- Tests: 69
- Failures: 0
- Errors: 0

Test results establish successful automated SD-WAN CI checks,
including configured WireGuard connectivity, LAN connectivity,
and CI-assisted reboot recovery.

## Known limitations

1. NAT1, NAT2, NAT3 and NAT5 share the GNS3 host interface virbr0.
2. Both WAN networks use the same 192.168.122.0/24 address space.
3. Independently isolated WAN paths and WAN failover have not
   been demonstrated.
4. The current reboot test includes CI-assisted WireGuard
   configuration replay. Fully autonomous tunnel restoration
   has not been demonstrated.
5. Independent dual-WAN validation is pending discussion
   with Giacomo.
6. The complete Master's thesis includes additional
   controller, provisioning and lifecycle automation work.

## Safety

- Never modify the original laboratory SD-WAN project.
- Use a unique disposable project name.
- Do not modify shared GNS3 NAT infrastructure without approval.
- Preserve existing test artifacts and prior passing evidence.
