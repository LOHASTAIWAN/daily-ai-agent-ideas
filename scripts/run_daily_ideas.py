#!/usr/bin/env python3
"""
Daily Global AI Agent Ideas — Automated Gemini + Google Search Grounding Engine.

Runs on GitHub Actions twice daily at 08:00 (am) and 15:00 (pm) Asia/Taipei (UTC 00:00 & 07:00),
or manually via workflow_dispatch.
If the target (date, slot) edition already exists in data/editions.json, exits cleanly without duplicating.
"""

from __future__ import annotations

import argparse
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

DEFAULT_MODELS = [
    os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
    "gemini-2.5-pro",
]
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
SLOT_META = {
    "am": ("08:00", "晨間版"),
    "pm": ("15:00", "午後版"),
}


def resolve_target_slot(now_taipei: datetime, raw_slot: str) -> str:
    val = (raw_slot or "").strip().lower()
    if val in SLOT_META:
        return val
    return "am" if now_taipei.hour < 12 else "pm"


def load_seen_summary() -> str:
    if not SEEN_FILE.exists():
        return "（目前尚無歷史收錄）"
    data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    recent = data.get("cases", [])[:45]
    return "\n".join(
        f"- [{c.get('edition_id', c['date'])}] {c['country']}・{c['city']} | {c['industry']} | {c['headline']} ({c['source_url']})"
        for c in recent
    )


def build_prompt(today_str: str, slot: str, seen_text: str) -> str:
    pub_time, slot_label = SLOT_META[slot]
    edition_id = f"{today_str}-{slot}"
    return f"""你是「全球每日 AI Agent 實戰創意點子策展總編」。本期為台北時間 {today_str} {pub_time} {slot_label}（期數編號 `{edition_id}`）。
請使用 Google Search Grounding 窮盡搜尋全球最新真實發生的 AI Agent 跨領域落地案例（須在 X / Reddit / Facebook / Instagram / Discord 等社群媒體有超高討論度），嚴選 **5 個不同國家／城市 × 5 個不同產業** 的真實落地案例。

嚴格規定（缺一不可）：
1. 每個案例必須是真實企業、醫療機構、地方服務、工廠或獨立開發者已上線落地的 AI Agent 專案，附上真實可驗證的原始網址 `source.url`、`source.publisher` 與精確發布日期 `source.date`（YYYY-MM-DD）。嚴禁捏造網址或假案例。
2. 每個案例必須附上跨社群媒體（從 X、Reddit、Facebook、Instagram、Discord、Threads、GitHub 中至少列出 2 個）的真實討論焦點摘要與熱度。
3. 不可與以下近期（含今日較早時段）已收錄案例重複（相同專案、相同 URL、相同 slug 均禁止）：
{seen_text}
4. 每個案例必須提供完整「即插即用」雙重架構：
   - `system_prompt`：繁體中文撰寫、專業精緻、可直接貼入 Google AI Studio 的完整 System Prompt（含 Role、核心任務、決策樹／演算法則、合規／安全護欄、明確輸出格式）。
   - `skill_md`：含標準 YAML frontmatter (`name`, `description`) 的 Google Antigravity `SKILL.md`。
   - `practice_drill`：包含一段可直接複製貼入實測的真實模擬輸入 `sample_input` 與至少 3 條驗收 `checklist`。

請僅輸出符合以下 Schema 的純 JSON 物件（不要任何額外文字）：
{{
  "id": "{edition_id}",
  "date": "{today_str}",
  "slot": "{slot}",
  "publish_time": "{pub_time}",
  "title": "跨國五城五業實戰精選（{slot_label}）：...",
  "summary": "本期（{today_str} {pub_time} {slot_label}）為您嚴選來自...的 5 個真實 AI Agent 跨領域落地案例，橫跨...",
  "practice_recommendation": "建議本時段優先演練【案例 X】或【案例 Y】，直接代入...",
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
      "pain_point": "核心營運痛點",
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
      "skill_md": "---\\nname: lowercase-hyphen-slug\\ndescription: ...\\n---\\n# ...",
      "practice_drill": {{
        "scenario_title": "實作情境名稱",
        "sample_input": "可直接貼入測試的完整模擬輸入資料",
        "checklist": ["驗收項目1", "驗收項目2", "驗收項目3"]
      }}
    }}
  ]
}}
"""


def call_gemini(prompt: str, model: str) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {
            "temperature": 0.35,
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
    parser = argparse.ArgumentParser(description="Daily Global AI Agent Ideas twice-daily automation runner")
    parser.add_argument("--self-test", action="store_true", help="Validate existing dataset & build artifacts only")
    parser.add_argument("--dry-run", action="store_true", help="Generate and validate in memory without modifying repo files")
    parser.add_argument("--slot", default="", help="Override slot: am (08:00), pm (15:00), or auto")
    args = parser.parse_args()

    if args.self_test:
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    now_taipei = datetime.now(TAIPEI_TZ)
    today_str = (os.environ.get("TARGET_DATE") or "").strip() or now_taipei.strftime("%Y-%m-%d")
    slot = resolve_target_slot(now_taipei, args.slot or os.environ.get("TARGET_SLOT", "auto"))
    pub_time, slot_label = SLOT_META[slot]
    edition_id = f"{today_str}-{slot}"

    payload = json.loads(EDITIONS_FILE.read_text(encoding="utf-8"))
    if any(
        e.get("date") == today_str and (e.get("slot") or "am") == slot
        for e in payload.get("editions", [])
    ):
        print(f"ℹ️ Edition {edition_id} ({slot_label}) already exists. Running build_and_validate.py only.")
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    if not API_KEY:
        print(f"::warning::GEMINI_API_KEY secret is not configured yet. Skipping live Gemini fetch for {edition_id}.")
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    sys.path.insert(0, str(ROOT / "scripts"))
    import build_and_validate  # noqa: E402

    prompt = build_prompt(today_str, slot, load_seen_summary())
    last_err = ""
    for model in dict.fromkeys(DEFAULT_MODELS):
        try:
            print(f"🔎 Generating {edition_id} ({pub_time} {slot_label}) via {model} + Google Search Grounding...")
            new_edition = call_gemini(prompt, model)
            new_edition["id"] = edition_id
            new_edition["date"] = today_str
            new_edition["slot"] = slot
            new_edition["publish_time"] = pub_time

            candidate_payload = {
                **payload,
                "editions": [new_edition, *payload["editions"]],
            }
            errors = build_and_validate.validate_editions(candidate_payload)
            if errors:
                last_err = "; ".join(errors)
                print(f"⚠️ Model {model} output failed validation: {last_err}", file=sys.stderr)
                continue

            if args.dry_run:
                print(f"✅ Dry-run succeeded for {edition_id} with {len(new_edition['cases'])} validated cases.")
                return 0

            EDITIONS_FILE.write_text(json.dumps(candidate_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py"), "--touch"])
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, TimeoutError) as exc:
            last_err = str(exc)
            print(f"⚠️ Model {model} failed: {exc}", file=sys.stderr)

    print(f"❌ All models failed to produce a valid edition for {edition_id}: {last_err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
