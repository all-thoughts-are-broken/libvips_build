#!/usr/bin/env python3
"""Work out what to build, and whether it is worth building at all.

Inputs (environment variables, all optional):
    EVENT_NAME         github.event_name
    REF_NAME           github.ref_name
    REQUESTED_VERSION  workflow_dispatch input "version"
    PUBLISH_INPUT      workflow_dispatch input "publish"  ("true"/"false")
    FORCE              workflow_dispatch input "force"    ("true"/"false")
    GH_TOKEN / GITHUB_TOKEN

Outputs (written to --github-output, and printed):
    version   libvips version to build, without the leading "v"
    sha512    SHA512 of https://github.com/libvips/libvips/archive/v<version>.tar.gz
    build     "true" when a build should run
    publish   "true" when the result should be published as a GitHub release

The tarball hash is computed the same way vcpkg does it, so it can be injected
straight into the overlay port without a second download inside vcpkg.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

API_ROOT = "https://api.github.com/repos/libvips/libvips"
TARBALL_URL = "https://github.com/libvips/libvips/archive/v{version}.tar.gz"

# One entry per platform we can build; the workflow turns this into a job matrix.
PLATFORM_MATRIX = {
    "windows": {
        "platform": "windows",
        "os": "windows-latest",
        "triplet": "x64-windows-static",
        "python": "python",
    },
    "linux": {
        "platform": "linux",
        "os": "ubuntu-latest",
        "triplet": "x64-linux",
        "python": "python3",
    },
}
USER_AGENT = "libvips_build (+https://github.com/all-thoughts-are-broken/libvips_build)"


def api_get(path: str, token: str | None) -> tuple[int, dict | None]:
    request = urllib.request.Request(API_ROOT + path)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("User-Agent", USER_AGENT)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, None


def latest_release_version(token: str | None) -> str:
    status, payload = api_get("/releases/latest", token)
    if status != 200 or not payload:
        raise SystemExit(f"cannot query the latest libvips release (HTTP {status})")
    return str(payload["tag_name"]).lstrip("v")


def release_exists(version: str, token: str | None) -> bool:
    status, _ = api_get(f"/releases/tags/v{version}", token)
    return status == 200


def tarball_sha512(version: str) -> str:
    url = TARBALL_URL.format(version=version)
    digest = hashlib.sha512()
    with urllib.request.urlopen(url, timeout=600) as response:
        for chunk in iter(lambda: response.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def as_bool(value: str | None, default: bool) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--github-output", help="file to append GitHub Actions outputs to")
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    event = (os.environ.get("EVENT_NAME") or "workflow_dispatch").strip()
    ref_name = (os.environ.get("REF_NAME") or "").strip()
    requested = (os.environ.get("REQUESTED_VERSION") or "").strip().lstrip("v")
    force = as_bool(os.environ.get("FORCE"), False)

    if event == "push" and ref_name.startswith("v"):
        version = ref_name[1:]
        publish = True
    elif requested:
        version = requested
        publish = as_bool(os.environ.get("PUBLISH_INPUT"), True)
    else:
        version = latest_release_version(token)
        publish = as_bool(os.environ.get("PUBLISH_INPUT"), True)

    if event == "pull_request":
        # Pull requests only prove that the pipeline still works: never publish.
        publish = False

    if not version or not version[0].isdigit():
        raise SystemExit(f"refusing to build suspicious version: {version!r}")

    sha512 = tarball_sha512(version)

    already_published = release_exists(version, token)
    build = True
    if already_published and not force and event != "pull_request":
        build = False

    platforms_input = (os.environ.get("PLATFORMS_INPUT") or "all").strip().lower()
    if platforms_input in ("", "all", "*"):
        selected = list(PLATFORM_MATRIX)
    else:
        selected = [p.strip() for p in platforms_input.split(",") if p.strip()]
    unknown = [p for p in selected if p not in PLATFORM_MATRIX]
    if not selected or unknown:
        raise SystemExit(f"unknown platform selection: {platforms_input!r}")

    outputs = {
        "version": version,
        "sha512": sha512,
        "build": "true" if build else "false",
        "publish": "true" if publish else "false",
        "build_windows": "true" if "windows" in selected else "false",
        "build_linux": "true" if "linux" in selected else "false",
    }

    for key, value in outputs.items():
        print(f"{key}={value}")

    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as handle:
            for key, value in outputs.items():
                handle.write(f"{key}={value}\n")

    print(
        f"\nlibvips {version}: platforms={','.join(selected)} "
        f"build={'yes' if build else 'no (release exists)'} "
        f"publish={'yes' if publish else 'no'}",
        file=sys.stderr,
    )
    if not build:
        print(
            "Nothing to do: a release for this version already exists "
            "(use the 'force' input to rebuild anyway).",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
