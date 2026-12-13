# 附录 A 算子速查

按用途分组。每条格式：**`昵称`**（C 函数名）— 说明。

- 昵称用于命令行和选项串：`vips <昵称>`、`".jpg[Q=90]"`
- C 函数是 `vips_<名字>()`，绝大多数与昵称同名（例外已标出）
- 完整参数用 `vips <昵称>` 查，或见[官方 API](https://www.libvips.org/API/current/modules.html)
- 标 ⚠️ 表示本手册配套的静态包**没有**编这个算子

---

## 1. 文件读写

| 昵称 | 说明 |
| --- | --- |
| `jpegload` / `jpegsave` | JPEG 读写；加载有 `shrink`，保存有 `Q` |
| `pngload` / `pngsave` | PNG 读写；保存可 `palette`、`compression` |
| `tiffload` / `tiffsave` | TIFF 读写；`tile`、`pyramid`、多种 `compression` |
| `webpload` / `webpsave` | WebP 读写；支持动图、`lossless` |
| `gifload` | GIF **只读**（内置 nsgif） |
| `ppmsave` / `ppmload` | PPM/PGM/PBM/PFM 读写（内置） |
| `qoiload` / `qoisave` | QOI 读写（内置） |
| `radload` / `radsave` | Radiance HDR 读写（内置） |
| `analyzeload` | Analyze 7.5 只读（医学影像） |
| `csvload` / `csvsave` | CSV 文本读写 |
| `matrixload` / `matrixsave` | 矩阵文本（卷积核文件 `.mat`） |
| `rawload` / `rawsave` | 无头裸像素，必须自己给宽高格式 |
| `vipsload` / `vipssave` | libvips 自己的 `.v` 格式（最快，无压缩） |
| `magickload` / `magicksave` | ⚠️ ImageMagick 格式，本包未编 |
| `heifload` / `heifsave` | ⚠️ HEIF/AVIF，未编 |
| `jp2kload` / `jp2ksave` | ⚠️ JPEG 2000，未编 |
| `pdfload` | ⚠️ PDF，未编 |
| `svgload` | ⚠️ SVG，未编 |

每种都有三个变体：`xxxload_buffer`、`xxxload_source`、`xxxsave_buffer`、`xxxsave_target`。
C 里通常用通用入口（`vips_image_new_from_file` / `vips_image_write_to_file`）而不是直接调它们。

---

## 2. 缩略图与重采样

| 昵称 | 说明 |
| --- | --- |
| `thumbnail` | 从文件生成缩略图，**首选**（解码时缩放） |
| `thumbnail_buffer` | 从内存生成缩略图 |
| `thumbnail_image` | 从已有图像生成缩略图 |
| `thumbnail_source` | 从 `VipsSource` 生成缩略图 |
| `resize` | 按比例缩放，`kernel` 选插值核 |
| `shrink` / `shrinkh` / `shrinkv` | 整数倍平均缩小（快，适合大倍率第一步） |
| `reduce` / `reduceh` / `reducev` | 高精度缩小（Lanczos 分离实现） |
| `mapim` | 用坐标图做任意重映射 |
| `affine` | 仿射变换（6 参数矩阵） |
| `similarity` | 相似变换（缩放+旋转+平移） |
| `rotate` | 任意角度旋转 |
| `quadratic` | 二次变换（透视矫正用） |

---

## 3. 几何

| 昵称 | C 函数 | 说明 |
| --- | --- | --- |
| `extract_area` | `vips_extract_area` / `vips_crop` | 裁剪（越界自动收缩） |
| `smartcrop` | `vips_smartcrop` | 智能裁剪到指定尺寸 |
| `rot` | `vips_rot` | 旋转 90 的倍数 |
| `rot45` | `vips_rot45` | 旋转 45 的倍数 |
| `autorot` | `vips_autorot` | 按 EXIF 方向转正 |
| `flip` | `vips_flip` | 水平/垂直镜像 |
| `insert` | `vips_insert` | 把一张图贴到另一张上 |
| `join` | `vips_join` | 左右/上下拼接两张图 |
| `embed` | `vips_embed` | 放进更大的画布（指定位置） |
| `gravity` | `vips_gravity` | 按方位放进画布（居中/四角…） |
| `subsample` | `vips_subsample` | 抽点缩小（隔行隔列取） |
| `replicate` | `vips_replicate` | 平铺放大 |
| `zoom` | `vips_zoom` | 整数倍最近邻放大 |
| `wrap` | `vips_wrap` | 循环平移（错切） |
| `grid` | `vips_grid` | 把图切成网格拼回 |
| `scale` | `vips_scale` | 缩放到 0–255 全范围 |
| `transpose3d` | — | 体数据的轴重排 |

---

## 4. 色彩与通道

| 昵称 | 说明 |
| --- | --- |
| `colourspace` | 色彩空间转换（硬编码矩阵，近似） |
| `icc_import` | 输入 profile → Lab（精确） |
| `icc_export` | Lab → 输出 profile |
| `icc_transform` | 一步完成 import + export |
| `profile_load` | 读 ICC profile 文件 |
| `sRGB2scRGB` / `scRGB2sRGB` | sRGB ↔ 线性光 |
| `sRGB2HSV` / `HSV2sRGB` | sRGB ↔ HSV |
| `scRGB2BW` | 转灰度 |
| `Lab2XYZ` / `XYZ2Lab` | Lab ↔ XYZ |
| `Lab2LCh` / `LCh2Lab` | Lab ↔ LCh |
| `CMYK2XYZ` / `XYZ2CMYK` | 印刷色往返 |
| `Oklab2XYZ` / `XYZ2Oklab` | Oklab 往返 |
| `dE76` / `dE00` / `dECMC` | 色差计算 |
| `float2rad` / `rad2float` | HDR 编码转换 |
| `falsecolour` | 伪彩（把灰度映射成彩色） |
| `gamma` | 伽马校正 |
| `extract_band` | 取单个通道 |
| `bandjoin` / `bandjoin_const` | 合并通道 / 加常数通道 |
| `bandmean` | 通道求平均 |
| `bandbool` | 通道间逻辑运算 |
| `bandrank` | 通道间排序取第 n 个 |
| `bandfold` / `bandunfold` | 波段折叠/展开 |
| `recomb` | 线性重组（通道矩阵变换） |

> `bandsplit` 不是算子：C 里 `vips_bandsplit()` 内部用 `extract_band` 实现。

---

## 5. 算术与逻辑

| 昵称 | 说明 |
| --- | --- |
| `linear` | `a*in + b`，逐通道 |
| `invert` | 按格式最大值取反 |
| `add` / `subtract` / `multiply` / `divide` | 双图运算 |
| `remainder` | 取余 |
| `minpair` / `maxpair` | 双图逐像素取小/大 |
| `abs` / `sign` | 绝对值 / 符号 |
| `math` | 单图数学（sin/cos/log/exp/sinh…） |
| `math2` | 双图数学（atan2/pow） |
| `round` | 取整（rint/ceil/floor） |
| `clamp` | 截断到 `[min, max]` |
| `complex` / `complexget` / `complexform` | 复数运算 / 取实虚部 |
| `relational` | 比较（EQ/NE/LESS/LESSEQ/MORE/MOREEQ）→ 0/255 |
| `boolean` | 位运算（AND/OR/EOR/LSHIFT/RSHIFT） |
| `ifthenelse` | 按条件选像素（可 `blend` 混合） |
| `switch` | 多路选择 |
| `case` | 按条件赋值 |
| `sum` | 多图求和 |
| `addalpha` | 加 alpha 通道 |

带 `_const` 后缀的版本（`add_const`、`relational_const` 等）是"图 + 常数"的便捷形式。

---

## 6. 卷积与滤波

| 昵称 | 说明 |
| --- | --- |
| `conv` | 通用卷积（`precision` 选 INTEGER/FLOAT） |
| `conva` / `convf` / `convi` | 非归一化 / 浮点 / 整数卷积 |
| `convsep` / `convasep` | 可分离卷积（更快） |
| `compass` | 旋转卷积核取极值（方向滤波） |
| `gaussblur` | 高斯模糊，参数是 `sigma` |
| `sharpen` | 反锐化掩模（`sigma`/`x1`/`m1`/`m2`） |
| `sobel` / `scharr` / `prewitt` | 边缘检测 |
| `canny` | Canny 边缘检测 |
| `rank` | 排序滤波（`index=0` 最小，`-1` 最大，中值是 `vips_median`） |
| `morph` | 形态学（`ERODE`/`DILATE`，需要结构元素 mask） |
| `countlines` | 数暗线/亮线（文档倾斜检测） |
| `labelregions` | 连通域标记 |
| `fill_nearest` | 用最近的有效像素填补空洞 |

---

## 7. 频域

| 昵称 | 说明 |
| --- | --- |
| `fwfft` / `invfft` | 正/反傅里叶变换 |
| `freqmult` | 频域相乘（滤波） |
| `spectrum` / `phasecor` | 频谱 / 相位相关 |
| `mask_ideal` / `mask_ideal_ring` / `mask_ideal_band` | 理想（砖墙）滤波器 |
| `mask_butterworth*` | 巴特沃斯滤波器 |
| `mask_gaussian*` | 高斯滤波器 |
| `mask_fractal` | 分形滤波器 |
| `gaussmat` / `logmat` | 生成高斯/LoG 卷积核 |

> **本包没有频域算子**：`fwfft` / `invfft` / `freqmult` / `phasecor` 依赖 FFTW，
> 而本手册的静态包没开 `fftw`（FFTW 是 GPL，静态链接会把你的程序也拖进 GPL）。
> 上面列出的 `mask_*` 只需要内置实现，但少了 `fwfft` 也就没有实际用途。
> 要频域处理请在完整 build 里自己开 `-Dfftw=enabled`。

---

## 8. 统计与分析

| 昵称 | 说明 |
| --- | --- |
| `avg` / `min` / `max` / `deviate` | 均值 / 最小 / 最大 / 标准差 |
| `stats` | 一次算出全部统计（bands×6 的图） |
| `hist_find` | 直方图 |
| `hist_cum` | 累积直方图 |
| `hist_equal` | 直方图均衡 |
| `hist_match` | 直方图匹配（把一张图的分布套到另一张） |
| `hist_norm` | 直方图归一化 |
| `hist_local` | 局部直方图均衡（CLAHE） |
| `hist_ismonotonic` | 判断直方图是否单调（找色阶断点） |
| `hist_entropy` | 直方图熵 |
| `hist_plot` | 把直方图画成图像 |
| `project` | 按行/列求和投影 |
| `profile` | 行/列剖面 |
| `measure` | 按矩阵坐标取点阵 |
| `getpoint` | 取单个像素 |
| `find_trim` | 找裁切边界（去白边/黑边） |
| `percent` / `percent_lum` | 按百分比截断（自动曝光） |
| `stdif` | 统计差分（局部对比度） |
| `hough` / `hough_line` / `hough_circle` | 霍夫变换 |
| `difference` | 两图差分统计 |

---

## 9. 生成

| 昵称 | 说明 |
| --- | --- |
| `black` | 全黑图（`bands` 可设） |
| `xyz` | 像素值 = 坐标 |
| `grey` | 水平灰度渐变 |
| `sines` | 正弦波 |
| `zone` | 波带片 |
| `eye` | 眼图 |
| `gaussnoise` | 高斯噪声（`sigma`/`mean`/`seed`） |
| `worley` / `perlin` / `fractsurf` | 程序化纹理 |
| `sdf` | 有符号距离场 |
| `identity` | 恒等查找表 |
| `buildlut` / `invertlut` / `tonelut` | 查找表构建/反转/色调曲线 |

---

## 10. 绘制

全部是**原地操作**，需要先物化（C 里 `vips_image_copy_memory`）。

| 昵称 | 说明 |
| --- | --- |
| `draw_rect` | 矩形（`fill` 决定填充还是描边） |
| `draw_circle` | 圆 |
| `draw_line` | 直线 |
| `draw_mask` | 按 mask 图绘制 |
| `draw_image` | 贴一张图 |
| `draw_smudge` | 涂抹（擦除） |
| `draw_flood` | 洪水填充 |
| `drawink` | 底层绘制原语 |

---

## 11. 拼接与合成

| 昵称 | 说明 |
| --- | --- |
| `composite` | 多图混合合成（`VIPS_BLEND_MODE_*`） |
| `composite2` | 两图混合的便捷版 |
| `arrayjoin` | 按数组拼图 |
| `merge` / `mosaic` / `mosaic1` | 全景拼接（需要重叠区域） |
| `match` | 找两图对齐偏移 |
| `globalbalance` | 拼接后全局配平亮度 |
| `remosaic` | 按已有位置重拼 |

---

## 12. 缓存与控制

| 昵称 | 说明 |
| --- | --- |
| `copy` | 复制（可顺带改 interpretation 等） |
| `tilecache` / `linecache` / `blockcache` | 中间结果缓存，随机访问时提速 |
| `sequential` | 强制下游顺序访问 |
| `cache` | 通用缓存 |
| `system` | 调用外部命令（把图像当管道数据） |

> `system` 会执行 shell 命令，**处理不可信输入时不要用**（可用 `VIPS_BLOCK_UNTRUSTED` 环境变量禁用）。

---

## 13. 矩阵与工具

| 昵称 | 说明 |
| --- | --- |
| `matrixinvert` | 矩阵求逆 |
| `matrixmultiply` | 矩阵乘法 |
| `recomb` | 用矩阵做通道线性组合 |

---

## 查算子是否存在

```c
if (vips_type_find("VipsOperation", "heifload") == 0)
    printf("这个构建没有 HEIF 支持\n");
```

```sh
vips -l | grep -c .        # 算子总数
vips -l VipsForeignLoad    # 按类过滤
```

---

上一章：[12 常见坑](12-pitfalls.md) · 下一章：[附录 B](appendix-b-env-terms.md)
