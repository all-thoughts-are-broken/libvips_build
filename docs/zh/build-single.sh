#!/usr/bin/env bash
# 把分章的手册拼成一个单文件，便于离线阅读、搜索和打印。
# 用法：./build-single.sh   →  生成 libvips-中文手册.md
set -euo pipefail
cd "$(dirname "$0")"

out="libvips-中文手册.md"

files=(
  01-install.md
  02-concepts.md
  03-first-program.md
  04-io.md
  05-options.md
  06-operations.md
  07-memory-and-errors.md
  08-cpp.md
  09-performance.md
  10-metadata.md
  11-cli.md
  12-pitfalls.md
  appendix-a-ops.md
  appendix-b-env-terms.md
)

for f in "${files[@]}"; do
  [ -f "$f" ] || { echo "缺少 $f" >&2; exit 1; }
done

{
  printf '%s\n\n' '# libvips 中文手册'
  printf '%s\n' '> 单文件版，由 `build-single.sh` 从 `docs/zh/` 下的分章文件生成，请勿直接编辑。'
  printf '%s\n\n' '> 基于 libvips 8.19.0；示例均在 libvips_build 发布的静态包上编译运行验证。'
  printf '%s\n\n' '## 目录'
  for f in "${files[@]}"; do
    title=$(grep -m1 '^# ' "$f" | sed 's/^# //')
    printf '%s\n' "- $title"
  done
  printf '\n%s\n' '---'

  for f in "${files[@]}"; do
    printf '\n\n<!-- ==================== %s ==================== -->\n\n' "$f"
    # 章内的一级标题降为二级；去掉章末的跳转行（单文件里没有意义）
    sed -E 's/^# (.*)$/## \1/' "$f" | grep -vE '^(下一章|上一章)：'
  done
} > "$out"

lines=$(wc -l < "$out")
size=$(du -h "$out" | cut -f1)
echo "已生成 $out（$lines 行，$size）"
