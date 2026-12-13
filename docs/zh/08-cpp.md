# 08 C++ API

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

下一章：[09 性能调优](09-performance.md)
