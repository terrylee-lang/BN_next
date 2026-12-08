# CHANGELOG

《數位時代》Skills 庫的完整版本紀錄。

> **更新流程**：每次更新 Skills 後，在此檔案最上方補上版本號、日期、異動說明，再 commit & push。
> 版本號規則：新增 Skill → 次版號 +1（v3.x.0）；修改既有 Skill 或交接文件 → 修訂號 +1（v3.x.x）。

---

## v3.6.4：2026-12-08

**`line-push-image/` 新增 Notion 雙軌自動切換讀寫（`notion_line_sync.py`：API 優先 → `ego-browser` 網頁兜底）**

源頭：同事多使用個人 Notion 帳號並跨 Workspace 共享「編輯台工單」，導致 `claude.ai` Notion 連接器或個人 `NOTION_TOKEN` 讀不到共享工單（404），或直接打 REST API 時未展開 `table_row` 造成表格空白。本版在保留既有高速 API 路徑的同時，加上零設定成本的 `ego-browser` 自動備援。

### 變更（`line-push-image/`）

- 新增 `scripts/notion_line_sync.py`（支援 `read` 與 `check-ai` 兩個子命令）：
  - **API 優先**：依序讀取 `LINE_NOTION_TOKEN`（編輯部可選配 LINE 專用 token）或 `NOTION_TOKEN`（位於 `~/.claude/settings.local.json`），透過 Notion REST API **自動遞迴展開 `table_row`**，並以單點 `PATCH /v1/blocks/{id}` 勾選 AI 方塊（完全不碰人類確認方塊與資料庫）
  - **`ego-browser` 自動備援**：若無可用 token 或 API 回傳 401／403／404，自動切換成 `ego-browser` 開啟 Notion 頁面、處理虛擬滾動收集各時段表格並勾選網頁 AI 方塊；未登入時自動 `handOff()` 請使用者登入後加 `--space-id` 接續
- 更新 `SKILL.md`：第一節、第四節與第五節整合 `notion_line_sync.py` 雙軌流程說明

### 交接文件同步

- `README.md`：版本紀錄更新至 v3.6.4

---

## v3.6.3：2026-12-08

**`line-push-image/` 預約時間已過仍要發這一檔：自動改走「立即傳送」草稿**

源頭：2026-12-08 的 1200 檔在 12:07 才完成出圖，表單上的 12:00 已過，原腳本只會選「預約傳送」並填過去的時間。編輯決定這種情況一律改成立即傳送，其餘流程不變，最後仍由人類按下傳送。

### 變更（`line-push-image/`）

- `scripts/schedule_line_draft.py`：
  - 執行當下若時段日期是今天、時間已過（台灣時間），該時段自動選「立即傳送」、不填日期時間，並確認選中的確實是立即傳送，否則中止（`SEND_NOW_CHECK_FAILED`）；仍**只按「儲存草稿」**，絕不按傳送
  - 新增 `--send-now`：時間未到也強制改立即傳送
  - `schedule_date` 早於今天一律拒絕（`VALIDATION_ERROR`），防止誤推舊時段
  - 防重複：同時段已有過期的預約草稿 → 就地改成立即傳送（`UPDATED_DRAFT`）；前次已建的立即傳送草稿以 A1 標題比對，3 則一致則 `SKIPPED_DUPLICATE`。只靠標題比對到的草稿不會自動覆寫，要覆寫需加 `--update-existing`
  - Dry-run 與執行摘要逐時段標示 `預約傳送`／`立即傳送`
- `SKILL.md`：Phase 2 新增「預約時間已過」說明；Gate 1 交付時若已過時段直接註明會改立即傳送、不另詢問；Gate 2 提醒立即傳送草稿按「傳送」

### 交接文件同步

- `README.md`：版本紀錄更新至 v3.6.3

---

## v3.6.2：2026-12-07

**`line-push-image/` 支援換稿／重做時「就地更新既有群發草稿」（`UPDATED_DRAFT`）與單篇直達草稿編輯頁**

源頭：實務上同日若臨時換文章或調整圖卡重新出圖，重跑後台排程不應多生重複草稿造成混淆；本版將「就地進入既有草稿抽換新版圖文訊息」補為預設重做路徑。

### 變更（`line-push-image/`）

- `scripts/schedule_line_draft.py`：
  - 新增 `updateBroadcastDraftInPlace()`：當同一排程時間已有群發草稿、且換稿或指定 `--update-existing` 時，自動上傳新版圖文訊息並導向 `/broadcast/edit/<draftId>` 清除舊圖文區塊、抽換新版後按「儲存草稿」（回報 `UPDATED_DRAFT`），不產生重複草稿
  - 單篇執行結束後統一直接導向 `/broadcast/edit/<draftId>`（可直接核對圖卡與時間並按「預約傳送」）再 `handOff()`
  - 保留 `--force-new-draft` 供明確需保留舊草稿時使用
- `SKILL.md`：更新 Phase 2 Step 2 說明就地更新（`UPDATED_DRAFT`）、`--update-existing` 與單篇直達編輯頁行為

### 交接文件同步

- `README.md`：版本紀錄更新至 v3.6.2

---

## v3.6.1：2026-12-07

**`line-push-image/` 升級為「做圖＋LINE 後台草稿排程」二階段雙關卡流程**

源頭：完成 LINE 官方帳號後台實測後，將 `ego-browser` 草稿排程、網址 UTM 正規化、視覺 QA 聯絡表、全行像素寬度遙測與 Notion 雙打勾狀態管理整併進共用 Skill 與腳本。

### ⚠️ 更新後要做的事（已安裝的同事）

- 拉取最新 repo：`git -C ~/.claude/agents pull`
- 若需使用 Phase 2（LINE 後台自動建圖文訊息與群發草稿），請確認本機已安裝 `ego-browser`（Ego Lite）並已在瀏覽器登入公司 LINE 官方帳號後台；只產圖者免裝
- Notion「編輯台工單」與「假日LINE」每個時段支援雙打勾：`- [ ] HHMM` 留給人類按預約傳送後勾選，`- [ ] LINE 後台草稿已備妥（AI）` 由 AI 於草稿建立並驗證後打勾

### 變更（`line-push-image/`）

- 新增 `scripts/line_utils.py`：統一清理 Notion 網址轉義（`\_`）、強制補齊 `bnext.com.tw` LINE UTM 參數、保護 LINE 100 字動作標籤／標題上限、正規化排程日期與時間
- 新增 `scripts/schedule_line_draft.py`：打包成單一 `ego-browser` 腳本，依同一份 `jobs.json` 依序完成登入檢查、防重複掃描、建立圖文訊息（自動套用 `A1｜原標`／`A2｜原標`／`A3｜原標`）、建立群發**草稿**（強制只點「儲存草稿」，程式碼不含最終傳送按鈕）並自動導向草稿頁 `handOff()`
- 更新 `scripts/fetch_images.py`：整合 URL／UTM 正規化，下載圖片時自動偵測低解析度（`< 800px`）與白底／高亮度圖表（`>= 35%` 亮區）並印出裁切提示
- 更新 `scripts/render.py`：HTML 中繼檔預設走系統暫存目錄不再遺留 `_html`、每次渲染印出 6 行實測像素寬度、新增 `--qa-dir` 產出 1 張 QA 聯絡表（3 張未裁切原圖＋1040×1040 成品）
- 更新 `SKILL.md`：補齊單篇／假日批次 2-Phase 2-Gate 標準步驟與 Notion 雙打勾分工規則

### 交接文件同步

- `README.md`：前置需求補 `ego-browser（Ego Lite）` 選配列，更新 `line-push-image/` 說明與版本紀錄至 v3.6.1
- `bn-claude-code-init.md`：Step 0 與 Step 2c 補 `ego-browser` 選配說明
- `CLAUDE-template.md`：更新 `line-push-image` 觸發說明含後台排草稿流程

---

## v3.6.0：2026-12-07

**新增 `line-push-image/`（LINE 推播三格圖）完整 skill 包**

源頭：將日常 LINE 官方帳號三格推播圖製作流程標準化並併入共用 repo，支援平常日「編輯台工單」、假日「假日LINE」批次與手動貼表三種模式，並套用 6px 黑色十字分割線、34px 眉標層級、6 段平滑漸層、鎖定字級不縮字（A1 47px／A2-A3 40px）與斷行去逗號留驚嘆號檢查。

### ⚠️ 更新後要做的事（已安裝的同事）

- 拉取最新 repo 並建 symlink：
  ```bash
  git -C ~/.claude/agents pull
  ln -s ~/.claude/agents/line-push-image ~/.claude/skills/line-push-image
  ```
- 若先前尚未裝過 `tutorial-step-image` 的 Python 依賴，補裝一次：`pip3 install --user pillow playwright && python3 -m playwright install chromium`
- **Notion 權限說明**：走 claude.ai Notion 連接器（OAuth）的同事，只要公司帳號原本看得到「編輯台工單／假日 LINE」即可直接讀取；若改用自建 internal integration token，須將你的 integration 加入「編輯台工單」Connections，或改直接貼上 3 則新聞表格（手動貼表模式免接 Notion）
- `ls ~/.claude/skills/` 應為 7 個（5 個 stub ＋ 2 個整包 symlink）；重開 session 讓 Skill 清單重新載入
- `~/.claude/agents/` 會被遞迴掃描，Agent 清單也會出現 `line-push-image`，這是預期行為；呼叫一律走 Skill 工具

### 新增

- `line-push-image/`：`SKILL.md`、`templates/line_push.html`、`scripts/`（`fetch_images.py`、`render.py`、`fetch_font.sh`）、`assets/.keep`
- 字型 `assets/NotoSansTC-Bold.otf`（5.6MB）不進 repo（`.gitignore`）：沒有快取時由 `fetch_font.sh` 下載並存回 `assets/`

### 規範與交接文件

- `bwt-visual-checklist.md`：補上與 `tutorial-step-image`／`line-push-image` 的分流邊界，明確兩者不適用 iframe／16:9 的無陰影／無漸層禁令
- `README.md`：Skills 一覽與前置需求補 `line-push-image/`；版本紀錄補 v3.6.0
- `bn-claude-code-init.md`：Step 2a 完整 skill 包補 `line-push-image/`；Step 2c 擴充為兩支整包 skill 建 symlink，檢查點數 6 → 7
- `CLAUDE-template.md`：Skill 工具名單與觸發表加 `line-push-image`；`~/.claude/skills/` 目錄數 6 → 7
- `SMOKE-TEST.md`：T2 預期項目數 6 → 7，補 `line-push-image` symlink 檢查

---

## v3.5.0：2026-12-01

**新增 `tutorial-step-image/`（教學步驟圖）完整 skill 包**

源頭：Terry 要把所有 Skill 對齊到這個 repo。這支 2026-10-29 由同事提供完整包安裝在 `~/.claude/skills/`，一直沒進 repo（見 v3.2.13 源頭說明）；本版起改由 repo 維護，本機與 repo 只留一份。

### ⚠️ 更新後要做的事（已安裝的同事）

- `git pull` 後會多一個 `tutorial-step-image/` 資料夾。若你的 `~/.claude/skills/tutorial-step-image/` 是當初 zip 解壓的實體資料夾：先把裡面的 `assets/GenSenRounded2TW-B.otf` 搬到 `~/.claude/agents/tutorial-step-image/assets/`（省一次下載），再移除舊資料夾，改建 symlink（安裝指南 Step 2c 有現成指令）
- 沒裝過的同事照安裝指南 Step 2c 建 symlink、裝 Python 依賴
- `ls ~/.claude/skills/` 應為 6 個（5 個 stub ＋ tutorial-step-image symlink）；重開 session 讓 Skill 清單重新載入
- `~/.claude/agents/` 會被遞迴掃描，Agent 清單也會出現 `tutorial-step-image`，這是預期行為；呼叫一律走 Skill 工具

### 新增

- `tutorial-step-image/`：`SKILL.md`、`templates/`（overview.html、step.html、base.css）、`scripts/`（render.py、prep_shot.py、fetch_font.sh）、`assets/logo.png`
- 字型 `assets/GenSenRounded2TW-B.otf`（源泉圓體 Bold，15.8MB）不進 repo（`.gitignore`）：沒有快取時由 `fetch_font.sh` 從作者 GitHub 下載；`SKILL.md` 第二節新增一行，首次下載後存回 `assets/`

### 交接文件

- `README.md`：Skills 一覽加一列；前置需求加 Python 依賴
- `bn-claude-code-init.md`：新增 Step 2c（建 symlink，不建 stub）；檔案清單補完整 skill 包
- `CLAUDE-template.md`：Skill 工具名單與觸發表加 `tutorial-step-image`；`~/.claude/skills/` 目錄數 5 → 6
- `SMOKE-TEST.md`：T2 預期項目數 5 → 6，補 symlink 檢查

---

## v3.4.0：2026-11-23

**`longform` 轉正，`deep-analysis` 與 `tutorial-article` 移除；規則對齊與譯名升級**

源頭：2026-11-23 系統上下游檢查。原則是讓規範追上實際工作方式，只刪減、不增建。`longform` 的論證型與步驟型兩條路徑都已實跑（步驟型 2026-11-06），過渡期結束。

### ⚠️ 更新後要做的事（已安裝的同事）

- `git pull` 後 `deep-analysis.md`、`tutorial-article.md` 會消失。「幫我寫深度分析」「幫我寫教學文」一律由 `longform` 接手，不再有「用舊的」這條退路
- 刪掉本機的 `~/.claude/skills/deep-analysis/` 與 `~/.claude/skills/tutorial-article/` 兩個 stub 目錄（本體已不存在，留著會指向空檔）。`ls ~/.claude/skills/` 應剩 5 個目錄
- 個人的 `~/.claude/CLAUDE.md` 若照舊範本寫了這兩支，對照新版 `CLAUDE-template.md` 刪掉對應兩列與 Skill 工具名單裡的名字

### 刪除

- `deep-analysis.md`、`tutorial-article.md`：內容已併入 `longform.md`（3a 論證型、3b 步驟型）

### longform.md

- frontmatter 與開頭的過渡期說明刪除
- 「單一觀點來源的收斂紀律」成為唯一權威：對照表從 `deep-analysis.md` 搬入，`draft-polish.md` 的指針改指這裡

### bwt-style-guide.md

