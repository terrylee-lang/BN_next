#!/bin/bash
# 下載並快取 LINE 推播圖專用字型 NotoSansTC-Bold.otf（不進 repo）。
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ASSET_DIR="$SKILL_DIR/assets"
FONT="$ASSET_DIR/NotoSansTC-Bold.otf"
URL="https://cdn.jsdelivr.net/gh/notofonts/noto-cjk@main/Sans/SubsetOTF/TC/NotoSansTC-Bold.otf"

mkdir -p "$ASSET_DIR"

if [ -s "$FONT" ] && file "$FONT" | grep -q "OpenType"; then
  echo "使用快取字型：$FONT"
  exit 0
fi

TMP="$FONT.tmp"
rm -f "$TMP"
if ! curl -fsSL -m 120 -o "$TMP" "$URL"; then
  rm -f "$TMP"
  echo "錯誤：無法下載 NotoSansTC-Bold.otf（$URL）" >&2
  exit 1
fi

if [ -s "$TMP" ] && file "$TMP" | grep -q "OpenType"; then
  mv "$TMP" "$FONT"
  echo "已下載並快取字型：$FONT"
  exit 0
fi

rm -f "$TMP"
echo "錯誤：下載的檔案不是有效的 OpenType 字型" >&2
exit 1
