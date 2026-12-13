# 06 常用操作

按用途分类。每条给**签名 + 关键选项 + 一行示例**，参数细节见 [附录 A](appendix-a-ops.md)，全部选项用 `vips <算子名>` 查。

约定：`int vips_xxx(VipsImage *in, VipsImage **out, ...)` 里的 `...` 都是选项，以 `NULL` 收尾。

---

## 1. 几何变换

### 裁剪：`vips_extract_area` / `vips_crop`

```c
int vips_extract_area(VipsImage *in, VipsImage **out,
                      int left, int top, int width, int height, ...);
int vips_crop(VipsImage *in, VipsImage **out,
              int left, int top, int width, int height, ...);
```

两者等价（`crop` 是更直观的别名，底层都是 `extract_area` 算子）。**越界会自动收缩**，不会报错，所以裁完记得检查尺寸。

```c
VipsImage *out;
vips_crop(im, &out, 50, 30, 300, 200, NULL);
```

### 缩放：`vips_resize`

```c
int vips_resize(VipsImage *in, VipsImage **out, double scale, ...);
// 选项：kernel（VIPS_KERNEL_*）、gap、vscale、centre
```

`scale` 是**比例**不是目标尺寸。缩小用 `LANCZOS3`（默认），放大用 `CUBIC`/`MITCHELL` 更平滑。

```c
vips_resize(in, &out, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL);

// 横纵不同比例
vips_resize(in, &out, 0.5, "vscale", 0.25, NULL);
```

`kernel` 取值：`NEAREST`（最快，锯齿）、`LINEAR`、`CUBIC`、`MITCHELL`、`LANCZOS2`、`LANCZOS3`（默认，最锐）、`MKS2013`、`MKS2021`（缩小专用，接近 =magick 的 Lanczos）。

### 缩略图：`vips_thumbnail` 系列

```c
int vips_thumbnail(const char *filename, VipsImage **out, int width, ...);
int vips_thumbnail_image(VipsImage *in, VipsImage **out, int width, ...);
int vips_thumbnail_buffer(void *buf, size_t len, VipsImage **out, int width, ...);
```

**做缩略图永远优先用这个**，而不是 `load + resize`：它在解码阶段就使用 JPEG 的 DCT 缩放（`shrink-on-load`），大图能快好几倍、省很多内存。

| 选项 | 类型 | 说明 |
| --- | --- | --- |
| `height` | int | 同时限制高度（默认 `width`） |
| `size` | `VipsSize` | `BOTH`（默认，等比缩进框）、`UP`、`DOWN`（只缩不放）、`FORCE`（强制拉伸） |
| `crop` | `VipsInteresting` | 裁到目标比例：`NONE`、`CENTRE`、`ENTROPY`、`ATTENTION`、`LOW`、`HIGH`、`ALL` |
| `auto-rotate` / `no-rotate` | bool | 按 EXIF 自动旋转（默认开） |
| `linear` | bool | 在线性光下缩放（更符合物理，但慢） |
| `input-profile`/`output-profile` | string | 同时做 ICC 转换 |
| `fail-on` | enum | 坏图处理策略 |

```c
VipsImage *thumb;
vips_thumbnail("in.jpg", &thumb, 160,
               "height", 120,
               "crop", VIPS_INTERESTING_ATTENTION,   // 智能裁切
               "size", VIPS_SIZE_BOTH, NULL);
vips_jpegsave(thumb, "thumb.jpg", "Q", 85, "strip", TRUE, NULL);
```

尺寸语义：

- `width=160`：等比缩到宽 160
- `width=160, height=120, size=BOTH`：等比缩进 160×120 的框（结果可能是 160×107）
- 再加 `crop=...`：先缩到覆盖 160×120，再裁掉多余部分（结果刚好 160×120）

### 智能裁剪：`vips_smartcrop`

```c
int vips_smartcrop(VipsImage *in, VipsImage **out, int width, int height, ...);
// 选项：interesting、premultiplied
```

