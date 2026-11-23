import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ci_fresh_topology_apply as builder


class DeploymentFailureTests(unittest.TestCase):

    def run_simulation(self, fail_on):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot_path = Path(tmp) / "sdwan-ci" / "current-topology.json"
            snapshot_path.parent.mkdir()

            nodes = []
            for name, kind in builder.topo.NODE_TYPES.items():
                props = (
                    {
                        **builder.topo.EXPECTED_QEMU,
                        "adapter_type": "virtio-net-pci",
                        "hda_disk_interface": "virtio",
                        "hdb_disk_interface": "virtio",
                        "qemu_path": "/usr/bin/qemu-system-x86_64",
                        "platform": "x86_64",
                    }
                    if kind == "qemu" else {}
                )
                if kind == "ethernet_switch":
                    props["ports_mapping"] = [
                        {"name": f"Ethernet{i}",
                         "port_number": i,
                         "type": "access", "vlan": 1}
                        for i in range(8)
                    ]
                nodes.append({
                    "name": name,
                    "node_type": kind,
                    "node_id": name,
                    "compute_id": "local",
                    "x": 0, "y": 0,
                    "properties": props,
                })

            links = [
                {"nodes": [
                    {"node_id": name, "adapter_number": adapter,
                     "port_number": port}
                    for name, adapter, port in sorted(endpoints)
                ]}
                for endpoints in builder.topo.EXPECTED_ENDPOINTS
            ]

            snapshot_path.write_text(json.dumps({
                "project": {
                    "name": "sdwan-ci",
                    "project_id": builder.SOURCE_ID
                },
                "nodes": nodes,
                "links": links
            }))

            client = Mock()
            client.get.return_value.raise_for_status.return_value = None

            def get_result(url, **kwargs):
                result = Mock()
                result.raise_for_status.return_value = None
                if url.endswith("/nodes") or url.endswith("/links"):
                    result.json.return_value = []
                else:
                    result.json.return_value = {
                        "name": builder.TARGET_NAME,
                        "project_id": builder.TARGET_ID,
                        "status": "opened"
                    }
                return result

            client.get.side_effect = get_result

            calls = {"nodes": 0, "links": 0}

            def create(url, json=None, **kwargs):
                response = Mock()
                if url.endswith("/nodes"):
                    calls["nodes"] += 1
                    if fail_on == "nodes" and calls["nodes"] == 2:
                        response.raise_for_status.side_effect = (
                            builder.requests.HTTPError("Node creation failed")
                        )
                    else:
                        response.json.return_value = {
                            "name": json["name"],
                            "node_type": json["node_type"],
                            "node_id": json["name"]
                        }

                elif url.endswith("/links"):
                    calls["links"] += 1
                    if fail_on == "links":
                        response.raise_for_status.side_effect = (
                            builder.requests.HTTPError("Link creation failed")
                        )
                    else:
                        response.json.return_value = {"link_id": "test-link"}
                return response

            client.post.side_effect = create

            with patch.object(
                builder.Path, "home", return_value=Path(tmp)
            ), patch.object(
                builder.requests, "Session", return_value=client
            ), patch.object(
                sys, "argv", ["ci_fresh_topology_apply.py", "--apply"]
            ), patch.dict(
                builder.os.environ,
                {
                    "GNS3_URL": "http://127.0.0.1:3080",
                    "GNS3_TOPOLOGY_WRITE_ACK": builder.ACK
                }
            ):
                with self.assertRaises(builder.requests.HTTPError):
                    builder.main()

            if fail_on == "nodes":
                self.assertEqual(calls["nodes"], 2)
                self.assertEqual(calls["links"], 0)
            else:
                self.assertEqual(calls["nodes"], 8)
                self.assertEqual(calls["links"], 1)

            client.delete.assert_not_called()
            client.put.assert_not_called()
            client.patch.assert_not_called()

    def test_node_creation_failure(self):
        self.run_simulation("nodes")

    def test_link_creation_failure(self):
        self.run_simulation("links")


if __name__ == "__main__":
    unittest.main()
