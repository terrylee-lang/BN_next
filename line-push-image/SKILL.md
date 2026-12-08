---
name: line-push-image
description: 《數位時代》LINE 推播三格圖製作與後台草稿排程 Skill。當使用者說「做 LINE 推播圖」「產 LINE 圖」「做今天的 LINE 圖」「做中午／1200／1800／2100 的 LINE 圖」「做假日 LINE 圖」「做週末 LINE 圖」「幫我把這張表格做成 LINE 推播圖」，或貼上 Notion「編輯台工單」「假日LINE」頁面或 3 則新聞標題與網址表格時使用。支援平常日單檔／指定時段、假日批次與手動貼表三種模式：Phase 1 依對稱版型自動抓主圖、鎖定字級、斷行標點與寬度檢查並輸出 1040×1040 JPG 至桌面；Phase 2 透過 ego-browser 在 LINE OA 後台建立圖文訊息與群發草稿（絕不按傳送），並回寫 Notion 的 AI 備妥方塊。
---

# LINE 推播圖（line-push-image）

把 3 則新聞（標題＋網址）排成《數位時代》LINE 官方帳號推播用的 1040×1040 三格圖（JPG）。

## 一、三種使用模式與輸入來源

### 模式 1：平常日模式（單檔／指定時段）
- **Notion 頁面**：**編輯台工單**，團隊預設 ID `24169f17-0dad-80d9-99bb-f398dec70614`（頁面標題會每天改為 `M/D編輯台工單`，但 ID 不變；使用 `mcp__claude_ai_Notion__notion-fetch` 讀取，參數 `id`）。
- **定位錨點**：只讀取 `平日LINE推播表單` 標題下方的時段表格（直到下方分隔線／`假日LINE Plus` 連結為止）。
- **常見時段**：`0800`、`1200`、`1800`（→ `今日焦點`）、`2100`（→ `深夜乾貨`）。
- **讀取與雙打勾（Dual-Checkbox）規則**：
  1. **雙打勾職責分離**：每個時段下方有兩格核取方塊：
     - `- [ ] HHMM`：**人類發布確認方塊** — AI **永遠不動它**（只讀狀態，由編輯手動按 LINE 預約傳送後自行打勾）。
     - `- [ ] LINE 後台草稿已備妥（AI）`：**AI 後台備妥方塊** — 僅在 LINE 後台群發草稿存檔驗證完成後，由 AI 勾選為 `- [x]`（若表單尚未建該行，於 `- [ ] HHMM` 下方補入 `- [x] LINE 後台草稿已備妥（AI）`）。
     - 回寫 Notion 一律使用 `mcp__claude_ai_Notion__notion-update-page` 的 `update_content` 局部精準替換（帶足前後文避免誤中其他時段），**嚴禁對工單／假日頁使用 `replace_content`**。
  2. **有指定時段**（如「做中午／1200 的 LINE 圖」「做 1800 跟 2100」「做晚上的」）：只處理指定時段。
  3. **未指定時段**（如「做今天的 LINE 圖」）：只抓**兩格方塊皆未勾選 `- [ ]` 且表格已填滿 3 則**的時段，只要任一方塊已為 `- [x]` 或表格未滿即自動跳過。
  4. **缺漏處理**：若目標時段表格為空或未滿 3 則，直接回報缺漏並停止，絕不自行補資料。
  5. **純讀表格**：只讀 `<table>` 內的 3 列「標題／網址」，忽略表格外的附註文字（如 `YT：` 影片連結）。
- **檔名格式**：`YYYYMMDD-HHMM-標籤.jpg`（例：`20261207-1200-今日焦點.jpg`）。

### 模式 2：假日／連假批次模式
- **Notion 頁面**：**假日LINE**，團隊預設 ID `3fb69f17-0dad-8096-9219-fb1de487dcab`。
- **觸發時機**：「做假日 LINE 圖」「做週末 LINE 圖」「做連假 LINE 圖」（常見於週五或連假前一次產出多張）。
- **讀取規則**：掃描各日期小標（`### 週六`、`### 週日` 或連假各日）下所有**兩格方塊皆未勾選 `- [ ]`（人類確認方塊與 AI 備妥方塊皆未勾）且表格有資料**的時段，一次批次執行（自動跳過任一方塊已 `- [x]` 與空白表格）。
- **檔名格式**：`YYYYMMDD-週X-HHMM-標籤.jpg`（例：`20261212-週六-1000-今日焦點.jpg`）。

