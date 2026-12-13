# 05 参数怎么传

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

下一章：[06 常用操作](06-operations.md)