从原图里找"最有意思"的区域裁成指定尺寸，不缩放。`interesting=ATTENTION` 用视觉显著性，`ENTROPY` 用信息熵。

```c
vips_smartcrop(in, &out, 800, 600, "interesting", VIPS_INTERESTING_ATTENTION, NULL);
```

### 旋转与翻转

```c
int vips_rot(VipsImage *in, VipsImage **out, VipsAngle angle, ...);  // 90 的倍数
int vips_rot90(VipsImage *in, VipsImage **out, ...);
int vips_rot180(VipsImage *in, VipsImage **out, ...);
int vips_rot270(VipsImage *in, VipsImage **out, ...);
int vips_flip(VipsImage *in, VipsImage **out, VipsDirection direction, ...);
int vips_autorot(VipsImage *in, VipsImage **out, ...);   // 按 EXIF Orientation
```

```c
vips_rot(im, &out, VIPS_ANGLE_D90, NULL);
vips_flip(im, &out, VIPS_DIRECTION_HORIZONTAL, NULL);   // 水平镜像
vips_autorot(im, &out, NULL);                           // 手机照片必备
```

任意角度：

```c
int vips_rotate(VipsImage *in, VipsImage **out, double angle, ...);  // 度，逆时针
int vips_similarity(VipsImage *in, VipsImage **out, ...);            // scale + angle + 平移
int vips_affine(VipsImage *in, VipsImage **out, double a, double b, double c, double d, ...);
```

```c
vips_rotate(im, &out, 45.0, "background", bg, "odx", 0.5, "ody", 0.5, NULL);
```

`rotate` 会扩大画布，空白处用 `background` 填充（`odx`/`ody` 控制输出偏移，单位是像素）。

### 画布与拼接

```c
int vips_embed(VipsImage *in, VipsImage **out,
               int x, int y, int width, int height, ...);   // 放进更大的画布
int vips_gravity(VipsImage *in, VipsImage **out,
                 VipsCompassDirection direction, int width, int height, ...);  // 按方位摆放
int vips_join(VipsImage *in1, VipsImage *in2, VipsImage **out,
              VipsDirection direction, ...);                  // 左右/上下拼接
int vips_insert(VipsImage *main, VipsImage *sub, VipsImage **out, int x, int y, ...);
int vips_subsample(VipsImage *in, VipsImage **out, int xfac, int yfac, ...);  // 抽点
```

```c
// 居中放进 1024x768 白底
vips_gravity(im, &out, VIPS_COMPASS_DIRECTION_CENTRE, 1024, 768,
             "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL);

// 左右拼接
vips_join(a, b, &out, VIPS_DIRECTION_HORIZONTAL, "expand", TRUE, NULL);
```

> 拼接要求两张图波段数和格式一致，否则报错。先 `vips_cast` / `vips_colourspace` 对齐。

### 通用重采样：`vips_mapim`

用一张"坐标图"做任意几何变形（每像素两个浮点值给出源坐标）：

```c
int vips_mapim(VipsImage *in, VipsImage **out, VipsImage *index, ...);
```

---

## 2. 色彩与通道

### 色彩空间转换：`vips_colourspace`

```c
int vips_colourspace(VipsImage *in, VipsImage **out, VipsInterpretation space, ...);
gboolean vips_colourspace_issupported(const VipsImage *image);
```

```c
vips_colourspace(in, &out, VIPS_INTERPRETATION_sRGB, NULL);   // 常见：转成 sRGB
vips_colourspace(in, &out, VIPS_INTERPRETATION_HSV, NULL);
```

能转的空间：`B_W`、`sRGB`、`RGB16`、`GREY16`、`scRGB`、`HSV`、`Lab`、`LCh`、`XYZ`、`CMYK`、`YXY`、`Oklab`、`Oklch` 等。转换路径由 libvips 自动选（可能经 Lab 中转），**矩阵是硬编码的近似值**，要精确就得用 ICC。

