# libvips 中文手册

面向 C / C++ 开发者的 libvips 中文文档。官方文档是英文的，这份手册只补中文侧：把概念讲清楚、把 API 用对、把坑提前指出来。

- **基于版本**：libvips **8.19.0**（API 版本 8.19）
- **示例验证**：本手册里的 C/C++ 示例都在 [libvips_build](https://github.com/all-thoughts-are-broken/libvips_build) 发布的静态包上实际编译、链接、运行过（GCC 12 / Debian 12 与 MSVC 2022 / Windows）
- **API 口径**：只讲 8.x 的 `vips_*` 接口。7.x 的 `im_*` 老接口已废弃，除非你维护老代码，否则不用看

> 官方英文文档是最终权威：<https://www.libvips.org/API/current/>。本手册在每个章节末尾标注了对应的官方页面，方便你对照细节（例如某个算子全部选项的默认值）。

---

## 目录

| 章节 | 内容 | 适合谁 |
| --- | --- | --- |
| [01 安装与构建](01-install.md) | 静态包、发行版包、源码构建、CLI、语言绑定 | 所有人 |
| [02 核心概念](02-concepts.md) | 图像模型、惰性求值、区域、顺序访问、线程、引用计数 | **必读** |
| [03 第一个程序](03-first-program.md) | 最小 C/C++ 程序、编译链接、三种接口对照 | 新手 |
| [04 读写与格式](04-io.md) | 文件/内存/流、格式能力表、加载与保存选项 | 所有人 |
| [05 参数怎么传](05-options.md) | C varargs、C++ VOption、字符串选项、类型对照 | **必读** |
| [06 常用操作](06-operations.md) | 几何、色彩、合成、算术、卷积、统计、生成、绘制 | 所有人 |
| [07 内存与错误](07-memory-and-errors.md) | 引用计数规则、错误缓冲、内存追踪 | 所有人 |
| [08 C++ API](08-cpp.md) | `vips8`、`VImage`、链式调用、异常 | C++ 用户 |
| [09 性能调优](09-performance.md) | 缩略图优先、顺序访问、并发与缓存、避免重复求值 | 处理大图的人 |
| [10 元数据](10-metadata.md) | EXIF、ICC、自定义字段、方向校正 | 图片处理服务 |
| [11 命令行](11-cli.md) | `vips`、`vipsheader`、`vipsthumbnail`、`vipsedit` | 运维/脚本 |
| [12 常见坑](12-pitfalls.md) | 20 条实测踩坑清单 | 所有人 |
| [附录 A 算子速查](appendix-a-ops.md) | 按分类的算子表（昵称 / 作用 / 关键参数） | 查表用 |
| [附录 B 环境变量与术语](appendix-b-env-terms.md) | 环境变量、环境调优、中英术语对照 | 查表用 |

## 三条阅读路线

**我要在项目里用 libvips**：02 → 03 → 05 → 04 → 06，遇到性能问题再看 09。

**我要搭一个图片处理服务**：02 → 04 → 09 → 10 → 12，重点看顺序访问、缩略图、ICC/EXIF。

**我在排查 bug**：12 → 07 → 05，多数问题出在这三章。

## 本手册相关的构建产物

手册配套的静态包（Windows MSVC `/MT`、Linux GCC `.a`）由 [libvips_build](https://github.com/all-thoughts-are-broken/libvips_build) 自动构建并校验：

- 能力范围：JPEG / PNG / TIFF / WebP 读写，GIF **只读**，PPM/QOI/HDR 读写，Analyze 只读，EXIF、ICC
- **不含**：SVG（librsvg）、PDF（poppler）、HEIF/AVIF、JPEG XL、OpenEXR、ImageMagick、FFTW、文字渲染（`vips_text`，需要 pango）

如果你的代码用到 `vips_text` 或 SVG 加载，那个包跑不起来——要么换包，要么自己按 [01 章](01-install.md) 的说明加上 feature 重建。算子是否存在可以这样查：

```c
if (vips_type_find("VipsOperation", "text") == 0)
    printf("这个构建没有文字渲染支持\n");
```

## 约定

- 代码块标了 `C` / `C++` / `sh`，未标注的默认是 C
- `...` 在函数原型里表示"后续是可变参数，必须以 `NULL` 收尾"
- 「算子（operation）」= 可通过名字调用的操作，C 里对应 `vips_<名字>()`，命令行对应 `vips <名字>`
- 示例统一用 `VIPS_INIT(argv[0])` 初始化，程序末尾 `vips_shutdown()`

## 配套示例代码

`docs/zh/examples/` 下是本手册里出现的全部示例程序（C 与 C++ 各若干），可以直接编译运行：

```sh
cd docs/zh/examples
cmake -S . -B build -DCMAKE_PREFIX_PATH=/path/to/libvips-8.19.0-<平台>-static
cmake --build build --parallel
./build/ex01     # 先跑 ex01，它会生成 test.jpg 供其它示例使用
```

| 文件 | 演示内容 |
| --- | --- |
| `ex01.c` | 生成测试图、读写、内存缓冲区 |
| `ex02.c` | 缩略图的各种尺寸语义 |
| `ex03.c` | 裁剪 + 缩放 + 锐化 + 数组参数 + TIFF 平铺 |
| `ex04.c` | 元数据枚举、错误缓冲、顺序访问物化、统计 |
| `ex05.cpp` | C++ 链式调用、`VOption` |
| `ex06.c` | 混合模式合成、直方图、中值滤波 |
| `ex07.c` | 文件名选项语法、`VipsArrayDouble` 用法 |
| `ex08.c` | 用 `vips_image_get_as_string` 打印全部头部字段 |

## 单文件版

不想在多个文件间跳转的话，`docs/zh/libvips-中文手册.md` 是全部章节拼成的单文件（约 4000 行），适合离线阅读、全文搜索和打印。内容变动后重新生成：

```sh
docs/zh/build-single.sh
```

---

下一章：[01 安装与构建](01-install.md)