### 模式 3：手動貼表模式（免接 Notion）
- 使用者直接貼上 3 則新聞（標題＋網址）與時段或標籤時，直接套版產圖。

### 預設路由與權限說明
- 若使用者只說「做 LINE 推播圖」且未附表格、未說明平日或假日：**平日優先讀「編輯台工單」**；若該頁時段全空，或適逢週五欲產週末圖時，詢問使用者或改讀「假日LINE」。
- **讀表與回寫（雙軌自動切換）**：一律優先呼叫 `python3 "$S"/scripts/notion_line_sync.py`，由腳本自動依序嘗試：
  1. **官方 Notion API（最快）**：自動讀取 `LINE_NOTION_TOKEN`（編輯部 LINE 專用 token，選配）或 `NOTION_TOKEN`（位於 `~/.claude/settings.local.json` 的 `env`），並**自動遞迴展開 `table_row`**，避免 REST API 只看到空的 `table` block；若你有安裝且可用 `mcp__claude_ai_Notion__notion-fetch`，亦可讀到完整表格。
  2. **`ego-browser` 網頁自動備援**：一旦無可用 token、或跨 Notion Workspace 導致 API 回傳 401/403/404，腳本自動改用 `ego-browser` 開啟 Notion 頁面抓取各時段表格與勾選 AI 方塊（若瀏覽器尚未登入 Notion 會先 `handOff()` 叫使用者登入，登完加 `--space-id` 接續）。
  3. **手動貼表模式**：若暫時不方便登入或讀不到，仍可改貼 3 則表格直接產圖。

## 二、版面與設計規格（禁止更動字級）

- **畫布與輸出**：`1040 × 1040` px、RGB **JPG**（品質 92，檔案須 `< 1 MB`）。
- **對稱三格幾何（含 6px 黑色十字分割線）**：
  - 上格 `a1`：`1040 × 517`（`top: 0, left: 0`）
  - 左下 `a2`：`517 × 517`（`top: 523, left: 0`）
  - 右下 `a3`：`517 × 517`（`top: 523, left: 523`）
  - 格間縫隙為 `#000000` 6px 十字分割線，避免相鄰淺色圖表黏在一起。
- **左上角時段眉標**（依推播時間自動切換）：
  - **20:00 前（早／午／傍晚，例 `0800`、`1000`、`1200`、`1800`）**：`今日焦點`，左條品牌橘 `#FF5500`
  - **20:00 起（晚間，例 `2100`）**：`深夜乾貨`，左條琥珀金 `#F5A623`
  - 樣式：左色條寬 `10px`＋半透明深黑毛玻璃底 `rgba(12,12,14,0.86)`＋白字 `NotoSansTC-Bold` `34px`（高 `56px`，`top: 32px`）。
- **6 段平滑底部漸層遮罩**：上格高 `240px`、下兩格各 `235px`，採 `0.90 → 0.72 → 0.42 → 0.16 → 0.04 → 0.00` 平滑曲線，搭配雙層文字陰影保對比且不讓照片中段發灰。
- **鎖定字級（絕對不可縮小字級）**：
  - 字型：`assets/NotoSansTC-Bold.otf`，行距 `1.26`
  - 上格 `a1`：**固定 `47px`**，最大行寬 `976px`（左右各留 `32px` 安全邊距，約 20 個全形字／行）
  - 下格 `a2`、`a3`：**固定 `40px`**，最大行寬 `473px`（左右各留 `22px` 安全邊距，約 11 個全形字／行）

## 三、標題修短與斷行鐵律

1. **禁止縮字**：遇長標題超出最大行寬時，**必須改寫修短標題**（保留核心資訊與數字），絕不縮小 `47px`／`40px` 字級。
2. **固定 2 行、不斷詞**：每格標題必須剛好排成 2 行，且依語意自然斷句（例如「拆解」不可拆成上一行「拆」、下一行「解」），以人類好讀為最高原則。
3. **斷行標點規則（`render.py` 會強制檢查）**：
   - 斷在第一行行尾的逗號 `，`（或 `,`、`、`、`：`、`；`）**一律省略不留**。
   - **只有驚嘆號 `！` 可以保留在斷行處**（問句結構必要時可保留 `？`，但逗號絕不保留）。
   - 例：原標「中國出手整頓短劇，5大流量密碼將洗牌？」→ 第一行 `中國出手整頓短劇`／第二行 `5大流量密碼將洗牌？`（拿掉 `，`）。
   - 例：原標「全球市值10強有8家是它的客戶！台積電成為科技業造王者」→ 第一行 `全球市值10強有8家是它的客戶！`／第二行 `台積電成為科技業造王者`（保留 `！`）。

