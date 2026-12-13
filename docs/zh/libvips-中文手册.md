# libvips 中文手册

> 单文件版，由 `build-single.sh` 从 `docs/zh/` 下的分章文件生成，请勿直接编辑。
> 基于 libvips 8.19.0；示例均在 libvips_build 发布的静态包上编译运行验证。

## 目录

- 01 安装与构建
- 02 核心概念
- 03 第一个程序
- 04 读写与格式
- 05 参数怎么传
- 06 常用操作
- 07 内存与错误
- 08 C++ API
- 09 性能调优
- 10 元数据（EXIF / ICC / 自定义字段）
- 11 命令行
- 12 常见坑
- 附录 A 算子速查
- 附录 B 环境变量与术语

---


<!-- ==================== 01-install.md ==================== -->

## 01 安装与构建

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

## 必须：本包是 /MT 编译的，消费方也要 /MT，否则 LNK2038
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

list(APPEND CMAKE_PREFIX_PATH "C:/sdk/libvips-8.19.0-windows-x64-msvc-static")
find_package(libvips CONFIG REQUIRED)

add_executable(app main.cpp)
target_link_libraries(app PRIVATE libvips::vips)       # C API
## target_link_libraries(app PRIVATE libvips::vips-cpp) # C++ API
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

## 想要连 glibc 都不依赖的完全静态可执行文件：
target_link_options(app PRIVATE -static)
```

不加 `-static` 时你的程序动态链接 glibc（正常做法），libvips 及其依赖仍全部静态；加了 `-static` 就得到"拷到任何 Linux 上都能跑"的二进制（只受内核版本限制）。

> **glibc 基线**：这个包在 Debian 12（glibc 2.36）里构建，所以能在 glibc ≥ 2.36 的系统上链接（Debian 12+、Ubuntu 22.04+、Deepin 23）。RHEL 9（2.34）这类更老的系统请用 `-static`，或自己在更老的镜像里重建。

### 这两个包的能力边界

不是完整版 libvips。见 [README 的能力范围](README.md#本手册相关的构建产物)，简单说：常用格式齐全，缺 SVG/PDF/HEIF/JXL/FFTW/文字渲染。

---

## 2. 发行版包（Linux 最省事）

```sh
## Debian / Ubuntu
sudo apt install libvips-dev libvips-tools

## Fedora / RHEL
sudo dnf install vips-devel vips-tools

## Arch
sudo pacman -S libvips

## macOS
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
## 依赖（按需裁剪）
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



<!-- ==================== 02-concepts.md ==================== -->

## 02 核心概念

这一章解释 libvips 为什么和你熟悉的 OpenCV / PIL 不一样。**如果不理解本章，后面所有性能问题都会变成玄学。**

---

## 1. 图像不是像素数组，是一张"加工单"

调用 `vips_resize()` 时，libvips **不处理任何像素**。它只是建了一个节点：

```c
VipsImage *in = vips_image_new_from_file("big.jpg", NULL);  // 节点：读文件
VipsImage *out;                                             // 空
vips_resize(in, &out, 0.5, NULL);                           // 节点：缩放，参数=in
// 到这里，磁盘上什么都没读，内存里一个像素都没有
```

真正的计算发生在你**索取结果**的时候：保存文件、算平均值、写进 buffer。这叫**按需求值**（demand-driven / lazy evaluation）。

```
   磁盘
    │  ① 只有 save 时才读
    ▼
┌────────┐   ┌────────┐   ┌────────┐   ┌────────┐
│ jpeg   │──▶│ resize │──▶│ sharpen│──▶│ save   │
│ load   │   │        │   │        │   │        │
└────────┘   └────────┘   └────────┘   └────────┘
   节点          节点          节点        触发点
```

好处：

- **省内存**：一行一行流过管线，不需要整张图驻留；
- **省时间**：libvips 会把相邻算子融合（fuse），一次遍历完成多步；
- **可组合**：随便拼，不用管中间结果放哪。

代价：**你必须理解"什么时候真正算"**，否则会写出重复计算的代码（见第 6 节和 [09 章](09-performance.md)）。

---

## 2. 图像对象的三个属性

每个 `VipsImage` 除了"怎么算"，还带三类信息：

| 属性 | 取法 | 说明 |
| --- | --- | --- |
| 尺寸与波段 | `vips_image_get_width/height/bands()` | 宽、高、通道数 |
| 数值格式 | `vips_image_get_format()` | `VIPS_FORMAT_UCHAR`（8 位）、`USHORT`、`FLOAT`、`DOUBLE`… |
| 解释方式 | `vips_image_get_interpretation()` | `VIPS_INTERPRETATION_sRGB`、`CMYK`、`LAB`、`B_W`、`MULTIBAND`… |

后两个容易混：

- **format** 是"每个样本用几个字节、有符号还是浮点"；
- **interpretation** 是"这几个通道该怎么理解"。

同样是 `uchar` 三通道，interpretation 是 `sRGB` 就是彩色图，是 `LAB` 就是 Lab 色彩空间，是 `MULTIBAND` 就只是"三个通道的数组"。色彩空间转换（`vips_colourspace`）、ICC（`vips_icc_transform`）看的都是 interpretation。

```c
printf("%d x %d, %d bands, %s, %s\n",
       vips_image_get_width(im), vips_image_get_height(im), vips_image_get_bands(im),
       vips_enum_nick(VIPS_TYPE_BAND_FORMAT, vips_image_get_format(im)),
       vips_enum_nick(VIPS_TYPE_INTERPRETATION, vips_image_get_interpretation(im)));
// 400 x 300, 3 bands, uchar, srgb
```

---

## 3. 区域（region）：管线的最小工作单位

libvips 在内部按**区域**处理图像：通常是一条条横带或一块块瓦片（tile），大小由缓存和线程数决定。

```
┌──────────────────────┐
│ ████████             │  ← 一个 VipsRegion：这块像素被"请求"了
│ ████████             │     上游只计算这些，不算整张图
│                      │
└──────────────────────┘
```

这解释了 libvips 的两个特性：

1. **内存占用与图像尺寸关系不大**，主要看区域大小和线程数；
2. **随机访问的代价高**：如果下游要跳着读（比如旋转 90°），上游就得重复算或整块缓存。

你一般不需要手动碰 `VipsRegion`，除非写自定义算子或做像素级处理（见 [08 章](08-cpp.md)末尾）。

---

## 4. 顺序访问：最重要的一个开关

打开文件时有个 `access` 选项：

```c
// 默认：随机访问，能在图里来回跳（适合裁剪、多次读取）
VipsImage *im = vips_image_new_from_file("big.jpg", NULL);

// 顺序访问：承诺"从第一行到最后一行只读一遍"
VipsImage *im = vips_image_new_from_file("big.jpg",
                                         "access", VIPS_ACCESS_SEQUENTIAL,
                                         NULL);
```

差别巨大：

| | 随机访问（默认） | 顺序访问 |
| --- | --- | --- |
| 内存 | 需要缓存解码结果，大图可能上 GB | 只留几行，常数级 |
| 速度 | 一般 | 更快（可以边解边算） |
| 限制 | 无所谓 | **只能从头到尾读一遍**，不能倒回、不能二次遍历 |

顺序访问的"只能一遍"是**硬约束**。同一张顺序图被求值两次，libvips 会报错：

```
VipsJpeg: out of order read at line 120
```

这不是 bug，是你违反了契约。常见触发方式：

```c
VipsImage *thumb;
vips_thumbnail_buffer(buf, len, &thumb, 64, NULL);   // 顺序图
vips_pngsave(thumb, "a.png", NULL);                  // 第 1 次遍历，OK
vips_webpsave(thumb, "b.webp", NULL);                // 第 2 次遍历 → 报错
```

解法见第 6 节。

### 什么时候该用顺序访问

**用**：一次性流水线——读大图 → 缩放 → 保存；缩略图；批量转码。

**不用**：要反复看同一张图的局部（交互式查看器）、要多次遍历（直方图 + 保存）、要做随机采样。

---

## 5. 线程

libvips 自带线程池，默认线程数 = CPU 核数（最多 1024）。多线程发生在**区域粒度**：不同线程算不同瓦片。

```c
vips_concurrency_set(4);   // 限制到 4 线程，默认是核数
int n = vips_concurrency_get();
```

也可以开进程时就定：`export VIPS_CONCURRENCY=4`。

线程和你自己的线程安全：

- **同一个 `VipsImage` 对象不要在多个线程里同时求值**（它不是为并发求值设计的）；
- **不同图像**可以各自在自己的线程里跑，libvips 内部线程池是共享的；
- 你的回调（比如进度回调）会在工作线程里被调用，注意同步。

---

## 6. 求值时机与"物化"

### 单次求值

一条管线被求值时，结果**可能**被缓存（默认缓存 100 个算子的中间结果，受内存上限约束）：

```c
vips_cache_set_max(100);              // 缓存多少个算子结果
vips_cache_set_max_mem(100 * 1024 * 1024);  // 缓存最多占多少内存
```

但**不要依赖缓存**。要复用一张图，正确做法是显式物化（materialize）：

```c
VipsImage *flat = vips_image_copy_memory(thumb);   // 一次性算完，结果进内存
if (!flat) vips_error_exit(NULL);

// 之后随便用多少次都行
vips_pngsave(flat, "a.png", NULL);
vips_webpsave(flat, "b.webp", NULL);
g_object_unref(flat);
```

`vips_image_copy_memory()` 会返回一张"内存图"，此时像素已经算好。对小图（缩略图、几百 MB 以内）这是最省心的解法。

### 什么时候真的在算

| 动作 | 是否触发计算 |
| --- | --- |
| `vips_resize()`、`vips_crop()`、`vips_sharpen()` | 否，只建节点 |
| `vips_image_get_width()` 等头部访问 | 否 |
| `vips_jpegsave()` / `vips_image_write_to_file()` | **是** |
| `vips_image_write_to_buffer()` / `..._to_memory()` | **是** |
| `vips_avg()` / `vips_max()` / `vips_stats()` 等 | **是** |
| `vips_image_copy_memory()` | **是** |

---

## 7. 引用计数

`VipsImage` 是 GObject。规则只有一条：**谁创建/持有，谁负责 `unref`**。

```c
VipsImage *in = vips_image_new_from_file("a.jpg", NULL);  // 你有 1 个引用
VipsImage *out = NULL;
vips_resize(in, &out, 0.5, NULL);   // out 也是你的，+1 引用
g_object_unref(in);                  // 释放 in（out 内部仍持有它，不会悬空）
// 用完 out
g_object_unref(out);
```

要点：

- 参数名带 `**out` 的，函数会给你一个新引用，用完要还；
- 把 `out` 传给下一个算子后，你**依然**可以立刻 `unref` 掉它，因为下游节点持有它；
- `VIPS_UNREF(ptr)` 是安全宏：为 NULL 时什么都不做。

```c
#define VIPS_UNREF(x) { if (x) { g_object_unref(x); x = NULL; } }
```

更多细节见 [07 章](07-memory-and-errors.md)。

---

## 8. 一张图能被求值几次？

| 图的性质 | 可以安全求值几次 | 怎么判断 |
| --- | --- | --- |
| 从文件/内存 buffer 加载，`access=random` | 多次 | 默认 |
| 从文件/内存 buffer 加载，`access=sequential` | **1 次** | 你设了 sequential |
| `vips_thumbnail*` 的产物 | **1 次**（顺序） | 缩略图内部就是 sequential |
| `vips_image_copy_memory()` 的产物 | 任意次 | 已物化 |
| `vips_image_new_memory()` 手工写入的 | 任意次 | 已物化 |

记住这张表，能省掉 80% 的"为什么报 out of order read"。

---

## 9. 与其他库的概念对照

| 概念 | libvips | OpenCV | PIL/Pillow |
| --- | --- | --- | --- |
| 图像 | `VipsImage`（惰性节点） | `cv::Mat`（内存块） | `Image`（内存块） |
| 加载 | `vips_image_new_from_file` | `imread` | `Image.open` |
| 处理 | 链式建节点 | 立即计算 | 立即计算 |
| 触发计算 | 保存/统计/物化 | 无需 | 无需 |
| 通道顺序 | RGB(A) | BGR | RGB |
| 内存管理 | 引用计数 | RAII | 引用计数 |
| 线程 | 内建 `VipsThreadPool` | 手动/Parallel | 无 |

**最容易踩的对照**：OpenCV 的 `BGR` 和 libvips 的 `RGB` 不同。两者互转时要 `vips_copy(im, &out, "interpretation", VIPS_INTERPRETATION_B_W, NULL)` 或手动交换通道。

---

