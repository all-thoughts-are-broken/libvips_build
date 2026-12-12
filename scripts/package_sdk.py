#!/usr/bin/env python3
"""Turn a vcpkg static install tree into a self-contained CMake package.

Input  : vcpkg_installed/<triplet>/  (headers, .lib files, licences)
Output : <stage>/libvips-<ver>-windows-<arch>-msvc-static/
             include/...                      merged public headers
             lib/*.lib                        static libraries
             lib/cmake/libvips/*.cmake        package config + imported targets
             share/licenses/*.txt             third-party licence texts
             README.md, VERSION.txt
         <out>/<name>.zip, .sha256, RELEASE_NOTES.md, meta.json

The generated CMake config is what makes this package usable at all: upstream
libvips installs pkg-config files only, and those are not usable for a static
MSVC build (they do not even list the codec libraries).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CMAKE_TEMPLATES = REPO_ROOT / "cmake"

ARCH_BY_TRIPLET = {
    "x64-windows-static": "x64",
    "arm64-windows-static": "arm64",
    "x86-windows-static": "x86",
}

# Import libraries from the Windows SDK that the static stack needs.  A few
# extra entries are harmless: link.exe ignores libraries nothing references.
SYSTEM_LIBS = [
    "advapi32",
    "bcrypt",
    "comdlg32",
    "crypt32",
    "dbghelp",
    "dnsapi",
    "gdi32",
    "imm32",
    "iphlpapi",
    "kernel32",
    "mfuuid",
    "ntdll",
    "ole32",
    "oleaut32",
    "psapi",
    "rpcrt4",
    "secur32",
    "setupapi",
    "shell32",
    "shlwapi",
    "user32",
    "userenv",
    "uuid",
    "version",
    "winmm",
    "wldap32",
    "ws2_32",
    "wsock32",
]

# Macros that switch GLib/Cairo headers from __declspec(dllimport) to plain
# extern declarations when the libraries are linked statically.  They are
# harmless when a header does not use them.
STATIC_DEFINES = [
    "G_STATIC_COMPILATION",
    "GLIB_STATIC_COMPILATION",
    "GOBJECT_STATIC_COMPILATION",
    "GIO_STATIC_COMPILATION",
    "GMODULE_STATIC_COMPILATION",
    "CAIRO_WIN32_STATIC_BUILD",
]

REQUIRED_HEADERS = [
    "vips/vips.h",
    "vips/version.h",
    "glib.h",
    "glib-object.h",
]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render(template: Path, replacements: dict[str, str]) -> str:
    text = template.read_text(encoding="utf-8")
    for needle, value in replacements.items():
        if needle not in text:
            raise SystemExit(f"{template}: placeholder {needle} not found")
        text = text.replace(needle, value)
    return text


def collect_static_libs(installed: Path) -> list[Path]:
    libs: list[Path] = []
    for directory in (installed / "lib", installed / "lib" / "manual-link"):
        if directory.is_dir():
            libs.extend(sorted(p for p in directory.glob("*.lib") if p.is_file()))
    return libs


def collect_include_dirs(installed: Path) -> list[str]:
    candidates = ["include", "include/glib-2.0"]
    for glibconfig in installed.rglob("glibconfig.h"):
        rel = glibconfig.parent.relative_to(installed).as_posix()
        if rel not in candidates:
            candidates.append(rel)
    existing = [rel for rel in candidates if (installed / rel).is_dir()]
    return existing


def collect_pc_defines(installed: Path) -> list[str]:
    """Pick up -D flags that dependency .pc files want consumers to have."""
    defines: list[str] = []
    pkgconfig = installed / "lib" / "pkgconfig"
    if not pkgconfig.is_dir():
        return defines
    for pc_file in sorted(pkgconfig.glob("*.pc")):
        for line in pc_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith(("Cflags:", "Cflags.private:")):
                continue
            for token in line.split(":", 1)[1].split():
                if token.startswith("-D") and len(token) > 2:
                    defines.append(token[2:])
    return defines


def load_exclusions(path: Path) -> set[str]:
    names: set[str] = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                names.add(line.lower())
    return names


def indent(lines: list[str], prefix: str = "  ") -> str:
    return "\n".join(f"{prefix}{line}" for line in lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--installed", required=True, help="vcpkg_installed/<triplet>")
    parser.add_argument("--version", required=True, help="libvips version, e.g. 8.19.0")
    parser.add_argument("--triplet", default="x64-windows-static")
    parser.add_argument("--out", default="dist", help="directory for zip/sha256/notes")
    parser.add_argument("--stage", default="stage", help="directory for the unpacked SDK")
    parser.add_argument(
        "--exclude-libs",
        default=str(REPO_ROOT / "packaging" / "exclude-libs.txt"),
        help="optional newline-separated list of library basenames to leave out",
    )
    parser.add_argument("--variant", default="", help="optional suffix, e.g. 'full'")
    args = parser.parse_args()

    installed = Path(args.installed).resolve()
    if not installed.is_dir():
        raise SystemExit(f"installed tree not found: {installed}")

    version = args.version.strip().lstrip("v")
    major, minor, patch = (version.split(".") + ["0", "0"])[:3]
    arch = ARCH_BY_TRIPLET.get(args.triplet, args.triplet.split("-")[0])

    name = f"libvips-{version}-windows-{arch}-msvc-static"
    if args.variant:
        name += f"-{args.variant}"

    out_dir = Path(args.out).resolve()
    stage_dir = Path(args.stage).resolve()
    sdk = stage_dir / name

    if sdk.exists():
        shutil.rmtree(sdk)
    sdk.mkdir(parents=True)

    # --- headers -----------------------------------------------------------
    headers_src = installed / "include"
    if not headers_src.is_dir():
        raise SystemExit(f"no include/ directory in {installed}")
    shutil.copytree(headers_src, sdk / "include")
    for header in REQUIRED_HEADERS:
        if not (sdk / "include" / header).is_file():
            raise SystemExit(f"missing required header after copy: include/{header}")

    # --- static libraries --------------------------------------------------
    lib_dir = sdk / "lib"
    lib_dir.mkdir()
    exclusions = load_exclusions(Path(args.exclude_libs))
    # vips / vips-cpp are always shipped, but exposed as separate targets and
    # therefore never part of the transitive link list.
    own_targets = {"vips", "vips-cpp"}
    shipped: list[Path] = []
    for lib in collect_static_libs(installed):
        if lib.stem.lower() in exclusions:
            print(f"  skipping excluded library: {lib.name}")
            continue
        shutil.copy2(lib, lib_dir / lib.name)
        if lib.stem.lower() not in own_targets:
            shipped.append(lib)

    for required in ("vips.lib",):
        if not (lib_dir / required).is_file():
            raise SystemExit(f"missing {required} in {installed}/lib")
    has_cpp = (lib_dir / "vips-cpp.lib").is_file()

    # --- licences ----------------------------------------------------------
    licences_dir = sdk / "share" / "licenses"
    licences_dir.mkdir(parents=True)
    share = installed / "share"
    if share.is_dir():
        for copyright_file in sorted(share.glob("*/copyright")):
            port = copyright_file.parent.name
            shutil.copy2(copyright_file, licences_dir / f"{port}.txt")

    # --- CMake package -----------------------------------------------------
    include_dirs = collect_include_dirs(installed)
    defines: list[str] = []
    for define in STATIC_DEFINES + collect_pc_defines(installed):
        if define not in defines:
            defines.append(define)

    link_items = [f'"${{_libvips_prefix}}/lib/{lib.name}"' for lib in shipped]
    link_items += [f'"{lib}"' for lib in SYSTEM_LIBS]

    include_lines = [f'"${{_libvips_prefix}}/{rel}"' for rel in include_dirs]

    if has_cpp:
        cpp_target = "\n".join(
            [
                "add_library(libvips::vips-cpp STATIC IMPORTED)",
                "set_target_properties(libvips::vips-cpp PROPERTIES",
                '  IMPORTED_CONFIGURATIONS "RELEASE"',
                '  IMPORTED_LOCATION_RELEASE "${_libvips_prefix}/lib/vips-cpp.lib"',
                '  MAP_IMPORTED_CONFIG_DEBUG "RELEASE"',
                '  MAP_IMPORTED_CONFIG_RELWITHDEBINFO "RELEASE"',
                '  MAP_IMPORTED_CONFIG_MINSIZEREL "RELEASE"',
                '  IMPORTED_LINK_INTERFACE_LANGUAGES "CXX"',
                '  INTERFACE_INCLUDE_DIRECTORIES "${_libvips_include_dirs}"',
                f'  INTERFACE_COMPILE_DEFINITIONS "{";".join(defines)}"',
                '  INTERFACE_LINK_LIBRARIES "libvips::vips"',
                ")",
            ]
        )
    else:
        cpp_target = "# (this package was built without the C++ API)"

    cmake_dir = lib_dir / "cmake" / "libvips"
    cmake_dir.mkdir(parents=True)
    targets = render(
        CMAKE_TEMPLATES / "libvipsTargets.cmake.in",
        {
            "@VERSION@": version,
            "@INCLUDE_DIRS@": indent(include_lines),
            "@LIBRARIES@": indent(link_items),
            "@DEFINITIONS@": ";".join(defines),
            "@CPP_TARGET@": cpp_target,
        },
    )
    (cmake_dir / "libvipsTargets.cmake").write_text(targets, encoding="utf-8", newline="\n")

    config = render(
        CMAKE_TEMPLATES / "libvipsConfig.cmake.in",
        {
            "@VERSION@": version,
            "@MAJOR@": major,
            "@MINOR@": minor,
            "@PATCH@": patch,
        },
    )
    (cmake_dir / "libvipsConfig.cmake").write_text(config, encoding="utf-8", newline="\n")

    version_file = render(
        CMAKE_TEMPLATES / "libvipsConfigVersion.cmake.in",
        {"@VERSION@": version, "@MAJOR@": major},
    )
    (cmake_dir / "libvipsConfigVersion.cmake").write_text(
        version_file, encoding="utf-8", newline="\n"
    )

    # --- documentation -----------------------------------------------------
    (sdk / "VERSION.txt").write_text(f"{version}\n", encoding="utf-8")
    (sdk / "README.md").write_text(sdk_readme(name, version, arch, has_cpp), encoding="utf-8")

    # --- archive -----------------------------------------------------------
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"{name}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(sdk.rglob("*")):
            if path.is_file():
                bundle.write(path, arcname=f"{name}/{path.relative_to(sdk).as_posix()}")

    digest = sha256_of(archive)
    (out_dir / f"{name}.zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")

    meta = {
        "version": version,
        "triplet": args.triplet,
        "arch": arch,
        "variant": args.variant,
        "sdk_dir": str(sdk),
        "archive": str(archive),
        "sha256": digest,
        "size_bytes": archive.stat().st_size,
        "libs": [lib.name for lib in shipped],
        "system_libs": SYSTEM_LIBS,
        "defines": defines,
        "include_dirs": include_dirs,
        "has_cpp": has_cpp,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (out_dir / "RELEASE_NOTES.md").write_text(release_notes(meta, name), encoding="utf-8")

    print(f"SDK   : {sdk}")
    print(f"zip   : {archive} ({archive.stat().st_size / 1e6:.1f} MB)")
    print(f"sha256: {digest}")
    print(f"libs  : {len(shipped)} static libraries + {len(SYSTEM_LIBS)} system import libraries")
    print(f"defs  : {';'.join(defines)}")
    return 0


def sdk_readme(name: str, version: str, arch: str, has_cpp: bool) -> str:
    cpp_line = (
        "  target_link_libraries(app PRIVATE libvips::vips-cpp)   # C++ API\n"
        if has_cpp
        else ""
    )
    return f"""# libvips {version} -- static MSVC SDK ({arch})