### ICC：`vips_icc_transform`

```c
int vips_icc_transform(VipsImage *in, VipsImage **out, const char *output_profile, ...);
int vips_icc_import(VipsImage *in, VipsImage **out, ...);   // 输入 profile → Lab
int vips_icc_export(VipsImage *in, VipsImage **out, ...);   // Lab → 输出 profile
```

```c
// 用嵌入的 profile 转 sRGB
vips_icc_transform(in, &out, "sRGB", "embedded", TRUE, NULL);

// 明确指定输入 profile
vips_icc_transform(in, &out, "/usr/share/color/icc/sRGB.icc",
                   "input-profile", "AdobeRGB1998.icc", NULL);
```

`"sRGB"`、`"cmyk"`、`"p3"` 这些是内置的短名，会从 `VIPS_ICC_DIR`（编译时的 `share/color/icc`）找。**找不到 profile 会失败**，生产环境建议传绝对路径。

### 通道操作

```c
int vips_extract_band(VipsImage *in, VipsImage **out, int band, ...);      // 取一个通道
int vips_bandjoin(VipsImage **in, VipsImage **out, int n, ...);            // 拼通道
int vips_bandjoin_const(VipsImage *in, VipsImage **out, double *c, int n, ...); // 加常数通道
int vips_bandmean(VipsImage *in, VipsImage **out, ...);                    // 通道求平均
int vips_bandbool(VipsImage *in, VipsImage **out, VipsOperationBoolean op, ...); // 通道间逻辑
```

```c
// 取 alpha（RGBA 的第 4 个通道，0 基是 3）
vips_extract_band(rgba, &alpha, 3, NULL);

// 给 RGB 加一个全 255 的 alpha 通道
vips_bandjoin_const(rgb, &rgba, (double[]){255}, 1, NULL);
```

### 透明处理

```c
int vips_premultiply(VipsImage *in, VipsImage **out, ...);
int vips_unpremultiply(VipsImage *in, VipsImage **out, ...);
int vips_flatten(VipsImage *in, VipsImage **out, ...);      // 把 alpha 合成到底色上
```

**预乘（premultiply）**是多通道插值/缩放的正确做法：先乘 alpha，处理完再除回去。

```c
VipsImage *pre, *scaled, *post;
vips_premultiply(rgba, &pre, NULL);
vips_resize(pre, &scaled, 0.5, NULL);
vips_unpremultiply(scaled, &post, NULL);
```

> `vips_flatten` 要求图**带 alpha 通道**（4 波段）。对 3 波段图调用会报
> `linear: vector must have 1 or 2 elements`——先 `bandjoin_const` 加个 alpha。

### 合成：`vips_composite`

```c
int vips_composite(VipsImage **in, VipsImage **out, int n, int *mode, ...);
// mode 是 VipsBlendMode 数组：VIPS_BLEND_MODE_OVER / ADD / MULTIPLY / SCREEN / ...
```

```c
VipsImage *in[] = { base, overlay };
int mode[] = { VIPS_BLEND_MODE_OVER, VIPS_BLEND_MODE_ADD };

vips_composite(in, &out, 2, mode,
               "compositing-space", VIPS_INTERPRETATION_sRGB, NULL);
```

注意：**输出的波段数可能比输入多**（libvips 会自动加 alpha，实测两个 3 波段输入得到 4 波段输出）。要 3 波段就再 `vips_flatten`。

---

## 3. 算术与逻辑

### 线性变换：`vips_linear`

```c
int vips_linear(VipsImage *in, VipsImage **out, const double *a, const double *b, int n, ...);
```

逐通道计算 `out = a * in + b`，`n` 是数组长度（1 表示所有通道同参数）。