- 人名規範新增「譯名分歧以中央社為準」與已定案個案表：古爾曼（Mark Gurman）、克瑞斯（Colette Kress）、Alexandr Wang 保留英文原名（「汪滔」是 DJI 創辦人）
- 署名格式「名稱慣例」：Bloomberg 一律寫《彭博》，正文歸屬、文末資料來源、Pluto `reference` title 皆同，其他英文媒體名不類推（2026-11-17 裁決）；來源歸屬分界的案例同步改寫
- 相對時間「永遠禁用」清單補齊為唯一版本（加入今天、明天、昨天、本周、近日、日前），`article-checker` 規則 F 不再另列清單
- 事實查核鐵律適用名單、AI 味句式總表的 Skill 名單改列 `longform`

### article-checker.md

- Step 0 刪除「『上周四』符合 style guide 口語寫法例外」：style-guide 沒有這條例外，「上周」屬永遠禁用
- 規則 F 的搜尋清單改為指向 style-guide

### notion-orchestrator.md

- 2e 新增「多張表格之間必須夾一段文字」：相鄰的 pipe 表格會被 MCP 併成一張並截掉欄位（實坑 2026-07-31 蘋果財報稿）
- 2b 類型對照刪除「備註明寫用舊的才派舊 Skill」

### lint-vault.md

- 刪除第 6 類「筆記量門檻提醒」（超過 30 篇建議分層），類別由八類改七類
- `valid` 時效標記過期只報最後修改在近 90 天內的筆記
- Draft 清理的 30 天改以「最後修改」計；`done` 檔不再建議搬 `archive/`（archive 已凍結，只檢查 ETF 長青稿維護卡）
- MEMORY.md 容量門檻的單位由「字元」更正為 bytes（`wc -c`）

### visual-asset.md

- iframe 配件與 16:9 主視覺的本機輸出路徑由 `draft/` 改為 `pic/`；檔名類型代碼不再寫死 `news`，沿用所屬稿件

### 指針與交接文件

- `etf-explainer.md`、`headline-generator.md`、`bwt-html-table-component.md`、`bwt-design-standard.md`、`bwt-iframe-visual-component.md`：提到 deep-analysis／tutorial-article 處改為 longform
- `README.md`：Skills 表刪兩列、longform 列拿掉過渡期與「步驟型尚未實測」、補 `bwt-pluto-push-spec.md`
- `SMOKE-TEST.md`、`bn-claude-code-init.md`：`bwt-*` 由 5 份改 6 份（補 `bwt-pluto-push-spec.md`）；有 frontmatter 的檔 15 改 13；Skill 工具 stub 由 7 支改 5 支，Agent-only 名單補 `longform`
- `CLAUDE-template.md`：Skill 工具名單與觸發表刪兩支舊 Skill；retrospective 列刪除「產稿類 feedback 改用丟發布連結比對差異流程」（全系統沒有定義這個流程）
- `ADAPTATION.md`：Q3 的 notion-orchestrator 步驟編號由 2a 更正為 2b／2c

---

## v3.3.2：2026-11-16

**設定檔脫節修正三處（`notion-orchestrator`、`longform`）**

源頭：2026-11-16 prompt-audit 逐檔比對，找到三處規範彼此打架或指向已搬走的內容。

### notion-orchestrator.md

- 2b 類型對照：`深度分析`與`教學文`改派 `longform`（原派 `deep-analysis`／`tutorial-article`），與 `longform` description 及個人 CLAUDE.md 範本「預設走 longform、明說用舊的才走舊 Skill」一致；兩者難判時不再暫停詢問，結構取向由 longform 大綱決定
- 2c 付費牆指針：由「依全域 CLAUDE.md」改為「依 `bwt-style-guide.md`「來源讀取優先序」」（清單早已單點化到該章）

### longform.md

- 「輸出與存檔」：刪除「類型代碼尚無 `longform` 選項、待裁定」，改寫為已定案的對應（論證型 `analysis`、步驟型 `tutorial`）

---

## v3.3.1：2026-11-16

**`notion-orchestrator` 2e 新增「Markdown 寫回的兩個已知變形」**

源頭：〈為什麼「少即是多」才是Claude 5.5的正確打開方式？〉（longform 分析型，Notion 流程）第一次寫回後 2f 回讀抓到兩種變形：`CLAUDE.md` 裸寫被 MCP 自動包成含前後中文的無效連結（`[於是不少人在CLAUDE.md](http://...)`），以及「`。**` 後面緊接中文」的粗體句閉合失敗、以字面 `\*\*` 顯示（5 處）。兩者都是 MCP 的 Markdown 轉換行為，不是稿件錯誤，但會原樣進到可發布頁面。

### notion-orchestrator.md

- 2e「寫入方式」段新增兩條：檔名、指令、設定鍵一律用行內代碼包住，不裸寫；粗體句的句末標點移到 `**` 外或讓粗體結束在段尾。2f 回讀時逐項比對，看到 `\*\*` 或 `http://%E…` 假連結即中招

---

## v3.3.0：2026-11-06

**新增 `explain-menu.md`（讀懂選單）；白話化原則新增第 7 條「八成簡化寫法」；讀感最終確認新增第 6 項「難度訊號」**

源頭：Karpathy HackerTube 教學文（Notion 流程，推內容池 948）讀感確認之後，Terry 問「讀完難度太高嗎」。診斷結果是中段「做了什麼」與第 4 步、限制段寫成工程師密度（術語約十個、配額數字、Workflow 計費），與標題鎖定的「普通人」讀者錯位，起因是兩輪查核補進的精確細節疊加。改寫時套用卡帕西 2026-10-01 X 貼文的四種輸出形式（文字用 ASD-STE100 簡化技術英文、圖表、互動網頁、解說影片；本刊 2026-10-02 已報導）：步驟段八成簡化、術語統一、注意事項前置、中段改兩張圖解，補跑複查 0 錯誤。Terry 要求把這套方法轉成 Skill，供資安等艱澀稿件選用輸出形式。三項裁決（Terry 2026-11-06）：文字層規則寫進 style-guide 共用章節；Skill 放共用 repo；影片層只在要求時處理。另裁定不與讀感分析合併：讀感是發布前最後一站、只修傷痕，結構性改動必須落在還有查核的位置。

### explain-menu.md（新增）

- 四步：診斷卡點（術語密度／流程或因果鏈／數字與規模／操作步驟／抽象機制）→ 給選單（文字／圖解／互動，影片不主動列）→ 使用者勾選後分派 → 護欄（改動段落輕量複查、術語表回查、文末兩行回查）
- 時機：article-checker 第一輪之後、貼 Codex 之前；素材艱澀時也可在 longform 大綱階段先跑
- 主對話 Read 後執行、不派子代理（要等勾選）；刻意不加 frontmatter，避免被註冊成 Agent 類型
- 文字層規則不在本檔複寫，指向 style-guide

### bwt-style-guide.md

- 「技術性稿件白話化原則」新增第 7 條「操作段落用八成簡化寫法」：適用範圍只到步驟、設定、注意事項、檢查清單；五條規則（一句一動作、一詞一義先建術語表、條件與注意事項前置、讀者用不到的精確細節壓成白話、改寫後回查事實）；附 HackerTube 稿前後對照
- 章首「五條具體原則」更正為「七條」（原本已有 6 條，計數早已過時）

### article-checker.md

- 「文體／讀感最終確認」新增第 6 項「難度訊號」：只提示「建議回頭跑 explain-menu」並指出段落，本站不做結構改寫

### 交接文件

- CLAUDE-template：呼叫方式對照新增第三類「主對話 Read 後執行」；工具型 Skills 表新增 explain-menu 觸發語
- README：檔案表新增 explain-menu；版本紀錄更新
- bn-claude-code-init：工具型 Skills 清單加 explain-menu（不需 stub）
- SMOKE-TEST：frontmatter 檔數預期由 14 更正為 15（v3.2.2 新增的 bwt-pluto-push-spec 一直未計入，屬舊誤差），並註明 explain-menu 不計入

### 個人層同步（不在本 repo）

- 全域 `~/.claude/CLAUDE.md`：呼叫方式對照與工具型 Skills 表同步新增

---

## v3.2.15 — 2026-11-06

**article-checker：移除 Step 0b「Jev 影子查核」，試驗未達轉正門檻**

源頭：v3.2.12（2026-09-21）接入的 TypeSafe Jev 兩週影子試驗，原訂 10-05 檢視、延至 11-06 評估。影子紀錄 31 篇、回填 Codex 結果 23 篇，對照預設門檻：召回 10%（Codex 抓到的 50 條「稿件與原文不符」，Jev 事前標出 5 條；門檻 80%）不過；誤報每篇 1.1 條（門檻 2 條以下）過；信心 0.8 以上判「支撐」卻被 Codex 抓錯至少 1 條（門檻 0）不過。主因是 Codex 抓到的錯以語意升級為大宗（傳聞寫成定案、規畫寫成已執行、can 寫成「會」），句子字面事實對得上原文，Jev 判不出來；標題也不在 Jev 輸入範圍。依試驗預設規則「任一不過 → article-checker 移除 Step 0b，腳本留作手動工具」處理，Terry 2026-11-06 確認。

### article-checker.md

- 刪除前置作業 Step 0b 整節（job JSON、執行、標記處理、報告一節、`jev-check note` 回填、排除與降級）
- 輸出格式刪第 8 項「Jev 影子查核」，回到 7 項
- Codex 協作協議「執行紀律」刪「Jev 回填」一條

### 交接文件

- README：不隨附檔案表刪 `jev-check` 一列；版本紀錄更新
- bn-claude-code-init：「需要找 Terry 的事」刪 `jev-check` 一項

### 個人層同步（不在本 repo）

- `~/.local/bin/jev-check` 與 `~/.claude/ops/tools/jev/` 保留，作為點名才跑的手動工具（長逐字稿、數百頁文件逐句比對）
- 評估全文與數據在 `~/Claude Project/projects/typesafe-claimcheck/Jev影子查核試驗.md`

---

## v3.2.14 — 2026-10-29

**主編 10.29 版用字表同步：新增比率、橋梁、委曲求全三條，其餘與 0907 版相同**

源頭：Terry 提供編輯部用字表 2026-10-29 版（檔名「統一用字表（2026.10.29）」）。逐條對照現行 style-guide（已同步 0907 版）：大通則五條、注音表、「其他」表、翻譯通則全部一致，只多出三條用字。上游兩處已知問題未改（第 27 列渠道／通路欄位仍顛倒、第 12 列仍寫密碼貨幣），本檔維持 v3.2.8／v3.2.9 裁決（通路為正、加密貨幣）。

### bwt-style-guide.md

- 第 1 節新增：梁／樑（橋梁）、曲／屈（委曲求全；「委屈」單用在情感表現時仍用「屈」）
- 第 2 節語意辨析組新增：比率／比例（表達百分比用「比率」，「比例」只用在相對關係）
- 節首 upstream 註解補 10.29 版同步日期；大通則標註 10.29 版未變

### 個人層同步（不在本 repo）

- `bwt-lint.sh`：字形從簡補「橋樑」「委屈求全」；語境判斷補「比例」為候選
- 上游原檔快照存 `~/Claude Project/.claude-refs/upstream/統一用字表-20261029.md`，下次上游改版直接 diff（0907 版與 2022 版未留本機副本，只能靠本 CHANGELOG 回推）

---

## v3.2.13 — 2026-10-29

**用字表補「產品改名用新名」通則；Pluto 圖片上傳 site 值結案**

源頭：安裝同事提供的本機 Skill `tutorial-step-image`（教學步驟圖，住 `~/.claude/skills/`、不進本 repo）時做上下游體檢，發現兩處共用規範落後於現實。

### bwt-style-guide.md

- 「譯名對照與量詞」新增「產品改名後一律用現行正式名稱」通則，首例 Gemini Notebook（原 NotebookLM，Google 2026-07-16 改名）；素材來源寫舊名時照改
- 「文章元件語意標記」的圖片註記同步：site 值已有，仍人工處理的原因改為「圖片與圖說嵌進內容的對應尚未實作」

### README.md

- 版本紀錄補 v3.2.12（先前漏記）與 v3.2.13

### bwt-pluto-push-spec.md

- 「待補」第 1 條結案：`request_photo_upload` 的 site enum 已含 `bn` 與 `sd`（實測 schema），《數位時代》圖片上傳填 `bn`

---

## v3.2.12 — 2026-09-21

**article-checker：新增 Step 0b「Jev 影子查核」（TypeSafe Jev 掛鉤，環境有才跑，兩週試驗）**

源頭：Terry 2026-09-21 決定試接 TypeSafe 的 System One 模型 Jev（只回傳型別化判斷與機率、不生成文字）當查核流程的第二個獨立模型。當日 19 題繁中斷言對英文／中文原文回歸測試 19/19，一篇真實分析稿端到端試跑並調參後接入。個人層腳本 `~/.local/bin/jev-check`（本體 `~/.claude/ops/tools/jev/jev_check.py`）不隨 repo 交接；沒有腳本或金鑰時 Step 0b 自動略過，同事的查核流程不變。影子模式：Jev 標記只是候選，不得單憑它修稿；Codex 輪後回填命中數，2026-10-05 依「召回 80% 以上、誤報每篇 2 條以下、自動放行零漏抓」三門檻決定轉正或拔除。

### article-checker.md

- 前置作業新增 Step 0b：job JSON 合約、執行方式、標記處理（矛盾／未支撐／疑似升級逐條核對；找不到對應段落對照鐵律 2）、報告新增一節、Codex 輪後 `jev-check note` 回填；排除專刊與 embargo 稿件；三種降級情境；明寫 Jev 不取代 Step 2 web_search
- 輸出格式加第 8 項「Jev 影子查核」（沒跑則省略）
- Codex 協作協議「執行紀律」加「Jev 回填」一條

### README.md／bn-claude-code-init.md

- 不隨附的個人層檔案表與選配腳本清單各加 `jev-check` 一列，說明缺了會自動略過

---

## v3.2.11 — 2026-09-14

**成品內文不再放頂部「三大重點＋摘要」區塊，摘要只進屬性欄，重點一二三停產**

源頭：Terry 2026-09-14 裁決「不再喜歡在文章前面放三大重點和摘要，只需要其他內文」，並拍板重點一二三屬性欄停填。這是把 etf-explainer 2026-07-07 的做法升級為全稿種通則。規則本體單點化在 `bwt-style-guide.md`「成品內文格式」，各 Skill 只留指針。Notion 資料庫的重點欄位保留不刪（同事共用），留空即可；已推 Pluto 的舊稿不回頭改。

### bwt-style-guide.md

- 「Notion 寫回內文格式」改為「成品內文格式（全稿種共用）」：內文從正文第一段開始，結構圖只剩正文、編輯附註、文末兩行；明寫摘要只填屬性欄（SEO meta 與 Pluto `summary`）、重點停產、內文不重複放 `## 標題`、draft/ 工作副本頂部可留一行摘要
- 「正文首段獨立閱讀原則」開頭改寫：成品沒有頂部區塊替首段鋪背景
- 「文章元件語意標記」的形狀比喻從「同『摘要：』形狀」改為「例如『抽言：』」

