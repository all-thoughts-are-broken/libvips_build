# libvips_build — 真正静态的 libvips（Windows MSVC + Linux GCC，CMake 包）

[![build](https://github.com/all-thoughts-are-broken/libvips_build/actions/workflows/build.yml/badge.svg)](https://github.com/all-thoughts-are-broken/libvips_build/actions/workflows/build.yml)

用 vcpkg 从 libvips 官方源码包构建**完全静态**的 libvips，产出标准 CMake 包：
`find_package(libvips)` 之后 `target_link_libraries(app PRIVATE libvips::vips)` 即可，
**不需要任何 DLL / .so，也不需要 VC++ 运行库**。

> 官方 libvips 只提供 MSYS2/MinGW 的共享库构建，既不支持 MSVC 静态库，也不生成 CMake config
> （源码包里连一个 `.cmake` 都没有）。这个仓库补的就是这块空白。

---

## 中文

### 这是什么

一个**构建脚本仓库**，不是 libvips 的 fork：

1. 自动发现上游最新 release（每天定时检查，也可手动指定版本）；
2. 用 vcpkg 把 libvips 及**全部依赖**编成静态库：
   - Windows：`x64-windows-static` triplet → `.lib` + `/MT` 静态 CRT
   - Linux：`x64-linux` triplet → `.a`
3. 打包成标准 CMake SDK（`include/` + 静态库 + `lib/cmake/libvips/*.cmake`）；
4. 在**全新机器**（GitHub Actions runner）上用这个 SDK 编译、链接、运行消费者程序，
   再用 `dumpbin /dependents`（Windows）或 `readelf`/`ldd`（Linux）断言没有任何第三方动态依赖；
5. 两个平台都通过后，发布同一个 GitHub Release。

上游发版 → 我们构建 → 我们发布，全程无人工。

### 下载

| 平台 | 资产 |
| --- | --- |
| Windows x64（MSVC，`/MT`） | `libvips-<版本>-windows-x64-msvc-static.zip` |
| Linux x64（GCC，`.a`） | `libvips-<版本>-linux-x64-gcc-static.tar.gz` |

见 [Releases](https://github.com/all-thoughts-are-broken/libvips_build/releases)。

### 用法

**Windows（MSVC）**

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()

# 关键：本包是 /MT 编的，消费方必须一致，否则 LNK2038
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

list(APPEND CMAKE_PREFIX_PATH "C:/sdk/libvips-8.19.0-windows-x64-msvc-static")
find_package(libvips CONFIG REQUIRED)

add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)       # C API
# target_link_libraries(app PRIVATE libvips::vips-cpp) # C++ API (vips8)
```

**Linux（GCC）**

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

list(APPEND CMAKE_PREFIX_PATH "/opt/libvips-8.19.0-linux-x64-gcc-static")
find_package(libvips CONFIG REQUIRED)

add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)

# 想要「连 glibc/libstdc++ 都不依赖」的完全静态可执行文件：
target_link_options(app PRIVATE -static)
```

`-static` 不是必须的：不加时你的程序会动态链接 glibc（正常做法），
但 libvips 及其所有依赖仍然是静态的。CI 里两种方式都验证过。

> **glibc 基线**：Linux 静态库在 **Debian 12 容器**（glibc 2.36 / GCC 12）里编译，
> 所以能在 glibc ≥ 2.36 的发行版上直接链接（Debian 12+、Ubuntu 22.04+、Deepin 23…）。
> RHEL 9（2.34）这类更老的系统请用 `-static` 生成完全静态的可执行文件，或自行在更老容器里重建。

### 包里有什么

```
libvips-<版本>-<平台>-<架构>-<工具链>-static/
├── include/                  libvips 及所有依赖的公开头文件（合并成一棵树）
├── lib/
│   ├── vips.lib / libvips.a          核心静态库
│   ├── vips-cpp.lib / libvips-cpp.a  C++ API 静态库
│   ├── glib-2.0…、jpeg…、png…         全部依赖的静态库（约 40 个）
│   └── cmake/libvips/
│       ├── libvipsConfig.cmake
│       ├── libvipsConfigVersion.cmake
│       └── libvipsTargets.cmake      ← imported target 定义
├── share/licenses/           每个组件的许可证原文
├── README.md
└── VERSION.txt
```

### 支持的格式

| 类别 | 能力 |
| --- | --- |
| JPEG | 读 / 写（libjpeg-turbo） |
| PNG | 读 / 写（libpng） |
| TIFF | 读 / 写（libtiff） |
| WebP | 读 / 写（libwebp） |
| GIF | **读**（内置 nsgif） |
| PPM/PGM/PBM、QOI、Radiance HDR | 读 / 写（内置） |
| Analyze 7.5 | 读（内置） |
| EXIF 元数据 | libexif |
| ICC 色彩管理 | lcms2 |
| 压缩 | zlib-ng、expat |

**不支持**：SVG（librsvg）、PDF（poppler/pdfium）、HEIF/AVIF（libheif）、JPEG XL、
OpenEXR、ImageMagick、OpenJPEG、FFT（fftw）。这些需要额外重量级依赖（FFTW 还是 GPL），
属于后续工作；需要某个就开 issue 或在 `vcpkg.json` 里加 feature 后自建。

### 静态性是怎么保证的

不是嘴上说说，每次构建都验证：

1. vcpkg 用静态 triplet（Windows `x64-windows-static` → `/MT`；Linux `x64-linux` → `.a`）；
2. 消费者程序**真实编译、链接、运行**，并通过 30+ 项断言（各编解码器是否真的链进来了、
   JPEG/PNG/WebP/TIFF 魔数、缩略图尺寸、`vips_resize` 结果……）；
3. Windows：`dumpbin /dependents` 解析导入表，命中
   `vcruntime*/msvcp*/ucrtbase/api-ms-win-crt-*/libvips*/glib*/jpeg*/png*/…` 任意一项即失败；
4. Linux：`readelf` 断言无 `PT_INTERP`、无 `NEEDED`（即完全静态），`ldd`/`file` 输出留档；
5. 断言 SDK 目录里**不存在任何 `.dll` / `.so`**。

### 构建环境

| 平台 | 环境 | 产物 |
| --- | --- | --- |
| Windows | `windows-latest`（VS 2022，MSVC 14.4x，`x64-windows-static`） | `.zip`，约 50 MB |
| Linux | `debian:bookworm` 容器（GCC 12，glibc 2.36，`x64-linux`） | `.tar.gz`，约 10 MB |

两个平台都是 **release-only** 构建（overlay triplet 里 `set(VCPKG_BUILD_TYPE release)`），
依赖版本由 vcpkg 提交 `5d4a3dc9`（标签 `2026.10.16`）锁定；libvips 本体则从上游对应版本的
源码包构建，哈希在 CI 里现场计算并与 vcpkg 端口核对。

### 已知限制

- **只有 Release**。Debug 配置通过 `MAP_IMPORTED_CONFIG_DEBUG` 映射到 Release 库，
  所以 Windows 上 Debug 构建请继续用 `/MT`（`MultiThreaded`，不是 `MultiThreadedDebug`）。
- 只提供 **x64**（Windows `x64-windows-static`、Linux `x64-linux`）。ARM64 需要加矩阵。
- Linux 静态库绑定构建环境 glibc：本包在 Debian 12（glibc 2.36）里构建，可链接于 glibc ≥ 2.36
  的系统；更老系统用 `-static`（完全静态，只受内核版本限制）。
- 静态链接 LGPL 的 libvips 会让你的可执行文件成为衍生作品，**需要满足 LGPL**：
  提供可重新链接的手段（附上目标文件，或改用动态链接）。请自行评估合规性。

### 自己构建

**Windows**（VS 2022 + CMake + Python 3）：

```powershell
python scripts/prepare_overlay.py --version 8.19.0 --sha512 <tarball 的 sha512>
git clone --depth 1 --branch 2026.10.16 https://github.com/microsoft/vcpkg.git C:\vcpkg
C:\vcpkg\bootstrap-vcpkg.bat -disableMetrics

$env:VCPKG_BINARY_SOURCES = "clear;files,$PWD\vcpkg-cache,readwrite"
C:\vcpkg\vcpkg.exe install --triplet x64-windows-static --overlay-ports="$PWD\overlay-ports"

python scripts/package_sdk.py --installed vcpkg_installed/x64-windows-static `
    --version 8.19.0 --triplet x64-windows-static
```

**Linux**：把 `bootstrap-vcpkg.bat` 换成 `bootstrap-vcpkg.sh`、triplet 换成 `x64-linux` 即可。

`sha512` 可以用 `scripts/plan_build.py` 自动算（它会下载上游 tarball）。

### 仓库结构

| 路径 | 作用 |
| --- | --- |
| `.github/workflows/build.yml` | 定时/手动/打标签触发：解析版本 → 两平台构建 → 打包 → 测试 → 发布 |
| `scripts/plan_build.py` | 决定构建哪个版本，算 tarball SHA512，判断是否已有 release |
| `scripts/prepare_overlay.py` | 用版本号 + 哈希生成 vcpkg overlay port |
| `scripts/package_sdk.py` | 把 vcpkg 安装树组装成 CMake 包并打 zip/tar.gz |
| `scripts/summary.py` | 把构建元数据写进 Actions 摘要 |
| `scripts/combine_release_notes.py` | 合并两平台的 release notes |
| `overlay-ports/libvips/` | libvips 的 vcpkg 端口模板（按上游版本动态实例化） |
| `cmake/*.cmake.in` | `libvipsConfig.cmake` / `libvipsTargets.cmake` 模板 |
| `tests/consumer/` | C 与 C++ 消费者程序，CI 里真实编译运行 |
| `tests/verify_static.ps1` | Windows：`dumpbin` 静态性断言 |
| `tests/verify_static.sh` | Linux：`readelf`/`ldd` 静态性断言 |
| `packaging/exclude-libs.txt` | 需要排除的静态库（默认空） |

### 版本策略

- Release tag 与上游一致：`v8.19.0`、`v8.19.1` …
- 每天 03:23（北京时间）检查上游；有新版本且尚未发布过就构建并发布；
- 手动补发/重建：Actions → build → Run workflow，填版本号并勾选 `force`。

---

## English

### What this is

A **build-script repository**, not a libvips fork:

1. discovers the latest upstream release (daily, or on demand);
2. builds libvips and *every* dependency as static libraries with vcpkg —
   `x64-windows-static` (`.lib`, `/MT`) on Windows, `x64-linux` (`.a`) on Linux;
3. packages the result as a standard CMake SDK (`include/`, static libraries,
   `lib/cmake/libvips/*.cmake`);
4. **proves it works on a clean machine**: CI compiles a consumer against the
   SDK, links it, runs it, then asserts with `dumpbin /dependents` (Windows) or
   `readelf`/`ldd` (Linux) that nothing third-party is linked dynamically;
5. publishes both packages in one GitHub release.

Upstream releases → we build → we release. No manual steps.

### Why it exists

Upstream libvips ships MSYS2/MinGW shared builds only: no MSVC static library
and no CMake package config at all (there is not a single `.cmake` file in the
release tarball). This project fills exactly that gap, for both platforms.

### Usage

Windows:

```cmake
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")  # mandatory
find_package(libvips CONFIG REQUIRED)
target_link_libraries(app PRIVATE libvips::vips)      # or libvips::vips-cpp
```

Linux:

```cmake
find_package(libvips CONFIG REQUIRED)
target_link_libraries(app PRIVATE libvips::vips)
target_link_options(app PRIVATE -static)   # optional: fully static executable
```

### Formats

JPEG, PNG, TIFF, WebP (read/write), GIF (**read**, bundled nsgif), PPM/QOI/HDR
(read/write), Analyze 7.5 (read), EXIF metadata, ICC profiles (lcms2), plus
zlib-ng and expat.

Not included: SVG (librsvg), PDF (poppler/pdfium), HEIF/AVIF, JPEG XL, OpenEXR,
ImageMagick, OpenJPEG, FFT (fftw — also GPL, deliberately excluded).

### How "static" is verified

Every build runs a consumer program that exercises each codec through the
in-memory API, then inspects the binary:

* Windows — `dumpbin /dependents` must show only Windows system DLLs;
* Linux — `readelf` must show no `PT_INTERP` and no `NEEDED` entries (the test
  binary is linked with `-static`).

The SDK is also asserted to contain zero `.dll`/`.so` files.

### Build environment

| Platform | Environment | Artefact |
| --- | --- | --- |
| Windows | `windows-latest` (VS 2022, MSVC 14.4x, `x64-windows-static`) | `.zip`, ~50 MB |
| Linux | `debian:bookworm` container (GCC 12, glibc 2.36, `x64-linux`) | `.tar.gz`, ~10 MB |

Both are release-only builds (`set(VCPKG_BUILD_TYPE release)` in an overlay
triplet).  Dependency versions are pinned by the vcpkg commit `5d4a3dc9`
(tag `2026.10.16`); libvips itself is built from the matching upstream release
tarball, whose hash is computed in CI and cross-checked against the vcpkg port.

### Limitations

- Release build only (Debug consumers are mapped to it — keep using `/MT`).
- x64 only.
- Linux archives were built in Debian 12 (glibc 2.36) and link on glibc >= 2.36
  systems; older distributions should use `-static` or rebuild.
- libvips is LGPL-2.1-or-later: static linking makes your binary a derivative
  work and requires you to allow relinking. Check your own compliance needs.

### Building it yourself

See the Chinese section — the commands are identical, swap the bootstrap script
and the triplet. Requirements: VS 2022 with the C++ workload (Windows) or a C/C++
toolchain plus autotools (Linux), CMake ≥ 3.20, Python 3.

---

## 中文文档

本仓库附带一份 libvips 中文手册（基于 8.19.0，示例都在本仓库发布的静态包上跑通）：

- 分章阅读：[docs/zh/README.md](docs/zh/README.md)
- 单文件版：[docs/zh/libvips-中文手册.md](docs/zh/libvips-中文手册.md)
- 重新生成单文件：`docs/zh/build-single.sh`

英文文档请以官方为准：<https://www.libvips.org/API/current/>。

## Licence

Build scripts: MIT (see [LICENSE](LICENSE)).
Produced binaries: libvips is LGPL-2.1-or-later, dependencies keep their own
licences — all texts are bundled in `share/licenses/` inside each archive.