## 四、二階段、雙關卡（2-Phase, 2-Gate）標準執行流程

單篇與假日批次共用**同一份 `jobs.json`**，分為「Phase 1：產圖與視覺驗收」與「Phase 2：LINE 後台草稿排程」。

> **Gate 1 原則**：Phase 1 完成後一律列出成品、裁切預覽與修短標題對照等待使用者確認再進 Phase 2；僅在使用者明確指令「做完直接排進 LINE 後台草稿」的**單篇**任務中，可直接接續 Phase 2。**假日／多篇批次一律在 Gate 1 停下確認。**

### Phase 1：產圖與視覺驗收（→ Gate 1）

1. **準備環境與暫存工作區**：
   ```bash
   S=~/.claude/skills/line-push-image
   W=<本session的scratchpad目錄>/line_push
   mkdir -p "$W"/{images,out,qa}
   bash "$S"/scripts/fetch_font.sh
   ```
2. **讀取並編排 `jobs.json`**：
   - 依第一節模式讀取指定時段或批次表格，建議直接執行統一讀表腳本（會自動展開 `table_row` 並在 API 權限不足時切換 `ego-browser`）：
     ```bash
     python3 "$S"/scripts/notion_line_sync.py read --mode weekday
     # 或假日批次：--mode holiday；若指定單一時段可加 --slot 1800
     ```
   - 依取得清單挑選待做時段後編排 `jobs.json`（同時服務出圖與後台排程）；每則除斷行 `lines` 外，務必保留 `original_title`、`url` 與時段的 `schedule_date`（`YYYY/MM/DD`）、`schedule_time`（`HH:MM`）。
   - 依第三節規則先將每則標題斷成 2 行，若過長則精簡修短；Notion Markdown 的跳脫反斜線（`\_`）與 `bnext.com.tw` 的 LINE UTM 參數（`?openExternalBrowser=1&utm_source=line&utm_medium=message`）會由腳本在程式層自動正規化，無須人工手動拼接。
   - `jobs.json` 格式範例：
     ```json
     [
       {
         "filename": "20261207-1200-今日焦點.jpg",
         "badge": "今日焦點",
         "schedule_date": "2026/12/07",
         "schedule_time": "12:00",
         "a1": { "id": "93253", "original_title": "完整原標...", "url": "https://www.bnext.com.tw/article/93253/...", "lines": ["第一行", "第二行"], "object_position": "50% 35%" },
         "a2": { "id": "93354", "original_title": "完整原標...", "url": "https://www.bnext.com.tw/article/93354/...", "lines": ["第一行", "第二行"], "object_position": "50% 35%" },
         "a3": { "id": "93322", "original_title": "完整原標...", "url": "https://www.bnext.com.tw/article/93322/...", "lines": ["第一行", "第二行"], "object_position": "52% 25%" }
       }
     ]
     ```
3. **抓取新聞主圖（含白底圖表／低解析度提示）**：
   ```bash
   python3 "$S"/scripts/fetch_images.py --jobs "$W"/jobs.json --out-dir "$W"/images
   ```
   - 腳本會自動正規化網址、偵測低解析度（`w < 800`）與白底／高亮度圖表（輸出 `[hint: light/infographic ...]`），提示調整 `object_position`（例如改為 `0% 35%`）或換文內配圖。
   - 若某篇需換成文章內其他配圖，改用：
     ```bash
     python3 "$S"/scripts/fetch_images.py --in-article "<文章網址>" --out-dir "$W"/images/candidates_<id>
     ```
     用 Read 檢視候選圖後複製覆蓋 `"$W"/images/<id>.jpg`。
4. **渲染、寬度遙測與 QA 聯絡表**：
   ```bash
   python3 "$S"/scripts/render.py --jobs "$W"/jobs.json --img-dir "$W"/images --out-dir "$W"/out --qa-dir "$W"/qa
   ```
   - HTML 中繼檔預設寫入系統暫存目錄並在結束時清理，**不會**在輸出資料夾留下 `_html`。
   - 每次渲染會印出全部 6 行的實測像素寬度（如 `a1[L1:912/976, L2:880/976]`）供快速微調；若報 `OVERFLOW` 或 `PUNCTUATION`，依提示修短標題後重跑，直到 exit code 0。
