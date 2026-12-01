---
name: tutorial-step-image
description: 《數位時代》教學步驟圖 Skill（Claude Code本機完整版，附版型與程式；claude.ai同步的同名Skill缺檔不要用）。把使用者提供的操作截圖排版成符合數位時代風格的教學步驟圖（1920×1080，輸出3840×2160 PNG），含紅框、編號、螢光說明文字與 logo，完成後上傳到 Pluto 後台。只要使用者提供 App 或網頁的操作截圖並說「做步驟圖」「做成教學圖」「教學配圖」「做成一張圖」「像這張參考圖一樣」「幫我把截圖排成步驟」，或教學文需要搭配步驟配圖時，都應主動使用此 Skill，即使沒有明說「步驟圖」。
---

# 教學步驟圖（tutorial-step-image）

把操作截圖排成《數位時代》教學文用的步驟圖。版型依據部門 Canva「BN作圖區」「Telegram教學」「Numbers記帳教學」的既有設計整理而成。

## 一、開工前先確認

1. **模式**：使用者沒指定時，一定先問要哪一種，不可自行決定：
   - 總覽模式：所有步驟放在同一張圖（適合3到4步、每步一個動作）
   - 分步模式：一個Step一張圖（適合步驟複雜、需要大量標註）
2. **背景色**：沒指定時用預設淺橘。
3. **截圖順序與每一步要框出的位置**：從截圖判斷，有疑慮再問。

## 二、準備環境

```bash
S=~/.claude/skills/tutorial-step-image
W=<本session的scratchpad目錄>/tsi; mkdir -p "$W"
cp "$S"/templates/* "$S"/assets/logo.png "$W"/
cp -c "$S"/assets/GenSenRounded2TW-B.otf "$W"/ 2>/dev/null   # 字型已快取，APFS clone不占空間
bash "$S"/scripts/fetch_font.sh "$W"                          # 有字型直接用，沒有才下載
[ -s "$S"/assets/GenSenRounded2TW-B.otf ] || cp "$W"/GenSenRounded2TW-B.otf "$S"/assets/ 2>/dev/null   # 首次下載後快取（字型檔不進 repo）
```

Python一律用 `python3`（本機沒有 `python` 指令）。`prep_shot` 從 skill 資料夾匯入：`sys.path.insert(0, os.path.expanduser('~/.claude/skills/tutorial-step-image/scripts'))`。

字型下載失敗時，CSS 會自動退回思源黑體Bold（Noto Sans CJK TC），並且要主動告知使用者這次改用了思源黑體。

## 三、版面規格

1. 畫布 1920×1080，以2倍解析度輸出 3840×2160 PNG（用 `scripts/render.py`）。
2. 外層淺色背景、內層白色圓角卡片（`.card`）。
3. logo 一律用 `assets/logo.png` 橘色原版，固定右上角，不隨背景色改變。
4. 字型：源泉圓體 Bold（GenSenRounded2 TW），文字顏色深咖啡 #3b2a1e。
5. 標題：
   - 總覽模式：「工具名稱＋功能＋怎麼用？」，深色字（`.otitle`）。
   - 分步模式：「StepN〉標題」，橘色粗體（`.stitle`）；需要時下方加一行深灰色說明（`.ssub`）。子步驟沿用同一個 Step 編號，或寫成「Step3-2」。

### 配色

`--bg` 為外層背景，`--accent` 為總覽模式步驟編號色。分步模式的「StepN〉」標題固定橘色 #EE7A2B，不隨主題改變。

| 主題 | --bg | --accent |
|---|---|---|
| 淺橘（預設） | #FBD2AE | #EE7A2B |
| 淺綠 | #E6EDD8 | #6E9A45 |
| 淺藍 | #DCEAF8 | #3E7BC4 |
| 淡紫 | #E9E0F3 | #8A5DB8 |
| 深紫 | #5E4B78 | #B5487F |

使用者指定其他顏色時，`--bg` 用該色的淺色版，`--accent` 取同色相、飽和度較高的深色，確保白色數字清楚可讀。

## 四、標註元素（樣式都在 `templates/base.css`）

1. **紅色方框**：框出要點選的按鈕或欄位。直接畫在截圖上（`scripts/prep_shot.py` 的 `boxes`）。
2. **紅色圓形編號** `.num`：同一張圖有多個動作時標①②③，放在紅框右上角。
3. **紅色弧形箭頭**：把動作連到結果（`step.html` 內有 SVG 範例）。
4. **橘色粗箭頭**：放在前後對照的兩張截圖之間。
5. **黃色螢光底說明文字** `.hl`：疊在截圖空白處，不可蓋住被框出的按鈕。
6. **黃色圓角說明框** `.note`：放提示詞範本或較長說明；需要提醒時加 `.warn`「注意！」。
7. **總覽模式步驟編號** `.onum`：主題色圓形，放每格左上角。

## 五、排版類型

依截圖數量與方向選擇，拿不準時先問：

