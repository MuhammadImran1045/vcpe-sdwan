# Automated GNS3 SD-WAN Connectivity CI

## Overview

This CI workflow creates a new, isolated GNS3 project, deploys a
two-CPE network topology, provisions Alpine Linux networking, and
verifies bidirectional connectivity between Linux namespaces.

The workflow was developed for the SD-WAN thesis CI task.

## Tested environment

- GNS3 server: 2.2.61
- GNS3 API: v2
- Guest operating system: Alpine Linux
- Automation: Python 3.12
- Host environment: Windows PowerShell

## Network topology

The generated project contains eight nodes and seven links.

Nodes:
- CPE-1 and CPE-2: Alpine Linux QEMU virtual machines
- NAT1 and NAT2: WAN connectivity
- Switch1 and Switch2: LAN switching
- PC1 and PC2: VPCS topology nodes

The connectivity tests use Linux namespaces inside the CPEs.
The VPCS nodes do not need to run for these namespace tests.

### IP addressing

| Setting | CPE-1 | CPE-2 |
|---|---|---|
| LAN gateway | 10.0.1.1/24 | 10.0.2.1/24 |
| Inter-CPE address | 10.200.0.1/30 | 10.200.0.2/30 |
| Remote LAN | 10.0.2.0/24 | 10.0.1.0/24 |
| Namespace | ci-ns1 | ci-ns2 |

## Prerequisites

- Access to a working GNS3 server
- Python 3.12 and required Python dependencies
- Supported QEMU Alpine disk images available on the GNS3 compute
- Topology snapshot at ~/sdwan-ci/current-topology.json
- Internet/DNS access from the Alpine WAN interfaces
- Namespace setup script available from the configured GitHub URL
- Authorization to create isolated test projects

## Preview

From the repository root:

```powershell
$env:GNS3_URL = "http://YOUR-GNS3-SERVER:3080"

py tests/gns3/ci_fresh_run.py --project-name sdwan-ci-run-demo-001

## Live execution

Run only on an authorized GNS3 server.

Set the GNS3_URL environment variable to the server URL.
Set GNS3_CI_PIPELINE_ACK to YES_RUN_NEW_ISOLATED_CI_PIPELINE.

Execute the following command using a unique project name:

    py tests/gns3/ci_fresh_run.py --project-name sdwan-ci-run-live-002 --execute

After execution, remove the GNS3_CI_PIPELINE_ACK environment variable.

The pipeline does not automatically delete a partially created
project if execution fails.

## Automated tests

Run the regression tests using:

    py -m unittest discover -s tests/gns3 -p "test_ci_*.py" -v

## Reports

The pipeline generates JSON, JUnit XML and text logs in:

    tests/gns3/test-results/

## Verified live result

Project: sdwan-ci-run-live-001

- Fresh project creation: PASS
- Topology deployment: PASS
- Both Alpine CPEs provisioned: PASS
- CPE-1 to CPE-2: 3/3 replies, 0% packet loss
- CPE-2 to CPE-1: 3/3 replies, 0% packet loss
- Overall CI result: PASS

Offline regression suite: 147 tests passed.

## Scope and limitations

This workflow validates automated GNS3 topology deployment,
CPE provisioning and routed Linux namespace connectivity.

It does not demonstrate a complete WireGuard SD-WAN overlay,
controller orchestration or lifecycle management.

Guest network configuration is primarily runtime-based.
Additional persistence and cleanup mechanisms may be needed.
