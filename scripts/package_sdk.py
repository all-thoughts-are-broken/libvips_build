#!/usr/bin/env python3
"""Turn a vcpkg static install tree into a self-contained CMake package.

Input  : vcpkg_installed/<triplet>/  (headers, static libs, licences)
Output : <stage>/libvips-<ver>-<platform>-<arch>-<toolchain>-static/
             include/...                      merged public headers
             lib/*.a | lib/*.lib              static libraries
             lib/cmake/libvips/*.cmake        package config + imported targets
             share/licenses/*.txt             third-party licence texts
             README.md, VERSION.txt
         <out>/<name>.zip | .tar.gz, plus .sha256, RELEASE_NOTES.md, meta.json

The generated CMake config is what makes this package usable at all: upstream
libvips installs pkg-config files only, and those are not usable for a static
build (they do not even list the codec libraries).

Platform differences handled here:
  * Windows: .lib files, /MT static CRT, needs the static-compilation macros
    for GLib/Cairo and a pile of Windows system import libraries.
  * Linux:   .a files, archives wrapped in --start-group/--end-group because
    GNU ld resolves symbols in order, plus -pthread and libm/libdl/librt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CMAKE_TEMPLATES = REPO_ROOT / "cmake"

# triplet -> (platform, arch, toolchain)
TRIPLETS = {
    "x64-windows-static": ("windows", "x64", "msvc"),
    "arm64-windows-static": ("windows", "arm64", "msvc"),
    "x86-windows-static": ("windows", "x86", "msvc"),
    "x64-linux": ("linux", "x64", "gcc"),
    "arm64-linux": ("linux", "arm64", "gcc"),
}

# Windows SDK import libraries needed by the static stack.  A few extra entries
# are harmless: link.exe ignores libraries nothing references.
SYSTEM_LIBS_WINDOWS = [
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

# System libraries every Linux build of this stack needs.  Listed after the
# archive group; libc/libstdc++ come from the compiler driver.
SYSTEM_LIBS_LINUX = ["m", "pthread", "dl", "rt"]

# Macros that switch GLib/Cairo headers from __declspec(dllimport) to plain
# extern declarations when the libraries are linked statically.  They are
# harmless when a header does not use them.
STATIC_DEFINES_WINDOWS = [
    "G_STATIC_COMPILATION",
    "GLIB_STATIC_COMPILATION",
    "GOBJECT_STATIC_COMPILATION",
    "GIO_STATIC_COMPILATION",
    "GMODULE_STATIC_COMPILATION",
    "CAIRO_WIN32_STATIC_BUILD",
]

PLATFORMS = {
    "windows": {
        "lib_suffix": ".lib",
        "system_libs": SYSTEM_LIBS_WINDOWS,
        "defines": STATIC_DEFINES_WINDOWS,
        "extra_properties": [],
        "archive": "zip",
        "group_archives": False,
    },
    "linux": {
        "lib_suffix": ".a",
        "system_libs": SYSTEM_LIBS_LINUX,
        "defines": [],
        "extra_properties": [
            '  INTERFACE_COMPILE_OPTIONS "-pthread"',
            '  INTERFACE_LINK_OPTIONS "-pthread"',
        ],
        "archive": "tgz",
        "group_archives": True,
    },
}

REQUIRED_HEADERS = ["vips/vips.h", "vips/version.h", "glib.h", "glib-object.h"]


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


def library_key(path: Path) -> str:
    """libglib-2.0.a -> glib-2.0, vips.lib -> vips."""
    name = path.name
    for suffix in (".lib", ".a"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    if name.startswith("lib"):
        name = name[3:]
    return name.lower()


def collect_static_libs(installed: Path, suffix: str) -> list[Path]:
    libs: list[Path] = []
    for directory in (installed / "lib", installed / "lib" / "manual-link"):
        if directory.is_dir():
            libs.extend(sorted(p for p in directory.glob(f"*{suffix}") if p.is_file()))
    return libs


def collect_include_dirs(installed: Path) -> list[str]:
    candidates = ["include", "include/glib-2.0"]
    for glibconfig in installed.rglob("glibconfig.h"):
        rel = glibconfig.parent.relative_to(installed).as_posix()
        if rel not in candidates:
            candidates.append(rel)
    return [rel for rel in candidates if (installed / rel).is_dir()]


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
    # Windows 控制台默认不是 UTF-8（cp1252），直接 print 中文会抛 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser()
    parser.add_argument("--installed", required=True, help="vcpkg_installed/<triplet>")
    parser.add_argument("--version", required=True, help="libvips version, e.g. 8.19.0")
    parser.add_argument("--triplet", default="x64-windows-static")
    parser.add_argument("--platform", choices=sorted(PLATFORMS), help="override the triplet's platform")
    parser.add_argument("--out", default="dist", help="directory for the archive and metadata")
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

    platform, arch, toolchain = TRIPLETS.get(
        args.triplet, (args.triplet.split("-")[0], "x64", "unknown")
    )
    if args.platform:
        platform = args.platform
    if platform not in PLATFORMS:
        raise SystemExit(f"unsupported platform: {platform}")

    spec = PLATFORMS[platform]
    version = args.version.strip().lstrip("v")
    major, minor, patch = (version.split(".") + ["0", "0"])[:3]

    name = f"libvips-{version}-{platform}-{arch}-{toolchain}-static"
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

    include_dirs = collect_include_dirs(installed)
    # Extra header roots such as lib/glib-2.0/include (where glibconfig.h lives)
    # must travel with the package at the same relative path the config uses.
    for rel in include_dirs:
        if rel.startswith("include"):
            continue
        shutil.copytree(installed / rel, sdk / rel, dirs_exist_ok=True)

    for header in REQUIRED_HEADERS:
        if not any((sdk / rel / header).is_file() for rel in include_dirs):
            raise SystemExit(
                f"missing required header {header} in any of: {', '.join(include_dirs)}"
            )

    # --- static libraries --------------------------------------------------
    lib_dir = sdk / "lib"
    lib_dir.mkdir(exist_ok=True)
    exclusions = load_exclusions(Path(args.exclude_libs))
    # vips / vips-cpp are always shipped, but exposed as separate targets and
    # therefore never part of the transitive link list.
    own_targets = {"vips", "vips-cpp"}
    shipped: list[Path] = []
    for lib in collect_static_libs(installed, spec["lib_suffix"]):
        key = library_key(lib)
        if key in exclusions:
            print(f"  skipping excluded library: {lib.name}")
            continue
        shutil.copy2(lib, lib_dir / lib.name)
        if key not in own_targets:
            shipped.append(lib)

    vips_lib_name = next(
        (p.name for p in lib_dir.iterdir() if library_key(p) == "vips"), None
    )
    if vips_lib_name is None:
        raise SystemExit(f"missing the libvips library in {installed}/lib")
    cpp_lib_name = next(
        (p.name for p in lib_dir.iterdir() if library_key(p) == "vips-cpp"), None
    )
    has_cpp = cpp_lib_name is not None

    # --- licences ----------------------------------------------------------
    licences_dir = sdk / "share" / "licenses"
    licences_dir.mkdir(parents=True)
    share = installed / "share"
    if share.is_dir():
        for copyright_file in sorted(share.glob("*/copyright")):
            port = copyright_file.parent.name
            shutil.copy2(copyright_file, licences_dir / f"{port}.txt")

    # --- CMake package -----------------------------------------------------
    defines: list[str] = []
    for define in spec["defines"] + collect_pc_defines(installed):
        if define not in defines:
            defines.append(define)

    archive_paths = [f'"${{_libvips_prefix}}/lib/{lib.name}"' for lib in shipped]
    system = [f'"{lib}"' for lib in spec["system_libs"]]
    if spec["group_archives"]:
        # GNU ld resolves archives in order and static libraries are heavily
        # interdependent, so let it rescan the whole set.
        link_items = ['"-Wl,--start-group"'] + archive_paths + ['"-Wl,--end-group"'] + system
    else:
        link_items = archive_paths + system

    include_lines = [f'"${{_libvips_prefix}}/{rel}"' for rel in include_dirs]

    if has_cpp:
        cpp_target = "\n".join(
            [
                "add_library(libvips::vips-cpp STATIC IMPORTED)",
                "set_target_properties(libvips::vips-cpp PROPERTIES",
                '  IMPORTED_CONFIGURATIONS "RELEASE"',
                f'  IMPORTED_LOCATION_RELEASE "${{_libvips_prefix}}/lib/{cpp_lib_name}"',
                '  MAP_IMPORTED_CONFIG_DEBUG "RELEASE"',
                '  MAP_IMPORTED_CONFIG_RELWITHDEBINFO "RELEASE"',
                '  MAP_IMPORTED_CONFIG_MINSIZEREL "RELEASE"',
                '  IMPORTED_LINK_INTERFACE_LANGUAGES "CXX"',
                '  INTERFACE_INCLUDE_DIRECTORIES "${_libvips_include_dirs}"',
                f'  INTERFACE_COMPILE_DEFINITIONS "{";".join(defines)}"',
                '  INTERFACE_LINK_LIBRARIES "libvips::vips"',
                *spec["extra_properties"],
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
            "@PLATFORM@": platform,
            "@VIPS_LIB@": vips_lib_name,
            "@INCLUDE_DIRS@": indent(include_lines),
            "@LIBRARIES@": indent(link_items),
            "@DEFINITIONS@": ";".join(defines),
            "@EXTRA_PROPERTIES@": "".join(
                f"\n{line}" for line in spec["extra_properties"]
            ),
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
            "@PLATFORM@": platform,
            "@VIPS_LIB@": vips_lib_name,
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
    (sdk / "README.md").write_text(
        sdk_readme(name, version, platform, arch, has_cpp, vips_lib_name, cpp_lib_name),
        encoding="utf-8",
    )

    # --- SIMD 断言 ---------------------------------------------------------
    # libjpeg-turbo 的 SIMD 汇编要靠 nasm 编译。缺 nasm 时端口会**静默退化成纯 C**，
    # 解码/编码慢 2~3 倍。这里直接检查静态库里有没有 jsimd_ 符号，防止再次静默退化。
    jpeg_libs = [p for p in shipped if p.name.lower() in ("jpeg.lib", "libjpeg.a")]
    if jpeg_libs:
        blob = jpeg_libs[0].read_bytes()
        if b"jsimd_" not in blob:
            raise SystemExit(
                f"{jpeg_libs[0].name} 里找不到 jsimd_ 符号：libjpeg-turbo 没编 SIMD，"
                "解码/编码会慢 2~3 倍。构建环境请确认装了 nasm。"
            )
        print("  SIMD: libjpeg-turbo 含 SIMD 实现 ✅")

    # --- sanity checks -----------------------------------------------------
    # A published SDK must not point back at the machine that built it, and it
    # must not smuggle in a shared library.
    build_root = str(installed).replace("\\", "/").lower()
    for generated in cmake_dir.glob("*.cmake"):
        text = generated.read_text(encoding="utf-8").replace("\\", "/").lower()
        if build_root in text:
            raise SystemExit(f"{generated.name} leaks the build-machine path {installed}")
    for pattern in ("*.dll", "*.so", "*.so.*"):
        leaked = sorted(sdk.rglob(pattern))
        if leaked:
            raise SystemExit(f"shared library leaked into the package: {leaked[0]}")

    # --- archive -----------------------------------------------------------
    out_dir.mkdir(parents=True, exist_ok=True)
    if spec["archive"] == "zip":
        archive = out_dir / f"{name}.zip"
        if archive.exists():
            archive.unlink()
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
            for path in sorted(sdk.rglob("*")):
                if path.is_file():
                    bundle.write(path, arcname=f"{name}/{path.relative_to(sdk).as_posix()}")
    else:
        archive = out_dir / f"{name}.tar.gz"
        if archive.exists():
            archive.unlink()
        with tarfile.open(archive, "w:gz") as bundle:
            for path in sorted(sdk.rglob("*")):
                if path.is_file():
                    bundle.add(path, arcname=f"{name}/{path.relative_to(sdk).as_posix()}")

    digest = sha256_of(archive)
    (out_dir / f"{archive.name}.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )

    meta = {
        "version": version,
        "platform": platform,
        "arch": arch,
        "toolchain": toolchain,
        "triplet": args.triplet,
        "variant": args.variant,
        "sdk_dir": str(sdk),
        "archive": str(archive),
        "sha256": digest,
        "size_bytes": archive.stat().st_size,
        "libs": [lib.name for lib in shipped],
        "system_libs": spec["system_libs"],
        "defines": defines,
        "include_dirs": include_dirs,
        "has_cpp": has_cpp,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (out_dir / "RELEASE_NOTES.md").write_text(release_notes(meta, name), encoding="utf-8")

    print(f"SDK   : {sdk}")
    print(f"archive: {archive} ({archive.stat().st_size / 1e6:.1f} MB)")
    print(f"sha256: {digest}")
    print(f"libs  : {len(shipped)} static libraries + {len(spec['system_libs'])} system libraries")
    if defines:
        print(f"defs  : {';'.join(defines)}")
    return 0


def sdk_readme(
    name: str,
    version: str,
    platform: str,
    arch: str,
    has_cpp: bool,
    vips_lib: str,
    cpp_lib: str | None,
) -> str:
    cpp_line = (
        f"  target_link_libraries(app PRIVATE libvips::vips-cpp)   # C++ API\n"
        if has_cpp
        else ""
    )
    if platform == "windows":
        runtime_cmake = (
            "if(POLICY CMP0091)\n"
            "  cmake_policy(SET CMP0091 NEW)\n"
            "endif()\n"
            "# /MT is mandatory: this SDK was built with the static CRT\n"
            'set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")\n'
        )
        runtime_zh = (
            "MSVC 运行库是 `/MT` 静态链接。最终产物不需要任何 DLL，也不需要安装 VC++ 运行库。\n"
            "**消费方必须同样使用 `/MT`**，否则链接会报 LNK2038。"
        )
        runtime_en = (
            "The MSVC runtime is linked statically (`/MT`). The resulting binary needs no DLLs\n"
            "and no VC++ redistributable. **Consumers must also use `/MT`**, otherwise the link\n"
            "fails with LNK2038."
        )
        toolchain_note_zh = ""
        toolchain_note_en = ""
    else:
        runtime_cmake = ""
        runtime_zh = (
            "所有依赖都是静态 `.a`。想要**完全静态**的可执行文件（不依赖 glibc/libstdc++），\n"
            "在链接时加 `-static`；本包的 CI 就是这么验证的。"
        )
        runtime_en = (
            "Every dependency is a static `.a`. For a **fully static** executable (no glibc /\n"
            "libstdc++ dependency at runtime) link with `-static` — that is exactly how CI\n"
            "verifies this package."
        )
        toolchain_note_zh = (
            "静态库在 Debian 12 容器里编译（glibc 2.36，GCC 12），因此在 glibc ≥ 2.36 的发行版上\n"
            "可以直接链接（Debian 12+、Ubuntu 22.04+、Deepin 23、RHEL 9 不行）。更老的发行版要么\n"
            "用 `-static` 彻底静态链接，要么在更老的容器里自行重建。\n"
        )
        toolchain_note_en = (
            "The archives were built in a Debian 12 container (glibc 2.36, GCC 12), so they link\n"
            "directly on distributions with glibc >= 2.36 (Debian 12+, Ubuntu 22.04+, Deepin 23;\n"
            "not RHEL 9).  Older systems should link with `-static`, or rebuild in an older image.\n"
        )

    return f"""# libvips {version} — {platform}/{arch} static SDK

