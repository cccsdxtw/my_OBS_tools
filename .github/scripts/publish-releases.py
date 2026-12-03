#!/usr/bin/env python3
"""Publish GitHub Releases listed in .github/release-requests/*.json.

Each file is one release. The git tag must already exist and must peel to
`target`. This script never creates or moves a tag. Set DRY_RUN=1 to validate
without calling `gh release create`.
"""

import glob
import json
import os
import subprocess
import sys

REQUESTS = sorted(glob.glob(".github/release-requests/*.json"))


def run(args, check=True):
    result = subprocess.run(args, text=True, capture_output=True)
    if check and result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(result.returncode)
    return result


def valid_tag(tag):
    if not tag.startswith("v"):
        return False
    rest = tag[1:]
    parts = rest.split(".")
    return len(parts) == 3 and all(part.isdigit() for part in parts)


def main():
    if not REQUESTS:
        raise SystemExit("no release requests in .github/release-requests/")

    dry_run = os.environ.get("DRY_RUN") == "1"
    for path in REQUESTS:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        tag = data["tag"]
        title = data["title"]
        body = data["body"]
        target = data["target"]
        if not valid_tag(tag):
            raise SystemExit(f"{path}: tag must look like v1.2.3")
        if not title.strip() or not body.strip() or not target.strip():
            raise SystemExit(f"{path}: title, body, and target are required")

        actual = run(["git", "rev-parse", f"{tag}^{{commit}}"]).stdout.strip()
        expected = run(["git", "rev-parse", target]).stdout.strip()
        if actual != expected:
            raise SystemExit(f"{tag} points at {actual}, request says {expected}")

        existing = run(["gh", "release", "view", tag], check=False)
        if existing.returncode == 0:
            print(f"exists: {tag}")
            continue
        if "release not found" not in (existing.stderr + existing.stdout).lower():
            sys.stderr.write(existing.stderr)
            raise SystemExit(existing.returncode or 1)

        print(f"create: {tag} -> {actual}")
        if dry_run:
            continue

        notes = f"/tmp/{tag}-notes.txt"
        with open(notes, "w", encoding="utf-8") as handle:
            handle.write(body if body.endswith("\n") else body + "\n")
        run(
            [
                "gh",
                "release",
                "create",
                tag,
                "--title",
                title,
                "--notes-file",
                notes,
                "--verify-tag",
            ]
        )
        print(f"published: {tag}")


if __name__ == "__main__":
    main()