```c
// 亮度 ×1.2，偏移 +10
double a = 1.2, b = 10;
vips_linear(in, &out, &a, &b, 1, NULL);

// 每个通道不同：反相（255 - x）
double ma[] = {-1, -1, -1}, mb[] = {255, 255, 255};
vips_linear(in, &out, ma, mb, 3, NULL);
```

### 双图运算

```c
int vips_add(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_subtract(VipsImage *in1, VipsImage *in2, VipsImage **out, ...);
int vips_multiply(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_divide(VipsImage *left, VipsImage *right, VipsImage **out, ...);
int vips_maxpair(...); int vips_minpair(...); int vips_remainder(...);
int vips_ifthenelse(VipsImage *cond, VipsImage *in1, VipsImage *in2, VipsImage **out, ...);
```

```c
// 按 mask 混合两张图（mask 是 0/255 的单通道图）
vips_ifthenelse(mask, a, b, &out, "blend", TRUE, NULL);
```

### 单图数学

```c
int vips_invert(VipsImage *in, VipsImage **out, ...);            // 255 - x（按格式最大值）
int vips_abs(VipsImage *in, VipsImage **out, ...);
int vips_sign(VipsImage *in, VipsImage **out, ...);
int vips_math(VipsImage *in, VipsImage **out, VipsOperationMath op, ...);  // sin/cos/log/exp...
int vips_round(VipsImage *in, VipsImage **out, VipsOperationRound op, ...); // rint/ceil/floor
int vips_clamp(VipsImage *in, VipsImage **out, ...);              // 选项 min/max
int vips_cast(VipsImage *in, VipsImage **out, VipsBandFormat format, ...);
```

```c
vips_math(in, &out, VIPS_OPERATION_MATH_LOG, NULL);
vips_round(in, &out, VIPS_OPERATION_ROUND_CEIL, NULL);
vips_clamp(in, &out, "min", 0.0, "max", 255.0, NULL);
vips_cast(in, &out, VIPS_FORMAT_UCHAR, NULL);
```

### 条件与比较

```c
int vips_relational(VipsImage *left, VipsImage *right, VipsImage **out,
                    VipsOperationRelational rel, ...);   // EQ/NE/LESS/LESSEQ/MORE/MOREEQ
int vips_boolean(VipsImage *left, VipsImage *right, VipsImage **out,
                 VipsOperationBoolean op, ...);          // AND/OR/EOR/LSHIFT/RSHIFT
int vips_switch(VipsImage **tests, VipsImage **out, int n, ...);
```

比较的结果是 0/255 的 `uchar` 图，可当 mask 用。

---

## 4. 卷积与滤波

```c
int vips_conv(VipsImage *in, VipsImage **out, VipsImage *mask, ...);
int vips_convsep(VipsImage *in, VipsImage **out, VipsImage *mask, ...);   // 可分离核，更快
int vips_gaussblur(VipsImage *in, VipsImage **out, double sigma, ...);
int vips_sharpen(VipsImage *in, VipsImage **out, ...);                    // 反锐化掩模
int vips_sobel(VipsImage *in, VipsImage **out, ...);
int vips_canny(VipsImage *in, VipsImage **out, ...);
int vips_rank(VipsImage *in, VipsImage **out, int width, int height, int index, ...);
int vips_median(VipsImage *in, VipsImage **out, int size, ...);
int vips_morph(VipsImage *in, VipsImage **out, VipsImage *mask, VipsOperationMorphology morph, ...);
int vips_compass(VipsImage *in, VipsImage **out, VipsImage *mask, ...);   // 旋转卷积核
```

```c
vips_gaussblur(in, &out, 2.5, NULL);                       // sigma = 2.5
vips_median(in, &out, 3, NULL);                            // 3x3 中值，去椒盐噪声
vips_rank(in, &out, 5, 5, -1, NULL);                       // 5x5 最大值滤波（-1 = 最大）
vips_sharpen(in, &out, "sigma", 1.2, "m1", 0.5, NULL);
```

`vips_conv` 的 `mask` 是一张 `double` 单通道图，用 `vips_matrixload()` 从文本矩阵文件读：

