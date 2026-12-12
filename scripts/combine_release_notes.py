#!/usr/bin/env python3
"""Combine the per-platform release notes of one release into a single file.

Usage: combine_release_notes.py <artifacts-dir> <version> <output-file>

<artifacts-dir> is expected to contain one subdirectory per platform, each with
meta.json and RELEASE_NOTES.md produced by scripts/package_sdk.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def archive_name(path: str) -> str:
    """Basename that works for both Windows and POSIX paths."""
    return str(path).replace("\\", "/").rsplit("/", 1)[-1]


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    artifacts, version, output = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])

    metas = []
    for meta_file in sorted(artifacts.glob("*/meta.json")):
        metas.append(json.loads(meta_file.read_text(encoding="utf-8")))

    lines = [
        f"# libvips {version} — static builds for Windows and Linux",
        "",
        f"Self-contained static libvips built from the official `libvips/libvips` "
        f"v{version} release tarball, packaged as a CMake SDK.",
        "",
        "| platform | archive | size | sha256 |",
        "| --- | --- | --- | --- |",
    ]
    for meta in metas:
        archive = archive_name(meta["archive"])
        lines.append(
            f"| {meta['platform']}/{meta['arch']} | `{archive}` | "
            f"{meta['size_bytes'] / 1e6:.1f} MB | `{meta['sha256'][:16]}…` |"
        )

    lines += [
        "",
        "Both packages are verified in CI on a clean runner: a consumer program is",
        "compiled against the SDK, linked, executed, and its dependencies are",
        "inspected (`dumpbin /dependents` on Windows, `ldd`/`file` on Linux).",
        "",
    ]

    for notes in sorted(artifacts.glob("*/RELEASE_NOTES.md")):
        lines += ["---", "", notes.read_text(encoding="utf-8").strip(), ""]

    output.write_text("\n".join(lines), encoding="utf-8")
    print(output.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