### notion-orchestrator.md

- 欄位說明表：摘要欄補用途，重點一／二／三合併為一列標「停填」；字數唯一定義刪「含頂部三大重點與摘要區塊」
- 2e 步驟一內文結構與 Block 規格重寫，刪除舊 tutorial-article 例外（新規則下無差異），etf-explainer 例外改為只述 intro 結構
- 2e 步驟二屬性表重點三列改「不填」；2f 驗證、2f-bis「完成」定義、2f-ter 回填程序第 2、3 步同步只看摘要

### news-daily.md／longform.md／deep-analysis.md／draft-polish.md

- 輸出結構刪「三大重點」節，「摘要」節改為「摘要（屬性欄用，不進內文）」並重新編號；news-daily 導言要求「涵蓋三大重點」改「涵蓋最具新聞價值的三件事」，自查清單同步；longform 3b 末段、draft-polish 後台潤稿五模式第 5 項改寫為新規則

### etf-explainer.md／bwt-pluto-push-spec.md／article-checker.md

- etf callout 不再自稱唯一載體，改指向 style-guide 通則；Pluto `content` 參數說明改「從正文第一段起，摘要走 `summary`」；article-checker「屬性欄同步」只剩摘要

## v3.2.10 — 2026-09-08

**採用主編大通則第 5 條「英、數前後勿加半形空格」，輸出格式範例全面同步**

源頭：編輯部 0907 版用字表大通則第 5 條。盤點 vault 270 份 Claude 產出稿件，中英數相鄰處 33,235 處有空格、2,031 處無空格；官網 9 月 4 日三篇外電標題全部不加空格，摘要兩種並存。Terry 2026-09-08 裁決採用，收斂到編輯部寫法。

### bwt-style-guide.md

- 大通則新增第 5 條：中文與英文、數字直接相連（4月27日、新台幣30億元、1TW、Claude Code上線）；英文詞組內部空格照原文（Claude Code、GPT-6 Astra）。明寫「本規範檔的說明文字不受此限，只有引號內與表格內的範例代表輸出格式」，因為規範檔散文有百餘處空格，屬內部用語不改
- 輸出格式範例同步去空格：大通則 4 幣值單位、SI 單位「1TW（太瓦）」、第 4 節新台幣XXXX元／美國FDA／歐盟CE認證、第 5 節 100間藥局、「日期格式」節全部範例（4月27日、2026年、2026年4月27日、6月1至5日、5月30日至6月2日、截至X月X日）

### article-checker.md

- Step 3 錯字偵測補「中文與英數相連處不得有半形空格」，指向 lint「中英數夾空格」（報總數與前 5 處，期望值 0）
- Step 5 貨幣格式改「新台幣XX億元」，範例句「該公司完成5億美元（約新台幣159億元）的C輪融資」；規則 F 錨點範例「7月8日」「截至7月7日」；規則 E 軟化語氣範例、ARR 里程碑範例同步去空格

### 其他 Skill 輸出範例同步

- news-daily.md 匯率格式 `原始金額（約合新台幣XX億元，匯率參考：XX來源）`
- bwt-html-table-component.md、bwt-iframe-visual-component.md 日期格式「2026年5月12日」
- etf-explainer.md 資料日期範例「2026年5月11日」
- CLAUDE-template.md 注意事項「截至X月X日」

### 個人層同步（不在本 repo）

- `bwt-lint.sh`：新增「中英數夾空格」檢查，只報總數與前 5 處（Claude 舊稿每篇 100 至 250 處，逐行列會淹沒其他項目）；「新台幣寫法」註解同步
- `~/.claude/CLAUDE.md` 注意事項「截至X月X日」

---

## v3.2.9 — 2026-09-08

**主編 0907 版用字表同步：大通則、姓氏譯名、企業後續稱呼、簡語格式，並修正 v3.2.8 一處誤判**

源頭：雜誌主編 2026-09-07 更新編輯部用字表（檔名「統一用字表（0907）」）。注音表與「其他」表主體與 2022 版相同，新增前置「大通則」與「看稿時常改的校對用字」兩段；刪除 PCR、TFDA、IPO、IDM 與 33 家企業清單（改為通則）。

### bwt-style-guide.md

- 節首新增大通則四條：字形從簡（台灣不做臺灣）、教育部字典為準、技術新詞依台灣財經媒體慣用且通篇一致、幣值單位勿漏（新台幣在前、其他貨幣置數字後）。上游第 5 條「英數前後勿加半形空格」與本檔既有寫法相反，待 Terry 裁決，本版未納入
- 第 1 節新增：台／臺、即使／即便、熱中／熱衷、思惟／思維、暴紅／爆紅；「表」列補「手表」（v3.2.8 誤寫「手錶仍用錶」，依上游更正）
- 第 3 節：互聯網對應改「網路」
- 第 4 節新增簡語譯名格式（英文在前中文在後、中文只附第一次、英文全稱可放可不放、大小寫比照官網或維基 logo）；EPS 改「每股盈餘」、COVID 改「新冠肺炎（COVID-19）」、CAGR 改「年均複合成長率」、CDMO 去英文全稱；刪 PCR、TFDA、IPO、IDM 四列
- 第 5 節改寫為企業譯名通則（第一次中（英）全稱、後續只取廣為人知稱呼）＋外國人名只翻姓氏（基辛格、馬斯克；冠夫姓難辨者如希拉蕊例外）；譯名表帕特·基辛格改基辛格、新增臉書；量詞補「一輛車不做一台」
- 「人名與公司名規範」同步：人名範例「伊隆·馬斯克」改「馬斯克 (Elon Musk)」並明寫只翻姓氏；公司名補後續稱呼與大小寫規則
- 加密貨幣：上游 0907 版仍寫「密碼貨幣」，Terry 2026-09-08 再次裁決維持「加密貨幣」（密碼貨幣為舊用法）；渠道／通路欄位上游仍顛倒，本檔維持通路為正

### 個人層同步（不在本 repo）

- `bwt-lint.sh`：字形從簡補即便、熱衷、思維、爆紅、臺灣、錶（全量）、一台＋車；新增「外國人名全名」候選規則（中點連接的中文全名）
- memory「Mark Gurman 中文譯名」改為只寫「古爾曼（Mark Gurman）」

---

## v3.2.8 — 2026-09-07

**編輯部《用字規範／常見錯字一覽表》20220315 版併入 style-guide，lint 腳本同步**

源頭：Terry 指定以編輯部 Google Doc「數位時代用字規範／常見錯字一覽表 20220315 版」為統一用字依據。盤點 vault 270 份 Claude 產出稿件，違反最多的是「週」179 處、「規劃」83 處、「佔」70 處、「一位」14 處，證實規則只寫進 style-guide 不夠，須同步進確定性掃描。

### bwt-style-guide.md：「兩岸用語轉換」節擴為「統一用字與常見錯字（必須執行）」

- 五個小節：① 字形從簡錯字表 34 條（正字 → 錯字單表；上游按注音排序、20 個注音區塊為空，對模型查找無意義，故重排）② 語意辨析組 11 組（紀錄／記錄、雇／僱、必須／必需等，lint 掃不出、須逐處判讀）③ 兩岸用語（原 10 條＋新增 11 條：智能、移動、互聯網、軟件、硬件、計算機、攝像頭、激光、初創、渠道、納斯達克；SI 前綴譯法原地保留）④ 專名、縮寫與貨幣寫法（App、Wi-Fi、Fintech、Ptt、MP3、美元、加密貨幣、FDA／TFDA／CDMO／EPS／GMP 全名寫法、財星、富比士）⑤ 譯名對照 22 組、直接用英文清單、量詞
- 節首以 HTML 註解標上游文件網址、版本與同步日期；上游改版時整節重比對，不逐條補丁
- Terry 裁決（2026-09-07）：「週」全量改「周」（含每周、本周等時間週期義）；「規劃」全量改「規畫」；「一位」改「一名」；「加密貨幣」為統一寫法（上游原訂「密碼貨幣」）；CAGR 譯「年複合成長率」（上游「複合年均增長率」偏大陸用語）
- 修正上游原檔錯誤：「渠道／通路」欄位左右顛倒（通路為正）、NIVIDIA 拼寫、汰除 2022 年「新冠狀病毒（俗稱武漢肺炎）」寫法；公司名順序統一依「人名與公司名規範」中文為主（上游混用兩種順序）
- 本檔自身用字同步：「上週」→「上周」、「公告後一週內」→「一周內」、「大綱規劃階段」→「規畫階段」

### article-checker.md：Step 3 錯字偵測指向新表

- 前置讀取與 lint 說明補「統一用字（含兩岸用語）」「常見錯字／專名格式」；Step 3 明寫第 1、4 節由 lint 掃候選後逐項確認、第 2 節語意辨析組須逐處判讀
- 規則 F 相對時間詞搜尋清單改「本周」「上周」，舊寫法同查
- 本檔自身用字同步：週活→周活、上週四→上周四、產品規劃→產品規畫、一位分析師→一名分析師

### 個人層同步（不在本 repo，交接者自行對應）

- `~/.local/bin/bwt-lint.sh`：新增「常見錯字（字形從簡）」「常見錯字（語境判斷）」「專名與縮寫格式」三條規則；兩岸用語正規表達式補 11 詞；相對時間詞補「本周／上周」
- `~/.claude/CLAUDE.md` 產稿 Skill 必讀行同步為「統一用字與常見錯字表（含兩岸用語）」

### 交接文件

- README.md 檔案表、CLAUDE-template.md、bn-claude-code-init.md、longform.md 規範對照表：style-guide 描述補「統一用字與常見錯字」；bwt-html-table-component.md、bwt-iframe-visual-component.md、bwt-visual-checklist.md、bwt-design-standard.md、etf-explainer.md 的 style-guide 對照清單同步加列

---

## v3.2.7 — 2026-09-04

**體檢糾正判讀長出的三條規則：口徑修正不加免責句、屬性欄同步、冗長列為 AI 味**

源頭：系統體檢（個人層 `ops/diagnosis-2026-09.md`）判讀 2026-08-05～09-04 的 50 筆糾正命中，34 筆為真。兩個發現要進規範：(1) 7 月第一名模式「寫太滿」仍在，攔截點從編輯移到 Codex；而 Codex 精度輪之後 Claude 反向補償、全文加滿限定語，Terry 明說「不喜歡口徑澄清，查證過確認沒錯就好」。(2)「冗長／廢話」12 筆成為第二大類（7 月無此類），集中在教學文（OpenClaw 教學文被批「整篇都在廢話，重寫算了」）與會員專刊（實作過程過細、全刊精簡 15%）；AI 味總表原本只管句式，管不到重複觀點與過度細節。另一筆流程漏洞：修內文後 Notion 摘要／重點屬性欄未同步，編輯多補一輪才一致。

### article-checker.md：「Codex 協作協議」執行紀律補兩條

- **口徑修正不等於加免責句**：只改被指出那一處的證據級別用語（依規則 E 五級表），不在全文他處補「可能／據稱／尚待確認」；修正後全文限定語數量不得高於修正前
- **屬性欄同步**：修訂動到摘要／重點所依據的事實或數字時，同一輪把 Notion 屬性欄改到與內文一致，不留舊版

### bwt-style-guide.md：AI 味句式總表新增「重複觀點與過度細節」列

- 上限：同一觀點全文只出現一次；實作過程只寫到讀者能重現（保留使用者下的 prompt 與調整原因，刪工具中間交付）；功能列舉每項一句、不超過三項
- 「替代寫法」表對應加一列：實作段改成「做了什麼→看到什麼→調整了什麼」三句一組
- 落點選總表而非只改 longform：article-checker 依總表掃全稿種，冗長不是步驟型獨有（專刊 5 筆是論證與實測的混合體）

### longform.md：步驟型補「實作精簡」

- 品質 rubric 新增「實作精簡（步驟型）」列；出稿前 checklist 第 11 項補「實作段是否只寫到能重現、有無工具中間交付與除錯往返寫進正文、同一觀點是否只出現一次」。規則本體指向 style-guide 新列，本檔只補步驟型的操作口徑

### 未改動（刻意）

- `deep-analysis.md`、`tutorial-article.md`：過渡期退路、預計廢除，靠 style-guide 總表覆蓋
- 會員專刊本身的動線（PDF 給路徑不給附檔、每工作天新 session、status 區塊格式、文末採條列）屬 Terry 個人流程，寫在 vault `.claude-refs/member-magazine-sop.md`，不進本 repo

---

## v3.2.6 — 2026-09-04

**首次實推 Pluto 內容池後補齊三個缺口：draft/ 回填程序、推送參數規則、讀感確認定義**

源頭：同日兩篇 Notion 流程稿（Xbox 雲端遊戲時數限制、Oura IPO）走完「Notion 斷線暫存 draft/ → 回填 Notion → Codex 修訂 → 讀感確認 → `content-pool-add` 推送（id 349／350）」全程，三處規範沒寫、只能現場重建：暫存到 draft/ 之後怎麼寫回；`content-pool-add` 的 `writer`／`permlink`／`page_title` 該填什麼；CLAUDE.md 品管流程最後一步「文體／讀感最終確認」查什麼。另發現「字數」欄在三處各有一種算法。

### notion-orchestrator.md

- 新增 **2f-ter 復原程序**：連接器恢復後從 draft/ 副本回填 Notion 的五步（定位頁面、內文回填、屬性回填、驗證、清理）；明訂驗證未過不得清理、draft 頂部工作標題不帶進內文、找不到頁面就停下問而非另建
- 欄位表：`permlink` 原寫「留空則推送時自動生成」為誤——`content-pool-add` 該參數必填、後台不生成，改為由推送者依規則產 slug；`SEO 標題` 補回退鏈（建議標題 → 標題）；`字數` 給出唯一定義（去 Markdown 後非空白字元數、不含文末兩行）
- 「對照 Pluto 參數」段補 `title` 回退、`content` 一比一，並指向 `bwt-pluto-push-spec.md` 的參數映射

### bwt-pluto-push-spec.md：新增「推送參數映射」

- `writer` 填 `authorinfo` 回傳的註冊名（如 Terry Lee），非署名行中文名（首推回傳 `creator` 由 API 帳號自動帶中文名，兩者用途不同）；`permlink` 產生規則與範例；`page_title` 回退鏈；`content` 一比一含文末兩行、`reference` 另傳
- 待 Terry 確認：資料來源同時在 `content` 文末與 `reference` 參數，後台是否重複顯示（看 id 349／350）；未確認前維持一比一映射