```
3 3
1 1 1
1 1 1
1 1 1
1 9
```

```c
VipsImage *mask;
vips_matrixload("blur3x3.mat", &mask, NULL);
vips_conv(in, &out, mask, "precision", VIPS_PRECISION_INTEGER, NULL);
```

`precision`：`INTEGER`（快，8 位精度够用时）、`FLOAT`（默认，准确）、`APPROXIMATE`。

形态学（腐蚀/膨胀）：

```c
// 3x3 方形结构元素
VipsImage *se;
vips_black(&se, 3, 3, NULL);   // 简化：全 1 的 mask 用 matrix 更方便
vips_morph(binary, &out, se, VIPS_OPERATION_MORPHOLOGY_ERODE, NULL);
```

---

## 5. 统计与分析

```c
int vips_avg(VipsImage *in, double *out, ...);
int vips_min(VipsImage *in, double *out, ...);       // 选项 x/y/out-array
int vips_max(VipsImage *in, double *out, ...);
int vips_deviate(VipsImage *in, double *out, ...);   // 标准差
int vips_stats(VipsImage *in, VipsImage **out, ...); // 一次算全部
int vips_hist_find(VipsImage *in, VipsImage **out, ...);   // 直方图
int vips_hist_equal(VipsImage *in, VipsImage **out, ...);  // 直方图均衡
int vips_hist_norm(VipsImage *in, VipsImage **out, ...);
int vips_hist_cum(VipsImage *in, VipsImage **out, ...);
int vips_hist_ismonotonic(VipsImage *in, gboolean *out, ...);
int vips_hist_local(VipsImage *in, VipsImage **out, int width, int height, ...);  // CLAHE
int vips_hist_match(VipsImage *in, VipsImage *ref, VipsImage **out, ...);
int vips_project(VipsImage *in, VipsImage **columns, VipsImage **rows, ...);
int vips_profile(VipsImage *in, VipsImage **columns, VipsImage **rows, ...);
```

```c
double avg, dev;
vips_avg(im, &avg, NULL);
vips_deviate(im, &dev, NULL);

VipsImage *hist;
vips_hist_find(im, &hist, NULL);   // 256 x 1 的 uchar 图，interpretation = histogram

// 自适应直方图均衡（局部对比度增强）
vips_hist_local(im, &out, 64, 64, NULL);
```

`vips_stats` 返回一张 `bands × 6` 的图，每行是：最小值、最大值、和、平方和、均值、标准差。

---

## 6. 生成图像

```c
int vips_black(VipsImage **out, int width, int height, ...);        // 选项 bands
int vips_xyz(VipsImage **out, int width, int height, ...);          // 像素值 = 坐标
int vips_grey(VipsImage **out, int width, int height, ...);         // 水平灰度渐变
int vips_sines(VipsImage **out, int width, int height, ...);        // 正弦波
int vips_zone(VipsImage **out, int width, int height, ...);         // 波带片
int vips_eye(VipsImage **out, int width, int height, ...);          // 眼图测试图
int vips_gaussnoise(VipsImage **out, int width, int height, ...);   // 高斯噪声
int vips_mask_ideal(VipsImage **out, int width, int height, double frequency_cutoff, ...);
int vips_mask_gaussian(VipsImage **out, int width, int height, double frequency_cutoff, double amplitude_cutoff, ...);
```

```c
VipsImage *blank, *noise, *heavy;
vips_black(&blank, 512, 512, "bands", 3, NULL);
vips_gaussnoise(&noise, 512, 512, "sigma", 20.0, "seed", 42, NULL);
vips_add(blank, noise, &heavy, NULL);
```