Self-contained, fully static build of libvips.

## 中文

这是一个**完全静态**的 libvips：所有依赖（glib/gobject、libjpeg-turbo、libpng、
libtiff、libwebp、lcms2、libexif、zlib、expat 等）都已编成静态库。
{runtime_zh}
{toolchain_note_zh}
```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

{runtime_cmake}find_package(libvips CONFIG REQUIRED)          # 本目录加入 CMAKE_PREFIX_PATH
add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)
{cpp_line}```

## English

A **fully static** libvips: every dependency (glib/gobject, libjpeg-turbo, libpng,
libtiff, libwebp, lcms2, libexif, zlib, expat, ...) is a static library.
{runtime_en}
{toolchain_note_en}
```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

{runtime_cmake}find_package(libvips CONFIG REQUIRED)          # add this directory to CMAKE_PREFIX_PATH
add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)
{cpp_line}```

Layout:

| Path | Contents |
| --- | --- |
| `include/` | public headers (libvips + all dependencies) |
| `lib/` | static libraries (`{vips_lib}`{f", `{cpp_lib}`" if cpp_lib else ""}, ...) |
| `lib/cmake/libvips/` | `libvipsConfig.cmake`, imported targets |
| `share/licenses/` | licence texts of every bundled component |

Only the Release build is provided; Debug consumers map to it automatically
(`MAP_IMPORTED_CONFIG_DEBUG`).
"""


def release_notes(meta: dict, name: str) -> str:
    platform = meta["platform"]
    if platform == "windows":
        runtime = "MSVC runtime linked statically (`/MT`); no `VCRUNTIME140.dll`, no `MSVCP140.dll`, no `ucrtbase.dll`."
        check = "`dumpbin /dependents` on a consumer binary; only Windows system DLLs may appear."
        static_note = "the package contains no `.dll` files at all."
    else:
        runtime = "archives only; no `.so` files are shipped or required."
        check = "`ldd` and `file` on a consumer linked with `-static`: it must report a statically linked executable."
        static_note = "the package contains no `.so` files at all."

    return f"""# libvips {meta['version']} — {platform}/{meta['arch']}, {meta['toolchain']}, fully static

