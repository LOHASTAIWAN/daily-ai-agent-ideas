#!/usr/bin/env python3
"""
Daily Global AI Agent Ideas — Automated Live Multi-Source Harvester + Gemini Synthesizer.

Runs on GitHub Actions twice daily at 08:00 (am) and 15:00 (pm) Asia/Taipei (UTC 00:00 & 07:00),
or manually via workflow_dispatch.

Architecture (Free-Tier Friendly & Zero-Hallucination):
1. Harvests fresh, real-world AI Agent deployment articles and community buzz live from:
   - Google News RSS across global, Taiwan, Japan/Korea, Europe/APAC, and social-media queries
   - Hacker News Algolia API (recent stories with points & comments)
2. Filters out previously published URLs from data/seen_cases.json.
3. Synthesizes 5 distinct countries x 5 distinct industries with Gemini (`gemini-3.5-flash-lite`
   with fallback chain), enforcing that every `source.url` MUST come verbatim from the live
   harvested dossier (zero invented URLs).
4. Validates strictly via scripts/build_and_validate.py before writing any files.
"""

from __future__ import annotations

import argparse
import email.utils
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EDITIONS_FILE = ROOT / "data" / "editions.json"
SEEN_FILE = ROOT / "data" / "seen_cases.json"
TAIPEI_TZ = timezone(timedelta(hours=8))

DEFAULT_MODELS = [
    m for m in [
        os.environ.get("GEMINI_MODEL", "").strip(),
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.5-flash",
    ]
    if m
]
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
SLOT_META = {
    "am": ("08:00", "晨間版"),
    "pm": ("15:00", "午後版"),
}
USER_AGENT = "Mozilla/5.0 (compatible; DailyAIAgentCurator/2.0; +https://github.com/LOHASTAIWAN/daily-ai-agent-ideas)"

