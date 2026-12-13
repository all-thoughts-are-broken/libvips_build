# 02 核心概念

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

下一章：[03 第一个程序](03-first-program.md)