### article-checker.md：新增「文體／讀感最終確認」

- 把 CLAUDE.md 流程圖裡存在但未定義的最後一站寫成五項檢查：補丁句、數字堆疊、語氣被削平、限定語過載、文末兩行與元件標記回查。不查事實不改口徑，改動先展示對照
- 五項全部來自同日兩篇的實際命中（Xbox 第 1、3 項，Oura 第 2 項）

### etf-explainer.md

- 字數欄「實際中文字＋英數字折算」改為沿用 orchestrator 唯一定義，消掉第三種算法

---

## v3.2.5 — 2026-09-04

**素材只給題目、沒給路徑時，會漏看 inbox 直接 web_search：新增「先掃 inbox 再對外找」前置步驟**

源頭：Terry 指出，請 longform 先出大綱時，Claude 常常自己跑去 web_search 找資料，浪費時間不說，等讀到 inbox 裡早就備好的指定素材後，大綱還要重工一次。

根因：`bwt-style-guide.md`「來源讀取優先序」與 `longform.md` Step 1a 的 inbox 檢查，原本只在使用者已經給出具體路徑／URL／Notion 來源欄位時，才會去比對 inbox frontmatter 的 `source`。但 Terry 的日常習慣是素材先丟進 `inbox/`、再口頭下產稿指令，訊息裡不會每次重複點名「inbox 那篇」。使用者只給題目、沒有具體路徑或連結的情境下，舊規則完全沒有觸發「先掃 inbox」的動作，導致直接跳去對外找資料，用到立場或細節不同的替代素材。

### bwt-style-guide.md：「來源讀取優先序」章開頭新增前置段落

- 進入既有的讀取流程前，先確認「有沒有素材需要主動找」：沒有具體路徑／連結時，先用題目關鍵字掃一輪 `inbox/`（`ls`／`grep`，不只是比對 frontmatter），命中就當作指定素材優先讀取；掃過確認沒有才進入 web_fetch／web_search
- 落點選共用章而非只修 longform，理由是這個「先查本地、再對外找」的邏輯不限長文，news-daily、deep-analysis 等其他 Skill 都經由指標引用同一節，一次修好全部受惠

### longform.md：Step 1a「指定素材的來源」清單補第 4 項

- 加入「`inbox/` 掃描命中的檔案」為指定素材來源之一，並註明不准跳過這一步直接對外找資料，與共用章節新前置段落對齊

### CLAUDE-template.md：交接摘要同步

- 「重點只記三件事」擴充為四件事，新增「先掃 inbox 再 web_search」的觸發情境，避免同步中新同事只看到舊摘要而漏掉這條

---

## v3.2.4 — 2026-08-04

**媒體是查核依據，不是正文出處：新增「正文的來源歸屬分界」**

源頭：亞馬遜 3 兆美元市值稿（news-daily）正文寫「據《Bloomberg》報導，當天盤中一度大漲 5.3%，《CNBC》報導終場收漲 4%」，Terry 指出股價是任何人查得到的客觀數據，「媒體報導可以當作查核時候的依據，但實際在寫新聞稿的時候，為什麼需要在股價上引用其他媒體？這根本毫無邏輯」。同稿另有兩處同型錯誤：亞馬遜自家財報公告的營收與 EPS 掛《CNBC》、微軟與 Alphabet 自家財報公布的雲端成長率也掛《CNBC》。

根因是把媒體報導的兩個身分混用：**查核階段的交叉驗證依據**被寫成**正文裡的出處歸屬**。副作用不只囉唆，掛名會暗示這個數字是「某家媒體的說法」，讀者誤以為它要靠該媒體的信用才成立；反向失準同樣存在（媒體專有彙整被寫成無出處的直述事實）。

### bwt-style-guide.md：新增「正文的來源歸屬分界（跨 Skill 共用）」章

- 兩張清單分界：**直接敘述**（股價與市值、公司自己公告的財報數字、政府與交易所數據、法院文書與 SEC filing 明載事實）vs **必須掛出處**（媒體的詮釋歸因、專有彙整與自訂指標、分析師預估值、獨家未確認消息、引言）
- 判準一句話：這項資訊被質疑時，靠得住的是原始事實本身，還是那家媒體的信用？
- 落點選跨 Skill 共用章而非塞進 news-daily 引述規範，理由是編譯外電的 Skill 不只一支（longform、draft-polish 同樣適用），規則住共用章才不會只修一支

### news-daily.md：三處對齊

- **導言規則改寫**：原本無條件要求「帶出原始來源媒體名稱」，正是這次失誤的直接誘因。改為導言含詮釋、專有彙整或引言時才順勢帶出；只有客觀數據時不掛媒體，名稱後移到正文首次出現詮釋處
- 引述規範補「引言以外的歸屬分界」指標，指向 style guide 新章、不複製規則內容
- 出稿前自查清單第 4 項補「股價、財報數字等客觀數據是否誤掛媒體出處」

### article-checker.md：Step 4「斷言過度／來源歸屬不當」改為雙向檢查

- 既有落點加掛，不新增查核維度：客觀數據被掛媒體出處、媒體專有彙整被寫成直述事實，兩個方向都要抓

### 未改動（刻意）

- **deep-analysis.md:117**（前兩段帶出原始來源名稱）：該條要求交代的是素材本身（Podcast、報告、專訪）與受訪者 credibility，不是客觀數據的歸屬，與新章不衝突
- **亞馬遜 3 兆美元那篇稿件**：Terry 裁定「只立規範，這篇不動」，已推送的內容池 id 198 保持原樣

---

## v3.2.3 — 2026-08-03

**素材優先於結構：規範裡的「必答」槽位不再被讀成生產指令**

源頭：Whatnot 產品長 PM 稿（longform，分析型）為了滿足品質 rubric 的「台灣關聯」必答項，生出「台灣科技業職級與薪酬區間普遍壓縮、資深產品人才供給更薄」這種零查證支撐的句子，Terry 要求整節刪除。他指出的根因不是「台灣關聯這一節不好」，而是**規範裡任何「必須有 X 段」的槽位，都會逼模型生產素材裡沒有的內容**，代價有二：查核時找不到出處只能標「無法核實」，讀感也因為岔開主軸而散掉。原則是「所有 Skill 都應以素材本身出發，不先射箭再畫靶」。

修法採全域規則加單點改寫，不逐條補 rubric（逐條補會變打地鼠：本次僅用五個關鍵字掃描就找到三個同型槽位，且 Skill 會持續新增）。

### bwt-style-guide.md：鐵律 2「無幽靈段落」增列子條

- 明訂各 Skill 的「必答」「必須有這一節」「全文至少一個 X」與**稿單備註列的項目**，一律是檢查提示不是生產指令；素材撐不住時的正解是在編輯附註寫明「素材無此面向，略過」，略過不算缺陷
- 落點選在鐵律區而非新增獨立章節，理由有二：鐵律明訂「所有產稿 Skill 在產稿階段就要遵守、article-checker 查核時逐項對照」，規則住這裡會被查核掃到而閉環；掛在既有鐵律 2 底下不動編號，不打斷下游對「鐵律 4」「鐵律 13」「鐵律四」的引用（依 maintenance-protocol「預設修剪、不增建」）

### longform.md：品質 rubric「擴散與台灣關聯」該列倒轉預設值

- 逃生口從句末提到句首，語氣對調：先判素材撐不撐得住，撐不住直接略過；刪去「台灣關聯是本刊讀者買單的理由，不是加分項」這組會蓋過全域規則的措辭
- 新增反例「憑印象斷言『台灣普遍是 X』是製造查核破口」，並指定要跟讀者對話時改用條件句、不下事實斷言

### 未改動（刻意）

- **rubric「洞察深度」「產業戰役定位」**：同屬會誘發生產的槽位，但既有逃生口寫得夠清楚（「找不到時明說…不硬掰」），由新增的全域鐵律覆蓋即可
- **反共識自檢、誠實揭露限制**（`longform.md`、`deep-analysis.md`、`tutorial-article.md`）：這類「必須有」是要求你去看反方、去揭露侷限，不會產生假事實，砍掉反而弱化品質
- **deep-analysis.md、tutorial-article.md**：過渡期退路、預計廢除，靠全域鐵律覆蓋

---

## v3.2.2 — 2026-08-03

**對齊 Pluto 後台推送規格：資料來源改為結構化資料，新增文章元件語意標記**

源頭：IT 工程同事提供 `pluto-markdown-plugin-format` 規格書，定義 Pluto CMS 的文章格式（正文 Markdown ＋ 富媒體包成 JSON 塞進 `<data type="application/json">`，共 9 個 plugin）。比對 `content-pool-add` 的 MCP schema 後確認兩件事：

1. **文末資料來源那一行早已是結構化資料**。`reference` 參數要的是 `[{"title":"","url":""}]`，而既有格式「`資料來源：[《TechCrunch》](URL)、[Anthropic 官方公告](URL)`」正好是 title + url 成對，不需改寫作方式，只需在規範裡確立它的身分。這讓 2026-07-01 先泰三篇的漂移問題（資料來源被改成條列、署名整行遺失）從審美要求升級為功能要求：格式跑掉不是不好看，是解析失敗。
2. **稿件層不能寫 plugin JSON**。三個理由：品管流程要貼 Codex 審稿，JSON 區塊無法審；`article-checker` 的文字掃描會失準；修訂輪要求 `old_string` 從 Read 原樣複製，在單行轉義 JSON 裡改中文是該紀律最容易崩的地方（中文稿常有引號，一個引號跑掉整塊失效）。因此採「語意標記在上游、JSON 在最後一哩」三層架構，本次只做前兩層。

### bwt-style-guide.md：「署名格式」章補結構化聲明

- 明寫解析規則（取 `資料來源：` 後整行、以「、」切開、`[名稱](URL)` → `title`／`url`），以及違反後果
- 明寫 `reference` **只取文末那一行、不取 Notion「來源 1／2／3」**：那三欄是 AI 讀的素材入口，文末是給讀者的引用清單，兩者不等價（`web_search` 補的來源在文末不在素材欄，讀了沒引用的則相反）。此區別經 Terry 確認

### bwt-style-guide.md：新增「文章元件語意標記（推送 Pluto 用）」章

- 定義四個元件標記：抽言（essence）、延伸閱讀（inlinelinks）、重點框（textblock）、影音（video）
- 沿用「行首粗體 ＋ 全形冒號」形狀而非自創語法，因既有的「**摘要**：」「**重點一**：」已實證能通過 Notion MCP 寫回不變形（對照 `notion-orchestrator.md` 手動建 block JSON 的踩坑紀錄）
- **只定格式、不要求 AI 主動產出**（Terry 決定）：抽言該挑哪一句是編輯判斷，不由 AI 決定。元件皆為選用，但一旦要寫就必須照表，推送層不做猜測
- 圖片與圖說刻意未納入：`picture` plugin 需 xs／s／m／l／o 五種尺寸網址，取得機制未向後台確認。現在定形狀，答覆回來很可能要重定，反而製造遷移成本

### notion-orchestrator.md：欄位表新增三個選填欄位

- SEO 標題（`page_title`）、permlink、標籤（`tag`），全部選填，未建立不影響既有產稿流程（同事各自持有自己的產稿資料庫）
- 新增「對照 Pluto `content-pool-add` 參數」小節，並明寫本流程**不自動填寫這三欄、不自動推送**，維持既有紀律（內容池寫的是正式後台，Notion 為 single source of truth、內容池是單向下游）

### article-checker.md：格式守護擴及元件標記（grep 下游同步）

改完 grep 掃描下游，發現 `article-checker` 是唯一真正的漂移風險點：元件標記由 Terry 手動加入，加入後稿件會進 Codex 多輪修改，而 checker 每輪都會「輸出修訂後全文」。若它不認識 `**抽言**：` 是必須原樣保留的標記，就會像過去打散文末兩行一樣把它改成 blockquote。

- Step 3 機械格式必查新增一條：元件標記原樣保留，不得改成 blockquote／條列／一般段落
- 既有的文末格式那條補一句說明「這一行推送時會解析成 `reference`，格式跑掉等於解析失敗」，把審美理由換成功能理由
- 「格式守護是每輪固定動作」與「第二輪查核範圍」兩處一併納入元件標記

其餘下游確認**不需改動**：`draft-polish`、`news-daily`、`longform`、`tutorial-article`、`deep-analysis`、`notion-orchestrator`、`SMOKE-TEST` 對「署名格式」皆為指路型引用、不複寫規則內容，新增段落自動繼承；`bn-claude-code-init.md` 建庫清單只列「最少要有」的必填欄位，新增三欄為選填故不動。全庫僅 `bwt-style-guide.md` 一份持有資料來源格式規則，無平行副本（符合 maintenance-protocol「預設修剪、不增建」）。

### 規範對齊實際資料庫（同批發現的既有漂移）

建三個新欄位時抓 Notion schema 對照欄位表，發現規範與實際資料庫早已不一致，且會造成靜默失敗：

- **負責人**：規範列 8 人（先泰、柔瑋、美欣、若彤、建鈞、祈安、宗穎、莞淇），資料庫實際 6 人（先泰、美欣、若彤、建鈞、祈安、**育萱**）。規範有而資料庫沒有的三人已離職或不再使用表單（Terry 確認），育萱則從未寫進規範。後果具體：說「跑柔瑋的稿件」時 API filter 送出不存在的 select 值，**靜默回傳 0 筆而非報錯**，看起來像「今天沒稿子」
- **稿件類型**：規範列 6 種，資料庫只有 3 種（即時新聞／深度分析／教學文）。缺的潤稿、社群貼文、文章查核經 Terry 確認**不走 Notion 流程**，一律在對話中直接處理
- 處置（Terry 裁決）：資料庫負責人選項保留 6 人不動（多留選項無害，日後有人加入不必重建），規範改為與資料庫逐字一致；稿件類型規範砍成 3 種

改動位置：`notion-orchestrator.md` 欄位表（稿件類型、負責人兩列）、Step 1 篩選模式範例（「跑柔瑋的待辦」→「跑育萱的待辦」）、負責人選項清單、類型→子代理對照（移除 draft-polish／social-post／article-checker 三個映射）；`~/.claude/CLAUDE.md` 的 Skill 觸發語表。欄位表新增一句「本表須與資料庫 select 選項逐字一致」並說明靜默失敗的機制，避免同一漂移再發生。

### ETF懶人包納入 Notion 流程；「社群貼文」欄位停用

