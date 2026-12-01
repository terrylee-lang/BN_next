#!/bin/bash
# 準備教學步驟圖字型：優先用源泉圓體 Bold，失敗時改用思源黑體 Bold（Noto Sans CJK TC Bold）。
# 兩者擇一可用即可，流程一律不中斷（exit 0）。最後一行印出本次使用的字型：
#   FONT=GenSenRounded  或  FONT=NotoSansCJKTC  或  FONT=NONE
OUT=${1:-/home/claude/tsi}
mkdir -p "$OUT"
F="$OUT/GenSenRounded2TW-B.otf"
URL="https://github.com/ButTaiwan/gensen-font/raw/master/otf/TW/GenSenRounded2TW-B.otf"

has_noto(){ fc-list 2>/dev/null | grep -q "Noto Sans CJK TC.*Bold\|NotoSansCJK-Bold"; }

# 1. 源泉圓體：已存在或下載成功就用
if [ ! -s "$F" ]; then
  curl -sL -m 120 -o "$F" "$URL" 2>/dev/null
fi
if [ -s "$F" ] && file "$F" | grep -q "OpenType"; then
  echo "使用源泉圓體 Bold：$F"
  echo "FONT=GenSenRounded"; exit 0
fi
rm -f "$F"
echo "提示：源泉圓體下載失敗，改用思源黑體 Bold。" >&2

# 2. 思源黑體：系統已安裝就用（CSS 會自動退回 "Noto Sans CJK TC"）
if has_noto; then
  echo "使用思源黑體 Bold（Noto Sans CJK TC Bold）"
  echo "FONT=NotoSansCJKTC"; exit 0
fi
# 系統沒有時嘗試安裝
if command -v apt-get >/dev/null 2>&1; then
  (apt-get install -y -qq fonts-noto-cjk >/dev/null 2>&1 || sudo apt-get install -y -qq fonts-noto-cjk >/dev/null 2>&1) && fc-cache -f >/dev/null 2>&1
fi
if has_noto; then
  echo "已安裝並使用思源黑體 Bold（Noto Sans CJK TC Bold）"
  echo "FONT=NotoSansCJKTC"; exit 0
fi

echo "警告：源泉圓體與思源黑體都無法取得，請手動安裝其中一種字型後再輸出。" >&2
echo "FONT=NONE"; exit 0