Self-contained, fully static build of libvips. No DLLs, no VC++ redistributable,
no third-party runtime files: link and ship a single .exe.

## 中文

这是一个**完全静态**的 libvips：所有依赖（glib/gobject、libjpeg-turbo、libpng、
libtiff、libwebp、lcms2、libexif、zlib、expat 等）都已编成 .lib，MSVC 运行库
也是 `/MT` 静态链接。最终产物不需要任何 DLL，也不需要安装 VC++ 运行库。

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
# 必须使用静态运行库，否则链接会报 LNK2038
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

find_package(libvips CONFIG REQUIRED)          # 本目录加入 CMAKE_PREFIX_PATH
add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)
{cpp_line}```

## English

This is a **fully static** libvips: every dependency (glib/gobject, libjpeg-turbo,
libpng, libtiff, libwebp, lcms2, libexif, zlib, expat, ...) is a static .lib and the
MSVC runtime is linked statically (`/MT`). The resulting binary needs no DLLs and no
VC++ redistributable.

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
# /MT is mandatory, otherwise the link fails with LNK2038
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

find_package(libvips CONFIG REQUIRED)          # add this directory to CMAKE_PREFIX_PATH
add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)
{cpp_line}```

Layout:

| Path | Contents |
| --- | --- |
| `include/` | public headers (libvips + all dependencies) |
| `lib/*.lib` | static libraries |
| `lib/cmake/libvips/` | `libvipsConfig.cmake`, imported targets |
| `share/licenses/` | licence texts of every bundled component |

