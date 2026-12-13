# 01 安装与构建

libvips 的安装有四种现实选择。先给结论：

| 你的场景 | 选哪个 |
| --- | --- |
| 要发一个**不需要任何 DLL / .so** 的 Windows 程序 | 用 [libvips_build 的静态包](#1-用现成的静态包推荐) |
| 在 Windows 上只想跑起来、发 DLL 也无所谓 | 官方 MSYS2 版或 vcpkg 动态 triplet |
| Linux 服务器 / 容器 | 发行版包（`apt install libvips-dev`） |
| 要特定版本的算子或自定义格式 | 源码构建（[最后一节](#4-从源码构建)） |

---

## 1. 用现成的静态包（推荐）

[libvips_build/releases](https://github.com/all-thoughts-are-broken/libvips_build/releases) 提供两平台**完全静态**的 SDK，形态是标准 CMake 包：

| 平台 | 资产 | 说明 |
| --- | --- | --- |
| Windows x64 | `libvips-<版本>-windows-x64-msvc-static.zip` | MSVC 编译，`/MT` 静态 CRT，无 DLL |
| Linux x64 | `libvips-<版本>-linux-x64-gcc-static.tar.gz` | GCC 12 / glibc 2.36（Debian 12）编译，纯 `.a` |

解压后目录长这样：

```
libvips-8.19.0-windows-x64-msvc-static/
├── include/            libvips 与全部依赖的公开头文件
├── lib/                vips.lib、vips-cpp.lib 以及 30 个依赖静态库
│   └── cmake/libvips/  libvipsConfig.cmake / libvipsTargets.cmake
└── share/licenses/     各组件的许可证
```

### Windows 用法

```cmake
cmake_minimum_required(VERSION 3.20)
project(app CXX)

if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()

# 必须：本包是 /MT 编译的，消费方也要 /MT，否则 LNK2038
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

list(APPEND CMAKE_PREFIX_PATH "C:/sdk/libvips-8.19.0-windows-x64-msvc-static")
find_package(libvips CONFIG REQUIRED)

add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)       # C API
# target_link_libraries(app PRIVATE libvips::vips-cpp) # C++ API
```

```bat
cmake -S . -B build -A x64 -DCMAKE_PREFIX_PATH=C:/sdk/libvips-8.19.0-windows-x64-msvc-static
cmake --build build --config Release
```

`find_package` 时如果没设 `/MT`，配置阶段会打印一条警告提醒你——这是有意设计的，因为漏设时链接错误信息（LNK2038）很难看懂。

### Linux 用法

```cmake
list(APPEND CMAKE_PREFIX_PATH "/opt/libvips-8.19.0-linux-x64-gcc-static")
find_package(libvips CONFIG REQUIRED)
add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)

# 想要连 glibc 都不依赖的完全静态可执行文件：
target_link_options(app PRIVATE -static)
```

不加 `-static` 时你的程序动态链接 glibc（正常做法），libvips 及其依赖仍全部静态；加了 `-static` 就得到"拷到任何 Linux 上都能跑"的二进制（只受内核版本限制）。

> **glibc 基线**：这个包在 Debian 12（glibc 2.36）里构建，所以能在 glibc ≥ 2.36 的系统上链接（Debian 12+、Ubuntu 22.04+、Deepin 23）。RHEL 9（2.34）这类更老的系统请用 `-static`，或自己在更老的镜像里重建。

### 这两个包的能力边界

不是完整版 libvips。见 [README 的能力范围](README.md#本手册相关的构建产物)，简单说：常用格式齐全，缺 SVG/PDF/HEIF/JXL/FFTW/文字渲染。

---

## 2. 发行版包（Linux 最省事）

```sh
# Debian / Ubuntu
sudo apt install libvips-dev libvips-tools

# Fedora / RHEL
sudo dnf install vips-devel vips-tools

# Arch
sudo pacman -S libvips

# macOS
brew install vips
```

包管理器给你的是**动态库**版本，通常功能最全（含 SVG/PDF），代价是部署时依赖 `libvips.so.42` 及一堆 `.so`。

CMake 里直接 `find_package(vips)`（注意：发行版自带的多半是 pkg-config 或 `FindVIPS`，不一定有 `libvipsConfig.cmake`），或者更省事：

```cmake
find_package(PkgConfig REQUIRED)
pkg_check_modules(VIPS REQUIRED IMPORTED_TARGET vips)
target_link_libraries(app PRIVATE PkgConfig::VIPS)
```

---

## 3. Windows 上的其他选择

**官方 MSYS2 构建**：<https://github.com/libvips/libvips/releases> 里的 `vips-dev-w64-web-*.zip`，解压即用，但它是 MinGW 编译的动态库，和 MSVC 混链会有 CRT 冲突，只能在 MinGW/CLion 工具链下用。

**vcpkg**：

```bat
vcpkg install libvips[tiff,jpeg,png,webp,zlib]:x64-windows
```

注意 vcpkg 默认是动态 triplet（`x64-windows`），要静态得用 `x64-windows-static`，而且它**不生成 CMake config**（只有 `.pc`），需要自己写链接列表——这正是 [libvips_build](https://github.com/all-thoughts-are-broken/libvips_build) 存在的原因。

---

## 4. 从源码构建

需要 Meson + Ninja + 一堆开发包。以 Linux 为例：

```sh
# 依赖（按需裁剪）
sudo apt install build-essential meson ninja-build pkg-config \
    libglib2.0-dev libexpat1-dev libjpeg-dev libpng-dev libtiff-dev \
    libwebp-dev liblcms2-dev libexif-dev

git clone https://github.com/libvips/libvips.git
cd libvips
meson setup build --buildtype=release --prefix=/usr/local \
    -Dintrospection=disabled -Dexamples=false -Dtests=false
meson compile -C build
sudo meson install -C build
```

常用的 Meson 开关（决定编译进哪些格式）：

| 开关 | 作用 | 默认 |
| --- | --- | --- |
| `-Djpeg=enabled` / `-Dpng=` / `-Dtiff=` / `-Dwebp=` | 编解码库 | `auto`（找到就开） |
| `-Dtiff=enabled` | TIFF | `auto` |
| `-Drsvg=enabled` | SVG（要 librsvg） | `auto` |
| `-Dheif=enabled` | HEIF/AVIF | `auto` |
| `-Dpangocairo=enabled` | `vips_text()` 文字渲染 | `auto` |
| `-Dfftw=enabled` | FFT 相关（FFTW 是 GPL，商业项目慎用） | `auto` |
| `-Dcpp=true` | C++ API（`vips-cpp`） | `true` |
| `-Dmodules=disabled` | 静态构建时必须关掉动态模块 | `enabled` |
| `-Ddeprecated=false` | 老的 `im_*` 接口 | `false` |

静态构建（想做"无 .so"分发）要把 `-Ddefault_library=static` 打开、`-Dmodules=disabled`，再用 `--wrap-mode=nodownload` 之类的策略管理依赖——这就是 vcpkg 的活，手搓很容易崩在依赖顺序上。

---

## 5. 语言绑定

libvips 本体是 C 库，其他语言都是绑定：

| 语言 | 包 | 说明 |
| --- | --- | --- |
| Python | `pyvips` | 最成熟，`pip install pyvips`，走 GObject introspection |
| JavaScript | `sharp` | 基于 libvips，Node.js 生态最流行 |
| Ruby | `ruby-vips` | 官方维护 |
| Rust | `libvips` crate | 走 C API |
| Go | `govips` | 走 C API |
| PHP | `php-vips` | 走 C API |

绑定不需要你写 CMake，但要保证运行时能找到 `libvips.so` / `libvips-42.dll`。**这些绑定都不能用本手册第一节的静态包**（静态库没法被 `dlopen` / introspection 加载），它们要的是动态库。

---

## 6. 验证安装

> 前提：下面的 `vips` / `vipsheader` 是**命令行工具**，发行版包和官方 MSYS2 版才有。
> 本手册第一节的静态包只提供库和 CMake 配置，不含工具（省体积）；用静态包的话直接跳到 C 代码那段。

```sh
vips --version          # 版本
vips -l | head -20      # 列出所有算子
vipsheader -a photo.jpg # 看一张图的全部头部字段
```

```c
#include <vips/vips.h>
int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);
    printf("%s (API %d.%d.%d)\n", vips_version_string(),
           vips_version(0), vips_version(1), vips_version(2));
    printf("jpeg: %s\n", vips_type_find("VipsOperation", "jpegload") ? "yes" : "no");
    vips_shutdown();
    return 0;
}
```

---

官方文档：[Installation](https://www.libvips.org/install.html)、[Building](https://www.libvips.org/API/current/Building-libvips.html)。

下一章：[02 核心概念](02-concepts.md)