1. 單張大截圖＋編號與螢光說明
2. 前後對照：兩張截圖中間放橘色箭頭（`templates/step.html`）
3. 3張直式並排，下方加說明
4. 4格總覽：上方截圖、下方說明（`templates/overview.html`）
5. 2×2子步驟格

總覽模式格子尺寸：
- 手機直式4格：`.step` 寬404、`.ph` 376×500，截圖裁成約3:4（例如原圖寬1179、高1570）。
- 電腦橫式3格：`.step` 寬540、`.ph` 540×348，截圖裁成約1.55:1。
- 調整 `.steps` 的 top，讓內容在卡片內垂直置中，下方不要留大片空白。

## 六、截圖處理

先用 `prep_shot.grid()` 產生座標格線縮圖判斷位置，再用 `prep()` 裁切、畫框、遮蓋。

1. 裁掉手機狀態列（時間、電量）。
2. 每格只保留跟該步驟相關的區域；橫式截圖不可整張縮小塞進小格。
3. 被切掉一半的文字、無關的選項、「AI用量」這類介面元素，用背景色遮掉（`masks`）。
4. 展示結果的畫面（例如生成的影片、圖表）完整呈現，不加框線，也不要另外截取周邊介面。
5. 避開個人資料與其他無關的筆記本、檔案名稱。
6. 每格編號會壓在左上角，截圖左上角若有重要文字，四周要留白。

## 七、文字規則

1. 總覽模式說明每格最多兩行，每行約11字以內，用 `<br>` 手動斷行，不能出現單字換行。
2. 按鈕名稱照抄截圖上的介面文字，不用說明中心的譯名。
3. 工具名稱用目前的正式名稱（例如 Gemini Notebook，而非舊名 NotebookLM）。
4. 中文與英文、數字之間不加空格，標點一律全形。
5. 避免 AI 味的排比句與口語動詞。

## 八、跟教學文對齊

1. 文章中的文字步驟數必須跟圖片一致；圖做完後回頭檢查文章，不一致就提出並協助調整。
2. 「XXX功能X步驟教學」只用在圖片本身的標題與 Pluto 的 title。文章的 H2 小標仍依 longform 步驟型規則問句化，不改成這個格式（2026-10-29 Terry 裁決，解決與 longform 的衝突）。
3. 圖片放在文字步驟之前。

## 九、交付流程

1. 在 `$W` 內用 `python3 "$S"/scripts/render.py page.html out.png` 輸出，先用 Read 看 `out_preview.png`：文字是否換行異常、編號是否遮字、下方是否留白過多。
2. 成品複製到 `~/Claude Project/pic/`，檔名 `YYYYMMDD-步驟圖-工具功能.png`（分步模式加 `-StepN`），回報完整路徑給使用者預覽確認。
3. 使用者確認後上傳 Pluto：
   - 呼叫 `mcp__bnext-service__request_photo_upload`：site 填 `bn`，source 填「數位時代實測」，title 格式「工具名稱＋功能怎麼用？X步驟教學圖」（分步模式為「工具名稱＋功能：StepN 標題」），description 簡述各步驟。
   - 用回傳的 token 上傳：
     ```bash
     curl -s -X POST "<upload_url>" -H "Accept: application/json" -H "Authorization: Bearer <token>" -F "photo=@<檔案路徑>;type=image/png"
     ```
   - token 有效10分鐘，取得後立即上傳。
4. 回報媒體ID、後台自動縮圖後的尺寸，以及建議放在文章的位置。

## 本機版調整紀錄

- 2026-10-29：同事提供完整包（tutorial-step-image.zip）安裝至本機。只改路徑與工具名：工作資料夾改session scratchpad、成品改存 `~/Claude Project/pic/`、`python`→`python3`、view／present_files改Read與回報路徑、Pluto工具寫全名；字型預先快取在 `assets/`。版型、配色、文字規則未動。
- 2026-12-01（BN_next v3.5.0）：併入共用 repo。本體住 `~/.claude/agents/tutorial-step-image/`，`~/.claude/skills/tutorial-step-image` 是指向它的 symlink，上方 `$S` 路徑照用。字型檔 15.8MB 不進 repo（`.gitignore`），沒有快取時由 `fetch_font.sh` 從源泉圓體作者的 GitHub 下載，首次下載後存回 `assets/`。`~/.claude/agents/` 會被遞迴掃描，Agent 清單也會出現同名項目，一律走 Skill 工具。
- 同事更新原版時，用新包覆蓋後重套以上改動（`assets/GenSenRounded2TW-B.otf` 保留），再依 repo 的 CHANGELOG 流程推送。
- claude.ai同步的 `anthropic-skills:tutorial-step-image` 只有SKILL.md、缺版型與程式，不要用。
- 依賴：系統 `python3`（3.9）＋ Pillow ＋ Python 版 Playwright（2026-10-29 裝在 `~/Library/Python/3.9/`，瀏覽器在 `~/Library/Caches/ms-playwright/chromium_headless_shell-*`）。render 報 `No module named 'playwright'` 或找不到瀏覽器時重裝：`pip3 install --user playwright && python3 -m playwright install chromium`。
