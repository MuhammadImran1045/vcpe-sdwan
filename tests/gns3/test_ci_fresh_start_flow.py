import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ci_fresh_start_dynamic as startup

PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-unit-006"


def response(data):
    result = Mock()
    result.json.return_value = copy.deepcopy(data)
    return result


class DynamicStartupFlowTests(unittest.TestCase):

    def test_start_only_two_cpes(self):
        snapshot = json.loads(
            (Path.home() / "sdwan-ci" / "current-topology.json")
            .read_text(encoding="utf-8-sig")
        )

        startup.topo.validate_snapshot(
            snapshot, "adc42d95-32bb-4b9f-857b-f9381205251a"
        )

        nodes = copy.deepcopy(snapshot["nodes"])
        links = copy.deepcopy(snapshot["links"])

        states = {}
        for node in nodes:
            # Preserve snapshot node IDs so links remain consistent.
            if node["name"] in ("CPE-1", "CPE-2"):
                node["console_type"] = "telnet"
                node["properties"]["hda_disk_interface"] = "virtio"
                node["properties"]["hdb_disk_interface"] = "virtio"
                states[node["node_id"]] = "stopped"

        server = "http://127.0.0.1:3080"
        base = f"{server}/v2/projects/{PROJECT_ID}"
        started = []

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

            for node_id, status in states.items():
                expected = (
                    f"{server}/v2/compute/projects/"
                    f"{PROJECT_ID}/qemu/nodes/{node_id}"
                )
                if url == expected:
                    return response({"status": status})

            raise AssertionError("Unexpected GET: " + url)

        def fake_post(url, json=None, timeout=45):
            for name in ("CPE-1", "CPE-2"):
                node_id = next(
                    node["node_id"]
                    for node in nodes
                    if node["name"] == name
                )
                if url == base + f"/nodes/{node_id}/start":
                    states[node_id] = "started"
                    started.append(name)
                    return response({"status": "started"})

            raise AssertionError("Unexpected POST: " + url)

        args = [
            "ci_fresh_start_dynamic.py",
            "--project-id", PROJECT_ID,
            "--project-name", PROJECT_NAME,
            "--start",
        ]

        with patch.object(sys, "argv", args), patch.dict(
            os.environ,
            {
                "GNS3_URL": server,
                "GNS3_CPE_START_ACK": "YES_START_NEW_CI_CPES",
            },
        ), patch.object(
            startup.requests, "Session"
        ) as factory:

            session = factory.return_value
            session.get.side_effect = fake_get
            session.post.side_effect = fake_post

            self.assertEqual(startup.main(), 0)

        self.assertEqual(started, ["CPE-1", "CPE-2"])
        self.assertEqual(
            states,
            {
                node["node_id"]: "started"
                for node in nodes
                if node["name"] in ("CPE-1", "CPE-2")
            },
        )

        print("\nPASS: Only CPE-1 and CPE-2 started")
        print("PASS: Both reached simulated started state")
        print("NO LIVE GNS3 REQUESTS MADE")


if __name__ == "__main__":
    unittest.main()