Self-contained static libvips for {platform}, built from the official
`libvips/libvips` v{meta['version']} release tarball with vcpkg.

## Asset

| | |
| --- | --- |
| File | `{name}.{'zip' if platform == 'windows' else 'tar.gz'}` |
| Size | {meta['size_bytes'] / 1e6:.1f} MB |
| SHA256 | `{meta['sha256']}` |
| Triplet | `{meta['triplet']}` |
| C++ API | {'yes' if meta['has_cpp'] else 'no'} |

## What "static" means here

* every dependency is a static library (`{len(meta['libs'])}` of them);
* {runtime}
* {static_note}

CI proves it on every build: a consumer program is compiled against this SDK,
linked, executed, and its dependencies are inspected — {check}

## Usage

```cmake
find_package(libvips CONFIG REQUIRED)
target_link_libraries(app PRIVATE libvips::vips)      # or libvips::vips-cpp
```

See `README.md` inside the archive for the full instructions (including the
`/MT` requirement on Windows and `-static` on Linux).

## Licence

libvips is LGPL-2.1-or-later; the bundled dependencies keep their own licences
(see `share/licenses/`).  **Static linking LGPL code makes your binary a
derivative work**: you must allow relinking against a modified libvips, e.g. by
shipping object files or by using dynamic linking.  Do your own due diligence.
"""


if __name__ == "__main__":
    sys.exit(main())
