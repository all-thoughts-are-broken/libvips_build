# 07 内存与错误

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

下一章：[08 C++ API](08-cpp.md)
