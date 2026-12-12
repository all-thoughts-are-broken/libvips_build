# libvips_build — 真正静态的 libvips（MSVC / CMake）

[![build](https://github.com/all-thoughts-are-broken/libvips_build/actions/workflows/build.yml/badge.svg)](https://github.com/all-thoughts-are-broken/libvips_build/actions/workflows/build.yml)

为 MSVC 提供**完全静态**的 libvips 分发包，形态是标准 CMake 包：`find_package(libvips)` 之后
`target_link_libraries(app PRIVATE libvips::vips)` 就能用，**不需要任何 DLL、不需要 VC++ 运行库**。

> 官方 libvips 只提供 MSYS2/MinGW 的共享库构建，既不支持 MSVC 静态库，也不生成 CMake config
> （源码包里连一个 `.cmake` 都没有）。这个仓库补的就是这块空白。

---

## 中文

### 这是什么

一个**构建脚本仓库**，不是 libvips 的 fork：

1. 自动发现上游最新 release（每天定时检查，也可手动指定版本）；
2. 用 vcpkg 的 `x64-windows-static` triplet 把 libvips 及其全部依赖编成静态库
   （`/MT`，静态 CRT）；
3. 打包成标准 CMake SDK（`include/` + `lib/*.lib` + `lib/cmake/libvips/*.cmake`）；
4. 在 CI 里用这个 SDK **真实编译、链接、运行**一个消费者程序，再用 `dumpbin /dependents`
   断言它只导入 Windows 系统 DLL；
5. 全部通过后发布 GitHub Release。

上游发版 → 我们构建 → 我们发布，全程无人工。

### 下载与使用

从 [Releases](https://github.com/all-thoughts-are-broken/libvips_build/releases) 下载
`libvips-<版本>-windows-x64-msvc-static.zip`，解压到任意目录，然后：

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
target_link_libraries(app PRIVATE libvips::vips)      # C API
# target_link_libraries(app PRIVATE libvips::vips-cpp) # C++ API (vips8)
```

命令行：

```bat
cmake -S . -B build -A x64 -DCMAKE_PREFIX_PATH=C:/sdk/libvips-8.19.0-windows-x64-msvc-static
cmake --build build --config Release
```

### 包里有什么

```
libvips-<版本>-windows-x64-msvc-static/
├── include/                  libvips 及所有依赖的公开头文件（合并成一棵树）
├── lib/
│   ├── vips.lib              核心静态库
│   ├── vips-cpp.lib          C++ API 静态库
│   ├── glib-2.0.lib …        全部依赖的静态库（约 40 个）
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

**不支持**：SVG（librsvg）、PDF（poppler/pdfium）、HEIF/AVIF（libheif）、JPEG XL、OpenEXR、
ImageMagick、OpenJPEG、FFT（fftw）。这些需要额外重量级依赖，属于后续工作；
如果你需要其中某个，开 issue 或在 `vcpkg.json` 里加 feature 后自建。

### 静态性是怎么保证的

不是嘴上说说，每次构建都验证：

1. `vcpkg` 用 `x64-windows-static` triplet（`VCPKG_CRT_LINKAGE=static` → `/MT`）；
2. 消费者程序强制 `CMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded`；
3. 程序**实际运行**并通过 30+ 项断言（各编解码器是否真的链进来了、JPEG/PNG/WebP/TIFF
   魔数、缩略图尺寸、`vips_resize` 结果……）；
4. `dumpbin /dependents` 解析导入表，命中
   `vcruntime*/msvcp*/ucrtbase/api-ms-win-crt-*/libvips*/glib*/jpeg*/png*/…` 任意一项即失败；
5. 断言 SDK 目录里**不存在任何 `.dll`**。

### 已知限制

- **只有 Release**。Debug 配置通过 `MAP_IMPORTED_CONFIG_DEBUG` 映射到 Release 库，
  所以 Debug 构建请继续用 `/MT`（`MultiThreaded`，不是 `MultiThreadedDebug`）。
- 只提供 **x64**（`windows-latest` + `x64-windows-static`）。ARM64 需要改 triplet 加矩阵。
- 静态链接 LGPL 的 libvips 会让你的可执行文件成为衍生作品，**需要满足 LGPL**：
  提供可重新链接的手段（附上目标文件，或改用动态链接）。请自行评估合规性。

### 自己构建

需要 Windows + Visual Studio 2022（C++ 工作负载）+ CMake + Python 3：

```powershell
python scripts/prepare_overlay.py --version 8.19.0 --sha512 <tarball 的 sha512>
git clone --depth 1 --branch 2026.10.16 https://github.com/microsoft/vcpkg.git C:\vcpkg
C:\vcpkg\bootstrap-vcpkg.bat -disableMetrics

$env:VCPKG_BINARY_SOURCES = "clear;files,$PWD\vcpkg-cache,readwrite"
C:\vcpkg\vcpkg.exe install --triplet x64-windows-static --overlay-ports="$PWD\overlay-ports"

python scripts/package_sdk.py --installed vcpkg_installed/x64-windows-static `
    --version 8.19.0 --triplet x64-windows-static
```

`sha512` 可以用 `scripts/plan_build.py` 自动算（它会下载上游 tarball）。

### 仓库结构

| 路径 | 作用 |
| --- | --- |
| `.github/workflows/build.yml` | 定时/手动/打标签触发：解析版本 → 构建 → 打包 → 测试 → 发布 |
| `scripts/plan_build.py` | 决定构建哪个版本，算 tarball SHA512，判断是否已有 release |
| `scripts/prepare_overlay.py` | 用版本号 + 哈希生成 vcpkg overlay port |
| `scripts/package_sdk.py` | 把 vcpkg 安装树组装成 CMake 包并打 zip |
| `overlay-ports/libvips/` | libvips 的 vcpkg 端口模板（按上游版本动态实例化） |
| `cmake/*.cmake.in` | `libvipsConfig.cmake` / `libvipsTargets.cmake` 模板 |
| `tests/consumer/` | C 与 C++ 消费者程序，CI 里真实编译运行 |
| `tests/verify_static.ps1` | `dumpbin` 静态性断言 |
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
2. builds libvips and *every* dependency as static libraries with vcpkg's
   `x64-windows-static` triplet (static CRT, `/MT`);
3. packages the result as a standard CMake SDK (`include/`, `lib/*.lib`,
   `lib/cmake/libvips/*.cmake`);
4. **proves it works**: CI compiles a consumer against the SDK, links it, runs
   it, and asserts with `dumpbin /dependents` that the binary imports Windows
   system DLLs only;
5. publishes a GitHub release.

Upstream releases → we build → we release. No manual steps.

### Why it exists

Upstream libvips ships MSYS2/MinGW shared builds only: no MSVC static library
and no CMake package config at all (there is not a single `.cmake` file in the
release tarball). This project fills exactly that gap.

### Usage

Download `libvips-<version>-windows-x64-msvc-static.zip` from
[Releases](https://github.com/all-thoughts-are-broken/libvips_build/releases),
unpack it, then:

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()

# Mandatory: this package is /MT, consumers must match or the link fails
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

list(APPEND CMAKE_PREFIX_PATH "C:/sdk/libvips-8.19.0-windows-x64-msvc-static")
find_package(libvips CONFIG REQUIRED)

add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)      # C API
# target_link_libraries(app PRIVATE libvips::vips-cpp) # C++ API (vips8)
```

### Formats

JPEG, PNG, TIFF, WebP (read/write), GIF (**read**, bundled nsgif), PPM/QOI/HDR
(read/write), Analyze 7.5 (read), EXIF metadata, ICC profiles (lcms2), plus
zlib-ng and expat.

Not included: SVG (librsvg), PDF (poppler/pdfium), HEIF/AVIF, JPEG XL, OpenEXR,
ImageMagick, OpenJPEG, FFT (fftw).

### How "static" is verified

Every build runs a consumer program that exercises each codec through the
in-memory API, then inspects the import table with `dumpbin /dependents` and
fails on any of `vcruntime*/msvcp*/ucrtbase/api-ms-win-crt-*/libvips*/glib*/
jpeg*/png*/…`. The SDK is also asserted to contain zero `.dll` files.

### Limitations

- Release build only (Debug consumers are mapped to it — keep using `/MT`).
- x64 only.
- libvips is LGPL-2.1-or-later: static linking makes your binary a derivative
  work and requires you to allow relinking. Check your own compliance needs.

### Building it yourself

See the Chinese section above — the commands are identical. Requirements:
Windows, Visual Studio 2022 with the C++ workload, CMake ≥ 3.20, Python 3.

### Layout

Same table as above; see `scripts/` for the three steps (plan → overlay →
package) and `tests/` for the verification used by CI.

---

## Licence

Build scripts: MIT (see [LICENSE](LICENSE)).
Produced binaries: libvips is LGPL-2.1-or-later, dependencies keep their own
licences — all texts are bundled in `share/licenses/` inside each archive.
