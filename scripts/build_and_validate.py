#!/usr/bin/env python3
"""
Deterministic validation, deduplication, and artifact generator for daily-ai-agent-ideas.

Supports twice-daily publishing (08:00 AM 晨間版 & 15:00 PM 午後版, Asia/Taipei).
Reads data/editions.json, validates every edition & case against strict quality rules,
updates data/seen_cases.json, generates editions/<id>.md, exports plug-and-play
skills/<id>/<slug>/SKILL.md files, and refreshes README.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
EDITIONS_FILE = DATA_DIR / "editions.json"
SEEN_FILE = DATA_DIR / "seen_cases.json"
EDITIONS_MD_DIR = ROOT / "editions"
SKILLS_DIR = ROOT / "skills"
README_FILE = ROOT / "README.md"

REPO_SLUG = "LOHASTAIWAN/daily-ai-agent-ideas"
SITE_URL = "https://lohastaiwan.github.io/daily-ai-agent-ideas/"
TAIPEI_TZ = timezone(timedelta(hours=8))

FORBIDDEN_DOMAINS = (
    "example.com",
    "example.org",
    "localhost",
    "127.0.0.1",
    "placeholder.com",
)
VALID_PLATFORMS = {"X", "Reddit", "Facebook", "Instagram", "Discord", "Threads", "GitHub", "YouTube", "Hacker News"}
VALID_SLOTS = {"am": ("08:00", "晨間版"), "pm": ("15:00", "午後版")}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EDITION_ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:-(?:am|pm))?$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}$")


def sha256_short(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:16]


def normalize_edition_meta(ed: dict[str, Any]) -> tuple[str, str, str, str]:
    """Returns (edition_id, slot, publish_time, slot_label)."""
    date_str = str(ed.get("date", "")).strip()
    slot = str(ed.get("slot", "am")).strip().lower() or "am"
    default_time, slot_label = VALID_SLOTS.get(slot, ("08:00", "晨間版"))
    publish_time = str(ed.get("publish_time", "")).strip() or default_time
    ed_id = str(ed.get("id", "")).strip() or (f"{date_str}-{slot}" if slot == "pm" else date_str)
    return ed_id, slot, publish_time, slot_label


def validate_url(url: str, ctx: str, errors: list[str]) -> None:
    if not isinstance(url, str) or not (url.startswith("https://") or url.startswith("http://")):
        errors.append(f"{ctx}: invalid URL '{url}' (must start with http:// or https://)")
        return
    lower = url.lower()
    for bad in FORBIDDEN_DOMAINS:
        if bad in lower:
            errors.append(f"{ctx}: forbidden placeholder domain in '{url}'")


def validate_editions(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict) or "editions" not in payload or not isinstance(payload["editions"], list):
        return ["Root JSON must be an object containing an 'editions' array."]

    seen_ids: set[str] = set()
    seen_date_slots: set[tuple[str, str]] = set()
    seen_slugs: set[str] = set()

    for idx, ed in enumerate(payload["editions"]):
        prefix = f"editions[{idx}]"
        ed_date = str(ed.get("date", "")).strip()
        if not DATE_RE.match(ed_date):
            errors.append(f"{prefix}: invalid edition date '{ed_date}' (expected YYYY-MM-DD)")

        ed_id, slot, _pub_time, _slot_label = normalize_edition_meta(ed)
        if slot not in VALID_SLOTS:
            errors.append(f"{prefix}: invalid slot '{slot}' (expected 'am' or 'pm')")
        if not EDITION_ID_RE.match(ed_id):
            errors.append(f"{prefix}: invalid edition id '{ed_id}' (expected YYYY-MM-DD or YYYY-MM-DD-am/pm)")

        if ed_id in seen_ids:
            errors.append(f"{prefix}: duplicate edition id '{ed_id}'")
        else:
            seen_ids.add(ed_id)

        date_slot = (ed_date, slot)
        if date_slot in seen_date_slots:
            errors.append(f"{prefix}: duplicate edition for date='{ed_date}' slot='{slot}'")
        else:
            seen_date_slots.add(date_slot)

        for field in ("title", "summary", "practice_recommendation"):
            if not str(ed.get(field, "")).strip():
                errors.append(f"{prefix}: missing non-empty '{field}'")

        cases = ed.get("cases", [])
        if not isinstance(cases, list) or len(cases) != 5:
            errors.append(f"{prefix} ({ed_id}): must contain exactly 5 cases, got {len(cases) if isinstance(cases, list) else 'non-list'}")
            continue

        countries: set[str] = set()
        industries: set[str] = set()

        for c_idx, case in enumerate(cases):
            cp = f"{prefix}.cases[{c_idx}]"
            slug = str(case.get("slug", "")).strip()
            if not SLUG_RE.match(slug):
                errors.append(f"{cp}: invalid slug '{slug}' (lowercase letters, digits, hyphens)")
            elif slug in seen_slugs:
                errors.append(f"{cp}: duplicate slug '{slug}' across editions")
            else:
                seen_slugs.add(slug)

            country = str(case.get("country", "")).strip()
            industry = str(case.get("industry", "")).strip()
            if not country:
                errors.append(f"{cp}: missing country")
            elif country in countries:
                errors.append(f"{cp}: duplicate country '{country}' in edition {ed_id}")
            else:
                countries.add(country)

            if not industry:
                errors.append(f"{cp}: missing industry")
            elif industry in industries:
                errors.append(f"{cp}: duplicate industry '{industry}' in edition {ed_id}")
            else:
                industries.add(industry)

            for req in (
                "city",
                "flag",
                "headline",
                "role_title",
                "role_background",
                "pain_point",
                "implementation",
                "impact_metric",
                "system_prompt",
                "skill_md",
            ):
                if not str(case.get(req, "")).strip():
                    errors.append(f"{cp}: missing '{req}'")

            src = case.get("source", {})
            if not isinstance(src, dict):
                errors.append(f"{cp}: 'source' must be an object")
            else:
                if not str(src.get("title", "")).strip():
                    errors.append(f"{cp}.source: missing title")
                if not str(src.get("publisher", "")).strip():
                    errors.append(f"{cp}.source: missing publisher")
                sdate = str(src.get("date", "")).strip()
                if not DATE_RE.match(sdate):
                    errors.append(f"{cp}.source: invalid date '{sdate}' (expected YYYY-MM-DD)")
                validate_url(str(src.get("url", "")), f"{cp}.source.url", errors)

            for a_idx, asrc in enumerate(case.get("additional_sources", [])):
                if not isinstance(asrc, dict):
                    errors.append(f"{cp}.additional_sources[{a_idx}]: must be an object")
                    continue
                validate_url(str(asrc.get("url", "")), f"{cp}.additional_sources[{a_idx}].url", errors)

            buzz = case.get("social_buzz", {})
            if not isinstance(buzz, dict):
                errors.append(f"{cp}: 'social_buzz' must be an object")
            else:
                platforms = buzz.get("platforms", [])
                if not isinstance(platforms, list) or len(platforms) < 2:
                    errors.append(f"{cp}.social_buzz: must list at least 2 social platforms")
                else:
                    for p in platforms:
                        if p not in VALID_PLATFORMS:
                            errors.append(f"{cp}.social_buzz: unsupported platform '{p}'")
                if not str(buzz.get("summary", "")).strip():
                    errors.append(f"{cp}.social_buzz: missing summary")
                if buzz.get("discussion_url"):
                    validate_url(str(buzz["discussion_url"]), f"{cp}.social_buzz.discussion_url", errors)

            skill_md = str(case.get("skill_md", ""))
            if not skill_md.startswith("---\n") or "name:" not in skill_md or "description:" not in skill_md:
                errors.append(f"{cp}: skill_md must include valid YAML frontmatter with 'name' and 'description'")

            drill = case.get("practice_drill", {})
            if not isinstance(drill, dict):
                errors.append(f"{cp}: 'practice_drill' must be an object")
            else:
                if not str(drill.get("sample_input", "")).strip():
                    errors.append(f"{cp}.practice_drill: missing sample_input")
                checklist = drill.get("checklist", [])
                if not isinstance(checklist, list) or len(checklist) < 2:
                    errors.append(f"{cp}.practice_drill: checklist must have at least 2 items")

    return errors


def render_edition_markdown(ed: dict[str, Any]) -> str:
    lines: list[str] = []
    ed_date = ed["date"]
    ed_id, _slot, pub_time, slot_label = normalize_edition_meta(ed)
    lines.append(f"# 🌐 每日全球 AI Agent 實戰點子｜{ed_date} {pub_time} {slot_label}")
    lines.append("")
    lines.append(f"> **{ed['title']}**")
    lines.append(f"> - 線上互動演練網頁：[{SITE_URL}?edition={ed_id}]({SITE_URL}?edition={ed_id})")
    lines.append(f"> - 本期 Antigravity 技能包目錄：[`skills/{ed_id}/`](../skills/{ed_id}/)")
    lines.append("")
    lines.append(f"## 📌 本期重點摘要（{ed_date} {pub_time} {slot_label}）")
    lines.append("")
    lines.append(f"- **跨國五城五業精選**：{ed['summary']}")
    lines.append("- **「即插即用」雙重架構**：每個案例皆附上完整系統提示詞（System Prompt，適用 Google AI Studio）與標準 Google Antigravity 專案技能（`SKILL.md`），可直接複製或安裝進行每日實作演練。")
    lines.append(f"- **本期實作建議**：{ed['practice_recommendation']}")
    lines.append("")
    lines.append("---")
    lines.append("")

    for i, c in enumerate(ed["cases"], start=1):
        src = c["source"]
        buzz = c["social_buzz"]
        drill = c["practice_drill"]
        skill_rel = f"../skills/{ed_id}/{c['slug']}/SKILL.md"
        lines.append(f"## {i}. {c['flag']} {c['country']}・{c['city']}｜{c['role_title']}（{c['headline']}）")
        lines.append("")
        lines.append(f"- **產業領域**：`{c['industry']}`")
        lines.append(f"- **真實落地出處與日期**：[{src['title']}]({src['url']}) — *{src['publisher']}*（發布日期：`{src['date']}`）")
        if c.get("additional_sources"):
            extras = " ｜ ".join(
                f"[{a['title']}]({a['url']})（{a.get('date', '')}）" for a in c["additional_sources"]
            )
            lines.append(f"- **延伸佐證來源**：{extras}")
        platforms_str = " / ".join(buzz["platforms"])
        buzz_line = f"- **跨社群熱議焦點（{platforms_str}）**：{buzz['summary']}"
        if buzz.get("discussion_url"):
            buzz_line += f"（[社群實況討論連結]({buzz['discussion_url']})）"
        lines.append(buzz_line)
        lines.append(f"- **實測量化成效**：{c['impact_metric']}")
        lines.append(f"- **Antigravity 技能檔案**：[`skills/{ed_id}/{c['slug']}/SKILL.md`]({skill_rel})")
        lines.append("")
        lines.append("### 角色與背景")
        lines.append(c["role_background"])
        lines.append("")
        lines.append("### 核心痛點與具體落地做法")
        lines.append(f"- **痛點**：{c['pain_point']}")
        lines.append(f"- **做法**：{c['implementation']}")
        lines.append("")
        lines.append("### 🧩 系統提示詞（Google AI Studio System Prompt）")
        lines.append("")
        lines.append("```markdown")
        lines.append(c["system_prompt"].strip())
        lines.append("```")
        lines.append("")
        lines.append("### 🛠️ 每日實作演練（可直接貼入測試）")
        lines.append("")
        lines.append("```text")
        lines.append(drill["sample_input"].strip())
        lines.append("```")
        lines.append("")
        lines.append("**驗收檢核清單**：")
        for item in drill["checklist"]:
            lines.append(f"- [ ] {item}")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_readme(editions: list[dict[str, Any]], updated_at: str) -> str:
    total_editions = len(editions)
    total_cases = sum(len(e["cases"]) for e in editions)
    all_countries = sorted({c["country"] for e in editions for c in e["cases"]})
    all_industries = sorted({c["industry"] for e in editions for c in e["cases"]})

    lines: list[str] = [
        "# 🌐 全球每日 AI Agent 實戰創意點子庫（Daily Global AI Agent Ideas）",
        "",
        f"> **線上互動策展與每日實作演練站**：[{SITE_URL}]({SITE_URL})  ",
        "> **自動排程時間**：每日上午 **08:00（晨間版）** 與下午 **15:00（午後版，Asia/Taipei GMT+8）** 一日兩刊全自動搜尋全球真實落地案例、驗證社群熱度、產出即插即用 `SKILL.md` 並推送更新本網站。",
        "",
        "## 🎯 五大核心策展鐵律",
        "",
        "1. **100% 真實落地可驗證**：每個案例皆為真實發生之跨領域 AI Agent 專案，強制註明**原始媒體／官方出處網址與發布日期**，零虛構、零腦補。",
        "2. **跨社群超高討論度**：窮盡搜尋 **X (Twitter)、Reddit、Facebook、Instagram、Discord** 等社群實戰討論，萃取真實營運眉角與避坑指南。",
        "3. **跨國五城五業每日雙刊**：上午 08:00 與下午 15:00 各嚴選 **5 個不同國家／城市 × 5 個不同產業**（一日共 10 案且跨刊嚴格去重）。",
        "4. **「即插即用」雙重架構**：每個案例同步附帶完整 **System Prompt（Google AI Studio）** 與標準 **Google Antigravity 專案技能（`SKILL.md`）**，可直接複製或一鍵下載安裝。",
        "5. **全自動彙整發佈與實作演練**：每次更新自動歸檔於 `editions/<edition-id>.md`、`skills/<edition-id>/<slug>/SKILL.md` 與 `data/editions.json`，並同步驅動 GitHub Pages 互動演練網頁與打卡追蹤器。",
        "",
        "## 📊 累積策展統計",
        "",
        f"- **已發佈期數**：`{total_editions}` 期",
        f"- **已收錄真實實戰案例**：`{total_cases}` 個（每個皆含獨立 `SKILL.md`）",
        f"- **已涵蓋國家／地區（{len(all_countries)}）**：{'、'.join(all_countries)}",
        f"- **已涵蓋產業（{len(all_industries)}）**：{'、'.join(all_industries)}",
        f"- **最後資料更新時間**：`{updated_at}`",
        "",
        "## 🗂️ 每日實戰期刊總覽（08:00 晨間版 × 15:00 午後版）",
        "",
        "| 日期／時段 | 期數主題 | 涵蓋五國五業 | Markdown 戰報 | 技能包目錄 |",
        "| --- | --- | --- | --- | --- |",
    ]

    for ed in editions:
        ed_id, _slot, pub_time, slot_label = normalize_edition_meta(ed)
        coverage = " / ".join(f"{c['flag']}{c['country']}({c['industry']})" for c in ed["cases"])
        lines.append(
            f"| `{ed['date']} {pub_time}` {slot_label} | [{ed['title']}]({SITE_URL}?edition={ed_id}) | {coverage} | [editions/{ed_id}.md](editions/{ed_id}.md) | [skills/{ed_id}/](skills/{ed_id}/) |"
        )

    lines.extend([
        "",
        "## ⚙️ 雙引擎全自動化架構（每日 08:00 與 15:00 台北時間）",
        "",
        "1. **引擎 A — GitHub Actions 雲端雙時段排程（`.github/workflows/daily-agent-ideas.yml`）**：排定每日台北時間 **08:00（`UTC 00:00`）** 與 **15:00（`UTC 07:00`）** 自動執行 `scripts/run_daily_ideas.py`，呼叫 Gemini Google Search Grounding 搜尋最新五國五業案例並自動提交推送刷新 GitHub Pages。只需前往本 Repo **Settings → Secrets and variables → Actions** 新增一組 `GEMINI_API_KEY` 即可全年無休關機自動跑。",
        "2. **引擎 B — Google Antigravity 專案技能（`daily-global-ai-agent-curator`）**：已預裝為 Antigravity 專案／全域技能（免 API Key），可直接於 Antigravity 對話或搭配 `/schedule` 於 08:00 與 15:00 執行，透過即時全球搜尋驗證案例後執行 `python3 scripts/build_and_validate.py --touch` 自動推送更新。",
        "",
        "## 🚀 如何安裝每日精選的 Google Antigravity 技能（`SKILL.md`）",
        "",
        "1. 開啟線上互動站或進入 `skills/<edition-id>/<skill-slug>/SKILL.md`。",
        "2. 一鍵複製或下載 `SKILL.md` 至您的專案目錄：`.agent/skills/<skill-slug>/SKILL.md`。",
        "3. 直接貼上該案例附帶的「每日實作演練」模擬輸入情境，即可立即體驗 AI Agent 的專業決策與結構化輸出。",
        "",
    ])
    return "\n".join(lines)


def write_if_changed(path: Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate data/editions.json and rebuild Markdown/SKILL.md artifacts")
    parser.add_argument("--touch", action="store_true", help="Force-refresh updated_at timestamp in JSON and README")
    args = parser.parse_args()

    if not EDITIONS_FILE.exists():
        print(f"ERROR: {EDITIONS_FILE} not found.", file=sys.stderr)
        return 1

    payload = json.loads(EDITIONS_FILE.read_text(encoding="utf-8"))
    errors = validate_editions(payload)
    if errors:
        print("❌ Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    # Normalize edition metadata & sort newest first (pm before am on same date)
    for ed in payload["editions"]:
        ed_id, slot, pub_time, _ = normalize_edition_meta(ed)
        ed["id"] = ed_id
        ed["slot"] = slot
        ed["publish_time"] = pub_time

    editions = sorted(
        payload["editions"],
        key=lambda e: (e["date"], 1 if e.get("slot") == "pm" else 0, e.get("id", "")),
        reverse=True,
    )
    payload["editions"] = editions

    existing_updated = str(payload.get("updated_at", "")).strip()
    now_taipei = datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M GMT+8")
    updated_at = now_taipei if (args.touch or not existing_updated) else existing_updated
    payload["updated_at"] = updated_at

    write_if_changed(EDITIONS_FILE, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

    EDITIONS_MD_DIR.mkdir(parents=True, exist_ok=True)
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)

    seen_cases: list[dict[str, Any]] = []
    skill_count = 0

    for ed in editions:
        ed_id, slot, pub_time, _ = normalize_edition_meta(ed)
        write_if_changed(EDITIONS_MD_DIR / f"{ed_id}.md", render_edition_markdown(ed))

        for case in ed["cases"]:
            slug = case["slug"]
            write_if_changed(SKILLS_DIR / ed_id / slug / "SKILL.md", case["skill_md"].strip() + "\n")
            skill_count += 1

            seen_cases.append({
                "edition_id": ed_id,
                "date": ed["date"],
                "slot": slot,
                "publish_time": pub_time,
                "slug": slug,
                "country": case["country"],
                "city": case["city"],
                "industry": case["industry"],
                "headline": case["headline"],
                "source_url": case["source"]["url"],
                "url_hash": sha256_short(case["source"]["url"]),
            })

    seen_payload = {
        "updated_at": updated_at,
        "total_cases": len(seen_cases),
        "cases": seen_cases,
    }
    write_if_changed(SEEN_FILE, json.dumps(seen_payload, ensure_ascii=False, indent=2) + "\n")
    write_if_changed(README_FILE, render_readme(editions, updated_at))

    print(f"✅ Validated {len(editions)} edition(s), {len(seen_cases)} case(s), exported {skill_count} SKILL.md file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
