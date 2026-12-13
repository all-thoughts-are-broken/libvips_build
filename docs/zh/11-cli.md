# 11 命令行

libvips 自带四个命令行工具，做批处理、验证、排障都很顺手。本手册的静态包里**没有**编它们（省体积），要用请装发行版包或官方 MSYS2 版。

| 工具 | 作用 |
| --- | --- |
| `vips` | 万能入口，能调用**任意**算子 |
| `vipsthumbnail` | 批量缩略图，性能最好 |
| `vipsheader` | 看/改头部字段 |
| `vipsedit` | 编辑图像头部（低级） |

---

## 1. `vips`：调用任意算子

**语法**

```sh
vips [全局选项] <算子名> [位置参数...] [--选项 值...]
```

**不知道某个算子怎么用？直接不带参数跑**：

```sh
$ vips insert
insert image @sub into @main at @x, @y
usage:
   insert main sub out x y
where:
   main         - Main input image, input VipsImage
   sub          - Sub-image to insert into main image, input VipsImage
   out          - Output image, output VipsImage
   x            - Left edge of sub in main, input gint
                default: 0
   y            - Top edge of sub in main, input gint
                default: 0
optional arguments:
   expand       - Expand output to hold all of both inputs, input gboolean
                default: false
   background   - Colour for new pixels, input VipsArrayDouble
operation flags: sequential
```

这就是最权威的参数表——**位置参数按顺序给，其余用 `--名字 值`**。

**列出算子**

```sh
vips -l                    # 全部
vips -l VipsForeign        # 按类名过滤
vips -l draw               # 按昵称过滤
```

**常见例子**

```sh
# 反相
vips invert in.jpg out.jpg

# 缩略图（位置参数：输入 输出 宽度）
vips thumbnail in.jpg out.webp 320 --height 240 --crop attention

# 裁剪 + 缩放
vips crop in.jpg tmp.v 100 100 800 600
vips resize tmp.v out.jpg 0.5 --kernel lanczos3

# 保存选项：--Q、--strip
vips jpegsave in.jpg out.jpg --Q 90 --strip

# 线性变换：亮度 ×1.2
vips linear in.jpg out.jpg 1.2 0
```

**选项写法**

| 类型 | 写法 |
| --- | --- |
| 整数/浮点 | `--Q 90`、`--sigma 1.5` |
| 布尔 | `--strip`（等价 `--strip true`） |
| 枚举 | `--kernel lanczos3`（小写昵称） |
| 字符串 | `--profile sRGB.icc` |
| 数组 | `--background "255 255 255"` |
| 图像参数 | 直接写文件名 |

**全局选项**

```sh
vips -l                    # 列算子
vips -v                    # 版本
vips -p plugin.so          # 加载插件
```

---

## 2. `vipsthumbnail`：批量缩略图

比 `vips thumbnail` 更适合批量：它内部做了缓存、并发和"按需加载"的优化。

```sh
# 最基本的用法：输出到同目录的 tn_xxx.jpg
vipsthumbnail photo1.jpg photo2.png

# 指定尺寸（N 或 MxN）
vipsthumbnail -s 200 img.jpg
vipsthumbnail --size=800x600 img.jpg

# 指定输出路径（%s = 输入文件名去后缀，%d = 输入目录，%c = 当前目录）
vipsthumbnail -s 256 --path="thumbs/%s.webp" *.jpg

# 只缩不放（输入比目标小就跳过）
vipsthumbnail -s '256>' img.jpg

# 居中裁剪成正方形
vipsthumbnail -s 200 -c img.jpg

# 按 EXIF 转正（默认就开）
vipsthumbnail -t img.jpg

# 处理完删除源文件（慎用）
vipsthumbnail -d img.jpg
```

**常用选项**

| 选项 | 作用 |
| --- | --- |
| `-s N` / `-s MxN` | 目标尺寸；`N>` 只缩不放、`N<` 只放不缩、`N@` 按面积 |
| `-o FMT` / `--path=FMT` | 输出路径模板，支持 `%s`/`%d`/`%c`，可以带格式选项如 `%s.webp[Q=80]` |
| `-c` / `--crop` | 居中裁剪到目标比例 |
| `-t` / `--rotate` | 按 EXIF 旋转（默认开） |
| `-e` / `-i` | 导出/导入 ICC profile |
| `-a` / `--linear` | 在线性光下缩放（更准，更慢） |
| `-d` / `--delete` | 成功处理后删除源文件 |

**并发**：`vipsthumbnail` 会并行处理多个文件，内部线程数由 `VIPS_CONCURRENCY` 控制。

```sh
VIPS_CONCURRENCY=2 vipsthumbnail -s 256 --path="thumbs/%s.jpg" *.jpg
```

---

## 3. `vipsheader`：看头部

```sh
# 简要信息
vipsheader photo.jpg
# photo.jpg: 4000x3000 uchar, 3 bands, srgb, jpegload

# 全部字段（人类可读，二进制会摘要）
vipsheader -a photo.jpg

# 单个字段（适合脚本解析）
vipsheader -f width photo.jpg
vipsheader -f orientation photo.jpg

# 多个字段
vipsheader -f width -f height -f bands photo.jpg

# VIPS 扩展块（XML）
vipsheader -f getext photo.jpg
```

脚本里典型用法：

```sh
w=$(vipsheader -f width in.jpg)
h=$(vipsheader -f height in.jpg)
echo "尺寸 ${w}x${h}"
```

---

## 4. `vipsedit`：改头部字段

低级工具，用来修补被写坏的头部，或者塞入自定义字段：

```sh
# 给图像加一个作者字段
vipsedit --set "author" "张三" in.v

# 改分辨率
vipsedit --set-xres 300 --set-yres 300 in.v
```

> 只建议对 `.v` 文件用（libvips 自己的格式）。对 JPEG/PNG 用它会破坏文件结构。

---

## 5. 批处理套路

**find + xargs（推荐，控制并发）**

```sh
find photos -name '*.jpg' -print0 |
  xargs -0 -P 4 -I{} vipsthumbnail -s 400 --path="thumbs/%s.jpg" {}
```

**for 循环（简单场景）**

```sh
for f in *.png; do
    vips thumbnail "$f" "thumbs/${f%.png}.jpg" 300 --strip
done
```

**给每个文件不同参数**

```sh
while IFS=, read -r src size; do
    vipsthumbnail -s "$size" --path="thumbs/%s.jpg" "$src"
done < jobs.csv
```

---

## 6. 退出码与错误

```sh
vips jpegsave in.jpg /nonexistent/out.jpg
# vips: unable to write to "/nonexistent/out.jpg"
# 退出码 1
```

脚本里检查：

```sh
if ! vips thumbnail "$f" "$out" 300; then
    echo "处理 $f 失败" >&2
    continue
fi
```

`vips` 默认把错误打到 stderr 并返回 1；`-v` 会打印更多信息。

---

## 7. 性能提示

- 批量任务**别一个文件开一次进程**——用 `vipsthumbnail` 一次传多个文件，或者用 `xargs -P` 控制进程数；
- 进程内并发（`VIPS_CONCURRENCY`）× 进程数 不要超过核数太多；
- 大图批处理时注意 `TMPDIR` 的空间（中间结果会落盘）；
- `vipsthumbnail` 的 `-s '256>'` 能跳过小图，批量场景省很多时间。

---

官方文档：[man pages](https://www.libvips.org/API/current/Using-the-CLI.html)、`man vips`、`man vipsthumbnail`。

下一章：[12 常见坑](12-pitfalls.md)