grep 掃描時發現 `etf-explainer.md` 的 Notion 寫回段要求填「社群貼文」欄位，與「社群貼文不走 Notion」的裁決衝突。追下去發現更根本的問題：**ETF懶人包從來不在稿件類型選項裡**，所以那整段寫回路徑是斷的。Terry 裁決：ETF 補進類型選項、社群貼文欄位停用（實務上貼文內容不在此工作流處理）。

- Notion 資料庫：`稿件類型` 新增 `ETF懶人包`（green），既有三個選項與現有資料完整保留
- `notion-orchestrator.md`：欄位表與類型→子代理對照新增 `ETF懶人包`→`etf-explainer`；「社群貼文」欄位標為**目前未使用**、欄位保留但不填；原「例外（社群貼文 social-post）」段改為「例外（ETF懶人包）」，說明 ETF 內文結構不套三大重點格式
- `etf-explainer.md`：Notion 寫回段的「社群貼文欄位填寫步驟型重點貼文」改為**明確禁止填寫**，需要貼文改走 `social-post`
- 署名全名對應表補「育萱 → 林育萱」，並加一句：其餘負責人的署名全名未登記，遇到時向 Terry 確認、**不自行推測姓氏**（人名錯誤會直接見報）

### IT 答覆到位：新增 bwt-pluto-push-spec.md 記錄裁決

同日取得 IT 工程同事對 7 個問題的答覆（Q6 textblock 樣式未獲回答）。**關鍵發現：現行規格書是對方以 AI 產出的，已確認含實質錯誤，對方正在重產。** 因此不照現版全面實作，只把人親口確認的裁決寫進新檔 `bwt-pluto-push-spec.md`（推送層規格的落點，與稿件層的 style-guide 元件標記章分工），細節等新版規格書補完。

已確認裁決：

- **內容池會原樣保留 plugin block**：`content-pool-add` 的 `content` 可直接帶 `<data type="application/json">`，階段 3 的轉換層因此可行
- **根 class 一律 `.mcp-ai-content`**：規格書寫的 `.wrapper-html` 是對方 AI 寫錯，非兩套並存
- **JSON 一定要單行**：規格書「Available Plugins」段的 pretty-print 範例只能看欄位結構，不可照抄。轉義層數對方未逐字回答，結合唯一 Correct 範例判定為單層正常 JSON 轉義、不做雙重轉義，此推論已在新檔標記，首次推送失敗時先回查此點
- **`picture` 的 `src` 取自 `media-upload` 回傳的 object**（內含 URL）
- **後台沒有表格 plugin**，表格一律自刻 HTML 走 `iframe` plugin，適用 `.mcp-ai-content` 隔離規則
- **有 stage 環境**（接法待問）

仍待補、明令不得憑猜實作：《數位時代》的 `media-upload` site 值（現行 enum 無 `bn`，對方稱要用 bn／mt／sd 但 bn 與 sd 不在 enum 內）、stage 接法、`textblock` 的 type1 到 type6 視覺、新版規格書。

`bwt-style-guide.md` 元件標記章的圖片註記同步更新（取得機制已確認，卡點改為 site 值未定），並加一行指向 `bwt-pluto-push-spec.md`。

`bwt-html-table-component.md` 仍未改寫：現行規範是為「直接貼後台」寫的，未套 `.mcp-ai-content` 根容器與前綴 class 要求，等新版規格書到手後一次改，避免照錯誤版本改兩遍。

### 原始 7 個問題（存證）

送出給 IT 同事的問題如下，答覆見上節：

1. 內容池（`content-pool-*`）是否解析 `<data type="application/json">` plugin block，或 plugin 格式僅適用 Pluto 編輯器內編輯
2. **根 class 兩份規格不一致**：規格書寫 `.wrapper-html`，`content-pool-add` schema 寫 `.mcp-ai-content`。掛錯會讓「只在框內生效」的保護失效、樣式外溢到整站
3. JSON 轉義層數：規格書文字說「escaped JSON serialized as a single-line string」像是要兩層，唯一的 Correct 範例卻只有一層（正常 JSON 的 `\n`／`\"`）。多做一層讀者看到反斜線，少做一層遇引號即壞
4. `picture` 的五尺寸網址從哪來（`media-upload` 似乎只回單一 URL）；另 `media-upload` 的 `site` enum 無《數位時代》選項，只能選 `other`
5. 表格無專用 plugin，是否一律走 iframe 自刻（影響 `bwt-html-table-component.md` 是否要整套改寫）
6. `textblock` 的 type1 到 type6 各自視覺
7. 有無 staging 環境（上述每題的驗證方式都是「推一次看看」，但內容池是正式後台）

