#!/usr/bin/env python3
"""Guarded creation of uniquely named, isolated GNS3 CI projects."""

import argparse
import os
import re
import sys
from urllib.parse import urlsplit

import requests

PROTECTED_IDS = {
    "59ddf821-311d-412e-8081-f41c5658afd1",
    "4ea2b705-8c46-4baf-a39c-414446e8af1e",
    "deaf3bcb-d5c5-438c-ad8c-0be98307dc86",
    "1254ec15-32b9-4ad1-bb6d-bb748f3c3164",
    "adc42d95-32bb-4b9f-857b-f9381205251a",
    "ca98b51a-b784-4af8-aaac-2f056ed44f6e",
    "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(
        r"sdwan-ci-run-[a-zA-Z0-9-]{4,48}",
        args.project_name
    ):
        raise RuntimeError("Invalid dedicated CI project name")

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

    if args.create and os.environ.get(
        "GNS3_FRESH_CREATE_ACK"
    ) != "YES_CREATE_EMPTY_PROJECT":
        raise RuntimeError("Explicit creation authorization missing")

    session = requests.Session()

    def get(path):
        response = session.get(server + path, timeout=15)
        response.raise_for_status()
        return response.json()

    print("=== DYNAMIC GNS3 CI PROJECT CREATION ===")
    print("Name:", args.project_name)
    print("Mode:", "CREATE" if args.create else "PREVIEW")

    projects = get("/v2/projects")

    if any(
        p.get("name", "").casefold() == args.project_name.casefold()
        for p in projects
    ):
        raise RuntimeError("Project name already exists")

    if not args.create:
        print("PASS: Project name available")
        print("RESULT: PREVIEW PASS — NO CHANGES")
        return 0

    # Recheck immediately before creating anything.
    latest = get("/v2/projects")
    if any(
        p.get("name", "").casefold() == args.project_name.casefold()
        for p in latest
    ):
        raise RuntimeError("Project name appeared during preflight")

    existing_ids = {
        p.get("project_id") for p in latest
    }

    response = session.post(
        server + "/v2/projects",
        json={"name": args.project_name},
        timeout=30,
    )
    response.raise_for_status()

    created = response.json()
    project_id = created.get("project_id")

    if (
        not project_id
        or project_id in PROTECTED_IDS
        or project_id in existing_ids
    ):
        raise RuntimeError(
            "Unexpected project identity; inspect server manually"
        )

    verified = get("/v2/projects/" + project_id)

    if (
        verified.get("project_id") != project_id
        or verified.get("name") != args.project_name
    ):
        raise RuntimeError("Created project verification failed")

    print("CREATED PROJECT ID:", project_id)
    print("RESULT: EMPTY CI PROJECT CREATED")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, requests.RequestException) as exc:
        print("FAIL:", exc, file=sys.stderr)
        sys.exit(1)