`mask_*` 是频域滤波用的，配合 `vips_fwfft` / `vips_invfft`。
**注意**：这两个算子依赖 FFTW，本手册配套的静态包没有编（见 [附录 A](appendix-a-ops.md#7-频域)）。

---

## 7. 绘制

libvips 的绘制是**原地修改**（in-place），所以必须作用在内存图上：

```c
int vips_draw_rect(VipsImage *image, double *ink, int n, int left, int top, int width, int height, ...);
int vips_draw_circle(VipsImage *image, double *ink, int n, int cx, int cy, int radius, ...);
int vips_draw_line(VipsImage *image, double *ink, int n, int x1, int y1, int x2, int y2, ...);
int vips_draw_mask(VipsImage *image, double *ink, int n, VipsImage *mask, int x, int y, ...);
int vips_draw_image(VipsImage *image, VipsImage *sub, int x, int y, ...);
int vips_draw_smudge(VipsImage *image, int left, int top, int width, int height, ...);
int vips_draw_flood(VipsImage *image, double *ink, int n, int x, int y, ...);
```

```c
// 必须先物化成内存图，否则绘制会失败
VipsImage *canvas = vips_image_new_from_file("base.jpg", NULL);
VipsImage *mem = vips_image_copy_memory(canvas);
g_object_unref(canvas);

double red[] = {255, 0, 0};
vips_draw_rect(mem, red, 3, 20, 20, 100, 50, "fill", TRUE, NULL);
vips_draw_line(mem, red, 3, 0, 0, 200, 200, NULL);

vips_jpegsave(mem, "drawn.jpg", NULL);
g_object_unref(mem);
```

`ink` 的长度 `n` 必须等于波段数（RGB 传 3 个）。

---

## 8. 文字（本包不支持）

```c
int vips_text(VipsImage **out, const char *text, ...);   // 选项 font、width、align、dpi...
```

`vips_text` 依赖 **pango + cairo + fontconfig**。本手册配套的静态包没有编进去，调用会得到"算子不存在"。需要文字就换用完整 build（发行版包），或者在 vcpkg 里加 `pangocairo` feature 自行重建。

---

## 9. 常用组合（复制粘贴用）

**生成缩略图并转 sRGB**

```c
VipsImage *thumb;
vips_thumbnail("in.heic", &thumb, 512,
               "height", 512, "crop", VIPS_INTERESTING_CENTRE,
               "input-profile", "embedded", "output-profile", "sRGB", NULL);
vips_jpegsave(thumb, "thumb.jpg", "Q", 85, "strip", TRUE, NULL);
```

**裁剪 + 缩放 + 锐化 + 存 TIFF**

```c
VipsImage *crop, *small, *sharp, *out;
vips_crop(im, &crop, 50, 30, 300, 200, NULL);
vips_resize(crop, &small, 0.5, "kernel", VIPS_KERNEL_LANCZOS3, NULL);
vips_sharpen(small, &sharp, "sigma", 1.2, NULL);

VipsArrayDouble *bg = vips_array_double_newv(3, 255.0, 255.0, 255.0);
vips_embed(sharp, &out, 10, 10,
           vips_image_get_width(sharp) + 20, vips_image_get_height(sharp) + 20,
           "extend", VIPS_EXTEND_BACKGROUND, "background", bg, NULL);
vips_area_unref(VIPS_AREA(bg));

vips_tiffsave(out, "out.tif", "compression", VIPS_FOREIGN_TIFF_COMPRESSION_DEFLATE,
              "tile", TRUE, "tile-width", 128, "tile-height", 128, NULL);
```

**合成两张图**

```c
VipsImage *in[] = { base, overlay };
int mode[] = { VIPS_BLEND_MODE_OVER, VIPS_BLEND_MODE_ADD };
VipsImage *out;
vips_composite(in, &out, 2, mode, "compositing-space", VIPS_INTERPRETATION_sRGB, NULL);
```

---

官方文档：[函数总览](https://www.libvips.org/API/current/modules.html)（按头文件分：conversion、arithmetic、colour、convolution、resample、morphology、histogram、create、draw）。

下一章：[07 内存与错误](07-memory-and-errors.md)