另：規格書檔案結尾被截斷（第 524 行的 ```html 未關閉，Incorrect 範例整段缺失），已請對方補完整版。

因此 `bwt-html-table-component.md`、`bwt-iframe-visual-component.md`、`visual-asset.md` 本次一律不動；轉換程式與推送流程亦未實作。

---

## v3.2.1 — 2026-07-30

**事實查核鐵律補一條：摘要不算「讀到」**

源頭：Boris Cherny 長文產稿時，Bun 改寫案例的數字錯了三輪。第一輪照 `web_search` 的搜尋摘要寫，第二輪察覺要查一手、卻又照 `web_fetch` 的頁面摘要「修正」，把原本正確的「約 50 個工作流」改成錯的「4 個」（那是尖峰同時併發數）；同篇另把約 16,000 個編譯錯誤寫成 1,600 個，並虛構「12 小時內清完」。一手來源（Jarred Sumner 的技術回顧）全程公開可讀，卻到 Terry 把檔案丟進 inbox 才真正讀完。

值得記錄的是**這條知識前一天就存在**：v3.2.0 已寫下「用網頁抓取工具讀 GitHub repo 頁面拿到的是摘要改寫版」，但它住在交接包安裝器的 README 與本 CHANGELOG，產稿流程載入不到。符合 `ops/maintenance-protocol.md` 第四節訊號 1：同一類錯誤重複出現，多半是規則住錯地方。

### bwt-style-guide.md：「事實查核鐵律」→「一、來源紀律」規則 1 增設子條

- 新增「**『讀到』的定義：摘要不算**」：`web_search` 摘要與 `web_fetch` 的小模型頁面摘要只能用來判斷來源值不值得讀，不得作為引用依據；要進稿的數字、引言、時序一律回原文核對，長文用 `Grep` 或章節標題定位再讀該段
- 明寫互補關係：規則 3（一手素材覆蓋）要求去找一手，本條定義找到之後怎樣才算讀了
- 採子條而非新編號，避免規則 4 之後全部重新編號（既有 memory 與 article-checker 以編號互相指涉）
- 未在 `article-checker.md` 另立平行規則：鐵律開頭已載明「article-checker 查核時逐項對照」，依 maintenance-protocol「預設修剪、不增建」不做副本

---

## v3.2.0 — 2026-07-29

**交接包自助化：貼一個 repo 網址，同事的 Claude Code 就能自己把產稿環境裝起來**

源頭：交接包（`bn-claude-code-init.md` ＋ `CLAUDE-template.md` ＋ `SMOKE-TEST.md`）v3.0.0 已就位，但入口在 README 第 144 行，第一屏還是給人看的介紹。實測發現一個決定架構的限制：**用網頁抓取工具讀 GitHub repo 頁面拿到的是摘要改寫版**（要求逐字引用 README 前 30 行，回來的是摘要），clone 指令、檢查點、參數小抄都可能被壓縮掉。所以網址只能承載「一句開機指令」，安裝細節必須 clone 後用 Read 讀本機檔案。

### README：新增「⚡ 開機指令」為第一屏

- 人類端只有一句話：在 Claude Code 說「照 <repo 網址> 的開機指令幫我設定」
- AI 端壓到三步（確認有 Bash 與家目錄寫入權限 → clone → Read `bn-claude-code-init.md` 執行到底），並明寫「不要憑這一頁推導安裝步驟，本頁經網頁抓取會失真」
- 非編輯部同事分流到 `ADAPTATION.md`，不要整套照裝
- 新增「需要本人動手的四件事」表（Notion 連接器授權、自建資料庫＋token、建 `bnext-visuals` repo 開 Pages、Pluto OAuth），各標所在步驟與所需時間
- 新增「這個 repo 交接什麼、不交接什麼」表：明列 5 項刻意不隨附的個人層檔案（`bwt-voice-reference.md`、每日收工 SOP、`ops/` 四件套、memory 政策與筆記格式範本、`bwt-lint.sh`）、缺了會怎樣、要的話怎麼拿。AI 不再去找不存在的檔案
- 補 `git`／`jq`／`poppler`／連接器到前置需求表；`pdftotext` 與 `jq` 的 symlink 要求寫進表格（Claude Code 的 Bash PATH 不含 `/opt/homebrew/bin`）

### 安裝器：人工事項前置化，修掉會讓 AI 中途卡死的反向依賴

- **Step 1 開場先攤開四件人工事項**，並把「建 Notion 資料庫＋integration」升為第 7 題（原本埋在 Step 5b）。修掉原本的順序 bug：Step 5b 要求「把資料庫 URL 記下來，**Step 3** 要寫進 CLAUDE.md」，而 Step 3 早已跑完，AI 照做會卡住。現在 URL 在 Step 1 就到手，Step 5b 只處理 token
- Step 5b 保留一條退路：URL 一時拿不到就先寫佔位符，5b 結束前回頭補並重跑 Step 3 檢查點
- **Notion「各自建置」口徑改乾淨**：Step 5a 檢查點改用使用者自己的資料庫 URL，失敗排查從「請他找 Terry 分享」改為「integration 沒加進 Connections 或 URL 貼錯」；Step 8 移除「把 `notion-orchestrator.md` 內的預設 URL 換成自己的」（與 Step 6c「不要動 repo 內檔案」相矛盾），改走 CLAUDE.md 覆寫規則
- 執行原則新增兩條：開場先講「會寫入 `~/.claude/`，權限詢問請按允許」與「Skills 清單要重開 session 才載入」；以及「不要為了讓檢查點通過而改規範檔」
- Step 2 檔案清單補上 `longform.md`，檔案數檢查點 `≥ 24` 改 `≥ 25`（與 SMOKE-TEST T1 對齊）
- Step 2b 明寫「其餘 6 支刻意不建 stub、只走 Agent 工具」，並說明想要 `/名稱` 就自己補 stub
- Step 4 補建 `.trash/`（範本附錄與收工流程都依賴它，原本沒建）
- Step 5d Playwright 指令補 `--`（`claude mcp add playwright -- npx @playwright/mcp@latest`），與現行 `claude mcp add --help` 對 stdio server 的寫法一致
- Step 7 明寫「先請使用者重開 session 再跑驗證」，避免 T2、T3 誤判成安裝失敗
- Step 8 改列「兩個容易被誤認成故障的預期行為」＋「真正需要找 Terry 的三類事」（Pluto 授權、`bwt-lint.sh`、個人層制度檔範例）

### 個人 CLAUDE.md 範本：補上 longform

- 產稿 Skills 表新增 `longform`（標為 1,500 字以上長稿主線），`deep-analysis`／`tutorial-article` 降為「過渡期退路，明確說『用舊的』才走」。原本範本完全沒有 longform，新同事照範本生成的 CLAUDE.md 等於裝了卻永遠不會觸發
- 「不確定稿件類型時（深度分析 vs 教學文）主動詢問」改為 longform 口徑：長稿不事前選稿種，要問的只有真正影響路由的分界
- stub 名單改為描述現況：只有 `notion-orchestrator` 有帶 `disable-model-invocation: true` 的 stub，其餘 Agent-only 的沒有 stub（原本寫成 7 支都應有，與安裝器的 7 個 stub、SMOKE-TEST T2 的預期三方打架）
- Notion 段新增覆寫規則（本檔的資料庫 URL 優先於 `notion-orchestrator.md` 的預設值）；附錄補 `pic/`、補 longform 產出的檔名代碼沿用規則
- 「12 支以上 Skill 寫死 `~/Claude Project`」更正為 6 個檔案並列出檔名（實查結果）

### 其他

- `SMOKE-TEST.md`：T1 的 frontmatter 清單改為 longform 主線口徑、T2 補「只有 7 支有 stub」說明、T6／T7 去除「請 Terry 分享／加 Connections」的共用庫殘留、開頭與結尾補「先重開 session」與「只有兩類事要找 Terry」
- `ADAPTATION.md`：`mv *.md ~/.claude/agents/` 改為逐檔 `curl -o`（原寫法會誤搬同目錄其他 `.md`）、補 clone 前的既有目錄警語、補「這三支怎麼觸發（Agent 工具，要斜線指令得自建 stub）」、Q3 skill 清單改為 longform 口徑、`notion-orchestrator` 改造建議改走 CLAUDE.md 覆寫而非改 Skill 檔
- `notion-orchestrator.md`：「資料庫資訊」加註「個人 CLAUDE.md 優先、不要改本檔」
- `bwt-style-guide.md`：「正文字數（全域規則）」正式登記 ETF 懶人包 3,500–4,500 字為唯一例外（原本例外只寫在 `etf-explainer.md`，而本節自稱「唯一硬上限就是本條」，形成單點化原則的破口）
- 版本號規則的示例從 `v2.x` 更新為 `v3.x`（README、CHANGELOG）

---

## v3.1.0 — 2026-07-29

**新增 `longform.md`（長文 Skill，⚠️ 實驗中，不是預設路徑）**

源頭：舊架構按「文章類型」選 Skill，但 deep-analysis 與 tutorial-article 的界線在實務上經常模糊，因為兩者的差異不在格式而在「結構是論證型還是步驟型」，而這件事在大綱長出來之前無法確定。事前選當然會模糊。新設計把 Skill 邊界改按「格式契約」劃：格式在素材進來那一刻就定了的稿種（外電即時新聞、ETF 懶人包、社群貼文）維持獨立 Skill；需要先定切角才能動筆的長稿合併為一支，**由大綱決定套哪一套結構**。

### 這支 Skill 的核心：grill 前置

動筆前先把切角逼問到共識，取消「事前選稿種」這個動作。流程是：

1. **讀完全部指定素材**（硬約束，素材沒讀完不得進入提問階段）。素材通常是多視角蒐集的，可能含當事者自述、受害者、第三方評論、調查報導
2. **來源立場盤點**：每份素材是什麼角色、主張什麼、彼此哪裡衝突。衝突點往往是最有新聞價值的地方
3. **判力度**（依素材形態不依主題）：單一來源且方法論已成形 → 中力度（一次列 3 到 5 個判斷點附建議答案，單輪往返，一階段）；多來源或素材本身沒有結論 → 高力度（逐題問、一次一題，兩階段：先 grill 到共識再生成大綱）
4. **兩題必問**：讀者是誰與這件事對其工作或決策的具體影響（影響間接也是有效答案）；核心主張一句話與有沒有反例
5. **反共識自檢**（大綱定案前強制）：主流敘事是什麼、誰從中獲益、最強反方論點是什麼
6. **退出條件**：同一題與使用者實際往返兩輪仍無共識，由模型定案、標記為假設並註明依據，繼續往下。grill 是為了讓稿子更準，不是為了取得授權

設計原則：grill **提供判斷資訊，不做風險控管**。選題與投入規模的決定權在編輯，模型問一次就好、不反覆確認；明文禁止把「會不會被轉發」寫進提問（那是傳播指標不是新聞判斷，當成前提會系統性偏向獵奇題目，擠掉重要但枯燥的題目）。

### 目前的驗證狀態（給接手同事看的）

- **已驗證**：論證型高力度整條路徑（2026-07-29 用一篇三來源的解釋型長稿實跑）。其中反共識自檢最有效，它找出的反向框架直接成為文章核心
- **未驗證**：步驟型結構（原 tutorial 那半，含多步驟 prompt 合成 one-shot master prompt 的邏輯）、中力度單輪往返、混合體處理
- **建議**：可以試用，但**別當主力**。`deep-analysis` 與 `tutorial-article` 仍是預設路徑，要走新的必須明確說「用 longform」或「幫我寫長文」

### 過渡期安排

舊的 `deep-analysis`、`tutorial-article`、`draft-polish` **全部保留**，作為退路。本 Skill 驗證穩定後才會廢除舊兩支（`draft-polish` 另有規劃，將改為「讀感分析」品質關卡並移入查核鏈）。`CLAUDE-template.md` **刻意不加**長文觸發語，因此照範本產生個人 CLAUDE.md 的人，預設流程不變、不會誤觸實驗中的 Skill。

同步更新 `SMOKE-TEST.md` 的檔案數期望值（≥25、frontmatter 14 支）與 `README.md` 的 Skills 一覽。

---

## v3.0.2 — 2026-07-29

**兩處編輯口徑定案（Terry 裁決）**

- `news-daily.md`：三大重點字數「60 字以內」改為 **50 字以內**，與 `deep-analysis.md:202` 出稿前自查、`notion-orchestrator.md:37` 的 Notion 欄位定義統一。原先三處各寫一個數字，同一篇稿在產稿與寫回階段會被要求不同長度
- `etf-explainer.md`：3,500-4,500 字作為全域 3,500 字上限的明定例外，**確認保留**（SEO 流量文），註記補上裁決日期
- 摘要下限「50 至 75 全形字元」已於 v3.0.0 統一，本次確認無誤

---

## v3.0.1 — 2026-07-29

**Notion 產稿資料庫改各自建置，不共用稿單與 token**

源頭：Terry 裁決——實務上不需要共用稿單，新同事自建一份即可。稿單是個人工作佇列，共用會混淆負責人歸屬與狀態；各自持有 integration token 也避免金鑰在人與人之間傳遞。連帶消除交接包原本的兩個阻塞（NOTION_TOKEN 傳遞管道、「負責人」下拉需請人代加選項）。

- `bn-claude-code-init.md`：Step 1 問答第 4 題與 Step 5b 改為自建流程（[notion.so/my-integrations](https://www.notion.so/my-integrations) 建 internal integration、自建資料庫與必要欄位、資料庫頁面 Connections 授權這一步漏做會回 404）；Step 8 移除「向 Terry 索取資料庫權限與負責人選項」
- `CLAUDE-template.md`：核心資料庫改為「你自建的產稿資料庫」；「負責人」選項改為自行設定；補述 `~/.claude/skills/` stub 帶 `disable-model-invocation: true` 的機制（**stub 存在 ≠ 可用 Skill 工具呼叫**，避免安裝驗證時誤判為規範矛盾）
- `SMOKE-TEST.md`：T7 前置條件改為「確認 `notion-orchestrator.md` 內的資料庫 URL 已換成自己的」
- `README.md`：`NOTION_TOKEN` 說明改為自建 integration secret，移除「公司內部金鑰可全體同仁共用」
- `ADAPTATION.md`：「CLAUDE.md 非公開、找 Terry 索取範例」過期指引改指 `CLAUDE-template.md`

**補 v3.0.0 漏改**：`CLAUDE-template.md` 的 deep-analysis「最多 2,500 字」、draft-polish「2000-2500 字」改為「目標」（全域 3,500 字唯一硬上限的裁決，該檔原漏同步）。

> **個人層同步提醒（不在本 repo）**：`~/.local/bin/bwt-lint.sh`（article-checker Step 0 呼叫的機械檢查腳本）的規則來源是 `bwt-style-guide.md` 與 `article-checker.md`，v3.0.0 改動後已同步四處：「值得注意的是」從禁詞改為每篇上限 1 次的計數檢查、白話轉場詞從「總次數上限 2」改為「同一轉場詞不重複」、破折號字元集補上 U+FF0D、字數表改「目標」並新增全域 3,500 字硬上限檢查（etf 除外）。**自行維護此腳本的人，改規範後記得同步腳本。**

---

## v3.0.0 — 2026-07-28

**全系統總體檢：活矛盾修復、約束單點化、交接包改造**

源頭：Terry 指出兩件事——(1) 舊 Skills 隱含「高效流水線」目的已過時，當前重心是獨創性內容、與 Codex 配合的多輪查核、配件發想；(2) 既有 Skills 以舊式 prompt（逐步腳本＋防呆條款堆疊）寫成，對 Claude 5 家族模型已不合用。經 5 份平行 audit 逐行盤點（證據存 Terry 個人 vault `projects/skills-renewal-2026h2/`），共 16 檔規範改寫，淨減 576 行。**硬約束（事實查核鐵律、design tokens、Notion 參數小抄、兩岸用語、SEO 骨架）全部保留**，砍除對象為同一約束多處複寫、對當前模型多餘的手把手腳本、歷史補丁堆疊。

### 一、活矛盾修復（規範互相打架，照哪份做都可能錯）

- **「值得注意的是」口徑**：`bwt-style-guide` 原列禁用詞、個人風格指紋檔卻列為建議用詞 → 統一為**每篇最多 1 次**。`etf-explainer` 同步（原列為「空洞開場白」禁用）；`article-checker` 該詞保留於旁支訊息偵測清單，但加註「此處是偵測訊號、非禁詞」
- **轉場詞規則**：原「≤2 次」vs「至少 2-3 次」數字互斥 → 改為**同一轉場詞不重複使用**，不設總次數
- **iframe 高度策略**：`bwt-iframe-visual-component` 決策表寫「postMessage 動態同步」、同檔高度策略章寫「禁 postMessage 純寫死」、`visual-asset` 又稱「配件端已內建發送機制」並引用不存在的段落 → 統一為**純寫死＋100px buffer，禁 postMessage**（2026-05-18 實測教訓保留為理由：CMS Alpine widget 有 listener 但接收後高度異常、點擊後 footer 出現空白）
- **RWD 寫法**：`visual-asset` 強制 `@media` vs iframe 子規範強制 `@container` 禁 `@media` → 統一為 **`@container` 主軌、`@media` 僅作 fallback**（inline 表格元件在文章欄約 600px 寬時，`@media` 會誤判為大螢幕而排錯版）
- **量測參數漂移**：buffer 91/100px、等待 1200/1500ms 兩處不一致 → 統一 1280×800 → `fonts.ready` → 等 1500ms → 量 `scrollHeight` → +100px
- **logo 尺寸**：規範寫 24px，實際部署配件無一使用 → 依部署實務定為源圖 `sz=64`、顯示 32px、密集清單 20-22px
- **inbox 去留**：`notion-orchestrator` 要求「請使用者一次確認」，與專案端 2026-07-09 零決策原則矛盾 → 整段改為一行指針
- **破折號**：三處口徑（2,000 字 1 個／完全禁用／節制）→ 統一**全面禁用**，自查 pattern 合一為 `grep -cE "[—－]"`

### 二、約束單點化（載體合併，約束本身不變）

- **`bwt-style-guide` 升為跨 Skill 共用段落的唯一權威**（21,484 → 約 28,000 bytes）：吸收來源讀取優先序（含付費牆政策、PDF 處理、Playwright 禁令）、AI 味句式總表與替代表、文末資料來源＋署名格式、Notion 寫回格式、首段獨立閱讀原則、他國金額取捨。各 Skill 原處改為一行指針
- **全稿種正文上限統一 3,500 字**，預估超過須在大綱規劃階段警示；`etf-explainer` 3,500-4,500 為明定例外（SEO 流量文）；roundup 2,000 字上限併入 style-guide
- **標題字數以 `headline-generator` 為唯一權威**（25-35 字），`tutorial-article` 原「≤30 字」改為指向
- **官方公告六項 pre-check 三份併一份**（原存在於 news-daily 兩處＋style-guide 一處）
- `etf-explainer`：7 大硬約束原散見角色原則／章節內文／checklist 各 2-3 次 → 統一收進「出稿驗收 Checklist」唯一載體；檔內兩份重複 checklist 合併；硬編的槓桿 ETF 持股數字改為「產稿當下查官方值」
- 視覺六檔職責單一化：rubric 歸 `bwt-visual-checklist`、workflow 歸 `visual-asset`、design tokens 目錄唯一歸 `bwt-design-standard`（iframe 子規範內的色票字體「節錄」刪除改引用）
- `bwt-html-table-component`：逐字重述自家範本的元素 inline style 清單改為變體差異表

### 三、article-checker 三軸改造

- **規則 A-F、矛盾協議、Step 0 機械檢查原樣保留**（全部 load-bearing），實戰案例壓縮至每規則 ≤2
- Step 4 重寫為**論點挑戰軸**：不只挑錯字與事實，要挑戰論證——主張是否有證據支撐、反例是否被忽略、因果是否過度推論；每項輸出附嚴重度＋建議處理
- **新增 Codex 協作協議**（原版 0 字提及 Codex，實際品管流程僅存在於個人層設定）：意見三分類處理（事實類衝突先 `web_search` 再決定，不盲從也不硬頂）、每輪修改集中執行、文末資料來源兩行改完必回查（多輪修改最易跑掉處）、逐輪強度遞減定義（第一輪全查 → 第二輪只查上輪改動處 → 第三輪起僅格式與抽查）
- 砍除：貨幣搜尋對照表（改一行「匯率一律即時 `web_search`」）、emoji 報告模板、重複注意事項

### 四、其他修正

- `deep-analysis`：「四個具體動作」實列五項的計數 bug
- `visual-asset`：2 處死引用（不存在的段落錨點、不存在的範例檔）
- `bwt-iframe-visual-component`：logo 登錄表補齊落後的 3 檔（spacex／starlink／xai），並改為以 `ls _assets/logos/` 實際目錄為準
- `visual-brief`：補上與 `bwt-visual-checklist`／`bwt-design-standard` 的連結（原為引用鏈孤島）
- 各 Skill 對個人風格指紋檔的引用改為條件句（「若存在則讀」），使用共用 repo 但無此個人檔的同事不受影響

### 五、交接包（新同事一次安裝）

- `bn-claude-code-init.md` 升級為**互動式安裝主體**（由 Claude Code 讀取後引導安裝，跨 CLI／VSCode）
- 新增 `CLAUDE-template.md`：全域 CLAUDE.md 可改寫範本，含 Skill 工具 vs Agent 工具兩張名單對照、Notion MCP 參數小抄、產稿 Skill 觸發語對照、付費牆政策
- 新增 `SMOKE-TEST.md`：功能性安裝驗證（每項含指令→預期結果→失敗怎麼修），取代原本僅有的靜態檔案檢查
- 補 `bnext-service` MCP 說明（原全 repo 0 提及）
- 配件托管改為**各自託管**：新同事在自己 GitHub 帳號建 bnext-visuals 並開 Pages（iframe 網址永久嵌在已發布文章，不宜綁他人帳號）
- `lint-vault.md`：個人專屬路徑參數化

---

## v2.9.9 — 2026-07-15

**article-checker：新增 Step 0 機械檢查（bwt-lint 腳本掛鉤，環境有才跑）**

源頭：Claude Code 官方〈Getting started with loops〉一文「確定性工作用腳本、不用模型推理」原則。查核流程中一批純字串比對項目（相對時間詞、禁止詞彙、破折號、文末署名格式）過去靠模型逐字掃描，有機率漏抓且每輪修訂重複燒 token；2026-06 相對時間詞單月被外部糾正 6 次即此類漏失。

- `article-checker.md`：前置作業新增 **Step 0 機械檢查**——若環境有 `~/.local/bin/bwt-lint.sh` 則先跑，取得含行號的確定性候選清單（相對時間詞／兩岸用語／禁止詞彙／文學成語／破折號／SI 前綴／新台幣寫法／斜線日期／半形標點／轉場詞密度／文末兩行格式／字數區間）；模型只補語境判斷、不重掃全文；輸出修訂後全文前需對修訂稿重跑一次確認無新增命中。腳本不存在時照原流程執行，同事環境不受影響（腳本本體屬個人層 `~/.local/bin`，不在本 repo）

---

## v2.9.8 — 2026-07-07

**etf-explainer：輸出結構調整——移除「三大重點」區塊，改由新聞時事切入 intro 打頭**

源頭：先泰指示 ETF 懶人包不再於正文開頭寫「三大重點／三大亮點」，改以扣合當前新聞時事的 intro 直接切入，接目錄與正文（呼應 00685L 以「1拆24 恢復交易」時事鉤子打頭）。

- `etf-explainer.md`：輸出順序改為「標題 → 新聞時事切入 intro → 目錄 → 九個 H2 → Q&A → 資料來源」，移除「三大重點」區塊；摘要（≤75 全形字元）改為只填 Notion「摘要」屬性欄作 SEO meta、不放正文開頭；「### 2. 開頭」改寫為「新聞時事切入 intro」，後續小節編號、出稿前自查清單、寫回 Notion 順序同步更新

---

## v2.9.7 — 2026-07-07

**etf-explainer：新增「槓桿型／反向型 ETF 成分股特殊處理」規則（結構因標的與操作而異，禁套單一假設）**

源頭：先泰的 00685L 群益臺灣加權正2 懶人包。初稿依基金月報「主要投資標的：台指期 199.53%」單一欄位，誤判為「純期貨、無成分股」；先泰指出應有成分股清單。查證後確認 00685L 官方揭露 43～78 檔持股（台指期約 200% ＋中央公債／公司債，無權值股現股），且比對元大 00631L（現股台積電約 38.7% ＋臺股期貨約 160%）發現同為正2、結構卻因追蹤標的不同而異（臺灣50 用現股複製、臺灣加權指數近千檔改用純期貨）。

- `etf-explainer.md`：角色定位原則由 6 條增為 7 條（新增原則 7 指向 H2 三細則）；Step 3 › H2 三成分股段新增「槓桿型／反向型 ETF 的成分股特殊處理」區塊——兩種型態判別（(a) 現股＋期貨型如 00631L／(b) 純衍生品型如 00685L）＋純衍生品型的三層呈現原則（只列可驗證期貨部位、債券文字帶過、間接曝險帶到指數權值股），附兩檔真實案例與 2026/7 查證日期

---

## v2.9.6 — 2026-07-07

**依 75 個 session 的 transcript 實證診斷，補三個高頻失準點的結構化防線**

源頭：掃描 2026-06-07~07-07 全部 75 個 session（含 33 筆使用者真實糾正、47 次可預測工具錯誤）後的診斷結論。最大宗糾正（14 筆）是「證據級別與語氣錯配」——未確定事項寫成已確定（美超微 IPO 條件）與已確定事實被過度 hedge（Ternus 接班人）雙向震盪；次大宗（6 筆）是相對時間詞見報即失效；Notion 參數同形錯誤一週內跨 session 重犯 26 次。

- `article-checker.md`：強制驗證規則新增**規則 E（確定性口徑五級對照）**——L1 已完成～L5 推論的證據級別 → 語氣對照表，雙向查核（寫太滿與 hedge 過頭都列事實錯誤），法律指控需一手文件；**規則 F（相對時間詞掃描）**——「明日／目前／即將」等機械式掃描改絕對日期、兩階段事件動詞對應、事件歸因時間錨定
- `notion-orchestrator.md`：Step 1 MCP 工具區新增**參數小抄**——notion-fetch 參數名只有 `id`（值可放 URL）、replace_content 用 `new_str`、狀態欄合法值「完成」、date 展開格式、archived 頁面檢查
- `bwt-visual-checklist.md`：修正「禁用破折號」節殘留的舊版內文規範描述（≤1 次／2,000 字已於 7/2 廢止，統一為全文 0 次），消除與 bwt-style-guide 的規範矛盾

---

## v2.9.5 — 2026-07-02（補記錄）

**全 Skills model／effort 分層 + 事實查核鐵律章節（7/2 盤整 session 完成、未即時記錄，本次補上）**

源頭：Terry 反映頻繁撞到 5 小時 token 上限，盤整發現全系統一律以最高規格模型執行所有任務（含機械式掃描），且 15 條查核類 memory 靠 recall 召回不可靠、反覆再犯。

- 13 個 Skill frontmatter 新增 `model:` + `effort:` 分層：深度層保 Opus + high（deep-analysis、draft-polish、etf-explainer、notion-orchestrator）；輕量層降 Sonnet（news-daily、social-post、headline-generator、visual-brief=medium、lint-vault=low、retrospective=medium、tutorial-article、visual-asset、article-checker=high）
- `bwt-style-guide.md`：新增「事實查核鐵律」章節——15 條查核類 memory（來源可回溯、動詞精準、欄位標題逐字核對、累積占比、SEC 文件分類、官方公告六模式等）濃縮為 18 條要點，血淚案例錨點全保留
- `lint-vault.md`：排除清單補 `.claude-refs/` 與 `_archived-*` 檔案

---

## v2.9.4 — 2026-07-01

**文末「資料來源 + 署名」格式強化，並在管線各手加強制保留（防多輪查核後文末被打散）**

源頭：先泰三篇即時新聞（Fable 5／Sonnet 5／Gemini）經 news-daily → article-checker → orchestrator 寫回多手後，文末資料來源被改成 `## 資料來源` 小標 + 條列（甚至英文「Sources:」），署名行整行遺失。格式規範原本就在，缺的是「多輪改寫後保留它」的強制點。