5. **視覺驗收（1 張 QA 聯絡表）**：
   - 用 Read 檢視 `"$W"/qa/*_qa.jpg`（上方含 A1/A2/A3 原始未裁切縮圖＋當前 `object_position`，下方為 1040×1040 成品），單時段讀 1 張即可確認人臉、Logo 或圖表核心有無裁切或遮擋；必要時調整 `object_position`（或透過 `style` 局部放大）後重跑 `render.py` 複檢。
   - **檢查 A1 左上角防重疊**：若 A1 原圖左上角本身已有浮水印、Logo 或節目角標（例如影音／活動封面左上角標），會與模板左上角的 `今日焦點`／`深夜乾貨` 眉標打架；此時必須用 `style` 適度放大人物／主體（例：`"style": "object-position: 50% 10%; transform: scale(1.46); transform-origin: 55% 34%;"`）將原圖角標推出畫框外，或改用 `--in-article` 乾淨內文圖。
6. **交付到桌面（Gate 1）**：
   - 將通過驗收的成品複製到 `~/Desktop/LINE推播圖/`，並回報完整檔案路徑、大小、修短標題對照，請使用者確認是否進入 Phase 2 後台排草稿。
   - 交付當下若該時段時間已過（例：12:07 才做完 1200 檔），在回報中註明「Phase 2 會自動改走立即傳送」，不必另問處理方式（見 Phase 2「預約時間已過」）。

### Phase 2：LINE 後台草稿排程與 Notion 同步（→ Gate 2）

> **安全鐵律（絕對不可違反）**：後台排程腳本**永遠只執行「儲存草稿」**，程式碼與操作流程中**絕對禁止點擊「傳送」或「預約傳送群發訊息」按鈕**，最終發送權限一律交還人類核對後手動按下。

1. **排程前 Dry-Run 檢查**：
   ```bash
   python3 "$S"/scripts/schedule_line_draft.py --jobs "$W"/jobs.json --img-dir ~/Desktop/LINE推播圖 --dry-run
   ```
   - 確認圖檔 `< 1 MB`、`schedule_date`／`schedule_time` 格式正確、所有 `bnext.com.tw` 網址已帶齊 UTM，以及動作標籤已套用團隊規範格式 **`A1｜<原標>`**、**`A2｜<原標>`**、**`A3｜<原標>`**（並做 100 字上限安全保護）。
   - Dry-run 會逐時段印出傳送模式：`預約傳送` 或 `立即傳送（12:00 已過，現在 12:15）`。
2. **執行後台草稿腳本（單一支 `ego-browser` 腳本完成）**：
   ```bash
   python3 "$S"/scripts/schedule_line_draft.py --jobs "$W"/jobs.json --img-dir ~/Desktop/LINE推播圖
   ```
   - 預設目標帳號為 `@zcr6533k`（可用 `--account` 覆寫）。
   - **就地更新既有草稿（換稿／調圖不生重複草稿）**：
     - 同一日期時間已有草稿且換了新稿／標題變動時，預設自動上傳新版圖文訊息並直接進入該既有草稿 `/broadcast/edit/<draftId>` 清除舊圖、抽換新版後按「儲存草稿」（回報 `UPDATED_DRAFT`），不會在後台多生一份同時間重複草稿。
     - 若僅重做圖片、3 則原標未變，需覆蓋既有草稿的圖文訊息時，加上 `--update-existing` 即可就地抽換圖片；只有在明確需要保留舊草稿並另建新檔時才用 `--force-new-draft`。
   - **預約時間已過（當天，仍要發這一檔）→ 自動改走立即傳送**：
     - 腳本執行當下若某時段的 `schedule_date` 是今天、`schedule_time` 已過（台灣時間），該時段自動改選「立即傳送」，不填日期時間，其餘流程不變（建圖文訊息、**只按「儲存草稿」**、回寫 Notion AI 方塊）；由人類核對後手動按「傳送」推出。不需改 `jobs.json`，也不需事先詢問使用者。
     - 同時段若已有一份時間過期的預約草稿，會就地改成立即傳送（`UPDATED_DRAFT`），不另建新檔；前次已建的立即傳送草稿以 A1 標題比對，3 則文章一致時回報 `SKIPPED_DUPLICATE`。
     - `schedule_date` 早於今天一律拒絕（`VALIDATION_ERROR`），防止誤推舊時段。
     - 時間未到但想直接改立即傳送時，加 `--send-now`。
   - 腳本自動執行：
     1. **登入檢查**：若 LINE OA 未登入，自動 `handOff()` 並輸出 `--space-id <id>` 提示；請同事在 Ego Lite 完成登入後加 `--space-id <id>` 接續同一個工作區重跑。
     2. **防重複／就地更新判斷**：建檔前先掃描既有「圖文訊息」與「群發訊息 → 草稿」清單——3 則文章完全一致且未強制覆蓋時回報 `SKIPPED_DUPLICATE`；同一日期時間已有草稿但內容更新或指定 `--update-existing` 時就地更新（`UPDATED_DRAFT`）。
     3. **建立圖文訊息**：填入 A1 原標為項目名稱、選 3 格方形版型（`data-type="6"`）、上傳桌機版 1040×1040 JPG、填入 Action A/B/C 的標準化網址與 `A1｜...`／`A2｜...`／`A3｜...` 動作標籤、儲存並擷取 `richMessageId`。
     4. **建立或就地更新群發草稿**：設收件對象「所有好友」、選「預約傳送」填入日期時間（時間已過或 `--send-now` 則選「立即傳送」，並確認選中的確實是立即傳送）、（若為就地更新先清除既有圖文區塊）插入新版圖文訊息、**只按「儲存草稿」**，並跳至「草稿」頁確認完成與擷取 `draftId`。
     5. **防誤觸導頁並交棒**：單篇完成後直接導向 `/broadcast/edit/<draftId>`（編輯頁可一鍵核對預約傳送），多篇批次導向「草稿」清單頁，再呼叫 `handOff()` 交還給使用者。
