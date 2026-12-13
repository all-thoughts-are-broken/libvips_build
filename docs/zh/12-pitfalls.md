# 12 常见坑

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

上一章：[11 命令行](11-cli.md) · 回[目录](README.md)