- `bwt-style-guide.md`：「署名格式」升級為最完整權威版——資料來源寫成單行、頓號分隔、加超連結（禁條列／禁 `## 資料來源` 小標／禁英文 Sources）；名稱慣例（新聞媒體用《》，官方公告／文件／定價／榜單不加《》）；署名行固定、責任編輯 = 負責人（Terry 為李先泰）；新增「多輪查核／改寫後最後一步必須確認文末兩行俱全」的強制條款
- `article-checker.md`：Step 3 新增文末資料來源／署名格式查核，被前一手打散時直接改回，且輸出修訂後全文須連同文末格式帶出
- `notion-orchestrator.md`：Step 2e 寫回結構新增文末資料來源／署名保留規則，禁止轉成小標 + 條列，署名取自負責人欄位
- `draft-polish.md`：內嵌署名副本對齊權威版（補《》慣例、責任編輯姓名、多輪保留提醒）

---

## v2.9.3 — 2026-07-01

**notion-orchestrator 新增「前景阻塞式派發」硬性規則（防背景派工提前結束回合）**

源頭：先泰名下 3 篇即時新聞（Fable 5／Mythos 5 解禁、Claude Sonnet 5、Gemini Nano Banana 2 Lite／Omni Flash）。orchestrator、news-daily、article-checker 三層各自用背景（`run_in_background`）派工後提前結束回合，反覆「假等待」僵住——已停止的代理不會因子代理完成而自動醒來（完成通知送到主迴圈／父代理，不喚醒已結束回合者），Step 2c-bis→2f 永遠走不到，稿件停在草稿、Notion 頁面全空，靠人工多次喚醒才走完寫回。既有 2f-bis 防的是「假完成回報」，攔不住這個「派完就結束回合」的上游肇因。

- `notion-orchestrator.md`：Step 2c 新增「派工方式硬性規則」——子代理一律前景（阻塞）派發（同一則訊息放多個 `Agent` 呼叫取得並發），禁止 `run_in_background`／非同步；必須在同一回合阻塞等所有子代理回傳才往下走 2c-bis→2f；2d 查核代理同理；附自我檢查（發現自己「正要派完就結束回合等通知」即為 bug）
- `notion-orchestrator.md`：2f-bis 補「孿生防線」交叉引用——本節防「沒寫回卻回報完成」，Step 2c 防「派完就結束回合、永遠走不到寫回」，同屬一個失敗家族的一體兩面

**補記錄：ETF 長青內容「發布後維護」功能（先前 session 完成、未即時 commit，本次一併補推）**

此功能實作於先前 session 但未寫入 CHANGELOG、也未推送，本次補上紀錄後隨這批一起上。內容為「ETF 懶人包是長青內容，發布後需定期更新成分股／配息／費率」的維護機制：

- `etf-explainer.md`：新增「發布後：歸檔與長期維護」一節——ETF 稿發布後移入 `archive/` 並定位為 living document（SSoT），附維護卡格式（線上位置／一手來源／配套配件／時效數據與複查時點）與「數月後成分股／配息變動時」的更新流程
- `lint-vault.md`：過時判定新增第 3 類 C「ETF 長青稿複查」——掃描 `archive/` 中 `-etf-` 稿的維護卡「下次複查：YYYY-MM」時點，到期提醒；`valid` 時效標記掃描範圍由 `research/` 擴及 `archive/`

---

## v2.9.2 — 2026-06-08

**notion-orchestrator 新增「完成的唯一定義」硬性閘門（防假完成回報）**

源頭：先泰名下 2 篇即時新聞，子代理產出草稿後直接回報「完成」，實際 Notion 兩頁仍停在「進行中」空白頁，靠人工回 Notion 核對才發現。既有 Step 2f 寫回驗證若確實執行就會攔下，缺口在「跳過 2e／2f 卻回報成功」。

- `notion-orchestrator.md`：Step 2f 後新增 2f-bis 子節。規定一筆稿件只有在 Step 2f 的 `notion-fetch` 實際回傳「內文非 blank-page ＋ 摘要／重點有值」後才能標「完成」；禁止以「草稿已產出」冒充「已寫回」；無法寫回時一律回報「僅產出草稿、尚未寫回」並附草稿全文，不得標完成、也不得標進行中後就結束（會變成下一輪才被 Step 1 回收的孤兒頁）

---

## v2.9.1 — 2026-06-04

**新增「單一受訪者／單一觀點來源的斷言收斂與觀點歸屬」原則（查核式收斂回饋升規範）**

源頭：先泰一篇 deep-analysis（Lenny's Podcast 逐字稿）經查核式收斂後的 10 處改動，收斂為可複用原則。把「受訪者觀點」誤寫成「作者強判斷」是 Podcast／talk 逐字稿類來源的系統性失誤。

- `deep-analysis.md`：「寫作原則」段新增完整原則（斷言收斂、觀點歸屬、不做無來源群體歸納、小標不替受訪者下結論，含對照表），出稿前自查清單補第 16、17 條
- `draft-polish.md`：新增精簡版同名原則（NotebookLM 草稿同屬單一講者來源高發區），自查清單補第 6 條，指向 deep-analysis.md 完整說明
- `article-checker.md`：Step 4 邏輯錯誤分析新增「斷言過度／來源歸屬不當」查核項，作為涵蓋所有稿型的 QC 網

**受訪者身分前置（同次回饋 A 項）**

- `deep-analysis.md`：「單一受訪者」原則補第 5 點（身分職稱與 credibility 必須在前兩段一次交代、不前缺後補）；開場 Hook 同步要求帶出受訪者身分

**破折號全面收緊為 0 次（產出文章一律不使用「——／—」）**

- `bwt-style-guide.md`：破折號規則由「限次數」改為「全文 0 次」，適用範圍涵蓋產稿與所有存檔 vault 筆記；唯對話即時生成放寬
- `draft-polish.md`（每 600 字最多 2 次 → 0）、`etf-explainer.md`（最多 2 次 → 0）同步歸零
- `article-checker.md`：Step 3 新增破折號 0 次查核（先前 QC 網未檢查破折號，是落實漏洞）
- `news-daily.md`：修正一個自身使用破折號的 ✅ 示範句
- `bwt-iframe-visual-component.md`：配件破折號由「最多 1 次」改為「0 次」，對齊 `bwt-visual-checklist.md`（修掉兩檔長期矛盾）
- news-daily／tutorial-article 無自有破折號條文，透過 bwt-style-guide 繼承生效

---

## v2.9.0 — 2026-06-01

**新增 `bwt-visual-checklist.md` 子規範（視覺配件工作流與交付 Checklist）**

- 從 memory 與既有規範收斂出單一 checklist：產品類型判斷（iframe vs 16:9 圖卡）、16:9 主視覺 SOP、iframe spot-check 8 項、禁用破折號、本地優先 iterate、預覽用 URL 不截圖
- 下游引用更新：`bwt-design-standard.md`（子規範清單）、`visual-asset.md`（讀取順序與破折號規則改引此檔）、`bn-claude-code-init.md`（安裝清單補視覺製品 Skills 與共用規範分層）

**`lint-vault.md` — Memory 健康檢查擴充（3 類 → 6 類）**

- 新增 D 類 retention 標記過期（`sunset-by` 到期、`quarterly` > 90 天、缺 `retention:` 欄位）
- 新增 E 類升級候選（同主題 ≥ 3 條 feedback memory 建議整併進 Skill）
- 新增 F 類容量警戒（memory ≥ 50 條、MEMORY.md > 12,000 字元）
- `project_*` memory 完成或 > 60 天無更新建議移 vault `projects/`

**`bwt-style-guide.md` — 白話化規則補充**

- 新增文學成語／軍事用詞對照表（事必躬親→親力親為等），要求出稿前 grep 自查
- 新增白話轉場詞密度節制（「白話說」「換句話說」單篇 ≤ 2 次）

**`notion-orchestrator.md` — 兩項更新**

- 摘要欄位公式依稿件類型分流：即時新聞以「講清楚事件」為先、不用疑問句結尾；教學／分析／潤稿可用「題旨 + 關鍵提問」
- **新增「進行中空白頁回收」規則**：掃描除「未開始」外一律加掃「進行中」，對內文為空的孤兒頁判定為上一輪寫回失敗、併入重跑（2026-06-01 踩坑：先泰名下五篇全卡在進行中空白頁）

---

## v2.8.0 — 2026-05-20

**新增 `visual-asset` Skill（互動視覺配件生成）**

- 新增 `visual-asset.md`：將文章資料、清單、CSV 轉化為符合 BN 視覺規範的 HTML 配件，支援兩種產品類型：
  - **iframe 嵌入式互動配件**（時間軸、氣泡圖、橫條排行、地圖等）：嵌入文章內、桌機 + 手機雙軌、自動托管至 GitHub Pages（`terrylee-lang/bnext-visuals`），產出可直接貼到後台的 iframe 嵌入碼
  - **16:9 主視覺圖卡**（1920×1080 PNG）：文章封面／社群分享／Notion 封面用，單張靜態圖
- 動手前先判斷產品類型；與 `visual-brief`（主視覺發想）、`bwt-html-table-component`（表格元件）的職責分工於檔內說明

**新增 `bwt-iframe-visual-component.md` 子規範**

- iframe 互動視覺配件的具體實作規範：HTML 結構模板、桌機 + 手機雙軌設計強制規則、Logo 加入規範
- Design tokens（色彩、字體、間距、圓角）一律引用 `bwt-design-standard.md`，本檔不重複定義
- 目前僅 `visual-asset` Skill 套用

**bwt-design-standard 同步更新**

- 子規範索引表新增 `bwt-iframe-visual-component.md` 條目，與既有 `bwt-html-table-component.md` 並列

**README 同步更新**

- Skill 列表新增 `visual-asset.md` 與 `bwt-iframe-visual-component.md` 兩條目（編輯部專用）

---

## v2.7.2 — 2026-05-15

**news-daily / article-checker（官方公告編譯六項查核同步補強）**

- `news-daily` 新增 **Step 2c：官方公告型素材處理流程**——當素材主體是單一公司官方公告（OpenAI／Apple／Google 等官方部落格、release notes、newsroom、產品發表會，及 9to5Mac／TechCrunch／The Verge 等轉述）時，動筆前必須完成六項 pre-check：
  1. publish date 字串提取（不依賴 URL path segment，必須用頁面內可見日期；補台灣時間轉換）
  2. 產品架構 verb 對應檢查（control/access/monitor → 遠端操控／存取／監看，禁用「進駐」「跑在」「整合進」等升級詞）
  3. 平台／版本支援度分階表（GA／preview／coming soon／Enterprise only 必須明寫）
  4. 技術名詞處理規則（secure relay 不擴寫成「加密通道」、sandboxed 不擴寫成「容器化」；白話化是「解釋」不是「擴寫」）
  5. 合規／法律術語語氣保守（HIPAA／GDPR／SOC 2 等必加「符合資格的客戶」「視部署條件而定」等限定詞，禁用「終於可以 X」）
  6. 旁支新聞分流（與原文主標題對照，砍掉非本次公告主體的次要訊息）
