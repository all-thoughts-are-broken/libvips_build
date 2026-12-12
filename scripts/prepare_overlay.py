#!/usr/bin/env python3
"""Materialise the overlay port for one specific libvips release.

Turns the checked-in templates
    overlay-ports/libvips/vcpkg.json.in
    overlay-ports/libvips/portfile.cmake.in
into the real files vcpkg needs, with the version and the source tarball hash
filled in.  Keeping the generated files out of git means the repository always
describes "build whatever upstream has", never a stale pinned copy.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA512_RE = re.compile(r"^[0-9a-f]{128}$")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True, help="libvips version, e.g. 8.19.0")
    parser.add_argument("--sha512", required=True, help="SHA512 of the upstream source tarball")
    parser.add_argument("--dir", default="overlay-ports/libvips")
    args = parser.parse_args()

    version = args.version.strip().lstrip("v")
    sha512 = args.sha512.strip().lower()

    if not VERSION_RE.match(version):
        raise SystemExit(f"bad version: {args.version!r} (expected something like 8.19.0)")
    if not SHA512_RE.match(sha512):
        raise SystemExit("bad sha512: expected 128 lowercase hex characters")

    directory = Path(args.dir)
    if not directory.is_dir():
        raise SystemExit(f"overlay port directory not found: {directory}")

    substitutions = {
        "vcpkg.json.in": ("vcpkg.json", {"@VERSION@": version}),
        "portfile.cmake.in": ("portfile.cmake", {"@SHA512@": sha512}),
    }

    for template_name, (output_name, replacements) in substitutions.items():
        template = directory / template_name
        if not template.is_file():
            raise SystemExit(f"missing template: {template}")
        text = template.read_text(encoding="utf-8")
        for needle, value in replacements.items():
            if needle not in text:
                raise SystemExit(f"{template}: placeholder {needle} not found")
            text = text.replace(needle, value)
        (directory / output_name).write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {directory / output_name}")

    print(f"overlay port ready: libvips {version} sha512={sha512[:16]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