NEWS_FEEDS = [
    ("Global-Industry", "https://news.google.com/rss/search?q=%22AI+agent%22+deployed+OR+launches+OR+pilot+hospital+OR+retail+OR+bank+OR+factory+OR+farm&hl=en-US&gl=US&ceid=US:en"),
    ("Taiwan-ZH", "https://news.google.com/rss/search?q=%22AI+Agent%22+%E5%B0%8E%E5%85%A5+OR+%E8%90%BD%E5%9C%B0+OR+%E6%A1%88%E4%BE%8B+OR+%E6%87%89%E7%94%A8&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ("Japan-Korea", "https://news.google.com/rss/search?q=%22AI+agent%22+(Japan+OR+Tokyo+OR+Korea+OR+Seoul)+(launches+OR+deploys+OR+retail+OR+telecom+OR+manufacturing)&hl=en-US&gl=US&ceid=US:en"),
    ("Europe-UK", "https://news.google.com/rss/search?q=%22AI+agent%22+(UK+OR+London+OR+Germany+OR+France+OR+Sweden+OR+Netherlands)+(deployed+OR+launched+OR+pilot)&hl=en-US&gl=US&ceid=US:en"),
    ("APAC-Americas", "https://news.google.com/rss/search?q=%22AI+agent%22+(Singapore+OR+Australia+OR+Canada+OR+India)+(deploys+OR+launches+OR+education+OR+logistics+OR+healthcare)&hl=en-US&gl=US&ceid=US:en"),
    ("Social-Buzz", "https://news.google.com/rss/search?q=%22AI+agent%22+(Reddit+OR+Discord+OR+Instagram+OR+Facebook+OR+X)+workflow+OR+viral+OR+business&hl=en-US&gl=US&ceid=US:en"),
]


def resolve_target_slot(now_taipei: datetime, raw_slot: str) -> str:
    val = (raw_slot or "").strip().lower()
    if val in SLOT_META:
        return val
    return "am" if now_taipei.hour < 12 else "pm"


def fetch_text(url: str, timeout: int = 18) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_rss_date(raw: str | None) -> str:
    if not raw:
        return datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(TAIPEI_TZ).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")


def load_seen_data() -> tuple[set[str], set[str], str]:
    if not SEEN_FILE.exists():
        return set(), set(), "（目前尚無歷史收錄）"
    data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    seen_urls = {str(c.get("source_url", "")).strip().lower() for c in cases}
    seen_slugs = {str(c.get("slug", "")).strip().lower() for c in cases}
    recent_summary = "\n".join(
        f"- [{c.get('edition_id', c['date'])}] {c['country']}・{c['city']} | {c['industry']} | {c['headline']} ({c['source_url']})"
        for c in cases[:45]
    )
    return seen_urls, seen_slugs, recent_summary


def harvest_live_candidates(seen_urls: set[str]) -> list[dict[str, str]]:
    """Harvest verified live news + community items balanced across global regions."""
    buckets: list[list[dict[str, str]]] = []
    used_urls: set[str] = set(seen_urls)
    used_titles: set[str] = set()

    for feed_name, feed_url in NEWS_FEEDS:
        bucket: list[dict[str, str]] = []
        try:
            xml_text = fetch_text(feed_url)
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                if not title or not link or not link.startswith("http"):
                    continue
                low_url = link.lower()
                low_title = title.lower()[:70]
                if low_url in used_urls or low_title in used_titles:
                    continue
                src_el = item.find("source")
                publisher = (src_el.text or "").strip() if src_el is not None else feed_name
                pub_date = parse_rss_date(item.findtext("pubDate"))
                used_urls.add(low_url)
                used_titles.add(low_title)
                bucket.append({
                    "channel": feed_name,
                    "title": title,
                    "publisher": publisher or feed_name,
                    "date": pub_date,
                    "url": link,
                })
                if len(bucket) >= 12:
                    break
            bucket.sort(key=lambda x: x["date"], reverse=True)
            if bucket:
                buckets.append(bucket)
        except Exception as exc:
            print(f"⚠️ Feed {feed_name} skipped: {exc}", file=sys.stderr)

    # Hacker News live stories (high signal community discussion)
    hn_bucket: list[dict[str, str]] = []
    try:
        hn_url = "https://hn.algolia.com/api/v1/search_by_date?query=%22AI+agent%22&tags=story&hitsPerPage=15"
        hn_data = json.loads(fetch_text(hn_url))
        for hit in hn_data.get("hits", []):
            title = (hit.get("title") or "").strip()
            story_url = (hit.get("url") or "").strip() or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
            if not title or story_url.lower() in used_urls:
                continue
            created = str(hit.get("created_at", ""))[:10] or datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
            points = hit.get("points") or 0
            comments = hit.get("num_comments") or 0
            used_urls.add(story_url.lower())
            hn_bucket.append({
                "channel": "HackerNews",
                "title": f"{title} (HN {points} pts / {comments} comments)",
                "publisher": "Hacker News / Linked Source",
                "date": created,
                "url": story_url,
            })
        if hn_bucket:
            buckets.append(hn_bucket)
    except Exception as exc:
        print(f"⚠️ HN Algolia skipped: {exc}", file=sys.stderr)

    # Round-robin interleave across all regional & social buckets for guaranteed country diversity
    candidates: list[dict[str, str]] = []
    max_len = max((len(b) for b in buckets), default=0)
    for i in range(max_len):
        for b in buckets:
            if i < len(b):
                candidates.append(b[i])
                if len(candidates) >= 65:
                    return candidates
    return candidates


def build_prompt(today_str: str, slot: str, seen_text: str, candidates: list[dict[str, str]]) -> str:
    pub_time, slot_label = SLOT_META[slot]
    edition_id = f"{today_str}-{slot}"
    dossier_lines = [
        f"[{idx}] ({c['channel']}) {c['date']} | {c['publisher']} | {c['title']}\n    URL: {c['url']}"
        for idx, c in enumerate(candidates, start=1)
    ]
    dossier_text = "\n".join(dossier_lines)

    return f"""你是「全球每日 AI Agent 實戰創意點子策展總編」。本期為台北時間 {today_str} {pub_time} {slot_label}（期數編號 `{edition_id}`）。

請嚴格從下方「即時採集的全球真實新聞與社群情報清單」中，挑選出最具有跨領域實戰啟發性與社群高討論度的 **5 個不同國家／城市 × 5 個不同產業** 真實 AI Agent 落地案例。

### 即時採集之全球真實情報清單（所有 `source.url` 與 `source.date` 必須 100% 逐字取自下方清單，嚴禁自行編造網址！）
{dossier_text}

### 嚴格策展規則（違反任何一條將自動退件）
1. **100% 真實可驗證出處**：每案的 `source.url`、`source.date`（YYYY-MM-DD）與 `source.publisher` 必須逐字對應上方清單中的真實條目；`additional_sources` 若有也必須取自上方清單（否則留空陣列 `[]`）；`social_buzz.discussion_url` 若無對應真實 URL 請留空字串 `""`。
2. **嚴格跨國五城五業**：本期 5 個案例必須來自 **5 個完全不同國家**（例如台灣、日本、韓國、美國、英國、德國、新加坡、法國、加拿大、澳洲、印度、瑞典等）且涵蓋 **5 個完全不同產業**（如餐飲、醫療、製造、金融、零售、農業、教育、物流、能源、電信、法務、一人創業等）。
3. **嚴格跨刊去重**：不可與下方近期已收錄案例重複（相同專案、相同 URL、相同 slug 均禁止）：
{seen_text}
4. **跨社群熱議標註**：`social_buzz.platforms` 必須從 `["X", "Reddit", "Facebook", "Instagram", "Discord", "Threads", "GitHub", "YouTube", "Hacker News"]` 選出至少 2 個平台，並具體寫出該案例在社群引發討論的核心痛點與避坑焦點。
5. **「即插即用」雙重架構（繁體中文高水準專業撰寫）**：
   - `slug`：唯一全小寫英數字與連字號識別碼（含日期短碼或國家前綴，例如 `tw-mfg-semantic-agent-1230`），長度 6–50 字元。
   - `system_prompt`：完整繁體中文 Google AI Studio System Prompt（須包含 `# Role:`、`## 1. 核心任務`、`## 2. 決策邏輯與安全護欄`、`## 3. 輸出格式`）。
   - `skill_md`：完整標準 Google Antigravity `SKILL.md`，開頭必須為合法 YAML frontmatter（`---\\nname: <與slug完全一致>\\ndescription: ...\\n---\\n`），接著包含適用時機、執行步驟、安全紅線與標準輸出格式。
   - `practice_drill`：包含具體場景標題 `scenario_title`、可直接複製測試的真實感模擬資料 `sample_input`，以及 3 條具體可驗收的 `checklist`。

請僅輸出符合以下 Schema 的純 JSON 物件：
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
      "slug": "country-topic-agent",
      "country": "國家名稱",
      "city": "城市名稱",
      "flag": "🇹🇼",
      "industry": "產業名稱",
      "role_title": "行業角色名稱",
      "headline": "一句話落地核心亮點",
      "role_background": "角色與真實專案背景描述（100-180字）",
      "pain_point": "核心營運痛點（80-140字）",
      "implementation": "具體 AI Agent 架構與落地做法（100-180字）",
      "impact_metric": "真實來源揭露之量化成效或落地里程碑",
      "source": {{
        "title": "真實文章標題",
        "publisher": "媒體或官方名稱",
        "date": "YYYY-MM-DD",
        "url": "https://..."
      }},
      "additional_sources": [],
      "social_buzz": {{
        "platforms": ["X", "Reddit", "Discord"],
        "heat_level": "高",
        "summary": "社群媒體熱議焦點與實戰反思",
        "discussion_url": ""
      }},
      "system_prompt": "# Role: ...",
      "skill_md": "---\\nname: country-topic-agent\\ndescription: ...\\n---\\n# ...",
      "practice_drill": {{
        "scenario_title": "實作情境名稱",
        "sample_input": "可直接貼入測試的完整模擬輸入資料",
        "checklist": ["驗收項目1", "驗收項目2", "驗收項目3"]
      }}
    }}
  ]
}}
"""


def call_gemini(prompt: str, model: str) -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 16384,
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
    parts = data["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts).strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text[:-3].strip()
    return json.loads(text)


def verify_urls_grounded(edition: dict[str, Any], allowed_urls: set[str]) -> list[str]:
    errs: list[str] = []
    for idx, c in enumerate(edition.get("cases", [])):
        u = str(c.get("source", {}).get("url", "")).strip()
        if u not in allowed_urls:
            errs.append(f"cases[{idx}].source.url not found in live harvested dossier: {u}")
    return errs


def normalize_edition_fields(edition: dict[str, Any], allowed_urls: set[str], today_str: str) -> None:
    """Clean minor formatting quirks (e.g. string items in additional_sources) without inventing facts."""
    for case in edition.get("cases", []):
        if not isinstance(case, dict):
            continue
        raw_add = case.get("additional_sources", [])
        clean_add: list[dict[str, str]] = []
        if isinstance(raw_add, list):
            for entry in raw_add:
                if isinstance(entry, dict) and str(entry.get("url", "")).strip() in allowed_urls:
                    clean_add.append({
                        "title": str(entry.get("title") or "延伸佐證來源"),
                        "publisher": str(entry.get("publisher") or "延伸閱讀"),
                        "date": str(entry.get("date") or today_str),
                        "url": str(entry["url"]).strip(),
                    })
                elif isinstance(entry, str) and entry.strip() in allowed_urls:
                    clean_add.append({
                        "title": "延伸佐證來源",
                        "publisher": "延伸閱讀",
                        "date": today_str,
                        "url": entry.strip(),
                    })
        case["additional_sources"] = clean_add
        buzz = case.get("social_buzz")
        if isinstance(buzz, dict):
            durl = str(buzz.get("discussion_url", "")).strip()
            if durl and durl not in allowed_urls:
                buzz["discussion_url"] = ""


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
        print(f"::warning::GEMINI_API_KEY secret is not configured yet. Skipping live fetch for {edition_id}.")
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py")])

    seen_urls, _seen_slugs, seen_text = load_seen_data()
    print(f"🌐 Harvesting live global AI Agent news & social feeds for {edition_id} ({pub_time} {slot_label})...")
    candidates = harvest_live_candidates(seen_urls)
    if len(candidates) < 10:
        print(f"❌ Insufficient live candidates harvested ({len(candidates)}).", file=sys.stderr)
        return 1
    print(f"📥 Harvested {len(candidates)} fresh verified candidate URLs.")
    allowed_urls = {c["url"] for c in candidates}

    sys.path.insert(0, str(ROOT / "scripts"))
    import build_and_validate  # noqa: E402

    base_prompt = build_prompt(today_str, slot, seen_text, candidates)
    last_err = ""
    for model in dict.fromkeys(DEFAULT_MODELS):
        feedback_suffix = ""
        for attempt in (1, 2):
            try:
                print(f"🤖 Synthesizing {edition_id} via {model} (attempt {attempt}, grounded on {len(candidates)} live URLs)...")
                new_edition = call_gemini(base_prompt + feedback_suffix, model)
                new_edition["id"] = edition_id
                new_edition["date"] = today_str
                new_edition["slot"] = slot
                new_edition["publish_time"] = pub_time
                normalize_edition_fields(new_edition, allowed_urls, today_str)

                candidate_payload = {
                    **payload,
                    "editions": [new_edition, *payload["editions"]],
                }
                errors = build_and_validate.validate_editions(candidate_payload)
                errors.extend(verify_urls_grounded(new_edition, allowed_urls))
                if errors:
                    last_err = "; ".join(errors)
                    print(f"⚠️ Model {model} (attempt {attempt}) failed validation: {last_err}", file=sys.stderr)
                    feedback_suffix = (
                        f"\n\n### 上一次輸出驗證失敗，請修正以下所有錯誤後重新輸出完整 JSON：\n- "
                        + "\n- ".join(errors)
                        + "\n提醒：5 個案例必須是 5 個完全不同的國家且 5 個完全不同的產業，每個 source.url 必須逐字取自情報清單。"
                    )
                    continue

                if args.dry_run:
                    summary = ", ".join(f"{c['flag']}{c['country']}({c['industry']})" for c in new_edition["cases"])
                    print(f"✅ Dry-run succeeded for {edition_id} via {model}: {summary}")
                    return 0

                EDITIONS_FILE.write_text(json.dumps(candidate_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return subprocess.call([sys.executable, str(ROOT / "scripts" / "build_and_validate.py"), "--touch"])
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")[:260].replace("\n", " ")
                last_err = f"HTTP {exc.code}: {err_body}"
                print(f"⚠️ Model {model} failed: {last_err}", file=sys.stderr)
                break
            except (urllib.error.URLError, json.JSONDecodeError, KeyError, TimeoutError, TypeError) as exc:
                last_err = str(exc)
                print(f"⚠️ Model {model} (attempt {attempt}) failed: {exc}", file=sys.stderr)
                feedback_suffix = f"\n\n### 上一次輸出格式錯誤（{exc}），請確保輸出嚴格合法之單一 JSON 物件。"

    print(f"❌ All models failed to produce a valid edition for {edition_id}: {last_err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