- 出稿前自查清單新增第 14 條（六小項自查），順手修正原檔兩個 `11.` 編號重複的 bug
- `article-checker` 新增 **規則 D：官方公告型稿件六項強制查核**（D-1 至 D-6），與 news-daily 的 Step 2c 形成兩道閘門：
  - D-1：日期必對應官方頁面 publish date 字串
  - D-2：產品架構 verb 升級檢查（擴寫黑名單）
  - D-3：平台／版本支援度逐項對應
  - D-4：技術名詞擴寫黑名單（secure relay／sandboxed／TLS／in-memory cache／zero-trust）
  - D-5：合規語氣保守度檢查
  - D-6：旁支新聞混入檢查
- 觸發背景：2026-05-15 OpenAI Codex 手機版公告稿件，七個失準點（日期 5/7 vs 5/14、「Codex 進駐手機版」、Windows 漏寫 coming soon、secure relay 擴寫成加密通道、HIPAA 寫太滿、結尾混入 Pro 方案 100 美元與 GPT-5.5）。原本的 article-checker 攔不到任何一項，因為這些不屬於既有查核維度（人名／公司名／財務數字／引言／技術術語）。產稿端、查核端兩邊都需要規則，單改一邊只攔一道閘門
- 同步新增 memory：`feedback_official_announcement_translation.md`（高優先級）

**bwt-style-guide（教學文／方法論稿開頭與結尾規則）**

- 新增第 6 條規則：開頭從「讀者利益」切入，避免「某公司宣布／某 CEO 主張」的權威切入；結尾用「先 X，再 Y；先 X，再 Y」遞進句式收束，比文學比喻更有記憶點
- 觸發背景：codex polish 教學文修潤學到的兩個動作（原 memory `feedback_codex_polish_lessons.md` 四動作中的前兩條升為共用規範）

---

## v2.7.1 — 2026-05-06

**notion-orchestrator（安全與寫回格式修正）**

- Step 1 token 處理改用 inline 環境變數注入模式（`NOTION_TOKEN=$(jq ...) curl ...` 同行寫法），不再 export 到 shell session。明確列出禁止事項：`export`、`echo`、寫入暫存檔、`set -x`、字面值貼 prompt
- Step 2 起強制走 MCP（`mcp__claude_ai_Notion__*`）：fetch、update-page、create-pages 不再呼叫 curl + Notion API。MCP 自動處理 markdown↔block 雙向轉換，避免手動建 block JSON 踩坑
- 新增頁面內文精確 block 規格：3 個 paragraph 行內粗體（重點一／二／三）→ divider → paragraph 行內粗體（摘要）→ divider → 正文。明確禁止 `bulleted_list_item` 與 `heading_2` 小標
- 教學文例外：頂部不放重點 paragraph，章節結構即為重點脈絡
- 觸發背景：5/6 子代理為了 fetch Notion 從 settings 讀 NOTION_TOKEN 並 export 到 shell，且寫回時用 heading + bullet 而非 paragraph 行內粗體

---

## v2.7.0 — 2026-05-04

**新增 Skill**

- `visual-brief.md`：主視覺發想 Skill，將稿件翻譯為結構化視覺 brief，作為 Claude Design 等設計工具的輸入。編輯不需直接下設計 prompt，就能產出風格一致的主視覺

**bwt-style-guide（風格規範大幅擴充）**

- 適用範圍明確擴大：除產稿 Skill 外，凡是 Claude 產出且寫進 vault / memory 的 Markdown 檔案（research、projects、archive、daily-notes、memory、Notion 寫回等），一律適用所有風格規則
- 新增 **SI 單位前綴譯法**：tera-（太瓦 TW）、giga-（吉瓦 GW）、mega-（百萬瓦 MW）；優先保留英文縮寫，避免「兆瓦」歧義
- 新增 **日期格式規範**：月日寫成「4 月 27 日」不用「4/27」斜線；ISO 格式僅限 frontmatter / URL 等機器讀取欄位
- 新增 **技術性稿件白話化原則（五條）**：技術名詞第一次出現加中文白話、小標問句化、技術細節壓縮為對讀者影響、抽象百分比改具體例子、官方語直譯改白話翻譯。AI／程式／晶片／API 主題預設啟用，字數彈性允許超出原規範 30–60%

**article-checker（強制驗證規則）**

- 新增「商業行為動詞」與「技術術語」精準度檢查（收購 vs 授權、zero-day exploit vs security vulnerability 不可語意升級）
- 新增 **規則 A：時效性財務數字必須 web_search 抓最新值**（ARR、估值、融資、用戶數、市值），警戒「二手引述舊里程碑」陷阱
- 新增 **規則 B：一手素材覆蓋檢查**（官方 X、newsroom、SEC filing、財報），單靠 Bloomberg／NYT 等二手報導常裁掉關鍵規格
- 新增 **規則 C：未成交事項語氣控制**（target / expected / reportedly 不可譯為確定式；IPO 估值以區間呈現；併購未交割不可寫「買下」）

**全產稿 Skill：URL → inbox/ frontmatter source 匹配**

- `news-daily`、`deep-analysis`、`tutorial-article`、`social-post`、`etf-explainer`、`notion-orchestrator` 收到 URL 時，先掃 `~/Claude Project/inbox/` 所有 md 檔案的 frontmatter `source` 欄位（嚴格相等優先；其次比對 hostname + path，忽略 query string／fragment／尾端斜線），命中即 Read 本機全文，未命中才走 `web_fetch`
- 為什麼：Web Clipper 抓下的素材 frontmatter `source` 即原始網址，自動對照本機檔案；本機讀取無 fetch 失敗、無付費牆、避開反爬限制

**deep-analysis（自檢清單擴充）**

- 新增第 14 條：事實必須能回溯至資料來源區，禁止「來源未列、正文有寫」幽靈段落
- 新增第 15 條：商業動詞（收購／授權／投資）與技術術語必須與來源原文精準對應

**news-daily**

- 摘要規則：明訂下限 50 全形字元、目標 60–75，避免事件交代不足；字元數計算規則明確化（中文／全形標點 = 1，英文／數字／空格 = 0.5），寫完標註實際字元數供驗證
- 新增禁用詞：「一句話來說」「先說結論」等公式化引導句一律 0 次。即時新聞的「結論先行」靠倒金字塔導言完成，不靠引導語

**lint-vault（同步 research 新格式）**

- 內文區塊檢查改為 `## 為什麼現在重要` / `## 發生了什麼` / `## 我怎麼看` / `## 延伸` 四區塊（舊 Summary／Key Points 格式視為歷史遺留，提示但不報錯）
- 新增 H1 主張句檢查：H1 應為完整主張（至少 10 字），不是單純主題標籤

**README / bn-claude-code-init**

- Vault 整合段落：Wiki Ingest 改為「每日收工批次處理」（Step 2.5），不再每次產稿後即時跑——降低中斷摩擦、避免一次性主題堆積成 stub
- bn-claude-code-init：內容讀取優先順序加入 inbox frontmatter source 匹配；風格規範段落補上技術白話化原則

---

## v2.6.1 — 2026-04-15

**跨部門同事友善化**
- 新增 [ADAPTATION.md](./ADAPTATION.md)：回答跨部門同事三個問題——哪些 Skill 可直接用、想做自己的 Skill 怎麼開始、要改編輯部 Skill 要改哪
- README Skills 一覽表加上 `[通用]` / `[編輯部]` 標籤，一眼看出適用範圍
- README 前置需求表區分「必要 / 編輯部需要 / 選配」，釐清 Playwright MCP 定位（不作為一般網頁讀取備援）
- README 頂部加上「給非編輯部同事」導覽提示

**文件一致性修正**
- `retrospective`：修正硬寫的個人 memory 路徑，改為動態 cwd 判斷，其他使用者安裝後可正常運作
- `bn-claude-code-init`：Skills 觸發方式表補上 `notion-orchestrator`、`retrospective`、`lint-vault` 三支；資料夾結構補上 `personal/`
- README：Vault 整合段落標註「需配合個人 CLAUDE.md 的 Wiki Ingest 規則」，避免同事誤以為是 Skill 內建行為

---

## v2.6.0 — 2026-04-15

**notion-orchestrator（架構擴展）**
- Step 2c 新增來源預讀：本地路徑（`/` 或 `~/` 開頭的 `.md`）由 orchestrator 先 Read 成全文，再傳給子代理
- Step 2c-bis 新增來源失敗彙整：所有子代理回傳後統一回報 `SOURCE_FAILED`，一次向使用者索取原文，不逐篇中斷
- Step 2d 新增自動事實查核：寫回 Notion 前呼叫 `article-checker` 三層查核，可自動修正處套用、無法核實處加 `[編按]` 標註
- Notion 流程稿件不再寫入 `draft/`，Notion 頁面即為 single source of truth
- Step 3 完成回報補上 inbox 檔案去留確認（依稿件類型給預設建議）
- 明文禁止硬寫：來源讀取失敗時子代理須回傳 `SOURCE_FAILED`，不得用二手來源改寫

**deep-analysis（分析框架擴展）**
- Step 1 新增「產業戰役定位」「示範效應與擴散」「反共識自檢」三個推演步驟
- 新增多源交叉查證要求：動筆前搜尋至少兩個媒體來源
- 新增「禁止誇大媒體反應」規範：不得自行推斷外界輿論，必須具體到媒體名稱
- 來源讀取不再使用 Playwright 備援，失敗即停止索取原文

**article-checker**
- 新增「來源矛盾處理（Contradiction Protocol）」：矛盾在報告中如實記錄，不強行收斂
- 報告模板新增「🔀 來源矛盾」區塊
- 前置作業明文要求先讀 `bwt-style-guide.md`

**news-daily / social-post / tutorial-article / bn-claude-code-init**
- 全面支援本地檔案路徑作為來源（inbox/ 流程對接）
- 來源失敗處理統一為「立即停止並索取原文」，不使用 Playwright 備援

**bwt-style-guide**
- 破折號使用規範收緊：全文僅用於關鍵停頓或補充說明；不足 2,000 字稿件最多 1 次；超過 2,000 字稿件每 2,000 字最多 1 次；禁用於連接句、堆疊形容詞、情緒渲染

**headline-generator**
- 前置作業明文要求先讀 `bwt-style-guide.md`

**lint-vault**
- 第 7 類 draft 清理與「每日收工流程」協調，不重複提醒已處理檔案

---

## v2.5.0 — 2026-04-08

**新增**
- `lint-vault.md`：Vault 健康檢查 Skill，掃描孤兒筆記、缺連結、過時內容、格式問題
- `bn-claude-code-init.md`：新同事初始化指南，丟給 Claude Code 即可自動設定完整工作環境

**README 更新**
- Skills 一覽表新增 lint-vault
- Vault 資料夾結構補上 draft/ 和 personal/
- 新增「快速上手」段落，指向初始化指南

---

## v2.4.1 — 2026-04-07

**README**
- 新增「進階：Obsidian Vault 整合」段落，說明如何搭配 Karpathy wiki 架構讓產稿知識自動累積

---

## v2.4.0 — 2026-04-02

**新增 Skill**

- `retrospective`：新增工作覆盤 Skill，session 結束後掃描對話，整理值得保留的偏好與教訓，產生記憶或 Skill 更新建議

**修改 Skills**

- `deep-analysis`、`news-daily`：更新內容邏輯
- `notion-orchestrator`：精簡執行步驟

---

## v2.3.3 — 2026-03-26

**draft-polish、social-post**
- 新增風格規範讀取步驟，開始前先讀取 `bwt-style-guide.md`
- `social-post` 說明限縮為「人名、公司名與兩岸用語」，避免過度套用不適用的寫作規則

---

## v2.3.2 — 2026-03-26

**notion-orchestrator**
- Bloomberg 讀取改為條件式：腳本存在才執行，不存在自動 fallback 到 Playwright，其他使用者不受影響
- 硬寫的 `/Users/terrylee` 路徑改為 `$HOME`，跨機器相容

---

## v2.3.1 — 2026-03-26

**修正**

- `news-daily`、`deep-analysis`、`tutorial-article`：`bwt-style-guide.md` 路徑從硬寫的 `/Users/terrylee/...` 改為 `~/.claude/agents/bwt-style-guide.md`，其他使用者安裝後可正常讀取
- `bwt-style-guide.md` 加入 repo，安裝後即可使用，不需額外手動複製

---

## v2.3.0 — 2026-03-25

**新增 Skill**

- `headline-generator`：新增標題生成 Skill，支援《數位時代》與《商周》兩種風格
  - 固定 5 種角度（企業轉型、人物決策、產業衝擊、數字驅動、工具教學）+ 動態補充角度
  - 工具教學型標題有獨立寫作規則（字數、感嘆號、利益承諾）
  - 輸出含首選/備選推薦理由，支援互動迭代

---

## v2.2.0 — 2026-03-24

**notion-orchestrator**

- 新增「建議標題」欄位支援（子代理動筆前優先採用編輯建議標題）
- 新增「社群貼文」、「字數」屬性欄位寫回
- 新增「負責人」欄位說明（支援「跑先泰的稿件」觸發模式）
- 稿件全文寫回策略改為 `replace_content`，解決含 code block 長文的 JSON 解析錯誤
- 新增 Bloomberg 付費內文特殊讀取路徑（使用 `bloomberg-fetch.js`），含 session 過期的處理說明
- 摘要欄位字數上限從「重點摘要」三合一格式拆分為獨立的「摘要」（75字）＋「重點一/二/三」（各50字）

---

## v2.1.0 — 2026-03-20

**notion-orchestrator**
- Step 1 改用 Notion API `curl` 查詢，取代原本無法列出條目的 `notion-fetch`
- 新增 `$NOTION_TOKEN` 環境變數支援
- 新增「負責人」篩選能力（支援「跑先泰的稿件」類觸發方式）
- 新增情境 A（指定負責人）/ 情境 B（全部待辦）兩種查詢模式

**環境設定**
- Playwright MCP 改用 persistent profile（`--user-data-dir`），保留登入 Cookie，解決 WSJ / Bloomberg 付費牆問題
- `settings.local.json` 新增常用工具 allow 清單，減少手動批准頻率

---

## v2.0.0 — 2026-03 以前

初始版本，包含 7 個 Skills 基礎架構。
