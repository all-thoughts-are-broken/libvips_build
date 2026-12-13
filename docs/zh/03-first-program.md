# 03 第一个程序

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

下一章：[04 读写与格式](04-io.md)
