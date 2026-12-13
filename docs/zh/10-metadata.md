# 10 元数据（EXIF / ICC / 自定义字段）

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

下一章：[11 命令行](11-cli.md)
