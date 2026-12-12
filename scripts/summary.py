#!/usr/bin/env python3
"""Append a short markdown summary of dist/meta.json to $GITHUB_STEP_SUMMARY."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def archive_name(path: str) -> str:
    """Basename that works for both Windows and POSIX paths."""
    return str(path).replace("\\", "/").rsplit("/", 1)[-1]


def main() -> int:
    meta_file = Path("dist/meta.json")
    if not meta_file.is_file():
        print("dist/meta.json not found", file=sys.stderr)
        return 1

    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    archive = archive_name(meta["archive"])

    lines = [
        f"### libvips {meta['version']} — {meta['platform']}/{meta['arch']} static SDK",
        "",
        "| key | value |",
        "| --- | --- |",
        f"| archive | `{archive}` |",
        f"| size | {meta['size_bytes'] / 1e6:.1f} MB |",
        f"| sha256 | `{meta['sha256']}` |",
        f"| triplet | `{meta['triplet']}` |",
        f"| static libraries | {len(meta['libs'])} |",
        f"| system libraries | {len(meta['system_libs'])} |",
        f"| C++ API | {meta['has_cpp']} |",
    ]
    if meta.get("defines"):
        lines += ["", f"compile definitions: `{';'.join(meta['defines'])}`"]
    lines += ["", f"include roots: `{', '.join(meta['include_dirs'])}`"]

    text = "\n".join(lines) + "\n"
    print(text)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
