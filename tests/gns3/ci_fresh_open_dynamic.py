#!/usr/bin/env python3
"""Safely open a newly created, empty GNS3 CI project."""

import argparse
import os
import re
import uuid
from urllib.parse import urlsplit

import requests
from ci_fresh_create_dynamic import PROTECTED_IDS

ACK = "YES_OPEN_NEW_CI_PROJECT"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name,
    ):
        raise RuntimeError("Invalid dedicated CI project name")

    try:
        if str(uuid.UUID(args.project_id)) != args.project_id:
            raise RuntimeError("Non-canonical project UUID")
    except ValueError as exc:
        raise RuntimeError("Invalid project UUID") from exc

    if args.project_id in PROTECTED_IDS:
        raise RuntimeError("Protected project ID")

    server = os.environ.get("GNS3_URL", "").rstrip("/")
    parsed = urlsplit(server)

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query or parsed.fragment
    ):
        raise RuntimeError("Invalid GNS3_URL")

    if args.open and os.environ.get(
        "GNS3_PROJECT_OPEN_ACK"
    ) != ACK:
        raise RuntimeError("Explicit project-opening authorization missing")

    session = requests.Session()
    base = f"{server}/v2/projects/{args.project_id}"

    def get(path):
        response = session.get(base + path, timeout=15)
        response.raise_for_status()
        return response.json()

    print("=== DYNAMIC CI PROJECT OPEN ===")
    print("Project:", args.project_name)
    print("Mode:", "OPEN" if args.open else "PREVIEW")

    project = get("")

    if (
        project.get("project_id") != args.project_id
        or project.get("name") != args.project_name
    ):
        raise RuntimeError("Project identity mismatch")

    if project.get("status") not in ("closed", "opened"):
        raise RuntimeError("Unexpected project status")

    nodes = get("/nodes")
    links = get("/links")

    if nodes or links:
        raise RuntimeError("Project is not empty")

    print("PASS: Project identity verified")
    print("PASS: Project contains no nodes or links")

    if not args.open:
        print("RESULT: PROJECT OPEN PREVIEW PASS — NO CHANGES")
        return 0

    if project["status"] == "closed":
        response = session.post(
            base + "/open",
            json={},
            timeout=30,
        )
        response.raise_for_status()

    verified = get("")

    if verified.get("status") != "opened":
        raise RuntimeError("Project did not reach opened state")

    if (
        verified.get("project_id") != args.project_id
        or verified.get("name") != args.project_name
    ):
        raise RuntimeError("Project identity changed")

    print("RESULT: NEW CI PROJECT OPENED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
