#!/usr/bin/env python3
"""
Optional backup / GitHub Actions runner using Gemini API with Google Search Grounding.
Primary daily 08:00 Asia/Taipei updates run via Antigravity Cloud Cron Trigger (no API key needed).
If GEMINI_API_KEY is configured in GitHub Secrets, this script can also generate a new edition on demand.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITIONS_FILE = ROOT / "data" / "editions.json"
SEEN_FILE = ROOT / "data" / "seen_cases.json"
TAIPEI_TZ = timezone(timedelta(hours=8))

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()


def load_seen_summary() -> str:
    if not SEEN_FILE.exists():
        return "（目前尚無歷史收錄）"
    data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    recent = data.get("cases", [])[:25]
    return "\n".join(
        f"- [{c['date']}] {c['country']}・{c['city']} | {c['industry']} | {c['headline']} ({c['source_url']})"
        for c in recent
    )


def build_prompt(today_str: str, seen_text: str) -> str:
    return f"""你是「全球每日 AI Agent 實戰創意點子策展總編」。今天是台北時間 {today_str}。
請使用 Google Search Grounding 窮盡搜尋全球真實發生的 AI Agent 跨領域落地案例（須在 X / Reddit / Facebook / Instagram / Discord 等社群有高度討論度），精選出 **5 個不同國家／城市 × 5 個不同產業** 的真實案例。

嚴格規定：
1. 每個案例必須是真實企業、組織或開發者已落地的 AI Agent 案例，附上真實可驗證的原始網址 `source.url` 與發布日期 `source.date`（YYYY-MM-DD），絕不捏造網址或數據。
2. 不可與以下近期已收錄案例重複：
{seen_text}
3. 每個案例必須提供完整「即插即用」雙重架構：
   - `system_prompt`：可直接貼入 Google AI Studio 的繁體中文專業 System Prompt（含角色、任務、決策規則、防呆護欄、輸出格式）。
   - `skill_md`：含完整 YAML frontmatter (`name`, `description`) 的 Google Antigravity `SKILL.md`。
   - `practice_drill`：包含一段可直接複製測試的真實模擬輸入 `sample_input` 與至少 3 條 `checklist`。

請僅輸出符合以下結構的純 JSON 物件（不要加上 markdown code fence 之外的說明文字）：
{{
  "date": "{today_str}",
  "title": "跨國五城五業實戰精選：...",
  "summary": "今日為您精選來自...的 5 個真實 AI Agent 跨領域落地案例，橫跨...",
  "practice_recommendation": "建議今天挑選案例...，直接代入...",
  "cases": [
    {{
      "slug": "lowercase-hyphen-slug",
      "country": "國家名稱",
      "city": "城市名稱",
      "flag": "🇹🇼",
      "industry": "產業名稱",
      "role_title": "行業角色名稱",
      "headline": "一句話落地核心亮點",
      "role_background": "角色與真實專案背景描述",
      "pain_point": "核心痛點",
      "implementation": "具體 AI Agent 架構與落地做法",
      "impact_metric": "真實來源揭露之量化成效",
      "source": {{
        "title": "真實文章或公告標題",
        "publisher": "媒體或官方名稱",
        "date": "YYYY-MM-DD",
        "url": "https://..."
      }},
      "additional_sources": [],
      "social_buzz": {{
        "platforms": ["X", "Reddit", "Discord"],
        "heat_level": "極高",
        "summary": "在各社群媒體引發熱烈討論的焦點與實戰回饋",
        "discussion_url": ""
      }},
      "system_prompt": "# Role: ...",
      "skill_md": "---\\nname: ...\\ndescription: ...\\n---\\n# ...",
      "practice_drill": {{
        "scenario_title": "實作情境名稱",
        "sample_input": "可直接貼入測試的完整模擬輸入資料",
        "checklist": ["驗收項目1", "驗收項目2", "驗收項目3"]
      }}
    }}
  ]
}}
"""


def call_gemini(prompt: str) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text[:-3].strip()
    return json.loads(text)


def main() -> int:
    today_str = os.environ.get("TARGET_DATE") or datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
    payload = json.loads(EDITIONS_FILE.read_text(encoding="utf-8"))
    if any(e["date"] == today_str for e in payload.get("editions", [])):
        print(f"ℹ️ Edition {today_str} already exists. Running build_and_validate.py only.")
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    if not API_KEY:
        print("ℹ️ GEMINI_API_KEY not set; skipping Gemini backup run (primary automation uses Antigravity Daily Trigger).")
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    print(f"🔎 Generating daily AI Agent edition for {today_str} via {MODEL} + Google Search Grounding...")
    new_edition = call_gemini(build_prompt(today_str, load_seen_summary()))
    new_edition["date"] = today_str
    payload["editions"].insert(0, new_edition)
    EDITIONS_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rc = subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])
    if rc != 0:
        print("❌ Generated edition failed validation.", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