官方文档：[How libvips works](https://www.libvips.org/API/current/How-it-works.html)、[VipsImage](https://www.libvips.org/API/current/libvips-image.html)、[VipsRegion](https://www.libvips.org/API/current/libvips-region.html)。



<!-- ==================== 03-first-program.md ==================== -->

## 03 第一个程序

同一个任务——**读一张 JPEG，缩到 160 像素宽，存成 WebP**——用四种接口各写一遍，方便你对照。

---

## 1. C：最小可运行程序

```c
// hello.c
#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0]))        // ① 必须最先调用
        vips_error_exit(NULL);

    VipsImage *in = vips_image_new_from_file("test.jpg", NULL);   // ②
    if (!in)
        vips_error_exit(NULL);

    VipsImage *thumb;
    if (vips_thumbnail_image(in, &thumb, 160, NULL))               // ③
        vips_error_exit(NULL);

    if (vips_webpsave(thumb, "out.webp", "Q", 80, NULL))           // ④ 这里才真正计算
        vips_error_exit(NULL);

    printf("ok: %d x %d\n", vips_image_get_width(thumb), vips_image_get_height(thumb));

    g_object_unref(thumb);   // ⑤
    g_object_unref(in);
    vips_shutdown();         // 可选
    return 0;
}
```

逐条解释：

**① `VIPS_INIT(argv[0])`**
必须是程序里第一个 libvips 调用。它做三件事：初始化 GObject 类型系统、建立线程池、把 `argv[0]` 记下来（用于定位数据文件）。传 `NULL` 也能跑，但遇到问题时定位信息会缺失。

`VIPS_INIT` 是个宏，除了调 `vips_init()` 还会检查编译时与运行时的 ABI 是否一致——你换了库版本却没重新编译时，它会报 `ABI mismatch` 而不是随机崩溃。

**② `vips_image_new_from_file`**
只是登记"待会儿读这个文件"，此刻还没读。第二个参数起是可选的加载选项，以 `NULL` 收尾。

**③ `vips_thumbnail_image`**
"生成不超过 160 像素宽的缩略图"。同样只是建节点。注意第三个参数是 `&thumb`（输出参数），不是返回值。

**④ `vips_webpsave`**
到这一步才真正读文件、解码、缩放、编码、写盘。`"Q", 80` 是保存选项。

**⑤ 引用计数**
`vips_image_new_from_file` 和 `vips_thumbnail_image` 各给你一个引用，用完自己还。顺序无所谓，但必须还。

### 编译

**用 CMake（推荐）**

```cmake
cmake_minimum_required(VERSION 3.20)
project(hello C)
find_package(libvips CONFIG REQUIRED)     # 静态包 / vcpkg 都行
add_executable(hello hello.c)
target_link_libraries(hello PRIVATE libvips::vips)
```

```sh
cmake -S . -B build && cmake --build build
```

**用 pkg-config（Linux 发行版包）**

```sh
cc hello.c -o hello $(pkg-config --cflags --libs vips)
```

**Windows 手动命令行**

```bat
cl hello.c /I C:\sdk\libvips\include /MT ^
   C:\sdk\libvips\lib\vips.lib C:\sdk\libvips\lib\glib-2.0.lib ... 
```

手写链接列表很痛苦（静态包有 30 个库），别这么干，用 CMake。

> 静态包必须 `/MT`，动态库版本必须 `/MD`。混用会得到 `LNK2038: mismatch detected for 'RuntimeLibrary'`。

---

## 2. C++：同样的程序

```cpp
// hello.cpp
#include <vips/vips8>
#include <cstdio>

using namespace vips;

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0]))
        vips_error_exit(nullptr);

    try {
        VImage in = VImage::new_from_file("test.jpg");
        VImage thumb = in.thumbnail_image(160);
        thumb.write_to_file("out.webp", VImage::option()->set("Q", 80));

        std::printf("ok: %d x %d\n", thumb.width(), thumb.height());
    }
    catch (const VError &e) {
        std::fprintf(stderr, "failed: %s\n", e.what());
        return 1;
    }
    return 0;
}
```

```cmake
target_link_libraries(hello PRIVATE libvips::vips-cpp)
```

具体差异在 [08 章](08-cpp.md)：C++ 层把错误变成了异常（`VError`），把选项变成了 `VImage::option()->set(...)`。

---

## 3. 命令行：一行搞定

```sh
vips thumbnail test.jpg out.webp 160 --height 120 --crop centre
```

或者用专门的缩略图工具：

```sh
vipsthumbnail test.jpg -s 160 -o out.webp
```

命令行参数规则：位置参数按算子定义的顺序给，其余用 `--选项名 值`。详见 [11 章](11-cli.md)。

---

## 4. Python（pyvips）：对照看看

```python
import pyvips

image = pyvips.Image.new_from_file("test.jpg", access="sequential")
thumb = image.thumbnail_image(160)
thumb.write_to_file("out.webp", Q=80)
print(f"{thumb.width} x {thumb.height}")
```

Python 绑定把 `vips_xxx(a, b, "opt", v)` 映射成 `a.xxx(b, opt=v)`，和 C++ 思路一致。**注意**：pyvips 要求系统装了动态库版本的 libvips，本手册第一节的静态包用不了。

---

## 5. 一个更完整的骨架

实际项目里建议这样组织（这个程序在测试里跑通过）：

```c
#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);

    /* 生成一张渐变测试图，省得依赖外部素材 */
    VipsImage *src, *rgb;
    if (vips_sines(&src, 400, 300, "uchar", TRUE, NULL) ||
        vips_colourspace(src, &rgb, VIPS_INTERPRETATION_sRGB, NULL))
        vips_error_exit(NULL);          // 失败时打印错误缓冲并退出
    g_object_unref(src);

    if (vips_jpegsave(rgb, "test.jpg", "Q", 90, NULL))
        vips_error_exit(NULL);
    g_object_unref(rgb);

    /* 读回来，看看基本信息 */
    VipsImage *im = vips_image_new_from_file("test.jpg", NULL);
    if (!im) vips_error_exit(NULL);
    printf("size : %d x %d, %d bands\n",
           vips_image_get_width(im), vips_image_get_height(im), vips_image_get_bands(im));
    printf("format: %s\n", vips_enum_nick(VIPS_TYPE_BAND_FORMAT, vips_image_get_format(im)));
    printf("interp: %s\n", vips_enum_nick(VIPS_TYPE_INTERPRETATION,
                                         vips_image_get_interpretation(im)));

    /* 存成 PNG，同时存进内存 */
    if (vips_pngsave(im, "test.png", NULL)) vips_error_exit(NULL);

    void *buf; size_t len;
    if (vips_image_write_to_buffer(im, ".webp[Q=80]", &buf, &len, NULL))
        vips_error_exit(NULL);
    printf("webp  : %zu bytes in memory\n", len);
    g_free(buf);           /* buffer 是 g_malloc 出来的 */
    g_object_unref(im);

    vips_shutdown();
    return 0;
}
```

输出：

```
size : 400 x 300, 3 bands
format: uchar
interp: srgb
webp  : 1068 bytes in memory
```

### 三种失败处理方式

```c
// 1) 直接退出并打印错误缓冲（脚本/工具里最常用）
if (vips_jpegsave(im, "a.jpg", NULL))
    vips_error_exit(NULL);          // 打印错误后 exit(1)

// 2) 自己处理
if (vips_jpegsave(im, "a.jpg", NULL)) {
    fprintf(stderr, "保存失败: %s\n", vips_error_buffer());
    vips_error_clear();             // 清空，否则错误会一直累积
    return 1;
}

// 3) 只判断返回 NULL
VipsImage *out = vips_image_new_from_file("x.jpg", NULL);
if (!out) { /* 详细原因看 vips_error_buffer() */ }
```

**关键**：libvips 的错误是**累积**在全局错误缓冲里的，同一个线程内不会自动清空。判断成功与否看返回值，看原因用 `vips_error_buffer()`，处理完记得 `vips_error_clear()`。

---

## 6. 编译期常见报错

| 报错 | 原因 | 解法 |
| --- | --- | --- |
| `fatal error: vips/vips.h: No such file` | 没加 include 路径 | CMake 里 `target_link_libraries` 会自动带上 |
| `undefined reference to 'vips_init'` | 没链接 `vips.lib`/`libvips.a` | 同上；手动编译检查 `-lvips` |
| `LNK2038: mismatch detected for 'RuntimeLibrary'` | CRT 不匹配 | 静态包用 `/MT`，动态库用 `/MD` |
| `undefined reference to 'g_object_unref'` | 只链了 vips，没链依赖 | 用官方 CMake 包，它会带上完整依赖 |
| `ABI mismatch` 运行时警告 | 头文件版本 ≠ 库版本 | 清掉构建目录重编 |
| `undefined reference to 'free_aligned_sized'` | 静态库由更新的 glibc 构建 | 换匹配的包，或全程 `-static` |

---

官方文档：[Getting started](https://www.libvips.org/API/current/Using-from-C.html)、[Using from C++](https://www.libvips.org/API/current/Using-from-C++.html)。



<!-- ==================== 04-io.md ==================== -->

## 04 读写与格式

libvips 的输入输出都是**流式**的：可以从文件、内存块、文件描述符、自定义目标读，也可以写到文件、内存、自定义目标。核心是六个入口和四个出口。

---

## 1. 三个入口（读）

```c
// ① 文件
VipsImage *im = vips_image_new_from_file("photo.jpg", NULL);

// ② 内存块（不复制，注意生命周期！）
VipsImage *im = vips_image_new_from_buffer(buf, len, NULL, NULL);

// ③ 通用源：文件、内存、fd、自定义
VipsSource *src = vips_source_new_from_file("photo.jpg");
VipsImage *im = vips_image_new_from_source(src, NULL, NULL);
g_object_unref(src);
```

「③ 通用源」的其它构造方式：

```c
VipsSource *src;
src = vips_source_new_from_memory(data, length);      // 内存
src = vips_source_new_from_descriptor(fd);            // 文件描述符（socket、管道都行）
src = vips_source_new_from_blob(blob);                // VipsBlob
src = vips_source_new_from_options("photo.jpg");      // 字符串里可以带选项
```

第三个参数（`option_string`）是**加载选项**，例如 `"shrink=2"`，或者 `""` 表示默认。

### `new_from_buffer` 的生命周期陷阱

`vips_image_new_from_buffer()` **不会复制**你的缓冲区。如果缓冲区是栈上或马上要被释放的，请用 `new_from_buffer_copy`：

```c
VipsImage *im = vips_image_new_from_buffer_copy(buf, len, NULL, NULL);
```

`vips_image_new_from_memory()`（原始像素）同样是零拷贝，要复制用 `vips_image_new_from_memory_copy()`。

---

## 2. 四个出口（写）

```c
// ① 文件：后缀决定格式，方括号里可以带保存选项
vips_image_write_to_file(im, "out.jpg[Q=90,strip]", NULL);

// ② 内存：返回 g_malloc 的缓冲区，记得 g_free
void *buf; size_t len;
vips_image_write_to_buffer(im, ".webp[Q=80]", &buf, &len, NULL);
g_free(buf);

// ③ 通用目标
VipsTarget *tgt = vips_target_new_to_file("out.png");
vips_image_write_to_target(im, ".png", tgt, NULL);
g_object_unref(tgt);

// ④ 原始像素（不要序列化，直接拿像素数组）
size_t size;
void *pixels = vips_image_write_to_memory(im, &size);
g_free(pixels);
```

`write_to_buffer` 的第二个参数是**后缀**，不是完整文件名——它是用来选编码器的（`.jpg`、`.png[compression=9]`）。**没有后缀会失败**。

也可以用具体算子的函数，参数更直观：

```c
vips_jpegsave(im, "out.jpg", "Q", 90, "strip", TRUE, NULL);
vips_pngsave(im, "out.png", "compression", 9, NULL);
vips_webpsave(im, "out.webp", "Q", 80, "effort", 6, NULL);
vips_tiffsave(im, "out.tif", "compression", VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE, NULL);
vips_jpegsave_buffer(im, &buf, &len, "Q", 90, NULL);
```

---

## 3. 格式能力表

### 本手册配套的静态包（libvips_build）

| 格式 | 读 | 写 | 依赖 |
| --- | --- | --- | --- |
| JPEG | ✅ | ✅ | libjpeg-turbo |
| PNG | ✅ | ✅ | libpng |
| TIFF | ✅ | ✅ | libtiff（含 deflate/lzw/jpeg 压缩） |
| WebP | ✅ | ✅ | libwebp（支持动图/多页） |
| GIF | ✅ | ❌ | 内置 nsgif 只实现了读；GIF 写需要 cgif，本包没编 |
| PPM/PGM/PBM/PFM | ✅ | ✅ | 内置 |
| QOI | ✅ | ✅ | 内置 |
| Radiance HDR | ✅ | ✅ | 内置 |
| Analyze 7.5 | ✅ | ❌ | 内置（医学影像，只读） |
| RAW / SVG / PDF / HEIF / JXL / OpenEXR / Magick | ❌ | ❌ | 未编译 |

完整安装（发行版包）会多出 SVG（librsvg）、PDF（poppler）、HEIF、JXL、OpenEXR、ImageMagick 等。

### 探测能力

```c
const char *loader = vips_foreign_find_load("x.heic");      // NULL = 没有对应加载器
const char *saver  = vips_foreign_find_save("out.heic");    // NULL = 不能存
const char *by_magic = vips_foreign_find_load_buffer(data, size);  // 按内容嗅探
```

`vips_foreign_find_load` 依据**文件名后缀 + 内容**判断，所以文件没有后缀时可能返回 NULL——这时用 `vips_image_new_from_source()` + 手动指定 `option_string`，或者先 `vips_foreign_find_load_buffer`。

---

## 4. 加载选项（通用）

所有加载器都提供这几个（个别格式另有专属选项）：

| 选项 | 类型 | 作用 |
| --- | --- | --- |
| `access` | `VipsAccess` | `VIPS_ACCESS_RANDOM`（默认）/ `VIPS_ACCESS_SEQUENTIAL`。见 [02 章](02-concepts.md) |
| `fail-on` | `VipsFailOn` | 遇到截断/坏数据时的策略：`NONE`、`TRUNCATED`、`ERROR`、`WARNING`（默认 ERROR） |
| `revalidate` | bool | 文件被替换时是否重新校验（默认 true） |
| `autorotate` | bool | 按 EXIF Orientation 自动旋转（JPEG/TIFF/HEIF 支持） |
| `unlimited` | bool | 去掉尺寸/内存的安全上限 |
| `memory` | bool | 强制整张读进内存（放弃流式） |
| `flags` | 输出 | 加载器能力标志（`vips_foreign_flags`）→ 一般不用 |

专属选项举例：

| 加载器 | 选项 | 说明 |
| --- | --- | --- |
| jpeg | `shrink` | 解码时直接 1/2、1/4、1/8 缩小，**极快** |
| png / tiff / webp / gif | `n`、`page` | 多页图像取哪几页 |
| webp | `scale`、`shrink` | 解码时缩小 |
| tiff | `subifd`、`autorotate` | 子图 / 方向 |

```c
// 加载时就在解码器里缩一半，比先解再缩快 2~3 倍
VipsImage *im = vips_image_new_from_file("big.jpg", "shrink", 2, NULL);

// 只要第 2 页（0 基）
VipsImage *page = vips_image_new_from_file("a.tif", "page", 1, "n", 1, NULL);
```

---

## 5. 保存选项

### 共有选项

所有保存器都有：

| 选项 | 类型 | 作用 |
| --- | --- | --- |
| `strip` | bool | 丢掉所有元数据（EXIF/IPTC/XMP/ICC），文件最小 |
| `keep` | `VipsForeignKeep` | 精确控制保留哪些：`NONE`/`EXIF`/`XMP`/`IPTC`/`ICC`/`OTHER`，可位或，或 `ALL` |
| `background` | `VipsArrayDouble` | 透明区域合成用的底色（JPEG 等不支持 alpha 的格式必需） |
| `page-height` | int | 把多页图写成"长条"时每页高度 |
| `profile` | string | 输出时附加的 ICC profile（文件路径） |

`strip=TRUE` 和 `keep=...` 是一对：`strip` 优先级更高（全丢）。

**JPEG 保存透明图必须给 background**，否则 libvips 会把 alpha 丢掉、结果发黑：

```c
VipsArrayDouble *white = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_jpegsave(rgba, "out.jpg", "Q", 90, "background", white, NULL);
vips_area_unref(VIPS_AREA(white));
```

### JPEG（`jpegsave`）

| 选项 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `Q` | int | 75 | 质量 0–100 |
| `optimize-coding` | bool | false | Huffman 优化，慢一点、小一点 |
| `interlace` | bool | false | 渐进式 JPEG |
| `no-subsample` | bool | false | 关闭 4:2:0 色度抽样（文字/线条图建议开） |
| `trellis-quant`、`overshoot-deringing`、`optimize-scans` | bool | false | 更慢更小 |
| `subsample-mode` | enum | AUTO | `ON`/`OFF`/`AUTO` |
| `restart-interval` | int | 0 | 容错用 |
| `quant-table` | int | 0 | 0 用标准表，1–8 用 libjpeg-turbo 的 IM 表 |

### PNG（`pngsave`）

| 选项 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `compression` | int | 6 | 0–9，越大越慢越小 |
| `interlace` | bool | false | Adam7 隔行 |
| `filter` | enum | ALL | `NONE`/`SUB`/`UP`/`AVG`/`PAETH`/`ALL` |
| `palette` | bool | false | 输出 8 位调色板 PNG（体积小、色少） |
| `colours` | int | 256 | 调色板颜色数 |
| `Q` | int | 100 | 量化质量（配合 `palette`） |
| `dither` | double | 1.0 | 调色板抖动强度 |
| `bitdepth` | int | 8 | 8 或 16 |
| `effort` | int | 7 | 1–10，量化/压缩努力程度 |

### WebP（`webpsave`）

| 选项 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `Q` | int | 75 | 有损质量 |
| `lossless` | bool | false | 无损 |
| `preset` | enum | DEFAULT | `PICTURE`/`PHOTO`/`DRAWING`/`ICON`/`TEXT` |
| `effort` | int | 4 | 0–6，越大越慢 |
| `target-size` | int | 0 | 目标字节数（有损自动调 Q） |
| `alpha-q`、`near-lossless`、`smart-subsample`、`min-size` | | | 高级调优 |
| `kmin`/`kmax`/`passes` | | | 动图编码参数 |

### TIFF（`tiffsave`）

| 选项 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `compression` | enum | NONE | `NONE`/`JPEG`/`DEFLATE`/`PACKBITS`/`CCITTFAX4`/`LZW`/`WEBP`/`ZSTD`/`JP2K` |
| `Q` | int | 75 | 配合 JPEG/WEBP 压缩 |
| `predictor` | enum | NONE | `HORIZONTAL`（水平预测，配合 DEFLATE/LZW 提升压缩率）/`FLOAT` |
| `tile`、`tile-width`、`tile-height` | bool/int | false / 128 | 平铺 TIFF（GIS 常用，必须能被 16 整除） |
| `pyramid` | bool | false | 金字塔 TIFF（深缩放用） |
| `bigtiff` | bool | false | >4 GB 用 BigTIFF |
| `bitdepth` | int | — | 8/16/32 |
| `xres`/`yres`/`resunit` | | | 分辨率元数据 |
| `subifd`、`depth`、`level`、`region-shrink` | | | 金字塔相关 |

---

## 6. 文件名里写选项

除了函数参数，选项也可以塞进"文件名"里，libvips 自己解析方括号：

```c
// 加载：解码时缩一半
VipsImage *im = vips_image_new_from_file("big.jpg[shrink=2]", NULL);

// 保存：Q、strip 一起写
vips_image_write_to_file(im, "out.jpg[Q=70,strip]", NULL);

// 写内存：后缀也能带选项
vips_image_write_to_buffer(im, ".jpg[Q=60]", &buf, &len, NULL);
```

规则：

- 方括号紧贴后缀/文件名，`名字.ext[opt=val,opt2=val2]`
- 多个选项用逗号分隔；字符串值不加引号（有逗号/空格时才需要转义）
- 布尔用 `TRUE`/`FALSE` 或 `1`/`0`
- 枚举用**小写昵称**：`kernel=lanczos3`、`compression=deflate`、`crop=attention`
- 数组用空格分隔：`background=255 255 255`

这在命令行和"只改一个参数的脚本"里特别方便，但**调试时容易看漏**——生产代码建议用显式参数。

---

## 7. 多页图像与动图

多页 TIFF、动图 GIF/WebP、PDF 在 libvips 里都是**一张高图**：

```
┌────────────┐
│   第 0 页   │  page-height 像素高
├────────────┤
│   第 1 页   │
├────────────┤
│   第 2 页   │
└────────────┘
```

```c
// 读全部页：高度 = n × page-height
VipsImage *all = vips_image_new_from_file("anim.gif", "n", -1, NULL);
int page_height = vips_image_get_page_height(all);

// 只读一页
VipsImage *one = vips_image_new_from_file("anim.gif", "page", 2, "n", 1, NULL);

// 写多页（WebP 动图）
vips_webpsave(all, "anim.webp", "page-height", page_height, "lossless", TRUE, NULL);
```

`vips_image_get_page_height()` 读的是头部字段 `page-height`；普通图片没有这个字段，会返回整张图的高度。

---

## 8. 大图与流式

处理超大图（几十 GB 的遥感/病理图）时：

```c
// ① 顺序访问，内存恒定
VipsImage *im = vips_image_new_from_file("huge.tif",
                                         "access", VIPS_ACCESS_SEQUENTIAL, NULL);

// ② 若下游会随机跳读，插一个 tilecache
VipsImage *cached;
vips_tilecache(im, &cached,
               "tile-width", 512, "tile-height", 512,
               "max-tiles", 1000, NULL);

// ③ 输出也用流式目标（不落盘到临时文件）
VipsTarget *tgt = vips_target_new_to_file("out.tif");
vips_image_write_to_target(cached, ".tif[compression=deflate]", tgt, NULL);
g_object_unref(tgt);
```

相关算子：`vips_linecache`（按行缓存，适合逐行扫描）、`vips_tilecache`（按块缓存，适合随机访问）、`vips_sequential`（强制下游顺序读取）。

---

官方文档：[libvips-foreign](https://www.libvips.org/API/current/libvips-foreign.html)、[VipsSource](https://www.libvips.org/API/current/libvips-source.html)、[VipsTarget](https://www.libvips.org/API/current/libvips-target.html)、[File formats](https://www.libvips.org/API/current/File-load-and-save.html)。



<!-- ==================== 05-options.md ==================== -->

## 05 参数怎么传

libvips 的算子参数是**运行时**拼出来的（GObject 属性），所以有三种表达方式：C 的可变参数、C++ 的 `VOption`、以及纯字符串形式的"选项串"。搞混了会得到莫名其妙的错误，比如：

```
no property named `0�UU'
```

看到这种乱码报错，**99% 是参数类型传错了**——本值被当成了指针读。

---

## 1. C：可变参数

```c
vips_jpegsave(im, "out.jpg",
              "Q", 90,
              "strip", TRUE,
              "interlace", FALSE,
              NULL);        // ← 必须是 NULL 结尾
```

规则：

1. 成对出现：`"选项名", 值`；
2. **必须以 `NULL` 收尾**，少写会读到栈上的垃圾，轻则报错重则崩；
3. 值的**类型必须精确匹配**，不做隐式转换；
4. 选项名是 GObject 属性名，大小写敏感（`Q` 是大写，`no-subsample` 带连字符）。

### 类型对照表

| 参数类型 | C 里传什么 | 例子 |
| --- | --- | --- |
| `gint`（整数） | `int` | `"Q", 90` |
| `gdouble`（浮点） | `double` | `"sigma", 1.5` |
| `gboolean` | `gboolean`（就是 int，`TRUE`/`FALSE`） | `"strip", TRUE` |
| `gchararray`（字符串） | `const char *` | `"filename", "a.jpg"` |
| 枚举（`VipsKernel` 等） | 枚举值（**不是字符串**） | `"kernel", VIPS_KERNEL_LANCZOS3` |
| `VipsImage *` | 指针 | `"mask", mask` |
| `VipsArrayDouble` | **`VipsArrayDouble *`** | 见下 |
| `VipsArrayInt` | `VipsArrayInt *` | `vips_array_int_newv(...)` |
| `VipsArrayImage` | `VipsArrayImage *` | `vips_array_image_newv(...)` |
| `VipsInterpolate` | `VipsInterpolate *` | `vips_interpolate_new("bicubic")` |

### 数组参数：唯一的坑

这是新手最容易翻车的地方。数组**必须**传 `VipsArrayDouble *`，直接传 `double` 或 `double[]` 都会错位：

```c
// ❌ 错：报 "no property named `...'" 或者段错误
vips_embed(im, &out, 5, 5, w + 10, h + 10, "background", 255.0, NULL);
vips_embed(im, &out, 5, 5, w + 10, h + 10, "background", (double[]){255,255,255}, NULL);

// ✅ 对：构造 VipsArrayDouble，传指针，用完 unref
VipsArrayDouble *bg = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_embed(im, &out, 5, 5, w + 10, h + 10,
           "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL);
vips_area_unref(VIPS_AREA(bg));
```

单元素数组也一样要构造：

```c
VipsArrayDouble *grey = vips_array_double_newv(1, 128.0);
```

> 网上不少示例写的是 `"background", 255.0`，在**老版本**里能跑（靠 GValue 的 transform 兜底），在 8.19 上实测会错位。别抄。

### 输出参数

C 接口里，输出是"指针的指针"：

```c
VipsImage *out = NULL;
if (vips_resize(in, &out, 0.5, NULL))     // &out 是输出位置
    vips_error_exit(NULL);

double avg;
vips_avg(in, &avg, NULL);                  // 标量输出也一样
```

算子的 `out` 一般是第一个或第二个参数（`vips_crop(in, &out, left, top, w, h)`），看原型别记错。

### 另一种写法：先建对象再设属性

等价但更啰嗦，只在需要动态拼参数时用：

```c
VipsOperation *op = vips_operation_new("jpegsave");
g_object_set(op, "in", im, "filename", "out.jpg", "Q", 90, NULL);
VipsImage *out;
vips_cache_operation_buildp(&op);          // 这一步才执行
```

---

## 2. C++：`VImage::option()`

```cpp
using namespace vips;

VImage out = thumb.resize(0.5,
    VImage::option()
        ->set("kernel", VIPS_KERNEL_LANCZOS3)
        ->set("gap", 2.0));

thumb.write_to_file("out.webp",
    VImage::option()->set("Q", 80)->set("effort", 6));
```

C++ 层的类型更自然：

| 参数类型 | C++ 里传 |
| --- | --- |
| 整数 | `int` |
| 浮点 | `double` |
| 布尔 | `bool` |
| 字符串 | `std::string` 或 `const char *` |
| 枚举 | 枚举值 |
| 数组 | `std::vector<double>` / `std::vector<int>` / `std::vector<VImage>` |
| 图像 | `VImage` |

```cpp
VImage out = im.embed(10, 10, im.width() + 20, im.height() + 20,
    VImage::option()
        ->set("extend", VIPS_EXTEND_BACKGROUND)
        ->set("background", std::vector<double>{255, 255, 255}));
```

没有 `NULL` 收尾的烦恼，也没有 `unref` 的负担（`VImage` 是 RAII 的）。

---

## 3. 字符串选项（"选项串"）

名字 → 值的纯文本形式，用在三处：文件名方括号、命令行、`vips_operation_new` 的字符串接口。

```c
vips_image_new_from_file("big.jpg[shrink=2,autorotate]", NULL);
vips_image_write_to_file(im, "out.jpg[Q=70,strip]", NULL);
vips_image_write_to_buffer(im, ".png[compression=9]", &buf, &len, NULL);
```

```sh
vips jpegsave in.jpg out.jpg --Q 90 --strip
vips thumbnail in.jpg out.webp 160 --height 120 --crop attention
```

书写规则：

| 类型 | 写法 | 例子 |
| --- | --- | --- |
| 整数 | 数字 | `Q=90` |
| 浮点 | 数字 | `sigma=1.5` |
| 布尔 | `true`/`false`、`1`/`0`，或省略值表示 true | `strip`、`strip=true` |
| 字符串 | 直接写；含逗号/空格时用反斜杠转义 | `profile=sRGB.icc` |
| 枚举 | **小写昵称** | `kernel=lanczos3`、`compression=deflate` |
| 数组 | 空格分隔，整体加引号 | `background="255 255 255"` |
| 图像 | 文件名 | `mask=blur.mat` |

枚举昵称就是 C 枚举名去掉前缀、转小写：`VIPS_KERNEL_LANCZOS3` → `lanczos3`，`VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE` → `deflate`。

C 里也能查：`vips_enum_nick(VIPS_TYPE_KERNEL, VIPS_KERNEL_LANCZOS3)` 返回 `"lanczos3"`。

> 命令行里 `--Q 90` 和 `--Q=90` 都行；布尔选项写 `--strip` 即可。

---

## 4. 三种方式怎么选

| 场景 | 用哪个 |
| --- | --- |
| 生产代码、参数固定 | C varargs 或 C++ `VOption` |
| 参数来自配置文件/网络 | 选项串（`[Q=90,strip]`），或自己解析后走 C 接口 |
| 排查"这个选项叫什么" | 选项串最直观 |
| 需要动态枚举选项 | `vips_object_get_args()` 或命令行 `vips <算子>` 看 usage |

查看某个算子**全部**选项和默认值，最省事的办法是命令行：

```sh
vips jpegsave         # 不带参数 = 打印 usage
vips -l VipsForeign   # 列出所有文件格式算子
```

---

## 5. 报错对照

| 报错 | 原因 | 修法 |
| --- | --- | --- |
| `no property named 'X'` | 选项名拼错 / 参数错位把值当成了名字 | 检查上一对参数的类型 |
| `no property named` + 乱码 | 数组参数传了裸 `double` | 用 `vips_array_double_newv` |
| `unable to get property ...` | 类型不匹配（比如给 int 传了 double） | 严格按类型表 |
| `invalid value for ...` | 枚举值越界 | 用 `VIPS_*` 常量，别自己填数字 |
| 段错误 | 漏了 `NULL` 收尾 | 补上 |
| `VipsOperation: class "xxx" not found` | 该算子没编进这个构建 | 换包或重建 |

---

官方文档：[VipsObject 参数机制](https://www.libvips.org/API/current/libvips-object.html)、[Using from C](https://www.libvips.org/API/current/Using-from-C.html)。



<!-- ==================== 06-operations.md ==================== -->

## 06 常用操作

按用途分类。每条给**签名 + 关键选项 + 一行示例**，参数细节见 [附录 A](appendix-a-ops.md)，全部选项用 `vips <算子名>` 查。

约定：`int vips_xxx(VipsImage *in, VipsImage **out, ...)` 里的 `...` 都是选项，以 `NULL` 收尾。

---

## 1. 几何变换

### 裁剪：`vips_extract_area` / `vips_crop`

```c
int vips_extract_area(VipsImage *in, VipsImage **out,
                      int left, int top, int width, int height, ...);
int vips_crop(VipsImage *in, VipsImage **out,
              int left, int top, int width, int height, ...);
```

两者等价（`crop` 是更直观的别名，底层都是 `extract_area` 算子）。**越界会自动收缩**，不会报错，所以裁完记得检查尺寸。

```c
VipsImage *out;
vips_crop(im, &out, 50, 30, 300, 200, NULL);
```

### 缩放：`vips_resize`

```c
int vips_resize(VipsImage *in, VipsImage **out, double scale, ...);
// 选项：kernel（VIPS_KERNEL_*）、gap、vscale、centre
```

`scale` 是**比例**不是目标尺寸。缩小用 `LANCZOS3`（默认），放大用 `CUBIC`/`MITCHELL` 更平滑。

```c
vips_resize(in, &out, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL);

// 横纵不同比例
vips_resize(in, &out, 0.5, "vscale", 0.25, NULL);
```

`kernel` 取值：`NEAREST`（最快，锯齿）、`LINEAR`、`CUBIC`、`MITCHELL`、`LANCZOS2`、`LANCZOS3`（默认，最锐）、`MKS2013`、`MKS2021`（缩小专用，接近 =magick 的 Lanczos）。

### 缩略图：`vips_thumbnail` 系列

```c
int vips_thumbnail(const char *filename, VipsImage **out, int width, ...);
int vips_thumbnail_image(VipsImage *in, VipsImage **out, int width, ...);
int vips_thumbnail_buffer(void *buf, size_t len, VipsImage **out, int width, ...);
```

**做缩略图永远优先用这个**，而不是 `load + resize`：它在解码阶段就使用 JPEG 的 DCT 缩放（`shrink-on-load`），大图能快好几倍、省很多内存。

| 选项 | 类型 | 说明 |
| --- | --- | --- |
| `height` | int | 同时限制高度（默认 `width`） |
| `size` | `VipsSize` | `BOTH`（默认，等比缩进框）、`UP`、`DOWN`（只缩不放）、`FORCE`（强制拉伸） |
| `crop` | `VipsInteresting` | 裁到目标比例：`NONE`、`CENTRE`、`ENTROPY`、`ATTENTION`、`LOW`、`HIGH`、`ALL` |
| `auto-rotate` / `no-rotate` | bool | 按 EXIF 自动旋转（默认开） |
| `linear` | bool | 在线性光下缩放（更符合物理，但慢） |
| `input-profile`/`output-profile` | string | 同时做 ICC 转换 |
| `fail-on` | enum | 坏图处理策略 |

```c
VipsImage *thumb;
vips_thumbnail("in.jpg", &thumb, 160,
               "height", 120,
               "crop", VIPS_INTERESTING_ATTENTION,   // 智能裁切
               "size", VIPS_SIZE_BOTH, NULL);
vips_jpegsave(thumb, "thumb.jpg", "Q", 85, "strip", TRUE, NULL);
```

尺寸语义：

- `width=160`：等比缩到宽 160
- `width=160, height=120, size=BOTH`：等比缩进 160×120 的框（结果可能是 160×107）
- 再加 `crop=...`：先缩到覆盖 160×120，再裁掉多余部分（结果刚好 160×120）

### 智能裁剪：`vips_smartcrop`

```c
int vips_smartcrop(VipsImage *in, VipsImage **out, int width, int height, ...);
// 选项：interesting、premultiplied
```

从原图里找"最有意思"的区域裁成指定尺寸，不缩放。`interesting=ATTENTION` 用视觉显著性，`ENTROPY` 用信息熵。

```c
vips_smartcrop(in, &out, 800, 600, "interesting", VIPS_INTERESTING_ATTENTION, NULL);
```

### 旋转与翻转

```c
int vips_rot(VipsImage *in, VipsImage **out, VipsAngle angle, ...);  // 90 的倍数
int vips_rot90(VipsImage *in, VipsImage **out, ...);
int vips_rot180(VipsImage *in, VipsImage **out, ...);
int vips_rot270(VipsImage *in, VipsImage **out, ...);
int vips_flip(VipsImage *in, VipsImage **out, VipsDirection direction, ...);
int vips_autorot(VipsImage *in, VipsImage **out, ...);   // 按 EXIF Orientation
```

```c
vips_rot(im, &out, VIPS_ANGLE_D90, NULL);
vips_flip(im, &out, VIPS_DIRECTION_HORIZONTAL, NULL);   // 水平镜像
vips_autorot(im, &out, NULL);                           // 手机照片必备
```

任意角度：

```c
int vips_rotate(VipsImage *in, VipsImage **out, double angle, ...);  // 度，逆时针
int vips_similarity(VipsImage *in, VipsImage **out, ...);            // scale + angle + 平移
int vips_affine(VipsImage *in, VipsImage **out, double a, double b, double c, double d, ...);
```

```c
vips_rotate(im, &out, 45.0, "background", bg, "odx", 0.5, "ody", 0.5, NULL);
```

`rotate` 会扩大画布，空白处用 `background` 填充（`odx`/`ody` 控制输出偏移，单位是像素）。

### 画布与拼接

```c
int vips_embed(VipsImage *in, VipsImage **out,
               int x, int y, int width, int height, ...);   // 放进更大的画布
int vips_gravity(VipsImage *in, VipsImage **out,
                 VipsCompassDirection direction, int width, int height, ...);  // 按方位摆放
int vips_join(VipsImage *in1, VipsImage *in2, VipsImage **out,
              VipsDirection direction, ...);                  // 左右/上下拼接
int vips_insert(VipsImage *main, VipsImage *sub, VipsImage **out, int x, int y, ...);
int vips_subsample(VipsImage *in, VipsImage **out, int xfac, int yfac, ...);  // 抽点
```

```c
// 居中放进 1024x768 白底
vips_gravity(im, &out, VIPS_COMPASS_DIRECTION_CENTRE, 1024, 768,
             "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL);

// 左右拼接
vips_join(a, b, &out, VIPS_DIRECTION_HORIZONTAL, "expand", TRUE, NULL);
```

> 拼接要求两张图波段数和格式一致，否则报错。先 `vips_cast` / `vips_colourspace` 对齐。

### 通用重采样：`vips_mapim`

用一张"坐标图"做任意几何变形（每像素两个浮点值给出源坐标）：

```c
int vips_mapim(VipsImage *in, VipsImage **out, VipsImage *index, ...);
```

---

## 2. 色彩与通道

### 色彩空间转换：`vips_colourspace`

```c
int vips_colourspace(VipsImage *in, VipsImage **out, VipsInterpretation space, ...);
gboolean vips_colourspace_issupported(const VipsImage *image);
```

```c
vips_colourspace(in, &out, VIPS_INTERPRETATION_sRGB, NULL);   // 常见：转成 sRGB
vips_colourspace(in, &out, VIPS_INTERPRETATION_HSV, NULL);
```

能转的空间：`B_W`、`sRGB`、`RGB16`、`GREY16`、`scRGB`、`HSV`、`Lab`、`LCh`、`XYZ`、`CMYK`、`YXY`、`Oklab`、`Oklch` 等。转换路径由 libvips 自动选（可能经 Lab 中转），**矩阵是硬编码的近似值**，要精确就得用 ICC。

### ICC：`vips_icc_transform`

```c
int vips_icc_transform(VipsImage *in, VipsImage **out, const char *output_profile, ...);
int vips_icc_import(VipsImage *in, VipsImage **out, ...);   // 输入 profile → Lab
int vips_icc_export(VipsImage *in, VipsImage **out, ...);   // Lab → 输出 profile
```

```c
// 用嵌入的 profile 转 sRGB
vips_icc_transform(in, &out, "sRGB", "embedded", TRUE, NULL);

// 明确指定输入 profile
vips_icc_transform(in, &out, "/usr/share/color/icc/sRGB.icc",
                   "input-profile", "AdobeRGB1998.icc", NULL);
```

`"sRGB"`、`"cmyk"`、`"p3"` 这些是内置的短名，会从 `VIPS_ICC_DIR`（编译时的 `share/color/icc`）找。**找不到 profile 会失败**，生产环境建议传绝对路径。

### 通道操作

```c
int vips_extract_band(VipsImage *in, VipsImage **out, int band, ...);      // 取一个通道
int vips_bandjoin(VipsImage **in, VipsImage **out, int n, ...);            // 拼通道
int vips_bandjoin_const(VipsImage *in, VipsImage **out, double *c, int n, ...); // 加常数通道
int vips_bandmean(VipsImage *in, VipsImage **out, ...);                    // 通道求平均
int vips_bandbool(VipsImage *in, VipsImage **out, VipsOperationBoolean op, ...); // 通道间逻辑
```

```c
// 取 alpha（RGBA 的第 4 个通道，0 基是 3）
vips_extract_band(rgba, &alpha, 3, NULL);

// 给 RGB 加一个全 255 的 alpha 通道
vips_bandjoin_const(rgb, &rgba, (double[]){255}, 1, NULL);
```

### 透明处理

```c
int vips_premultiply(VipsImage *in, VipsImage **out, ...);
int vips_unpremultiply(VipsImage *in, VipsImage **out, ...);
int vips_flatten(VipsImage *in, VipsImage **out, ...);      // 把 alpha 合成到底色上
```

**预乘（premultiply）**是多通道插值/缩放的正确做法：先乘 alpha，处理完再除回去。

```c
VipsImage *pre, *scaled, *post;
vips_premultiply(rgba, &pre, NULL);
vips_resize(pre, &scaled, 0.5, NULL);
vips_unpremultiply(scaled, &post, NULL);
```

> `vips_flatten` 要求图**带 alpha 通道**（4 波段）。对 3 波段图调用会报
> `linear: vector must have 1 or 2 elements`——先 `bandjoin_const` 加个 alpha。

### 合成：`vips_composite`

```c
int vips_composite(VipsImage **in, VipsImage **out, int n, int *mode, ...);
// mode 是 VipsBlendMode 数组：VIPS_BLEND_MODE_OVER / ADD / MULTIPLY / SCREEN / ...
```

```c
VipsImage *in[] = { base, overlay };
int mode[] = { VIPS_BLEND_MODE_OVER, VIPS_BLEND_MODE_ADD };

vips_composite(in, &out, 2, mode,
               "compositing-space", VIPS_INTERPRETATION_sRGB, NULL);
```

注意：**输出的波段数可能比输入多**（libvips 会自动加 alpha，实测两个 3 波段输入得到 4 波段输出）。要 3 波段就再 `vips_flatten`。

---

## 3. 算术与逻辑

### 线性变换：`vips_linear`

```c
int vips_linear(VipsImage *in, VipsImage **out, const double *a, const double *b, int n, ...);
```

逐通道计算 `out = a * in + b`，`n` 是数组长度（1 表示所有通道同参数）。

```c
// 亮度 ×1.2，偏移 +10
double a = 1.2, b = 10;
vips_linear(in, &out, &a, &b, 1, NULL);

// 每个通道不同：反相（255 - x）
double ma[] = {-1, -1, -1}, mb[] = {255, 255, 255};
vips_linear(in, &out, ma, mb, 3, NULL);
```

### 双图运算

```c
int vips_add(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_subtract(VipsImage *in1, VipsImage *in2, VipsImage **out, ...);
int vips_multiply(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_divide(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_maxpair(...); int vips_minpair(...); int vips_remainder(...);
int vips_ifthenelse(VipsImage *cond, VipsImage *in1, VipsImage *in2, VipsImage **out, ...);
```

```c
// 按 mask 混合两张图（mask 是 0/255 的单通道图）
vips_ifthenelse(mask, a, b, &out, "blend", TRUE, NULL);
```

### 单图数学

```c
int vips_invert(VipsImage *in, VipsImage **out, ...);            // 255 - x（按格式最大值）
int vips_abs(VipsImage *in, VipsImage **out, ...);
int vips_sign(VipsImage *in, VipsImage **out, ...);
int vips_math(VipsImage *in, VipsImage **out, VipsOperationMath op, ...);  // sin/cos/log/exp...
int vips_round(VipsImage *in, VipsImage **out, VipsOperationRound op, ...); // rint/ceil/floor
int vips_clamp(VipsImage *in, VipsImage **out, ...);              // 选项 min/max
int vips_cast(VipsImage *in, VipsImage **out, VipsBandFormat format, ...);
```

```c
vips_math(in, &out, VIPS_OPERATION_MATH_LOG, NULL);
vips_round(in, &out, VIPS_OPERATION_ROUND_CEIL, NULL);
vips_clamp(in, &out, "min", 0.0, "max", 255.0, NULL);
vips_cast(in, &out, VIPS_FORMAT_UCHAR, NULL);
```

### 条件与比较

```c
int vips_relational(VipsImage *left, VipsImage *right, VipsImage **out,
                    VipsOperationRelational rel, ...);   // EQ/NE/LESS/LESSEQ/MORE/MOREEQ
int vips_boolean(VipsImage *left, VipsImage *right, VipsImage **out,
                 VipsOperationBoolean op, ...);          // AND/OR/EOR/LSHIFT/RSHIFT
int vips_switch(VipsImage **tests, VipsImage **out, int n, ...);
```

比较的结果是 0/255 的 `uchar` 图，可当 mask 用。

---

## 4. 卷积与滤波

```c
int vips_conv(VipsImage *in, VipsImage **out, VipsImage *mask, ...);
int vips_convsep(VipsImage *in, VipsImage **out, VipsImage *mask, ...);   // 可分离核，更快
int vips_gaussblur(VipsImage *in, VipsImage **out, double sigma, ...);
int vips_sharpen(VipsImage *in, VipsImage **out, ...);                    // 反锐化掩模
int vips_sobel(VipsImage *in, VipsImage **out, ...);
int vips_canny(VipsImage *in, VipsImage **out, ...);
int vips_rank(VipsImage *in, VipsImage **out, int width, int height, int index, ...);
int vips_median(VipsImage *in, VipsImage **out, int size, ...);
int vips_morph(VipsImage *in, VipsImage **out, VipsImage *mask, VipsOperationMorphology morph, ...);
int vips_compass(VipsImage *in, VipsImage **out, VipsImage *mask, ...);   // 旋转卷积核
```

```c
vips_gaussblur(in, &out, 2.5, NULL);                       // sigma = 2.5
vips_median(in, &out, 3, NULL);                            // 3x3 中值，去椒盐噪声
vips_rank(in, &out, 5, 5, -1, NULL);                       // 5x5 最大值滤波（-1 = 最大）
vips_sharpen(in, &out, "sigma", 1.2, "m1", 0.5, NULL);
```

`vips_conv` 的 `mask` 是一张 `double` 单通道图，用 `vips_matrixload()` 从文本矩阵文件读：

```
3 3
1 1 1
1 1 1
1 1 1
1 9
```

```c
VipsImage *mask;
vips_matrixload("blur3x3.mat", &mask, NULL);
vips_conv(in, &out, mask, "precision", VIPS_PRECISION_INTEGER, NULL);
```

`precision`：`INTEGER`（快，8 位精度够用时）、`FLOAT`（默认，准确）、`APPROXIMATE`。

形态学（腐蚀/膨胀）：

```c
// 3x3 方形结构元素
VipsImage *se;
vips_black(&se, 3, 3, NULL);   // 简化：全 1 的 mask 用 matrix 更方便
vips_morph(binary, &out, se, VIPS_OPERATION_MORPHOLOGY_ERODE, NULL);
```

---

## 5. 统计与分析

```c
int vips_avg(VipsImage *in, double *out, ...);
int vips_min(VipsImage *in, double *out, ...);       // 选项 x/y/out-array
int vips_max(VipsImage *in, double *out, ...);
int vips_deviate(VipsImage *in, double *out, ...);   // 标准差
int vips_stats(VipsImage *in, VipsImage **out, ...); // 一次算全部
int vips_hist_find(VipsImage *in, VipsImage **out, ...);   // 直方图
int vips_hist_equal(VipsImage *in, VipsImage **out, ...);  // 直方图均衡
int vips_hist_norm(VipsImage *in, VipsImage **out, ...);
int vips_hist_cum(VipsImage *in, VipsImage **out, ...);
int vips_hist_ismonotonic(VipsImage *in, gboolean *out, ...);
int vips_hist_local(VipsImage *in, VipsImage **out, int width, int height, ...);  // CLAHE
int vips_hist_match(VipsImage *in, VipsImage *ref, VipsImage **out, ...);
int vips_project(VipsImage *in, VipsImage **columns, VipsImage **rows, ...);
int vips_profile(VipsImage *in, VipsImage **columns, VipsImage **rows, ...);
```

```c
double avg, dev;
vips_avg(im, &avg, NULL);
vips_deviate(im, &dev, NULL);

VipsImage *hist;
vips_hist_find(im, &hist, NULL);   // 256 x 1 的 uchar 图，interpretation = histogram

// 自适应直方图均衡（局部对比度增强）
vips_hist_local(im, &out, 64, 64, NULL);
```

`vips_stats` 返回一张 `bands × 6` 的图，每行是：最小值、最大值、和、平方和、均值、标准差。

---

## 6. 生成图像

```c
int vips_black(VipsImage **out, int width, int height, ...);        // 选项 bands
int vips_xyz(VipsImage **out, int width, int height, ...);          // 像素值 = 坐标
int vips_grey(VipsImage **out, int width, int height, ...);         // 水平灰度渐变
int vips_sines(VipsImage **out, int width, int height, ...);        // 正弦波
int vips_zone(VipsImage **out, int width, int height, ...);         // 波带片
int vips_eye(VipsImage **out, int width, int height, ...);          // 眼图测试图
int vips_gaussnoise(VipsImage **out, int width, int height, ...);   // 高斯噪声
int vips_mask_ideal(VipsImage **out, int width, int height, double frequency_cutoff, ...);
int vips_mask_gaussian(VipsImage **out, int width, int height, double frequency_cutoff, double amplitude_cutoff, ...);
```

```c
VipsImage *blank, *noise, *heavy;
vips_black(&blank, 512, 512, "bands", 3, NULL);
vips_gaussnoise(&noise, 512, 512, "sigma", 20.0, "seed", 42, NULL);
vips_add(blank, noise, &heavy, NULL);
```

`mask_*` 是频域滤波用的，配合 `vips_fwfft` / `vips_invfft`。
**注意**：这两个算子依赖 FFTW，本手册配套的静态包没有编（见 [附录 A](appendix-a-ops.md#7-频域)）。

---

## 7. 绘制

libvips 的绘制是**原地修改**（in-place），所以必须作用在内存图上：

```c
int vips_draw_rect(VipsImage *image, double *ink, int n, int left, int top, int width, int height, ...);
int vips_draw_circle(VipsImage *image, double *ink, int n, int cx, int cy, int radius, ...);
int vips_draw_line(VipsImage *image, double *ink, int n, int x1, int y1, int x2, int y2, ...);
int vips_draw_mask(VipsImage *image, double *ink, int n, VipsImage *mask, int x, int y, ...);
int vips_draw_image(VipsImage *image, VipsImage *sub, int x, int y, ...);
int vips_draw_smudge(VipsImage *image, int left, int top, int width, int height, ...);
int vips_draw_flood(VipsImage *image, double *ink, int n, int x, int y, ...);
```

```c
// 必须先物化成内存图，否则绘制会失败
VipsImage *canvas = vips_image_new_from_file("base.jpg", NULL);
VipsImage *mem = vips_image_copy_memory(canvas);
g_object_unref(canvas);

double red[] = {255, 0, 0};
vips_draw_rect(mem, red, 3, 20, 20, 100, 50, "fill", TRUE, NULL);
vips_draw_line(mem, red, 3, 0, 0, 200, 200, NULL);

vips_jpegsave(mem, "drawn.jpg", NULL);
g_object_unref(mem);
```

`ink` 的长度 `n` 必须等于波段数（RGB 传 3 个）。

---

## 8. 文字（本包不支持）

```c
int vips_text(VipsImage **out, const char *text, ...);   // 选项 font、width、align、dpi...
```

`vips_text` 依赖 **pango + cairo + fontconfig**。本手册配套的静态包没有编进去，调用会得到"算子不存在"。需要文字就换用完整 build（发行版包），或者在 vcpkg 里加 `pangocairo` feature 自行重建。

---

## 9. 常用组合（复制粘贴用）

**生成缩略图并转 sRGB**

```c
VipsImage *thumb;
vips_thumbnail("in.heic", &thumb, 512,
               "height", 512, "crop", VIPS_INTERESTING_CENTRE,
               "input-profile", "embedded", "output-profile", "sRGB", NULL);
vips_jpegsave(thumb, "thumb.jpg", "Q", 85, "strip", TRUE, NULL);
```

**裁剪 + 缩放 + 锐化 + 存 TIFF**

```c
VipsImage *crop, *small, *sharp, *out;
vips_crop(im, &crop, 50, 30, 300, 200, NULL);
vips_resize(crop, &small, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL);
vips_sharpen(small, &sharp, "sigma", 1.2, NULL);

VipsArrayDouble *bg = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_embed(sharp, &out, 10, 10,
           vips_image_get_width(sharp) + 20, vips_image_get_height(sharp) + 20,
           "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL);
vips_area_unref(VIPS_AREA(bg));

vips_tiffsave(out, "out.tif", "compression", VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE,
              "tile", TRUE, "tile-width", 128, "tile-height", 128, NULL);
```

**合成两张图**

```c
VipsImage *in[] = { base, overlay };
int mode[] = { VIPS_BLEND_MODE_OVER, VIPS_BLEND_MODE_ADD };
VipsImage *out;
vips_composite(in, &out, 2, mode, "compositing-space", VIPS_INTERPRETATION_sRGB, NULL);
```

---

官方文档：[函数总览](https://www.libvips.org/API/current/modules.html)（按头文件分：conversion、arithmetic、colour、convolution、resample、morphology、histogram、create、draw）。



<!-- ==================== 07-memory-and-errors.md ==================== -->

## 07 内存与错误

libvips 的内存模型很简单：**谁拿到引用谁负责释放**，没有 GC，没有隐式拷贝。错误模型也很简单：**全局错误缓冲 + 返回值**，没有异常（C 层）。

---

## 1. 引用计数规则

`VipsImage` 是 GObject，用引用计数管理生命周期。

### 三条规则

**规则一：返回 `VipsImage *` 的函数给你一个引用**

```c
VipsImage *im = vips_image_new_from_file("a.jpg", NULL);   // 你的引用 +1
// ...
g_object_unref(im);                                        // 还回去
```

**规则二：参数带 `VipsImage **` 的，通过它给你一个引用**

```c
VipsImage *out = NULL;
vips_resize(im, &out, 0.5, NULL);   // out 也是你的，+1
g_object_unref(out);
```

**规则三：传给下一个算子后，你可以立刻释放自己的引用**

```c
VipsImage *in  = vips_image_new_from_file("a.jpg", NULL);
VipsImage *mid = NULL;
vips_resize(in, &mid, 0.5, NULL);
g_object_unref(in);                 // 安全！mid 内部持有 in

VipsImage *out = NULL;
vips_sharpen(mid, &out, NULL);
g_object_unref(mid);                // 同样安全
vips_jpegsave(out, "b.jpg", NULL);
g_object_unref(out);
```

这是 libvips 代码能写得很短的原因——但它要求你真的理解"下游会持有上游"。

### 安全宏

```c
#define VIPS_UNREF(x) { if (x) { g_object_unref(x); x = NULL; } }

VIPS_UNREF(im);   // im 为 NULL 时什么都不做
```

项目里建议统一用 `VIPS_UNREF`，避免忘记判空。

### 常见泄漏

| 写法 | 问题 |
| --- | --- |
| `vips_resize(im, &out, ...)` 后没有 `unref(out)` | 每次调用漏一张图 |
| `vips_operation_new()` 后没 `vips_object_unref_outputs()` | 输出参数漏 |
| `vips_image_get_fields()` 返回的 `gchar **` 没 `g_strfreev()` | 字符串数组漏 |
| `vips_image_write_to_buffer()` 的 `buf` 没 `g_free()` | 整块像素漏 |
| `vips_array_double_newv()` 没 `vips_area_unref(VIPS_AREA(x))` | 小漏，但高频调用可观 |
| `vips_interpolate_new()` 没 `g_object_unref()` | 小漏 |

### 非 VipsImage 的返回值

| 返回类型 | 怎么释放 |
| --- | --- |
| `void *`（`write_to_buffer`、`write_to_memory`） | `g_free()` |
| `char *`（`vips_error_buffer_copy`） | `g_free()` |
| `gchar **`（`vips_image_get_fields`） | `g_strfreev()` |
| `VipsArrayDouble *` / `VipsArrayInt *` | `vips_area_unref(VIPS_AREA(x))` |
| `VipsBlob *` | `vips_area_unref(VIPS_AREA(x))` |
| `VipsSource *` / `VipsTarget *` | `g_object_unref()` |

---

## 2. 错误处理

### 错误是"全局缓冲 + 返回值"

```c
VipsImage *im = vips_image_new_from_file("nope.png", NULL);
if (!im) {
    // 失败原因在全局缓冲里
    fprintf(stderr, "%s\n", vips_error_buffer());   // VipsForeignLoad: file "nope.png" does not exist
    vips_error_clear();                            // 处理完必须清
}
```

**关键特性**：错误缓冲是**累积**的，不清空会一直挂着，导致后续的"成功"也被误判。

```c
vips_error_buffer();   // 读：返回 const char *，不要释放
vips_error_buffer_copy();  // 复制一份 char *，用完 g_free
vips_error_clear();    // 清空当前线程可见的错误
```

### 用返回值判断成功

```c
if (vips_jpegsave(im, "a.jpg", NULL) != 0) {
    // 返回非 0 表示失败
}
```

- 返回 `int` 的算子：0 成功，-1 失败
- 返回指针的构造函数：`NULL` 失败
- 返回 `void` 的（如 `vips_draw_rect` 之外的绘制类）：见具体原型

### `vips_error_exit` 的语义

```c
if (vips_jpegsave(im, "a.jpg", NULL))
    vips_error_exit(NULL);      // 打印错误缓冲 → exit(1)
```

它**不返回**。脚本和命令行工具里最省事，但库代码里千万别用（会把宿主进程干掉）。

### 自定义错误

自己写算子/工具时，用同样的机制：

```c
vips_error("myapp", "无法处理 %s：尺寸 %dx%d", name, w, h);
return -1;

// 带 errno
vips_error_system(errno, "myapp", "打开 %s 失败", path);

// 转成 GError（和 GLib 生态对接）
GError *error = NULL;
vips_error_g(&error);
```

### 多线程注意（重要）

错误缓冲是**进程级全局**的（内部有锁保护，但内容共享）。这意味着：

```c
// ❌ 两个线程同时操作，错误信息会互相串
thread A: vips_jpegsave(...) 失败
thread B: vips_jpegsave(...) 失败
// 你读到的错误可能是 A 的，也可能是 B 的
```

正确做法：

- 每个工作线程在开始处理前 `vips_error_clear()`，处理完**立即**读错误并转成自己的结构；
- 或者给错误处理加自己的锁，把"失败 → 读取错误 → 清空"作为一个原子段；
- 不要跨线程读错误缓冲。

```c
static GMutex err_lock;

// 失败路径
g_mutex_lock(&err_lock);
char *msg = g_strdup(vips_error_buffer());
vips_error_clear();
g_mutex_unlock(&err_lock);
log_error(id, msg);
g_free(msg);
```

---

## 3. 内存追踪

libvips 自己统计所有图像内存分配，可以拿来排查泄漏：

```c
size_t cur  = vips_tracked_get_mem();          // 当前占用（字节）
size_t peak = vips_tracked_get_mem_highwater();// 峰值
int    n    = vips_tracked_get_allocs();       // 当前分配块数
int    files = vips_tracked_get_files();       // 当前打开的临时文件数
```

典型用法：

```c
size_t before = vips_tracked_get_mem();
process_one_file(...);
size_t after = vips_tracked_get_mem();
if (after > before)
    fprintf(stderr, "泄漏 %zu 字节\n", after - before);
```

开 `VIPS_LEAK=1` 环境变量（或 `vips_leak_set(TRUE)`）后，`vips_shutdown()` 时会打印所有未释放的对象及其创建位置——排查泄漏的终极手段。

---

## 4. 缓存与内存上限

libvips 会缓存**算子结果**（不是图像文件），以支持"同一张图被多处使用"：

```c
vips_cache_set_max(100);                       // 最多缓存 100 个算子（默认 100）
vips_cache_set_max_mem(200 * 1024 * 1024);     // 缓存内存上限，默认 100 MB
vips_cache_set_max_files(0);                   // 最多缓存多少临时文件
```

**服务端标准做法**：每个请求结束前把缓存清掉，避免内存越用越多：

```c
vips_cache_set_max(0);            // 简单粗暴：完全关掉缓存
// 或者
vips_cache_drop_all();            // 保留配置，清空当前内容
vips_cache_set_max_mem(64 * 1024 * 1024);
```

> `vips_cache_set_max(0)` 会让重复使用的算子重新计算，吞吐量下降。更常见的折中是
> `vips_cache_set_max(10)` + 限制 `max_mem`。

---

## 5. 临时文件与"直接内存"阈值

libvips 在管线中间结果太大时会把像素落到临时文件（`.v` 格式）：

```c
vips_cache_set_disc_threshold(1 << 20);   // 默认 100 MB
vips_cache_drop_all();
```

环境变量 `VIPS_DISC_THRESHOLD` 也能设，单位字节。临时目录由 `TMPDIR` 决定：

```sh
export TMPDIR=/var/tmp/vips   # 超大图处理时建议单独挂个大盘
```

如果服务器是只读文件系统或者不希望落盘，把阈值调大，代价是内存吃得更多。

---

## 6. 生命周期反模式

**❌ 把 `VipsImage *` 存进全局变量，在另一个线程用**

```c
static VipsImage *g_image;    // 别这样
```
不是线程安全的。要共享，物化成像素缓冲区（`vips_image_write_to_memory`），或者每次重新加载。

**❌ 在回调里 `unref` 正在用的图**

```c
g_signal_connect(im, "eval", cb, im);   // 回调里 unref(im) → 悬空
```

**❌ 忘了 `vips_shutdown()`**

不调用不会崩，但泄漏检查、临时文件清理、线程池回收都不会执行。**长驻服务里建议不调**（省得下次 `VIPS_INIT` 重建），**命令行工具里建议调**。

**❌ 在多线程里共用同一个 `VipsImage` 求值**

同一个惰性节点被两个线程同时触发求值，会重复计算甚至报错。共享的是"物化后的图"而不是"管线"。

---

## 7. 一段可以照抄的模板

```c
typedef struct {
    char *jpeg;
    size_t len;
    char *err;
} Result;

Result *process(const unsigned char *data, size_t size) {
    Result *r = g_new0(Result, 1);
    VipsImage *in = NULL, *thumb = NULL;

    vips_error_clear();                       // ① 先清

    in = vips_image_new_from_buffer_copy(data, size, "", NULL);
    if (!in) goto fail;

    if (vips_thumbnail_image(in, &thumb, 256, NULL)) goto fail;

    if (vips_jpegsave_buffer(thumb, (void **) &r->jpeg, &r->len, "Q", 85, NULL))
        goto fail;

    VIPS_UNREF(thumb);
    VIPS_UNREF(in);
    return r;

fail:
    VIPS_UNREF(thumb);
    VIPS_UNREF(in);
    r->err = g_strdup(vips_error_buffer());   // ② 立刻复制
    vips_error_clear();                       // ③ 立刻清空
    return r;
}
```

调用方：`r->err` 非空就是失败，用完 `g_free(r->err); g_free(r->jpeg); g_free(r);`。

---

官方文档：[Error handling](https://www.libvips.org/API/current/libvips-error.html)、[Memory](https://www.libvips.org/API/current/libvips-memory.html)。



<!-- ==================== 08-cpp.md ==================== -->

## 08 C++ API

C++ 接口是 C API 的一层薄封装（`libvips-cpp`），目标只有一个：**让链式调用和错误处理写起来舒服**。它没有隐藏 libvips 的任何语义——[02 章](02-concepts.md)讲的惰性求值、顺序访问、引用计数规则，在 C++ 里同样成立，只是引用计数被 RAII 接管了。

```cpp
#include <vips/vips8>
using namespace vips;
```

链接：

```cmake
target_link_libraries(app PRIVATE libvips::vips-cpp)   # 会自动带上 vips 及其依赖
```

---

## 1. 和 C 的对照

| | C | C++ |
| --- | --- | --- |
| 图像 | `VipsImage *` | `VImage` |
| 创建 | `vips_image_new_from_file(...)` | `VImage::new_from_file(...)` |
| 调用算子 | `vips_resize(in, &out, 0.5, ...)` | `in.resize(0.5, ...)` |
| 选项 | `"Q", 90, NULL` | `VImage::option()->set("Q", 90)` |
| 释放 | `g_object_unref(im)` | 自动（析构时） |
| 出错 | 返回 -1 + 全局错误缓冲 | 抛 `VError` 异常 |
| 链式 | 不支持 | `im.crop(...).resize(...).gaussblur(...)` |

---

## 2. 基本用法

```cpp
#include <vips/vips8>
#include <cstdio>

using namespace vips;

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0]))
        vips_error_exit(nullptr);

    try {
        VImage in = VImage::new_from_file("test.jpg");

        VImage thumb = in.thumbnail_image(160,
            VImage::option()->set("height", 120)
                            ->set("crop", VIPS_INTERESTING_CENTRE));

        std::printf("thumb %d x %d\n", thumb.width(), thumb.height());
        thumb.write_to_file("thumb.jpg",
            VImage::option()->set("Q", 85));
    }
    catch (const VError &e) {
        std::fprintf(stderr, "失败: %s\n", e.what());
        return 1;
    }
    return 0;
}
```

`VImage` 是值语义的引用计数包装：

```cpp
VImage a = VImage::new_from_file("a.jpg");
VImage b = a;            // 共享同一个底层对象，引用 +1
VImage c = a.copy_memory();  // 新的对象（已物化）
```

**注意**：`b = a` 不会拷贝像素，只是多一个引用。真要复制像素用 `copy_memory()`。

---

## 3. 链式调用

C++ 层为每个算子生成了成员函数，所以可以一路点下去：

```cpp
VImage out = in
    .crop(40, 20, 200, 160)
    .resize(0.5, VImage::option()->set("kernel", VIPS_KERNEL_LANCZOS3))
    .gaussblur(1.5);

out.write_to_file("out.webp", VImage::option()->set("Q", 80));
```

每个成员函数返回新的 `VImage`，原来的不受影响（[惰性](02-concepts.md)：这些都只是建节点）。

需要给某个中间步骤加选项时，链式写法会变长，可以拆开：

```cpp
VImage cropped = in.crop(40, 20, 200, 160);
VImage small   = cropped.resize(0.5, VImage::option()->set("kernel", VIPS_KERNEL_LANCZOS3));
VImage out     = small.gaussblur(1.5);
```

---

## 4. `VOption`：选项构造器

```cpp
VImage::option()
    ->set("Q", 90)                          // int
    ->set("sigma", 1.5)                     // double
    ->set("strip", true)                    // bool
    ->set("profile", "sRGB.icc")            // const char *
    ->set("kernel", VIPS_KERNEL_LANCZOS3)   // 枚举（其实是 int）
    ->set("background", std::vector<double>{255, 255, 255})   // 数组
    ->set("mask", mask_image)               // VImage
```

`set()` 的重载覆盖了所有参数类型：

| 参数类型 | C++ 写法 |
| --- | --- |
| 整数 | `set("Q", 90)` |
| 浮点 | `set("sigma", 1.5)` |
| 布尔 | `set("strip", true)` |
| 字符串 | `set("profile", "sRGB.icc")` |
| 枚举 | `set("kernel", VIPS_KERNEL_LANCZOS3)` |
| 浮点数组 | `set("background", std::vector<double>{255, 255, 255})` |
| 整数数组 | `set("mode", std::vector<int>{VIPS_BLEND_MODE_OVER})` |
| 图像数组 | `set("in", std::vector<VImage>{a, b})` |
| 输出参数 | 传指针：`set("x", &x)`、`set("out", &out)` |

对照 [05 章](05-options.md)：C 里那个"数组必须传 `VipsArrayDouble *`"的坑，在 C++ 里用 `std::vector<double>` 就没了——这是 C++ 层最实在的好处。

输出参数（比如 `vips_min` 的 `x`/`y`）：

```cpp
int x = 0, y = 0;
double minimum = in.min(VImage::option()->set("x", &x)->set("y", &y));
std::printf("min=%.3f at (%d, %d)\n", minimum, x, y);
```

---

## 5. 构造与输出

```cpp
// 构造
VImage::new_from_file("a.jpg", VImage::option()->set("access", VIPS_ACCESS_SEQUENTIAL));
VImage::new_from_buffer(buf, len, "");
VImage::new_from_buffer(std::string(buf, len), "");        // std::string 重载
VImage::new_from_source(source, "");
VImage::new_from_memory(pixels, size, width, height, bands, VIPS_FORMAT_UCHAR);
VImage::new_from_memory_copy(pixels, size, width, height, bands, VIPS_FORMAT_UCHAR);
VImage::new_memory();                                       // 空内存图，自己填
VImage::new_temp_file(".v");                                // 落盘的临时图
VImage::new_matrix(3, 3);                                   // 3x3 矩阵（卷积核用）

// 输出
img.write_to_file("out.jpg", VImage::option()->set("Q", 90));
void *buf = nullptr; size_t len = 0;
img.write_to_buffer(".png[compression=9]", &buf, &len);
g_free(buf);
size_t size = 0;
void *pixels = img.write_to_memory(&size);                 // 原始像素
g_free(pixels);                                            // 注意：用 g_free
```

`write_to_memory` 与 `copy_memory` 的区别：前者给你**裸像素缓冲区**（要自己 `g_free`），后者给你**另一张 VipsImage**。

---

## 6. 属性访问

```cpp
int w = img.width();
int h = img.height();
int b = img.bands();
VipsBandFormat f = img.format();
VipsInterpretation i = img.interpretation();
bool alpha = img.has_alpha();
VipsAngle orient = img.orientation();      // EXIF 方向
const char *name = img.filename();
```

元数据：

```cpp
img.set("my-field", 42);                   // int
img.set("my-text", "hello");               // string
double v = img.get_double("my-field2");
std::string s = img.get_string("my-field");
GType t = img.get_typeof("exif-ifd0-Make");  // 0 表示没有这个字段
```

---

## 7. 像素级访问

三种方式，按需要选：

**① 拿整块像素（最简单）**

```cpp
const void *pixels = img.data();   // 触发求值，全部进内存
// 注意：返回值不需要释放，随 img 生命周期
```

`data()` 会把整张图算完放进内存，大图慎用。

**② 按区域访问（推荐）**

```cpp
VRegion region = img.region(0, 0, 100, 100);   // 左、上、宽、高
VipsRegion *r = region.get_region();
VipsRect *rect = &r->valid;
VipsPel *p = VIPS_REGION_ADDR(r, rect->left, rect->top);
// 逐像素读：p[y * VIPS_REGION_LSKIP(r) + x * 3]
```

**③ 自己建内存图写像素**

```cpp
VImage canvas = VImage::new_memory();
// 或者从已有数据构造
VImage img = VImage::new_from_memory(pixels, size, w, h, 3, VIPS_FORMAT_UCHAR);
```

---

## 8. 绘图

绘制类是原地操作。C++ 里会自动处理"物化"，不用像 C 那样手动 `copy_memory`：

```cpp
VImage canvas = VImage::new_from_file("base.jpg");
canvas.draw_rect(std::vector<double>{255, 0, 0}, 20, 20, 100, 50,
                 VImage::option()->set("fill", true));
canvas.draw_circle(std::vector<double>{0, 255, 0}, 100, 100, 30,
                   VImage::option()->set("fill", true));
canvas.write_to_file("drawn.jpg");
```

> 原地操作**不是线程安全的**（`inplace()` 的注释明确说明了）。同一张图不要跨线程绘制。

---

## 9. 错误处理

C++ 层把所有 C 的 `-1` 返回值转成了异常：

```cpp
try {
    VImage in = VImage::new_from_file("nope.png");
}
catch (const VError &e) {
    std::fprintf(stderr, "%s\n", e.what());
    // VipsForeignLoad: file "nope.png" does not exist
}
```

`VError` 继承自 `std::exception`，`what()` 返回 libvips 的错误缓冲内容（出异常时会自动清空缓冲）。

**注意异常安全**：`VImage` 是 RAII 的，异常传播时会自动 `unref`，所以不需要写 `catch` 里的清理代码。但**裸指针**（比如 `write_to_buffer` 拿到的 `buf`）不会自动释放：

```cpp
void *buf = nullptr; size_t len = 0;
try {
    img.write_to_buffer(".jpg[Q=90]", &buf, &len);
    // ... 用 buf
}
catch (const VError &e) { /* buf 可能已分配也可能没有 */ }
g_free(buf);      // 无论如何都释放一次（g_free(NULL) 是安全的）
```

---

## 10. 动态调用

算子名在运行时才知道时：

```cpp
VImage out = VImage::call("resize",
    VImage::option()->set("in", in)->set("scale", 0.5)->set("out", &out));
```

或者字符串接口：

```cpp
VImage out = img.call_option_string("jpegsave_buffer", "Q=90,strip");
```

---

## 11. 与 C API 混用

```cpp
VipsImage *raw = vips_image_new_from_file("a.jpg", NULL);
VImage wrapped(raw);                 // 接管所有权（默认 STEAL）
// 或者只借用引用：
VImage borrowed(raw, VImage::VSteal::NOSTEAL);
```

反过来：

```cpp
VImage img = VImage::new_from_file("a.jpg");
VipsImage *raw = img.get_image();     // 借用，不要 unref
```

混用时**极易双重释放**。能全程用 C++ 就全程用 C++。

---

## 12. 一个完整的小工具

```cpp
// 把目录里所有图片转成缩略图 + WebP
#include <vips/vips8>
#include <cstdio>
#include <string>

using namespace vips;

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(nullptr);
    if (argc < 4) {
        std::fprintf(stderr, "用法: %s <输入> <输出> <宽度>\n", argv[0]);
        return 2;
    }

    int width = std::atoi(argv[3]);
    int failures = 0;

    try {
        VImage in = VImage::new_from_file(argv[1],
            VImage::option()->set("access", VIPS_ACCESS_SEQUENTIAL));

        VImage thumb = in.thumbnail_image(width,
            VImage::option()->set("size", VIPS_SIZE_DOWN)
                            ->set("auto-rotate", true));

        thumb.write_to_file(argv[2],
            VImage::option()->set("Q", 85)->set("strip", true));

        std::printf("%s: %dx%d -> %s\n", argv[1],
                    thumb.width(), thumb.height(), argv[2]);
    }
    catch (const VError &e) {
        std::fprintf(stderr, "%s: %s\n", argv[1], e.what());
        failures++;
    }

    return failures ? 1 : 0;
}
```

编译：

```cmake
target_link_libraries(app PRIVATE libvips::vips-cpp)
```

注意 `#include <cstdlib>`，上面代码里用了 `std::atoi`。

---

官方文档：[Using from C++](https://www.libvips.org/API/current/Using-from-C++.html)、[VImage 类参考](https://www.libvips.org/API/current/classvips_1_1VImage.html)。



<!-- ==================== 09-performance.md ==================== -->

## 09 性能调优

libvips 之所以快，是因为它把"读一行 → 处理 → 写一行"的流水线做到了极致。**你写代码的方式决定了它有多快**。这一章按收益从大到小排。

---

## 1. 第一大原则：缩略图用 `thumbnail`，别自己 `load + resize`

```c
// ❌ 慢：完整解码 → 再缩小。一张 6000×4000 的 JPEG 要解 72 MB
VipsImage *im = vips_image_new_from_file("big.jpg", NULL);
VipsImage *small;
vips_resize(im, &small, 0.1, NULL);

// ✅ 快：解码时就用 DCT 缩放（shrink-on-load），跳过 90% 的像素
VipsImage *small;
vips_thumbnail("big.jpg", &small, 600, NULL);
```

实测差异通常是 **3–10 倍**，取决于缩放比例。`vips_thumbnail` 会：

1. 读 JPEG 头部，决定 `shrink` 因子（1/2、1/4、1/8）；
2. 用 libjpeg 的 `scale_num/scale_denom` 直接输出小图；
3. 只对小图做高质量重采样。

自己写等价代码也可以：

```c
VipsImage *im = vips_image_new_from_file("big.jpg", "shrink", 4, NULL);  // 直接 1/4
```

---

## 2. 顺序访问 + 一遍到底

```c
VipsImage *in = vips_image_new_from_file("huge.tif",
                                         "access", VIPS_ACCESS_SEQUENTIAL, NULL);
VipsImage *out;
vips_sharpen(in, &out, "sigma", 1.0, NULL);
vips_tiffsave(out, "out.tif", "compression", VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE, NULL);
```

区别（处理 20000×20000 的图）：

| 方式 | 峰值内存 |
| --- | --- |
| 默认随机访问 | 可能几 GB（要缓存解码结果） |
| `access=sequential` | 几十 MB（只留几行） |

**代价**：只能从前到后读一遍。一旦你写了"先算直方图、再保存"这种两次遍历的代码，就会报 `out of order read`。

需要多次遍历时的正确做法：

```c
// 方案 A：物化（图不大时最省心）
VipsImage *flat = vips_image_copy_memory(in);

// 方案 B：加缓存（图很大但内存够）
VipsImage *cached;
vips_tilecache(in, &cached, "tile-width", 512, "tile-height", 512,
               "max-tiles", 2000, NULL);

// 方案 C：重排管线，一次遍历完成所有事
// 比如"均值 + 保存"：先保存，再从已保存的小图算统计
```

---

## 3. 别让同一张图被算两遍

```c
// ❌ 三条独立管线，缩略图被算了三次（且顺序图会直接报错）
vips_jpegsave(thumb, "a.jpg", NULL);
vips_webpsave(thumb, "b.webp", NULL);
vips_pngsave(thumb, "c.png", NULL);

// ✅ 物化一次，之后随便用
VipsImage *flat = vips_image_copy_memory(thumb);
vips_jpegsave(flat, "a.jpg", NULL);
vips_webpsave(flat, "b.webp", NULL);
vips_pngsave(flat, "c.png", NULL);
```

即使图是"随机访问"的，三次求值也意味着三次解码。`copy_memory` 的代价是内存，换来的是 CPU 时间。

判断标准：**这张图要不要被消费两次以上**。要，就物化。

---

## 4. 线程数：别盲目开满

```c
vips_concurrency_set(4);        // 建议 = 物理核数
int n = vips_concurrency_get();
```

或者：

```sh
export VIPS_CONCURRENCY=4
```

常见误区：

- **在容器里被限制 CPU 配额**，但 libvips 看到的是宿主核数 → 线程开太多，反而上下文切换爆炸。容器里务必手动设小。
- **每个请求自己再开线程**，和 libvips 内部线程池打架 → 总线程数超标。通常做法是：请求级并发限制在 N，libvips 内部并发设 1~2。
- **小图（<1 MP）开多线程没有收益**，调度开销占比太高。可以按尺寸动态调整：

```c
if (vips_image_get_width(im) * vips_image_get_height(im) < 1000000)
    vips_concurrency_set(1);
```

---

## 5. 缓存：服务端要主动清

```c
vips_cache_set_max(100);                    // 缓存多少算子结果（默认 100）
vips_cache_set_max_mem(100 * 1024 * 1024);  // 缓存内存上限（默认 100 MB）
```

长驻服务里，默认配置会让内存随请求缓慢上涨（缓存保留着不再需要的中间结果）。两种处理：

```c
// 每个请求结束
vips_cache_drop_all();

// 或者干脆关掉缓存（吞吐略降，内存可控）
vips_cache_set_max(0);
```

同一进程里重复处理同一批图（批量任务），保留缓存反而更快。

---

## 6. 避免中间文件

libvips 在中间结果超过 100 MB（`vips_cache_set_disc_threshold`）时会写到临时文件：

```c
vips_cache_set_disc_threshold(512 * 1024 * 1024);   // 提到了 512 MB
```

```sh
export TMPDIR=/mnt/ssd/vips-tmp   # 落盘不可避免时，至少放到快盘
```

临时文件用的是 libvips 自己的 `.v` 格式（未压缩的裸像素），IO 量不小。**能用内存解决就别落盘**，但要注意 OOM。

---

## 7. 输出也走流式

```c
// ❌ 先存临时文件再读出来上传
vips_jpegsave(im, "/tmp/x.jpg", NULL);
// ✅ 直接进内存
void *buf; size_t len;
vips_jpegsave_buffer(im, &buf, &len, "Q", 85, NULL);
```

`write_to_buffer` / `write_to_target` 是流式的：编码器边压边往缓冲区写，不需要落盘。

如果目标是网络：`vips_target_new_to_descriptor(fd)` 可以直接写 socket。

---

## 8. 选择合适的缩放核

| 场景 | kernel | 说明 |
| --- | --- | --- |
| 缩略图 | `LANCZOS3`（默认） | 最锐，适合缩小 |
| 大幅缩小（>4×） | 先 `shrink` 或 `reduce`，再 `resize` | 避免采样失真 |
| 放大 | `CUBIC` / `MITCHELL` | 不会有 LANCZOS 的振铃 |
| 实时预览 | `LINEAR` / `NEAREST` | 最快，画质够用 |

大幅缩小（比如 10 倍）时，`vips_resize` 内部会自动分两级（先 `shrink` 再 `reduce`），也可以手动：

```c
VipsImage *a, *b;
vips_shrink(im, &a, 4, 4, NULL);              // 先粗暴缩 4 倍
vips_reduce(a, &b, 2.5, 2.5, NULL);           // 再精细缩 2.5 倍
```

---

## 9. 一个服务端的参考配置

```c
// 启动时
vips_concurrency_set(2);                        // 假设容器 4 核，每实例 2 线程
vips_cache_set_max(0);                          // 不用算子缓存
vips_cache_set_max_mem(64 * 1024 * 1024);
vips_cache_set_disc_threshold(256 * 1024 * 1024);

// 每个请求
VipsImage *in = vips_image_new_from_buffer_copy(data, size, "", NULL);
VipsImage *thumb;
vips_thumbnail_buffer((void *) data, size, &thumb, 512,
                      "height", 512, "size", VIPS_SIZE_DOWN,
                      "auto-rotate", TRUE, NULL);
void *out; size_t out_len;
vips_jpegsave_buffer(thumb, &out, &out_len, "Q", 82, "strip", TRUE, NULL);
```

要点：

- `new_from_buffer_copy`：请求数据用完就释放，别让 libvips 依赖你的缓冲区；
- 不落盘、不写临时文件；
- 输出直接进内存。

---

## 10. 测量而不是猜

```c
#include <vips/vips.h>

double t = vips_tracked_get_mem();      // 不是时间，但能看内存
```

计时用标准手段即可（`clock_gettime` / `std::chrono`）。关注三个数：

1. **墙钟时间**：用户体验
2. **峰值内存**：`vips_tracked_get_mem_highwater()`
3. **CPU 时间 / 墙钟**：接近核数说明并行良好，接近 1 说明瓶颈在单线程或 IO

命令行快速对比：

```sh
time vips thumbnail big.jpg out.jpg 512
time vipsthumbnail big.jpg -s 512 -o out.jpg
```

---

## 11. 性能问题速查表

| 症状 | 最可能的原因 | 检查点 |
| --- | --- | --- |
| 缩略图慢 | 用了 `load + resize` | 换 `vips_thumbnail` |
| 内存暴涨 | 没用 `access=sequential` | 加载时加选项 |
| 报 `out of order read` | 顺序图被多次求值 | 加 `copy_memory` |
| CPU 没跑满 | 线程数被容器限制 / 图太小 | `vips_concurrency_get()` |
| CPU 跑满但慢 | 用了 `NEAREST`/`INTEGER` 精度？ | 检查 kernel / precision |
| 反复处理同一张图很慢 | 缓存被关掉了 | `vips_cache_set_max` |
| 磁盘 IO 高 | 中间结果在落盘 | 调 `disc_threshold` / `TMPDIR` |
| 多线程程序偶发报错 | 共享了同一个 VipsImage | 每线程独立加载 |

---

官方文档：[Performance](https://www.libvips.org/API/current/Performance.html)（讲得很细，值得读原文）。



<!-- ==================== 10-metadata.md ==================== -->

## 10 元数据（EXIF / ICC / 自定义字段）

libvips 把图像的头部信息存成**命名 GValue 表**——宽高、格式、EXIF、ICC、GPS、自定义字段，全都在这一张表里。读写都通过统一接口。

---

## 1. 字段模型

```c
GType type = vips_image_get_typeof(im, "字段名");   // 0 表示没有这个字段
```

| 返回值 | 含义 |
| --- | --- |
| `0`（`G_TYPE_INVALID`） | 字段不存在 |
| `G_TYPE_INT` / `G_TYPE_DOUBLE` / `G_TYPE_STRING` | 基本类型 |
| `VIPS_TYPE_REF_STRING` | libvips 的"引用字符串"（大多数 EXIF 文本） |
| `VIPS_TYPE_BLOB` | 二进制块（ICC profile、EXIF 原始块、gainmap…） |
| `VIPS_TYPE_ARRAY_DOUBLE` / `VIPS_TYPE_ARRAY_INT` | 数组 |
| `VIPS_TYPE_IMAGE` | 内嵌图像 |

**注意**：EXIF 文本字段是 `VipsRefString` 而不是 `G_TYPE_STRING`，所以不能用 `g_type_is_a(type, G_TYPE_STRING)` 判断。统一用 `vips_image_get_as_string()` 或 `vips_image_get_string()` 取值。

---

## 2. 列出所有字段（可直接跑）

```c
#include <vips/vips.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (VIPS_INIT(argv[0])) vips_error_exit(NULL);
    VipsImage *im = vips_image_new_from_file("test.jpg", NULL);
    if (!im) vips_error_exit(NULL);

    gchar **fields = vips_image_get_fields(im);
    for (gchar **p = fields; *p; p++) {
        char *str;
        if (vips_image_get_as_string(im, *p, &str) == 0) {
            if (str && str[0] && strlen(str) < 40)
                printf("%-32s = %s\n", *p, str);
            else
                printf("%-32s = <%s>\n", *p,
                       g_type_name(vips_image_get_typeof(im, *p)));
            g_free(str);
        }
    }
    g_strfreev(fields);

    g_object_unref(im);
    vips_shutdown();
    return 0;
}
```

真实输出（一张手机拍的 JPEG，节选）：

```
width                            = 400
height                           = 300
bands                            = 3
format                           = ((VipsBandFormat) VIPS_FORMAT_UCHAR)
coding                           = ((VipsCoding) VIPS_CODING_NONE)
interpretation                   = ((VipsInterpretation) VIPS_INTERPRETATION_sRGB)
xoffset                          = 0
yoffset                          = 0
xres                             = 1
yres                             = 1
filename                         = "test.jpg"
vips-loader                      = jpegload
jpeg-multiscan                   = 0
jpeg-chroma-subsample            = 4:4:4
exif-data                        = <VipsBlob>
resolution-unit                  = in
exif-ifd0-Orientation            = 1 (Top-left, Short, 1 components, 2 bytes)
exif-ifd0-ResolutionUnit         = 2 (Inch, Short, 1 components, 2 bytes)
exif-ifd2-ExifVersion            = <VipsRefString>
```

可以看到几类字段：

- **核心字段**：`width`、`height`、`bands`、`format`、`coding`、`interpretation`
- **分辨率**：`xres`/`yres`/`resolution-unit`
- **来源**：`filename`、`vips-loader`、`vips-sequential`
- **编码器信息**：`jpeg-chroma-subsample`、`png-comment`…
- **EXIF**：`exif-ifd0-<Tag>`、`exif-ifd2-<Tag>`（ifd0 是主图，ifd2 是 EXIF 子目录，ExifIFD）
- **原始块**：`exif-data`（Blob）、`icc-profile-data`（Blob）

---

## 3. 读特定字段

```c
const char *loader;
if (vips_image_get_string(im, "vips-loader", &loader) == 0)
    printf("loader = %s\n", loader);

int orientation;
if (vips_image_get_int(im, "orientation", &orientation) == 0)
    printf("orientation = %d\n", orientation);

double xres;
vips_image_get_double(im, "xres", &xres);
```

EXIF 字符串：

```c
const char *make = NULL;
if (vips_image_get_string(im, "exif-ifd0-Make", &make) == 0)
    printf("相机: %s\n", make);         // 例如 "Apple"

const char *model = NULL;
vips_image_get_string(im, "exif-ifd0-Model", &model);
```

GPS（也是普通字段，前缀 `exif-ifd3-` 或 `exif-ifd0-GPS*`，取决于相机）：

```c
const char *lat = NULL;
if (vips_image_get_string(im, "exif-ifd3-GPSLatitude", &lat) == 0)
    printf("纬度: %s\n", lat);
```

> 不是所有值都是字符串。`exif-ifd2-ExifVersion` 这类是 `VipsRefString`，用 `vips_image_get_as_string()`
> 拿到的可能是二进制表示；拿原始字节用 `vips_image_get_blob()`。

---

## 4. 方向（Orientation）

手机照片经常带 EXIF Orientation（1–8），直接显示会横躺。两个办法：

```c
// ① 保存时让 libvips 转正（读取时自动应用）
vips_autorot(im, &upright, NULL);

// ② 加载时直接转正
VipsImage *im = vips_image_new_from_file("photo.jpg", "autorotate", TRUE, NULL);

// ③ 缩略图默认就会转正（auto-rotate 默认 TRUE）
vips_thumbnail("photo.jpg", &thumb, 512, NULL);
```

**坑**：`autorotate` 只是把像素转正，**不会把 Orientation 字段改成 1**。如果你转正后又原样保存，下游可能再转一次。正确做法是转正后把字段覆写：

```c
vips_image_set_int(upright, "orientation", 1);
```

---

## 5. ICC 色彩配置

读取嵌入的 profile：

```c
VipsBlob *blob = NULL;
if (vips_image_get_blob(im, "icc-profile-data", &blob) == 0) {
    size_t len;
    const void *data = vips_blob_get(blob, &len);
    printf("ICC profile: %zu 字节\n", len);
    // 保存到文件后可以给 icc_transform 用
}
```

转换色彩空间（**推荐用 ICC 而不是 `vips_colourspace`**，后者是硬编码近似值）：

```c
// 用图片里嵌入的 profile 转 sRGB
vips_icc_transform(im, &out, "sRGB", "embedded", TRUE, NULL);

// 显式指定输入 profile
vips_icc_transform(im, &out, "sRGB",
                   "input-profile", "/path/to/AdobeRGB1998.icc", NULL);

// 输出时嵌回 profile
vips_jpegsave(out, "out.jpg", "profile", "/path/to/sRGB.icc", NULL);
```

系统里的 profile 一般在：

```
/usr/share/color/icc/     # Linux
C:\Windows\System32\spool\drivers\color\   # Windows
```

`"sRGB"`、`"cmyk"` 这类短名会被解析到 `VIPS_ICC_DIR`（编译时定死的目录），跨平台部署时**建议传绝对路径**。

---

## 6. 写字段

```c
vips_image_set_int(im, "my-index", 42);
vips_image_set_double(im, "my-score", 0.93);
vips_image_set_string(im, "my-caption", "测试图片");
vips_image_set_blob_copy(im, "my-data", data, len);   // 会复制一份

// 删除
vips_image_remove(im, "my-index");
```

自定义字段会被很多保存器**丢弃**（JPEG 只认 EXIF/IPTC/XMP）。要跨进程传递，用：

- 保存成 TIFF 的 `properties`（`tiffsave` 的 `properties` 选项）
- 写进 XMP
- 或者干脆存数据库

---

## 7. 保存时保留 / 丢弃元数据

```c
// 全丢（文件最小）
vips_jpegsave(im, "a.jpg", "strip", TRUE, NULL);

// 精确控制
vips_jpegsave(im, "b.jpg", "keep", VIPS_FOREIGN_KEEP_EXIF | VIPS_FOREIGN_KEEP_ICC, NULL);

// 全保留（默认行为）
vips_jpegsave(im, "c.jpg", "keep", VIPS_FOREIGN_KEEP_ALL, NULL);
```

| 常量 | 含义 |
| --- | --- |
| `VIPS_FOREIGN_KEEP_NONE` | 全丢 |
| `VIPS_FOREIGN_KEEP_EXIF` | EXIF |
| `VIPS_FOREIGN_KEEP_XMP` | XMP |
| `VIPS_FOREIGN_KEEP_IPTC` | IPTC |
| `VIPS_FOREIGN_KEEP_ICC` | ICC profile |
| `VIPS_FOREIGN_KEEP_OTHER` | 其它 |
| `VIPS_FOREIGN_KEEP_ALL` | 全部 |

**隐私提醒**：用户上传的照片常带 GPS 坐标。对外发布前至少 `strip=TRUE` 或
`keep=VIPS_FOREIGN_KEEP_ICC`。

---

## 8. 多页图像的 page-height

```c
int page_height;
if (vips_image_get_int(im, "page-height", &page_height) == 0)
    printf("共 %d 页\n", vips_image_get_height(im) / page_height);

// 手动设置（把长条图声明成多页）
vips_image_set_int(im, "page-height", 300);

// 或者用便利函数
int h = vips_image_get_page_height(im);   // 没有该字段时返回整张高度
```

---

## 9. 二进制块与 XML

libvips 的"扩展块"（VIPS extension block）是 XML，存在 `xml` 字段里：

```c
const char *xml = NULL;
if (vips_image_get_string(im, "xml", &xml) == 0)
    printf("%s\n", xml);
```

命令行看它：

```sh
vipsheader -f getext photo.jpg
```

这对调试"为什么某个字段丢了"很有用——如果 XML 里没有，说明保存时就没写进去。

---

## 10. 常见问题

| 现象 | 原因 | 解法 |
| --- | --- | --- |
| 读不到 EXIF | 保存时用了 `strip` | 去掉 `strip` / 加 `keep` |
| EXIF 字段名对不上 | ifd 编号随相机不同 | 遍历 `vips_image_get_fields` 找 |
| ICC 转换失败 | 找不到 profile 文件 | 传绝对路径 |
| 照片方向不对 | 没做 autorot | `autorotate=TRUE` 或 `vips_autorot` |
| 转正后又被转一次 | Orientation 字段没重置 | `vips_image_set_int(im, "orientation", 1)` |
| GPS 泄露 | 保存时保留全部元数据 | `strip=TRUE` |
| 多页图高度异常 | 没设 `page-height` | 保存时指定 `page-height` |

---

官方文档：[Header fields](https://www.libvips.org/API/current/libvips-header.html)、[Metadata](https://www.libvips.org/API/current/Handling-metadata.html)、[ICC profiles](https://www.libvips.org/API/current/ICC-profiles.html)。



<!-- ==================== 11-cli.md ==================== -->

## 11 命令行

libvips 自带四个命令行工具，做批处理、验证、排障都很顺手。本手册的静态包里**没有**编它们（省体积），要用请装发行版包或官方 MSYS2 版。

| 工具 | 作用 |
| --- | --- |
| `vips` | 万能入口，能调用**任意**算子 |
| `vipsthumbnail` | 批量缩略图，性能最好 |
| `vipsheader` | 看/改头部字段 |
| `vipsedit` | 编辑图像头部（低级） |

---

## 1. `vips`：调用任意算子

**语法**

```sh
vips [全局选项] <算子名> [位置参数...] [--选项 值...]
```

**不知道某个算子怎么用？直接不带参数跑**：

```sh
$ vips insert
insert image @sub into @main at @x, @y
usage:
   insert main sub out x y
where:
   main         - Main input image, input VipsImage
   sub          - Sub-image to insert into main image, input VipsImage
   out          - Output image, output VipsImage
   x            - Left edge of sub in main, input gint
                default: 0
   y            - Top edge of sub in main, input gint
                default: 0
optional arguments:
   expand       - Expand output to hold all of both inputs, input gboolean
                default: false
   background   - Colour for new pixels, input VipsArrayDouble
operation flags: sequential
```

这就是最权威的参数表——**位置参数按顺序给，其余用 `--名字 值`**。

**列出算子**

```sh
vips -l                    # 全部
vips -l VipsForeign        # 按类名过滤
vips -l draw               # 按昵称过滤
```

**常见例子**

```sh
## 反相
vips invert in.jpg out.jpg

## 缩略图（位置参数：输入 输出 宽度）
vips thumbnail in.jpg out.webp 320 --height 240 --crop attention

## 裁剪 + 缩放
vips crop in.jpg tmp.v 100 100 800 600
vips resize tmp.v out.jpg 0.5 --kernel lanczos3

## 保存选项：--Q、--strip
vips jpegsave in.jpg out.jpg --Q 90 --strip

## 线性变换：亮度 ×1.2
vips linear in.jpg out.jpg 1.2 0
```

**选项写法**

| 类型 | 写法 |
| --- | --- |
| 整数/浮点 | `--Q 90`、`--sigma 1.5` |
| 布尔 | `--strip`（等价 `--strip true`） |
| 枚举 | `--kernel lanczos3`（小写昵称） |
| 字符串 | `--profile sRGB.icc` |
| 数组 | `--background "255 255 255"` |
| 图像参数 | 直接写文件名 |

**全局选项**

```sh
vips -l                    # 列算子
vips -v                    # 版本
vips -p plugin.so          # 加载插件
```

---

## 2. `vipsthumbnail`：批量缩略图

比 `vips thumbnail` 更适合批量：它内部做了缓存、并发和"按需加载"的优化。

```sh
## 最基本的用法：输出到同目录的 tn_xxx.jpg
vipsthumbnail photo1.jpg photo2.png

## 指定尺寸（N 或 MxN）
vipsthumbnail -s 200 img.jpg
vipsthumbnail --size=800x600 img.jpg

## 指定输出路径（%s = 输入文件名去后缀，%d = 输入目录，%c = 当前目录）
vipsthumbnail -s 256 --path="thumbs/%s.webp" *.jpg

## 只缩不放（输入比目标小就跳过）
vipsthumbnail -s '256>' img.jpg

## 居中裁剪成正方形
vipsthumbnail -s 200 -c img.jpg

## 按 EXIF 转正（默认就开）
vipsthumbnail -t img.jpg

## 处理完删除源文件（慎用）
vipsthumbnail -d img.jpg
```

**常用选项**

| 选项 | 作用 |
| --- | --- |
| `-s N` / `-s MxN` | 目标尺寸；`N>` 只缩不放、`N<` 只放不缩、`N@` 按面积 |
| `-o FMT` / `--path=FMT` | 输出路径模板，支持 `%s`/`%d`/`%c`，可以带格式选项如 `%s.webp[Q=80]` |
| `-c` / `--crop` | 居中裁剪到目标比例 |
| `-t` / `--rotate` | 按 EXIF 旋转（默认开） |
| `-e` / `-i` | 导出/导入 ICC profile |
| `-a` / `--linear` | 在线性光下缩放（更准，更慢） |
| `-d` / `--delete` | 成功处理后删除源文件 |

**并发**：`vipsthumbnail` 会并行处理多个文件，内部线程数由 `VIPS_CONCURRENCY` 控制。

```sh
VIPS_CONCURRENCY=2 vipsthumbnail -s 256 --path="thumbs/%s.jpg" *.jpg
```

---

## 3. `vipsheader`：看头部

```sh
## 简要信息
vipsheader photo.jpg
## photo.jpg: 4000x3000 uchar, 3 bands, srgb, jpegload

## 全部字段（人类可读，二进制会摘要）
vipsheader -a photo.jpg

## 单个字段（适合脚本解析）
vipsheader -f width photo.jpg
vipsheader -f orientation photo.jpg

## 多个字段
vipsheader -f width -f height -f bands photo.jpg

## VIPS 扩展块（XML）
vipsheader -f getext photo.jpg
```

脚本里典型用法：

```sh
w=$(vipsheader -f width in.jpg)
h=$(vipsheader -f height in.jpg)
echo "尺寸 ${w}x${h}"
```

---

## 4. `vipsedit`：改头部字段

低级工具，用来修补被写坏的头部，或者塞入自定义字段：

```sh
## 给图像加一个作者字段
vipsedit --set "author" "张三" in.v

## 改分辨率
vipsedit --set-xres 300 --set-yres 300 in.v
```

> 只建议对 `.v` 文件用（libvips 自己的格式）。对 JPEG/PNG 用它会破坏文件结构。

---

## 5. 批处理套路

**find + xargs（推荐，控制并发）**

```sh
find photos -name '*.jpg' -print0 |
  xargs -0 -P 4 -I{} vipsthumbnail -s 400 --path="thumbs/%s.jpg" {}
```

**for 循环（简单场景）**

```sh
for f in *.png; do
    vips thumbnail "$f" "thumbs/${f%.png}.jpg" 300 --strip
done
```

**给每个文件不同参数**

```sh
while IFS=, read -r src size; do
    vipsthumbnail -s "$size" --path="thumbs/%s.jpg" "$src"
done < jobs.csv
```

---

## 6. 退出码与错误

```sh
vips jpegsave in.jpg /nonexistent/out.jpg
## vips: unable to write to "/nonexistent/out.jpg"
## 退出码 1
```

脚本里检查：

```sh
if ! vips thumbnail "$f" "$out" 300; then
    echo "处理 $f 失败" >&2
    continue
fi
```

`vips` 默认把错误打到 stderr 并返回 1；`-v` 会打印更多信息。

---

## 7. 性能提示

- 批量任务**别一个文件开一次进程**——用 `vipsthumbnail` 一次传多个文件，或者用 `xargs -P` 控制进程数；
- 进程内并发（`VIPS_CONCURRENCY`）× 进程数 不要超过核数太多；
- 大图批处理时注意 `TMPDIR` 的空间（中间结果会落盘）；
- `vipsthumbnail` 的 `-s '256>'` 能跳过小图，批量场景省很多时间。

---

官方文档：[man pages](https://www.libvips.org/API/current/Using-the-CLI.html)、`man vips`、`man vipsthumbnail`。



<!-- ==================== 12-pitfalls.md ==================== -->

## 12 常见坑

按"症状 → 原因 → 解法"编排。标 🧪 的是我在 libvips 8.19 上实测复现过的。

---

## A. 参数与调用

### 1. 🧪 数组参数传了裸 `double`，报乱码错误

```
no property named `0�UU'
```

**原因**：数组参数是 `VipsArrayDouble`，C 可变参数要求传**指针**。传 `255.0` 或 `(double[]){...}` 会让后续参数整体错位。

**解法**：

```c
VipsArrayDouble *bg = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_embed(im, &out, 5, 5, w, h, "background", bg, NULL);
vips_area_unref(VIPS_AREA(bg));
```

C++ 里直接用 `std::vector<double>`，没这个问题。

### 2. 漏了 `NULL` 收尾 → 随机崩溃

```c
vips_jpegsave(im, "a.jpg", "Q", 90);      // ❌ 少个 NULL
```

**症状**：有时正常、有时段错误、有时读到栈上的垃圾当选项名。

**解法**：所有可变参数调用都以 `NULL` 结尾。开启 `-Wall` 也查不出来（可变参数不检查），只能靠纪律。

### 3. 枚举传了数字而不是常量

```c
vips_resize(im, &out, 0.5, "kernel", 5, NULL);   // ❌ 5 是哪个核？
vips_resize(im, &out, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL);  // ✅
```

枚举值会随版本变化，别写数字。

### 4. 选项名大小写写错

`Q` 是大写，`no-subsample` 带连字符，`page-height` 不是 `page_height`。

**解法**：`vips <算子名>` 打印的 usage 是唯一权威。

---

## B. 求值语义

### 5. 🧪 顺序图被求值两次 → `out of order read`

```
VipsJpeg: out of order read at line 120
```

**原因**：`thumbnail` / `access=sequential` 的图只能从头到尾读一遍，你读了两遍。

**解法**：

```c
VipsImage *flat = vips_image_copy_memory(thumb);   // 物化一次
vips_pngsave(flat, "a.png", NULL);
vips_webpsave(flat, "b.webp", NULL);
```

### 6. 以为算子立刻执行，结果什么都没发生

```c
vips_resize(im, &out, 0.5, NULL);
// 这里 out 还没算出来，磁盘没写，内存没分配
```

**解法**：看 [02 章](02-concepts.md)的"什么时候真的在算"。要强制执行：`vips_image_copy_memory(out)`。

### 7. 同一张图被三条管线重复解码

```c
vips_jpegsave(thumb, "a.jpg", NULL);   // 解码一次
vips_webpsave(thumb, "b.webp", NULL);  // 又解码一次
```

**解法**：物化，或者只算一次再分发。

---

## C. 图像内容

### 8. 🧪 对没有 alpha 的图调用 `vips_flatten`

```
linear: vector must have 1 or 2 elements
```

**原因**：`flatten` 假设输入有 alpha 通道（4 波段），3 波段图会让内部运算错位。

**解法**：

```c
// 先加一个不透明的 alpha
VipsImage *rgba;
vips_bandjoin_const(rgb, &rgba, (double[]){255}, 1, NULL);
vips_flatten(rgba, &flat, NULL);
```

### 9. 透明图存 JPEG 变黑底

**原因**：JPEG 不支持 alpha，libvips 默认把透明区域当黑色。

**解法**：

```c
VipsArrayDouble *white = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_jpegsave(rgba, "out.jpg", "background", white, NULL);
```

或者先 `vips_flatten(rgba, &rgb, "background", white, NULL)` 再存。

### 10. `vips_resize` 的第二个参数是**比例**不是像素

```c
vips_resize(im, &out, 800, NULL);   // ❌ 放大 800 倍
vips_resize(im, &out, 0.5, NULL);   // ✅ 缩一半
```

要"缩到宽 800"用 `vips_thumbnail_image(im, &out, 800, NULL)`。

### 11. 比较运算的结果是 0/255，不是 0/1

```c
vips_relational(a, b, &mask, VIPS_OPERATION_RELATIONAL_MORE, NULL);
// mask 是 uchar 的 0 或 255
```

拿它做乘法要 `/255`，做 `ifthenelse` 的 cond 则正好（非 0 即真）。

### 12. OpenCV 的 BGR 和 libvips 的 RGB 不一致

从 OpenCV 拿到的 `cv::Mat` 是 BGR，直接包成 VipsImage 会红蓝互换。

```c
vips_copy(mat_wrapped, &out, "interpretation", VIPS_INTERPRETATION_sRGB, NULL);
// 或者
vips_extract_band(...)  // 手动重排 0 2 1
```

### 13. CMYK 的 JPEG 转 RGB 发暗

**原因**：CMYK→RGB 需要 ICC profile，`vips_colourspace` 的硬编码矩阵不准。

**解法**：

```c
vips_icc_transform(im, &out, "sRGB", "embedded", TRUE, NULL);
```

没嵌入 profile 时传 `"input-profile", "USWebCoatedSWOP.icc"` 之类的标准 CMYK profile。

---

## D. 生命周期与内存

### 14. 🧪 `new_from_buffer` 后缓冲区被释放 → 崩溃或花屏

```c
VipsImage *im;
{
    std::vector<unsigned char> data = load();
    im = vips_image_new_from_buffer(data.data(), data.size(), NULL, NULL);
}   // data 析构，im 还在引用它 → 悬空
```

**解法**：用 `vips_image_new_from_buffer_copy()`（会复制），或者保证缓冲区活得比图像久。

### 15. 忘记 `unref` → 内存缓慢上涨

每个 `vips_xxx(in, &out, ...)` 都给你一个引用。循环里漏掉就是稳定泄漏。

**排查**：`vips_tracked_get_allocs()` 在循环前后对比；或 `VIPS_LEAK=1` 跑一遍。

### 16. 多线程共享同一个 `VipsImage` 求值

**症状**：偶发错误、结果错乱、`out of order read`。

**原因**：惰性节点不是为并发求值设计的。

**解法**：每个线程独立加载；要共享就共享物化后的像素缓冲区。

### 17. 错误缓冲是全进程的，多线程会串

**症状**：日志里的错误信息和实际失败的请求对不上。

**解法**：失败时**立刻**在锁内 `vips_error_buffer()` + `vips_error_clear()`，见 [07 章](07-memory-and-errors.md#多线程注意重要)。

### 18. 忘了 `vips_error_clear()`，后续成功也被判失败

```c
if (vips_jpegsave(im, "a.jpg", NULL)) { /* 打印错误 */ }
// 没清空
...
if (vips_error_buffer()[0]) { /* 仍然非空，误判 */ }
```

**解法**：处理完错误就清空。

---

## E. 构建与链接

### 19. 🧪 MSVC 静态包用 `/MD` 链接 → `LNK2038`

```
LNK2038: mismatch detected for 'RuntimeLibrary': value 'MD_DynamicRelease' doesn't match 'MT_StaticRelease'
```

**解法**：静态包必须 `/MT`：

```cmake
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
```

Debug 配置也要用 `MultiThreaded`（不是 `MultiThreadedDebug`），因为发布的库只有 Release 版。

### 20. 🧪 Linux 静态库链接报 `free_aligned_sized` 未定义

```
undefined reference to `free_aligned_sized'
```

**原因**：静态库是在更新的 glibc 上编的（比如 Ubuntu 24.04 / glibc 2.39），你的系统 glibc 太老。

**解法**：用匹配的包，或者全程 `-static`（静态链接时用的是你本机的 libc.a，仍需符号存在），或者自己重建。

### 21. 只链了 `vips.lib`，报一堆 `g_object_unref` 未定义

**原因**：静态 libvips 需要它的全部依赖库（glib、jpeg、png…约 30 个）。

**解法**：用官方 CMake 包（`target_link_libraries(app PRIVATE libvips::vips)` 会自动带上），别手写链接列表。

---

## F. 本构建的能力边界

### 22. 🧪 `vips_text` / SVG / HEIF 不存在

```c
vips_type_find("VipsOperation", "text");    // 返回 0
```

**原因**：本手册配套的静态包没编 pango/SVG/HEIF。

**解法**：换完整 build，或自己加 feature 重建（见 [01 章](01-install.md)）。

### 23. 🧪 `vips_gifsave` 不可用

```
VipsOperation: class "gifsave" not found
```

**原因**：GIF 写入需要 cgif，vcpkg 没有对应端口，本包只编了读取。

**解法**：存成 WebP 动图 / APNG，或用完整 build。

---

## G. 服务端部署

### 24. 容器里线程数按宿主核数开，CPU 被打爆

**症状**：CPU 使用率远超配额，latency 抖动。

**原因**：libvips 读 `/proc/cpuinfo`，容器里看到的还是宿主核数。

**解法**：

```c
vips_concurrency_set(2);      // 或者按 cgroup 配额算
```

```sh
export VIPS_CONCURRENCY=2
```

### 25. 内存随请求数缓慢上涨

**原因**：默认开启算子缓存（100 个 / 100 MB），长驻进程会一直留着。

**解法**：

```c
vips_cache_set_max(0);              // 或者每请求 vips_cache_drop_all()
vips_cache_set_max_mem(64 << 20);
```

### 26. 临时文件写满磁盘

**原因**：中间结果超过 `disc_threshold`（默认 100 MB）会落盘。

**解法**：

```sh
export TMPDIR=/data/vips-tmp     # 指到空间大的盘
```

```c
vips_cache_set_disc_threshold(512 * 1024 * 1024);
```

### 27. 长驻进程里反复 `vips_shutdown()` / `VIPS_INIT()`

**症状**：偶尔崩溃、线程池异常。

**解法**：进程启动时 `VIPS_INIT` 一次，退出时 `vips_shutdown` 一次。中间不要反复。

---

## 附：一条排障顺序

遇到"结果不对"时，按这个顺序查：

1. **图真的算了吗**——`vips_image_copy_memory()` 强制求值，看错误缓冲；
2. **尺寸和波段对吗**——`vipsheader` / `vips_image_get_*`；
3. **interpretation 对吗**——`srgb` 还是 `multiband`？色彩空间错会颜色全错；
4. **format 对吗**——`uchar` 还是 `float`？`float` 存成 PNG 会溢出；
5. **是不是读了两遍**——顺序图问题；
6. **元数据有没有丢**——`vipsheader -a`；
7. **链接的是不是对的库**——`ldd` / `dumpbin /dependents`。

---



<!-- ==================== appendix-a-ops.md ==================== -->

## 附录 A 算子速查

按用途分组。每条格式：**`昵称`**（C 函数名）— 说明。

- 昵称用于命令行和选项串：`vips <昵称>`、`".jpg[Q=90]"`
- C 函数是 `vips_<名字>()`，绝大多数与昵称同名（例外已标出）
- 完整参数用 `vips <昵称>` 查，或见[官方 API](https://www.libvips.org/API/current/modules.html)
- 标 ⚠️ 表示本手册配套的静态包**没有**编这个算子

---

## 1. 文件读写

| 昵称 | 说明 |
| --- | --- |
| `jpegload` / `jpegsave` | JPEG 读写；加载有 `shrink`，保存有 `Q` |
| `pngload` / `pngsave` | PNG 读写；保存可 `palette`、`compression` |
| `tiffload` / `tiffsave` | TIFF 读写；`tile`、`pyramid`、多种 `compression` |
| `webpload` / `webpsave` | WebP 读写；支持动图、`lossless` |
| `gifload` | GIF **只读**（内置 nsgif） |
| `ppmsave` / `ppmload` | PPM/PGM/PBM/PFM 读写（内置） |
| `qoiload` / `qoisave` | QOI 读写（内置） |
| `radload` / `radsave` | Radiance HDR 读写（内置） |
| `analyzeload` | Analyze 7.5 只读（医学影像） |
| `csvload` / `csvsave` | CSV 文本读写 |
| `matrixload` / `matrixsave` | 矩阵文本（卷积核文件 `.mat`） |
| `rawload` / `rawsave` | 无头裸像素，必须自己给宽高格式 |
| `vipsload` / `vipssave` | libvips 自己的 `.v` 格式（最快，无压缩） |
| `magickload` / `magicksave` | ⚠️ ImageMagick 格式，本包未编 |
| `heifload` / `heifsave` | ⚠️ HEIF/AVIF，未编 |
| `jp2kload` / `jp2ksave` | ⚠️ JPEG 2000，未编 |
| `pdfload` | ⚠️ PDF，未编 |
| `svgload` | ⚠️ SVG，未编 |

每种都有三个变体：`xxxload_buffer`、`xxxload_source`、`xxxsave_buffer`、`xxxsave_target`。
C 里通常用通用入口（`vips_image_new_from_file` / `vips_image_write_to_file`）而不是直接调它们。

---

## 2. 缩略图与重采样

| 昵称 | 说明 |
| --- | --- |
| `thumbnail` | 从文件生成缩略图，**首选**（解码时缩放） |
| `thumbnail_buffer` | 从内存生成缩略图 |
| `thumbnail_image` | 从已有图像生成缩略图 |
| `thumbnail_source` | 从 `VipsSource` 生成缩略图 |
| `resize` | 按比例缩放，`kernel` 选插值核 |
| `shrink` / `shrinkh` / `shrinkv` | 整数倍平均缩小（快，适合大倍率第一步） |
| `reduce` / `reduceh` / `reducev` | 高精度缩小（Lanczos 分离实现） |
| `mapim` | 用坐标图做任意重映射 |
| `affine` | 仿射变换（6 参数矩阵） |
| `similarity` | 相似变换（缩放+旋转+平移） |
| `rotate` | 任意角度旋转 |
| `quadratic` | 二次变换（透视矫正用） |

---

## 3. 几何

| 昵称 | C 函数 | 说明 |
| --- | --- | --- |
| `extract_area` | `vips_extract_area` / `vips_crop` | 裁剪（越界自动收缩） |
| `smartcrop` | `vips_smartcrop` | 智能裁剪到指定尺寸 |
| `rot` | `vips_rot` | 旋转 90 的倍数 |
| `rot45` | `vips_rot45` | 旋转 45 的倍数 |
| `autorot` | `vips_autorot` | 按 EXIF 方向转正 |
| `flip` | `vips_flip` | 水平/垂直镜像 |
| `insert` | `vips_insert` | 把一张图贴到另一张上 |
| `join` | `vips_join` | 左右/上下拼接两张图 |
| `embed` | `vips_embed` | 放进更大的画布（指定位置） |
| `gravity` | `vips_gravity` | 按方位放进画布（居中/四角…） |
| `subsample` | `vips_subsample` | 抽点缩小（隔行隔列取） |
| `replicate` | `vips_replicate` | 平铺放大 |
| `zoom` | `vips_zoom` | 整数倍最近邻放大 |
| `wrap` | `vips_wrap` | 循环平移（错切） |
| `grid` | `vips_grid` | 把图切成网格拼回 |
| `scale` | `vips_scale` | 缩放到 0–255 全范围 |
| `transpose3d` | — | 体数据的轴重排 |

---

## 4. 色彩与通道

| 昵称 | 说明 |
| --- | --- |
| `colourspace` | 色彩空间转换（硬编码矩阵，近似） |
| `icc_import` | 输入 profile → Lab（精确） |
| `icc_export` | Lab → 输出 profile |
| `icc_transform` | 一步完成 import + export |
| `profile_load` | 读 ICC profile 文件 |
| `sRGB2scRGB` / `scRGB2sRGB` | sRGB ↔ 线性光 |
| `sRGB2HSV` / `HSV2sRGB` | sRGB ↔ HSV |
| `scRGB2BW` | 转灰度 |
| `Lab2XYZ` / `XYZ2Lab` | Lab ↔ XYZ |
| `Lab2LCh` / `LCh2Lab` | Lab ↔ LCh |
| `CMYK2XYZ` / `XYZ2CMYK` | 印刷色往返 |
| `Oklab2XYZ` / `XYZ2Oklab` | Oklab 往返 |
| `dE76` / `dE00` / `dECMC` | 色差计算 |
| `float2rad` / `rad2float` | HDR 编码转换 |
| `falsecolour` | 伪彩（把灰度映射成彩色） |
| `gamma` | 伽马校正 |
| `extract_band` | 取单个通道 |
| `bandjoin` / `bandjoin_const` | 合并通道 / 加常数通道 |
| `bandmean` | 通道求平均 |
| `bandbool` | 通道间逻辑运算 |
| `bandrank` | 通道间排序取第 n 个 |
| `bandfold` / `bandunfold` | 波段折叠/展开 |
| `recomb` | 线性重组（通道矩阵变换） |

> `bandsplit` 不是算子：C 里 `vips_bandsplit()` 内部用 `extract_band` 实现。

---

## 5. 算术与逻辑

| 昵称 | 说明 |
| --- | --- |
| `linear` | `a*in + b`，逐通道 |
| `invert` | 按格式最大值取反 |
| `add` / `subtract` / `multiply` / `divide` | 双图运算 |
| `remainder` | 取余 |
| `minpair` / `maxpair` | 双图逐像素取小/大 |
| `abs` / `sign` | 绝对值 / 符号 |
| `math` | 单图数学（sin/cos/log/exp/sinh…） |
| `math2` | 双图数学（atan2/pow） |
| `round` | 取整（rint/ceil/floor） |
| `clamp` | 截断到 `[min, max]` |
| `complex` / `complexget` / `complexform` | 复数运算 / 取实虚部 |
| `relational` | 比较（EQ/NE/LESS/LESSEQ/MORE/MOREEQ）→ 0/255 |
| `boolean` | 位运算（AND/OR/EOR/LSHIFT/RSHIFT） |
| `ifthenelse` | 按条件选像素（可 `blend` 混合） |
| `switch` | 多路选择 |
| `case` | 按条件赋值 |
| `sum` | 多图求和 |
| `addalpha` | 加 alpha 通道 |

带 `_const` 后缀的版本（`add_const`、`relational_const` 等）是"图 + 常数"的便捷形式。

---

## 6. 卷积与滤波

| 昵称 | 说明 |
| --- | --- |
| `conv` | 通用卷积（`precision` 选 INTEGER/FLOAT） |
| `conva` / `convf` / `convi` | 非归一化 / 浮点 / 整数卷积 |
| `convsep` / `convasep` | 可分离卷积（更快） |
| `compass` | 旋转卷积核取极值（方向滤波） |
| `gaussblur` | 高斯模糊，参数是 `sigma` |
| `sharpen` | 反锐化掩模（`sigma`/`x1`/`m1`/`m2`） |
| `sobel` / `scharr` / `prewitt` | 边缘检测 |
| `canny` | Canny 边缘检测 |
| `rank` | 排序滤波（`index=0` 最小，`-1` 最大，中值是 `vips_median`） |
| `morph` | 形态学（`ERODE`/`DILATE`，需要结构元素 mask） |
| `countlines` | 数暗线/亮线（文档倾斜检测） |
| `labelregions` | 连通域标记 |
| `fill_nearest` | 用最近的有效像素填补空洞 |

---

## 7. 频域

| 昵称 | 说明 |
| --- | --- |
| `fwfft` / `invfft` | 正/反傅里叶变换 |
| `freqmult` | 频域相乘（滤波） |
| `spectrum` / `phasecor` | 频谱 / 相位相关 |
| `mask_ideal` / `mask_ideal_ring` / `mask_ideal_band` | 理想（砖墙）滤波器 |
| `mask_butterworth*` | 巴特沃斯滤波器 |
| `mask_gaussian*` | 高斯滤波器 |
| `mask_fractal` | 分形滤波器 |
| `gaussmat` / `logmat` | 生成高斯/LoG 卷积核 |

> **本包没有频域算子**：`fwfft` / `invfft` / `freqmult` / `phasecor` 依赖 FFTW，
> 而本手册的静态包没开 `fftw`（FFTW 是 GPL，静态链接会把你的程序也拖进 GPL）。
> 上面列出的 `mask_*` 只需要内置实现，但少了 `fwfft` 也就没有实际用途。
> 要频域处理请在完整 build 里自己开 `-Dfftw=enabled`。

---

## 8. 统计与分析

| 昵称 | 说明 |
| --- | --- |
| `avg` / `min` / `max` / `deviate` | 均值 / 最小 / 最大 / 标准差 |
| `stats` | 一次算出全部统计（bands×6 的图） |
| `hist_find` | 直方图 |
| `hist_cum` | 累积直方图 |
| `hist_equal` | 直方图均衡 |
| `hist_match` | 直方图匹配（把一张图的分布套到另一张） |
| `hist_norm` | 直方图归一化 |
| `hist_local` | 局部直方图均衡（CLAHE） |
| `hist_ismonotonic` | 判断直方图是否单调（找色阶断点） |
| `hist_entropy` | 直方图熵 |
| `hist_plot` | 把直方图画成图像 |
| `project` | 按行/列求和投影 |
| `profile` | 行/列剖面 |
| `measure` | 按矩阵坐标取点阵 |
| `getpoint` | 取单个像素 |
| `find_trim` | 找裁切边界（去白边/黑边） |
| `percent` / `percent_lum` | 按百分比截断（自动曝光） |
| `stdif` | 统计差分（局部对比度） |
| `hough` / `hough_line` / `hough_circle` | 霍夫变换 |
| `difference` | 两图差分统计 |

---

## 9. 生成

| 昵称 | 说明 |
| --- | --- |
| `black` | 全黑图（`bands` 可设） |
| `xyz` | 像素值 = 坐标 |
| `grey` | 水平灰度渐变 |
| `sines` | 正弦波 |
| `zone` | 波带片 |
| `eye` | 眼图 |
| `gaussnoise` | 高斯噪声（`sigma`/`mean`/`seed`） |
| `worley` / `perlin` / `fractsurf` | 程序化纹理 |
| `sdf` | 有符号距离场 |
| `identity` | 恒等查找表 |
| `buildlut` / `invertlut` / `tonelut` | 查找表构建/反转/色调曲线 |

---

## 10. 绘制

全部是**原地操作**，需要先物化（C 里 `vips_image_copy_memory`）。

| 昵称 | 说明 |
| --- | --- |
| `draw_rect` | 矩形（`fill` 决定填充还是描边） |
| `draw_circle` | 圆 |
| `draw_line` | 直线 |
| `draw_mask` | 按 mask 图绘制 |
| `draw_image` | 贴一张图 |
| `draw_smudge` | 涂抹（擦除） |
| `draw_flood` | 洪水填充 |
| `drawink` | 底层绘制原语 |

---

## 11. 拼接与合成

| 昵称 | 说明 |
| --- | --- |
| `composite` | 多图混合合成（`VIPS_BLEND_MODE_*`） |
| `composite2` | 两图混合的便捷版 |
| `arrayjoin` | 按数组拼图 |
| `merge` / `mosaic` / `mosaic1` | 全景拼接（需要重叠区域） |
| `match` | 找两图对齐偏移 |
| `globalbalance` | 拼接后全局配平亮度 |
| `remosaic` | 按已有位置重拼 |

---

## 12. 缓存与控制

| 昵称 | 说明 |
| --- | --- |
| `copy` | 复制（可顺带改 interpretation 等） |
| `tilecache` / `linecache` / `blockcache` | 中间结果缓存，随机访问时提速 |
| `sequential` | 强制下游顺序访问 |
| `cache` | 通用缓存 |
| `system` | 调用外部命令（把图像当管道数据） |

> `system` 会执行 shell 命令，**处理不可信输入时不要用**（可用 `VIPS_BLOCK_UNTRUSTED` 环境变量禁用）。

---

## 13. 矩阵与工具

| 昵称 | 说明 |
| --- | --- |
| `matrixinvert` | 矩阵求逆 |
| `matrixmultiply` | 矩阵乘法 |
| `recomb` | 用矩阵做通道线性组合 |

---

## 查算子是否存在

```c
if (vips_type_find("VipsOperation", "heifload") == 0)
    printf("这个构建没有 HEIF 支持\n");
```

```sh
vips -l | grep -c .        # 算子总数
vips -l VipsForeignLoad    # 按类过滤
```

---



<!-- ==================== appendix-b-env-terms.md ==================== -->

## 附录 B 环境变量与术语

---

## 1. 环境变量

libvips 大量行为可以用环境变量调节，**不用改代码**——排查线上问题时特别有用。

| 变量 | 作用 | 常用值 |
| --- | --- | --- |
| `VIPS_CONCURRENCY` | 线程数（覆盖 `vips_concurrency_set`） | `2`、`4`；容器里必设 |
| `IM_CONCURRENCY` | 同上（7.x 老名字，仍兼容） | 同上 |
| `VIPS_MAX_THREADS` | 线程池硬上限 | `8` |
| `VIPS_MIN_STACK_SIZE` | 每个工作线程的栈大小（字节） | 大图深管线时调大 |
| `VIPSHOME` | 数据文件前缀（覆盖编译时的 prefix） | 便携部署时指到解压目录 |
| `VIPS_PROGRESS` / `IM_PROGRESS` | 打印处理进度到 stderr | `1` |
| `VIPS_LEAK` | 退出时打印未释放对象 | `1` |
| `VIPS_TRACE` | 打印实际执行的算子调用链 | `1` |
| `VIPS_INFO` / `IM_INFO` | 输出 info 级日志 | `1` |
| `VIPS_WARNING` / `IM_WARNING` | 抑制/开启警告 | `0` 关闭 |
| `G_MESSAGES_DEBUG` | GLib 调试域（`all` 全开） | `all` |
| `VIPS_DISC_THRESHOLD` / `IM_DISC_THRESHOLD` | 中间结果落盘阈值（字节） | `536870912` |
| `VIPS_MAX_COORD` | 坐标最大值上限（安全阀） | 默认很小，超大图要调 |
| `VIPS_UNLIMITED` | 去掉尺寸/内存的安全限制 | `1` |
| `VIPS_PIPE_READ_LIMIT` | 管道单次读上限 | 调大加速流式 |
| `VIPS_STALL` | 卡住检测（秒） | 诊断死锁 |
| `VIPS_PROFILE` | 性能剖析输出 | `1` |
| `VIPS_BLOCK_UNTRUSTED` | 禁用 `system` 等危险算子 | `1`（处理用户上传时必开） |
| `TMPDIR` | 临时文件目录 | 大图处理指向大盘 |

### 最常用的四个

```sh
## 容器里限制线程，防止打爆 CPU
export VIPS_CONCURRENCY=2

## 临时文件放数据盘
export TMPDIR=/data/vips-tmp

## 处理用户上传的图片，禁用外部命令
export VIPS_BLOCK_UNTRUSTED=1

## 查内存泄漏
VIPS_LEAK=1 ./my-tool
```

### `VIPS_TRACE` 的输出长什么样

```
VIPS_TRACE: jpegload: "in.jpg" -> 0x55d0...
VIPS_TRACE: thumbnail_image: ...
VIPS_TRACE: jpegsave: ...
```

排查"为什么它算了三次缩略图"这类问题，一眼就能看出来。

---

## 2. 中英术语对照

### 核心概念

| 中文 | 英文 | 说明 |
| --- | --- | --- |
| 图像 | image | `VipsImage`，惰性节点 |
| 算子 | operation | 可通过名字调用的操作，`vips_<名>()` |
| 管线 | pipeline | 由算子连成的处理链 |
| 惰性求值 / 延迟求值 | lazy evaluation | 建节点时不算，索取时才算 |
| 按需求值 | demand-driven | 从输出往输入推 |
| 区域 | region | 计算的窗口（`VipsRegion`） |
| 瓦片 | tile | 分块处理的块 |
| 顺序访问 | sequential access | 只从头读一遍的访问模式 |
| 随机访问 | random access | 可任意跳读 |
| 物化 | materialise | 把惰性图算成内存像素 |
| 引用计数 | reference counting | GObject 生命周期 |
| 缓存 | cache | 算子结果缓存 |
| 落盘 | disc / spill to disk | 中间结果写临时文件 |

### 图像属性

| 中文 | 英文 | 说明 |
| --- | --- | --- |
| 波段 / 通道 | band | 通道数，RGB=3 |
| 数值格式 | band format | `VIPS_FORMAT_UCHAR` 等 |
| 解释方式 | interpretation | `sRGB`/`CMYK`/`Lab`/`B_W` |
| 编码 | coding | `NONE`、`LABQ` |
| 方向 | orientation | EXIF 的 1–8 |
| 分辨率 | resolution | `xres`/`yres` + 单位 |
| 头部字段 | header field / metadata | 命名 GValue |
| 页高 | page height | 多页图单页高度 |

### 操作

| 中文 | 英文 | 说明 |
| --- | --- | --- |
| 裁剪 | crop / extract area | `extract_area` |
| 缩放 | resize / scale | `resize` |
| 缩略图 | thumbnail | `thumbnail`，解码时缩放 |
| 重采样 | resample | 重采样类算子总称 |
| 插值核 | interpolate kernel | `LANCZOS3` 等 |
| 卷积 | convolution | `conv` |
| 反锐化掩模 | unsharp mask | `sharpen` |
| 中值滤波 | median filter | `vips_median` → `rank` |
| 形态学 | morphology | 腐蚀/膨胀 |
| 预乘 | premultiply | 颜色乘 alpha |
| 扁平化 | flatten | alpha 合成到底色 |
| 合成 | composite | 按混合模式叠加 |
| 直方图均衡 | histogram equalisation | `hist_equal` |
| 色彩空间转换 | colourspace conversion | `colourspace` |
| 色差 | colour difference | `dE76`/`dE00` |

### 文件与 IO

| 中文 | 英文 | 说明 |
| --- | --- | --- |
| 加载器 | loader | `jpegload` 等 |
| 保存器 | saver | `jpegsave` 等 |
| 源 | source | `VipsSource`，通用输入 |
| 目标 | target | `VipsTarget`，通用输出 |
| 二进制块 | blob | `VipsBlob`，元数据里的二进制 |
| 保留元数据 | keep | `VIPS_FOREIGN_KEEP_*` |
| 剥离元数据 | strip | 丢掉全部头部 |
| 减采样 | subsample | JPEG 色度抽样 |
| 平铺 | tile（TIFF） | 分块存储 |
| 金字塔 | pyramid | 多分辨率 TIFF |

---

## 3. 与官方英文文档的对照

| 本手册章节 | 官方页面 |
| --- | --- |
| [01 安装](01-install.md) | [Install](https://www.libvips.org/install.html) · [Building](https://www.libvips.org/API/current/Building-libvips.html) |
| [02 概念](02-concepts.md) | [How it works](https://www.libvips.org/API/current/How-it-works.html) |
| [03 第一个程序](03-first-program.md) | [Using from C](https://www.libvips.org/API/current/Using-from-C.html) |
| [04 读写](04-io.md) | [File load and save](https://www.libvips.org/API/current/File-load-and-save.html) |
| [05 参数](05-options.md) | [libvips-object](https://www.libvips.org/API/current/libvips-object.html) |
| [06 操作](06-operations.md) | [Modules 总览](https://www.libvips.org/API/current/modules.html) |
| [07 内存错误](07-memory-and-errors.md) | [libvips-error](https://www.libvips.org/API/current/libvips-error.html) · [libvips-memory](https://www.libvips.org/API/current/libvips-memory.html) |
| [08 C++](08-cpp.md) | [Using from C++](https://www.libvips.org/API/current/Using-from-C++.html) |
| [09 性能](09-performance.md) | [Performance](https://www.libvips.org/API/current/Performance.html) |
| [10 元数据](10-metadata.md) | [libvips-header](https://www.libvips.org/API/current/libvips-header.html) · [ICC](https://www.libvips.org/API/current/ICC-profiles.html) |
| [11 命令行](11-cli.md) | `man vips` / `man vipsthumbnail` |
| [12 坑](12-pitfalls.md) | [FAQ](https://www.libvips.org/API/current/FAQ.html) |

---

## 4. 版本对应的 API 版本

| libvips 版本 | API 版本 | 说明 |
| --- | --- | --- |
| 8.19 | 8.19 | 本手册基准 |
| 8.15+ | 8.15 | `VipsSource`/`VipsTarget` 成为主流 IO |
| 8.12+ | 8.12 | 引入 `VipsSource` |
| 8.10+ | 8.10 | 移除 `im_*` 老接口（保留部分兼容宏） |
| 7.x | 7.x | 老接口，不要用 |

`vips_version(0/1/2)` 拿版本号，`vips_version(3/4/5)` 拿 ABI 的 current/age/revision：

```c
printf("libvips %s (API %d.%d.%d, ABI %d/%d/%d)\n",
       vips_version_string(),
       vips_version(0), vips_version(1), vips_version(2),
       vips_version(3), vips_version(4), vips_version(5));
```

`VIPS_INIT` 会在启动时检查头文件与库的 ABI 是否匹配，不匹配就报 `ABI mismatch`——升级库后一定要重新编译。

---

