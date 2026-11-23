import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ci_fresh_provision_dynamic as provision

PROJECT_ID = "11111111-2222-4333-8444-555555555555"
PROJECT_NAME = "sdwan-ci-run-unit-007"
SOURCE_ID = "adc42d95-32bb-4b9f-857b-f9381205251a"


def response(data):
    result = Mock()
    result.json.return_value = copy.deepcopy(data)
    return result


class DynamicProvisionPreflightTests(unittest.TestCase):

    def test_valid_started_cpes(self):
        snapshot = json.loads(
            (Path.home() / "sdwan-ci" / "current-topology.json")
            .read_text(encoding="utf-8-sig")
        )

        provision.topology.validate_snapshot(snapshot, SOURCE_ID)

        nodes = copy.deepcopy(snapshot["nodes"])
        links = copy.deepcopy(snapshot["links"])

        for node in nodes:
            if node["name"] in ("CPE-1", "CPE-2"):
                node["console_type"] = "telnet"
                node["properties"]["hda_disk_interface"] = "virtio"
                node["properties"]["hdb_disk_interface"] = "virtio"

        server = "http://127.0.0.1:3080"
        base = f"{server}/v2/projects/{PROJECT_ID}"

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

            for node in nodes:
                if node["name"] in ("CPE-1", "CPE-2"):
                    runtime_url = (
                        f"{server}/v2/compute/projects/"
                        f"{PROJECT_ID}/qemu/nodes/{node['node_id']}"
                    )
                    if url == runtime_url:
                        return response({"status": "started"})

            raise AssertionError("Unexpected GET: " + url)

        args = [
            "ci_fresh_provision_dynamic.py",
            "--project-id", PROJECT_ID,
            "--project-name", PROJECT_NAME,
        ]

        with patch.object(sys, "argv", args), patch.dict(
            os.environ, {"GNS3_URL": server},
        ), patch.object(
            provision.requests, "Session"
        ) as factory:

            session = factory.return_value
            session.get.side_effect = fake_get

            self.assertEqual(provision.main(), 0)
            session.post.assert_not_called()

        print("\nPASS: Both running CPEs accepted")
        print("PASS: Exact topology and hardware verified")
        print("NO LIVE GNS3 REQUESTS MADE")


if __name__ == "__main__":
    unittest.main()
