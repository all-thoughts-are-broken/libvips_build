# 附录 B 环境变量与术语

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
# 容器里限制线程，防止打爆 CPU
export VIPS_CONCURRENCY=2

# 临时文件放数据盘
export TMPDIR=/data/vips-tmp

# 处理用户上传的图片，禁用外部命令
export VIPS_BLOCK_UNTRUSTED=1

# 查内存泄漏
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

上一章：[附录 A 算子速查](appendix-a-ops.md) · 回[目录](README.md)
