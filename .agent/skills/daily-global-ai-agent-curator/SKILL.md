---
name: daily-global-ai-agent-curator
description: 每日上午 8:00 與下午 3:00 自動搜尋全球真實 AI Agent 跨領域落地案例（驗證來源網址、發布日期與 X/Reddit/FB/IG/Discord 社群熱議），精選五國五業並生成即插即用 System Prompt 與 Google Antigravity SKILL.md，驗證後自動推送至 LOHASTAIWAN/daily-ai-agent-ideas 更新 GitHub Pages 網頁。
---

# Daily Global AI Agent Ideas Curator（每日 08:00 ＆ 15:00 全球 AI Agent 實戰點子自動策展技能）

## 1. 任務目標
每日台北時間（Asia/Taipei, GMT+8）**上午 08:00（晨間版 `am`）** 與 **下午 15:00（午後版 `pm`）** 執行，為使用者窮盡所能搜尋全球最新、討論度最高的真實 AI Agent 跨領域落地實戰案例，每刊嚴選 **5 個不同國家／城市 × 5 個不同產業**，製作成「即插即用」雙重架構（Google AI Studio System Prompt + Google Antigravity `SKILL.md`）與每日演練沙盒，並自動彙整發佈到 GitHub 專案 `LOHASTAIWAN/daily-ai-agent-ideas` 與 GitHub Pages 網站。

## 2. 雙時段期數編號規範
- 依當下台北時間自動判定時段：
  - `hour < 12` → `slot: "am"`、`publish_time: "08:00"`、`id: "YYYY-MM-DD-am"`（晨間版）
  - `hour >= 12` → `slot: "pm"`、`publish_time: "15:00"`、`id: "YYYY-MM-DD-pm"`（午後版）
- 同一日晨間版與午後版共 10 個案例須**完全不重複**（嚴格比對 `data/seen_cases.json`）。

## 3. 嚴格策展五大鐵律（缺一不可）
1. **真實落地＋強制出處與日期**：
   - 必須是真實發生之企業、機構、地方組織或獨立開發者已部署上線的 AI Agent 案例。
   - 必須附上經即時搜尋驗證之真實 `source.url`、`source.publisher`、`source.title` 與精確發布日期 `source.date`（`YYYY-MM-DD`）。嚴禁編造網址或假案例。
2. **跨社群超高討論度**：
   - 搜尋範圍涵蓋 **X (Twitter)、Reddit（如 `r/AI_Agents`、`r/LocalLLaMA`、`r/n8n`、`r/automation`、`r/ClaudeAI`）、Facebook、Instagram、Discord、Hacker News、GitHub** 與主流科技財經媒體。
   - 每個案例須標註至少 2 個社群平台與真實討論焦點（若有公開社群貼文 URL 務必附上）。
3. **跨國五城五業＋跨刊去重**：
   - 先讀取 `data/seen_cases.json`，嚴禁重複收錄已報導過的專案、同一來源 URL 或重複 `slug`。
   - 每刊 5 個案例必須來自 **5 個不同國家** 且涵蓋 **5 個不同產業**。
4. **「即插即用」雙重專業架構**：
   - `system_prompt`：繁體中文撰寫、結構完整（角色設定、核心任務、決策樹／演算法則、防呆／合規紅線、明確輸出格式），可直接複製貼入 Google AI Studio System instructions。
   - `skill_md`：含標準 YAML Frontmatter（`name`、`description`）、觸發時機、執行步驟、護欄規範、輸出模板與測試範例，可直接放入 `.agent/skills/<slug>/SKILL.md`。
   - `practice_drill`：附一段「直接貼上就能實測」的真實情境輸入資料（`sample_input`）與 3–4 條演練驗收檢核項目（`checklist`）。
5. **自動彙整驗證與發佈 GitHub**：
   - 將新期數加入 `data/editions.json` 最前方。
   - 執行 `python3 scripts/build_and_validate.py --touch` 驗證 Schema、URL、日期、去重，並自動產生 `editions/<id>.md`、`skills/<id>/<slug>/SKILL.md`、`data/seen_cases.json` 與更新 `README.md`。
   - 確認回傳碼為 `0` 後，執行 `git add`、`git commit`、`git push origin main`。

## 4. 標準自動化執行流程
1. 確認本機 Repo 目錄 `/home/antigravity/LOHASTAIWAN/daily-ai-agent-ideas`：若不存在則執行 `gh repo clone LOHASTAIWAN/daily-ai-agent-ideas /home/antigravity/LOHASTAIWAN/daily-ai-agent-ideas`，存在則執行 `git pull --rebase origin main`。
2. 讀取 `data/seen_cases.json` 與 `data/editions.json`（檢查今日目標時段 `(date, slot)` 是否已存在）。
3. 執行多組高覆蓋度 `google_search`（涵蓋美、歐、日、韓、台、星、澳等地區，與 X / Reddit / FB / IG / Discord / 官方新聞稿）。
4. 嚴選 5 個最高信噪比案例，依 `data/editions.json` Schema 寫入本期物件（含 `id`、`date`、`slot`、`publish_time`）。
5. 執行 `python3 scripts/build_and_validate.py --touch`，修復任何檢核錯誤直到 100% 通過。
6. 執行 `git add data/ editions/ skills/ README.md && git commit -m "feat(daily): publish <id> global AI Agent 5 cases" && git push origin main`。
7. 以繁體中文向使用者回報本期五國五業摘要、出處與線上網頁連結 `https://lohastaiwan.github.io/daily-ai-agent-ideas/?edition=<id>`。