3. **回寫 Notion「AI 備妥方塊」並回讀驗證**：
   - 優先執行單點回寫腳本（走 API `PATCH` 單顆 block 或 `ego-browser` 點擊網頁 AI 方塊，完全不碰資料庫與人類確認方塊）：
     ```bash
     python3 "$S"/scripts/notion_line_sync.py check-ai --mode weekday --slot <HHMM>
     # 假日批次補上 --day <週六|週日>
     ```
   - 若改用 `mcp__claude_ai_Notion__notion-update-page`，一律使用 `update_content`（**嚴禁 `replace_content`**）將已完成排程之時段底下的 `- [ ] LINE 後台草稿已備妥（AI）` 更新為 `- [x] LINE 後台草稿已備妥（AI）`（若無該行則補在 `- [ ] HHMM` 正下方）；**絕對不可改動 `- [ ] HHMM` 人類確認方塊**，完成後整頁 `notion-fetch` 回讀一次驗證。
4. **Gate 2 交付**：
   - 整理摘要表（時段、圖檔路徑、Rich Message ID、Broadcast Draft ID、Notion AI 方塊狀態），請使用者在 Ego Lite 瀏覽器核對草稿內容與時間無誤後手動按「預約傳送」（立即傳送草稿則按「傳送」，摘要表標明是哪一種），發布後自行勾選 `- [x] HHMM`。

## 五、依賴與維護紀錄

- **圖片製作依賴**：系統 `python3`（3.9+）＋ Pillow ＋ Python 版 Playwright（與 `tutorial-step-image` 共用同一套環境：`pip3 install --user pillow playwright && python3 -m playwright install chromium`）。
- **後台排草稿依賴（Phase 2）**：`ego-browser`（Ego Lite）CLI，且 Ego Lite 內須曾開啟並登入《數位時代》LINE 官方帳號後台。僅跑 Phase 1 出圖時不需安裝。
- **字型快取**：`assets/NotoSansTC-Bold.otf`（5.6 MB）不進 repo（`.gitignore`），首次執行由 `scripts/fetch_font.sh` 自 `notofonts/noto-cjk` 下載並快取於 `assets/`。
- **腳本構成**：`scripts/notion_line_sync.py`（API 優先遞迴讀表＋`ego-browser` 網頁自動備援＋單點勾選 AI 方塊）、`scripts/line_utils.py`（網址／UTM 正規化與 100 字裁切）、`scripts/fetch_images.py`（抓主圖／文內圖與白底圖表偵測）、`scripts/render.py`（鎖定字級渲染、全行寬度遙測、QA 聯絡表）、`scripts/schedule_line_draft.py`（透過 `ego-browser` 批次建圖文訊息＋群發草稿）。
- **安裝方式**：本體住 `~/.claude/agents/line-push-image/`，由 `~/.claude/skills/line-push-image` 建 symlink 指向它（見 `bn-claude-code-init.md` Step 2c）。`~/.claude/agents/` 會被遞迴掃描，Agent 清單也會出現同名項目，一律走 Skill 工具呼叫。
