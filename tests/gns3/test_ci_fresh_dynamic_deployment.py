import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ci_fresh_topology_dynamic as builder

PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-unit-005"


def response(data):
    result = Mock()
    result.json.return_value = copy.deepcopy(data)
    return result


class DynamicTopologyDeploymentTests(unittest.TestCase):

    def test_successful_eight_node_seven_link_deployment(self):
        snapshot_path = (
            Path.home() / "sdwan-ci" / "current-topology.json"
        )
        self.assertTrue(
            snapshot_path.is_file(),
            "Approved topology snapshot is required"
        )

        snapshot = json.loads(
            snapshot_path.read_text(encoding="utf-8-sig")
        )
        builder.topo.validate_snapshot(snapshot, builder.SOURCE_ID)

        nodes = []
        links = []
        posted_nodes = []
        posted_links = []

        base = (
            "http://127.0.0.1:3080"
            f"/v2/projects/{PROJECT_ID}"
        )

        def fake_get(url, timeout=15):
            if url == base:
                return response({
                    "project_id": PROJECT_ID,
                    "name": PROJECT_NAME,
                    "status": "opened",
                })
            if url == base + "/nodes":
                return response(nodes)
            if url == base + "/links":
                return response(links)
            raise AssertionError("Unexpected GET: " + url)

        def fake_post(url, json=None, timeout=30):
            if url == base + "/nodes":
                node = copy.deepcopy(json)
                node["node_id"] = "mock-node-" + node["name"]
                nodes.append(node)
                posted_nodes.append(node["name"])
                return response(node)

            if url == base + "/links":
                link = copy.deepcopy(json)
                links.append(link)
                posted_links.append(link)
                return response(link)

            raise AssertionError("Unexpected POST: " + url)

        args = [
            "ci_fresh_topology_dynamic.py",
            "--project-id", PROJECT_ID,
            "--project-name", PROJECT_NAME,
            "--apply",
        ]

        with patch.object(sys, "argv", args), patch.dict(
            os.environ,
            {
                "GNS3_URL": "http://127.0.0.1:3080",
                "GNS3_TOPOLOGY_WRITE_ACK":
                    "YES_DEPLOY_FRESH_TOPOLOGY",
            },
        ), patch.object(
            builder.requests, "Session"
        ) as session_factory:

            session = session_factory.return_value
            session.get.side_effect = fake_get
            session.post.side_effect = fake_post

            self.assertEqual(builder.main(), 0)

        self.assertEqual(len(posted_nodes), 8)
        self.assertEqual(len(posted_links), 7)
        self.assertEqual(
            set(posted_nodes),
            set(builder.topo.NODE_TYPES)
        )

        self.assertEqual(
            builder.topo.signatures(
                links, nodes, "mock deployed topology"
            ),
            builder.topo.EXPECTED_ENDPOINTS
        )

        for name in ("CPE-1", "CPE-2"):
            node = next(n for n in nodes if n["name"] == name)
            self.assertEqual(
                node.get("console_type"), "telnet",
                f"{name} must use a Telnet console"
            )
            props = node["properties"]

            self.assertEqual(
                props["hda_disk_interface"], "virtio"
            )
            self.assertEqual(
                props["hdb_disk_interface"], "virtio"
            )

        print(
            "\nPASS: Mock deployment created 8 nodes "
            "and 7 links with approved CPE hardware"
        )
        print("NO LIVE GNS3 REQUESTS MADE")


if __name__ == "__main__":
    unittest.main()
