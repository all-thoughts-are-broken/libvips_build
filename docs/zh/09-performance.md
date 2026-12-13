# 09 性能调优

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

下一章：[10 元数据](10-metadata.md)