Only the Release build is provided; Debug consumers map to it automatically
(`MAP_IMPORTED_CONFIG_DEBUG`).  Keep using `/MT` even in Debug builds.
"""


def release_notes(meta: dict, name: str) -> str:
    return f"""# libvips {meta['version']} — Windows {meta['arch']}, MSVC, fully static

Self-contained static libvips for MSVC, built from the official
`libvips/libvips` v{meta['version']} release tarball.

## Asset

| | |
| --- | --- |
| File | `{name}.zip` |
| Size | {meta['size_bytes'] / 1e6:.1f} MB |
| SHA256 | `{meta['sha256']}` |
| Triplet | `{meta['triplet']}` (static CRT, `/MT`) |
| C++ API | {'yes' if meta['has_cpp'] else 'no'} |

## What "static" means here

* every dependency is a static library (`{len(meta['libs'])}` of them);
* the MSVC runtime is linked statically (`/MT`) — no `VCRUNTIME140.dll`,
  no `MSVCP140.dll`, no `ucrtbase.dll` dependency;
* the package contains no `.dll` files at all.

CI proves it on every build: a consumer program is compiled against this SDK,
linked, executed, and its import table is checked with `dumpbin /dependents`.
Only Windows system DLLs may appear.

## Usage

```cmake
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
find_package(libvips CONFIG REQUIRED)
target_link_libraries(app PRIVATE libvips::vips)      # or libvips::vips-cpp
```

## Licence

libvips is LGPL-2.1-or-later; the bundled dependencies keep their own licences
(see `share/licenses/`).  **Static linking LGPL code makes your binary a
derivative work**: you must allow relinking against a modified libvips, e.g. by
shipping object files or by using dynamic linking.  Do your own due diligence.
"""


if __name__ == "__main__":
    sys.exit(main())
