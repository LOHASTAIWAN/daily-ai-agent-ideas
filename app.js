(() => {
  "use strict";

  const REPO_BASE = "https://github.com/LOHASTAIWAN/daily-ai-agent-ideas/blob/main";
  const STORAGE_THEME = "daily_agent_ideas_theme";
  const STORAGE_PRACTICE = "daily_agent_ideas_practice_v1";

  const state = {
    data: null,
    activeDate: null, // YYYY-MM-DD or "ALL"
    search: "",
    industry: "all",
    platform: "all",
    unpracticedOnly: false,
    activeTabBySlug: {},
    practice: loadPractice(),
  };

  function loadPractice() {
    try {
      const raw = localStorage.getItem(STORAGE_PRACTICE);
      return raw ? JSON.parse(raw) : { done: {}, checks: {}, notes: {} };
    } catch {
      return { done: {}, checks: {}, notes: {} };
    }
  }

  function savePractice() {
    try {
      localStorage.setItem(STORAGE_PRACTICE, JSON.stringify(state.practice));
    } catch {
      // Ignore storage quota issues
    }
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  let toastTimer = null;
  function showToast(message) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
    }, 2400);
  }

  async function copyText(text, label) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(`已複製：${label}`);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(`已複製：${label}`);
    }
  }

  function downloadFile(filename, content) {
    const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`已下載：${filename}`);
  }

  function initTheme() {
    const saved = localStorage.getItem(STORAGE_THEME) || "light";
    applyTheme(saved);
    const btn = document.getElementById("btn-theme-toggle");
    if (btn) {
      btn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
        localStorage.setItem(STORAGE_THEME, next);
      });
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const btn = document.getElementById("btn-theme-toggle");
    if (btn) {
      btn.textContent = theme === "dark" ? "紙本淺色" : "夜間工坊";
    }
  }

  function getAllCases() {
    if (!state.data) return [];
    const list = [];
    for (const ed of state.data.editions) {
      for (const c of ed.cases) {
        list.push({ ...c, editionDate: ed.date, editionTitle: ed.title });
      }
    }
    return list;
  }

  function getCurrentEdition() {
    if (!state.data || state.activeDate === "ALL") return null;
    return state.data.editions.find((e) => e.date === state.activeDate) || state.data.editions[0];
  }

  function updateStats() {
    const editions = state.data.editions;
    const allCases = getAllCases();
    const countries = new Set(allCases.map((c) => c.country));
    const industries = new Set(allCases.map((c) => c.industry));
    const doneTotal = allCases.filter((c) => state.practice.done[c.slug]).length;

    document.getElementById("meta-updated").textContent = `最後更新：${state.data.updated_at || "—"}`;
    document.getElementById("stat-editions").textContent = `${editions.length} 期`;
    document.getElementById("stat-cases").textContent = `${allCases.length} 案`;
    document.getElementById("stat-coverage").textContent = `${countries.size} 國 / ${industries.size} 業`;
    document.getElementById("stat-practiced").textContent = `${doneTotal} / ${allCases.length}`;
  }

  function populateFilters() {
    const allCases = getAllCases();
    const industries = [...new Set(allCases.map((c) => c.industry))].sort();
    const sel = document.getElementById("filter-industry");
    sel.innerHTML = `<option value="all">全部產業（${industries.length}）</option>` +
      industries.map((ind) => `<option value="${escapeHtml(ind)}">${escapeHtml(ind)}</option>`).join("");
  }

  function renderEditionRail() {
    const rail = document.getElementById("edition-rail");
    const buttons = state.data.editions.map((ed, idx) => {
      const label = idx === 0 ? `${ed.date}（最新）` : ed.date;
      const active = state.activeDate === ed.date ? "active" : "";
      return `<button type="button" class="edition-pill ${active}" role="tab" aria-selected="${state.activeDate === ed.date}" data-date="${escapeHtml(ed.date)}">${escapeHtml(label)}</button>`;
    });
    const allActive = state.activeDate === "ALL" ? "active" : "";
    buttons.push(`<button type="button" class="edition-pill ${allActive}" role="tab" aria-selected="${state.activeDate === "ALL"}" data-date="ALL">全期彙整總庫（${getAllCases().length}）</button>`);
    rail.innerHTML = buttons.join("");

    rail.querySelectorAll(".edition-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeDate = btn.dataset.date;
        const url = new URL(window.location.href);
        if (state.activeDate === "ALL") {
          url.searchParams.delete("date");
        } else {
          url.searchParams.set("date", state.activeDate);
        }
        window.history.replaceState({}, "", url.toString());
        renderEditionRail();
        renderBriefing();
        renderCases();
      });
    });
  }

  function renderBriefing() {
    const ed = getCurrentEdition();
    const allCases = getAllCases();

    if (!ed) {
      const doneAll = allCases.filter((c) => state.practice.done[c.slug]).length;
      const pct = allCases.length ? Math.round((doneAll / allCases.length) * 100) : 0;
      document.getElementById("briefing-date-label").textContent = `ARCHIVE MODE · 共 ${state.data.editions.length} 期累積`;
      document.getElementById("briefing-title").textContent = "全期全球 AI Agent 實戰創意點子彙整總庫";
      document.getElementById("briefing-summary").textContent = `涵蓋所有已發佈期數共 ${allCases.length} 個真實落地案例，支援跨日期依產業、社群熱議來源與關鍵字快速檢索。`;
      document.getElementById("briefing-recommendation").textContent = "勾選上方「僅顯示待演練」即可快速鎖定尚未實作的跨領域 AI Agent 技能，逐一收編進您的個人 Google Antigravity 技能庫。";
      document.getElementById("edition-progress-text").textContent = `${doneAll} / ${allCases.length}`;
      document.getElementById("edition-progress-fill").style.width = `${pct}%`;
      return;
    }

    const doneCount = ed.cases.filter((c) => state.practice.done[c.slug]).length;
    const pct = Math.round((doneCount / ed.cases.length) * 100);
    document.getElementById("briefing-date-label").textContent = `${ed.date} 晨間自動推播 · ISSUE`;
    document.getElementById("briefing-title").textContent = ed.title;
    document.getElementById("briefing-summary").textContent = ed.summary;
    document.getElementById("briefing-recommendation").textContent = ed.practice_recommendation;
    document.getElementById("edition-progress-text").textContent = `${doneCount} / ${ed.cases.length}`;
    document.getElementById("edition-progress-fill").style.width = `${pct}%`;
  }

  function getFilteredCases() {
    const base = state.activeDate === "ALL"
      ? getAllCases()
      : (getCurrentEdition()?.cases || []).map((c) => ({ ...c, editionDate: getCurrentEdition().date }));

    const q = state.search.trim().toLowerCase();
    return base.filter((c) => {
      if (state.industry !== "all" && c.industry !== state.industry) return false;
      if (state.platform !== "all" && !(c.social_buzz?.platforms || []).includes(state.platform)) return false;
      if (state.unpracticedOnly && state.practice.done[c.slug]) return false;
      if (!q) return true;
      const haystack = [
        c.country, c.city, c.industry, c.role_title, c.headline,
        c.role_background, c.pain_point, c.implementation, c.impact_metric,
        c.source?.title, c.source?.publisher, c.social_buzz?.summary, c.system_prompt
      ].join(" ").toLowerCase();
      return haystack.includes(q);
    });
  }

  function renderCases() {
    const container = document.getElementById("cases-container");
    const list = getFilteredCases();
    document.getElementById("result-count").textContent = `顯示 ${list.length} 個真實落地案例`;

    if (!list.length) {
      container.innerHTML = `<div class="empty-state">找不到符合目前篩選條件的案例，請嘗試清除搜尋關鍵字或切換期數。</div>`;
      return;
    }

    container.innerHTML = list.map((c, idx) => {
      const activeTab = state.activeTabBySlug[c.slug] || "prompt";
      const isDone = Boolean(state.practice.done[c.slug]);
      const skillGithubUrl = `${REPO_BASE}/skills/${c.editionDate}/${c.slug}/SKILL.md`;
      const extraSourcesHtml = (c.additional_sources || []).length
        ? `<div class="extra-sources">${c.additional_sources.map((a) =>
            `<a href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer">佐證：${escapeHtml(a.publisher || a.title)}（${escapeHtml(a.date || "")}）↗</a>`
          ).join("")}</div>`
        : "";

      const platformsHtml = (c.social_buzz?.platforms || [])
        .map((p) => `<span class="platform-chip">${escapeHtml(p)}</span>`)
        .join("");

      const discussionLinkHtml = c.social_buzz?.discussion_url
        ? ` <a href="${escapeHtml(c.social_buzz.discussion_url)}" target="_blank" rel="noopener noreferrer">檢視社群實況討論 ↗</a>`
        : "";

      const checklistHtml = (c.practice_drill?.checklist || []).map((item, ci) => {
        const key = `${c.slug}::${ci}`;
        const checked = state.practice.checks[key] ? "checked" : "";
        return `<li><label><input type="checkbox" data-check-key="${escapeHtml(key)}" ${checked} /><span>${escapeHtml(item)}</span></label></li>`;
      }).join("");

      const savedNote = state.practice.notes[c.slug] || "";

      return `
        <article class="case-card ${isDone ? "is-done" : ""}" data-slug="${escapeHtml(c.slug)}">
          <div class="case-head">
            <div class="case-kicker-row">
              <div class="case-geo">
                <span class="case-index">#${String(idx + 1).padStart(2, "0")}</span>
                <span>${escapeHtml(c.flag)} ${escapeHtml(c.country)}・${escapeHtml(c.city)}</span>
                <span class="industry-tag">${escapeHtml(c.industry)}</span>
                ${state.activeDate === "ALL" ? `<span class="platform-chip">${escapeHtml(c.editionDate)}</span>` : ""}
              </div>
              ${isDone ? `<span class="done-badge">✓ 已完成實作演練</span>` : ""}
            </div>
            <h3 class="case-title">${escapeHtml(c.headline)}</h3>
            <p class="case-role">${escapeHtml(c.role_title)}</p>
          </div>

          <div class="provenance-bar">
            <div>
              <span class="prov-block-label">真實案例出處與日期（已驗證）</span>
              <a class="source-link" href="${escapeHtml(c.source.url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(c.source.title)} ↗
              </a>
              <div class="source-meta">${escapeHtml(c.source.publisher)} · 發布日期 ${escapeHtml(c.source.date)}</div>
              ${extraSourcesHtml}
            </div>
            <div>
              <span class="prov-block-label">跨社群媒體熱議實況</span>
              <div class="buzz-tags">
                ${platformsHtml}
                <span class="heat-chip">熱度：${escapeHtml(c.social_buzz?.heat_level || "高")}</span>
              </div>
              <p class="buzz-text">${escapeHtml(c.social_buzz?.summary || "")}${discussionLinkHtml}</p>
            </div>
          </div>

          <div class="case-body">
            <div class="narrative-block narrative-full">
              <h4>角色與真實落地背景</h4>
              <p>${escapeHtml(c.role_background)}</p>
            </div>
            <div class="narrative-block">
              <h4>核心營運痛點</h4>
              <p>${escapeHtml(c.pain_point)}</p>
            </div>
            <div class="narrative-block">
              <h4>AI Agent 具體落地做法</h4>
              <p>${escapeHtml(c.implementation)}</p>
            </div>
            <div class="impact-callout">
              <strong>實測量化成效：</strong>${escapeHtml(c.impact_metric)}
            </div>
          </div>

          <div class="workbench">
            <div class="wb-tabs">
              <div class="wb-tab-group" role="tablist">
                <button type="button" class="wb-tab ${activeTab === "prompt" ? "active" : ""}" data-tab="prompt">System Prompt（AI Studio）</button>
                <button type="button" class="wb-tab ${activeTab === "skill" ? "active" : ""}" data-tab="skill">Antigravity SKILL.md</button>
                <button type="button" class="wb-tab ${activeTab === "drill" ? "active" : ""}" data-tab="drill">每日演練沙盒</button>
              </div>
              <div class="wb-actions">
                <button type="button" class="btn btn-primary" data-action="copy-prompt">複製 System Prompt</button>
                <button type="button" class="btn btn-ghost" data-action="download-skill">下載 SKILL.md</button>
              </div>
            </div>

            <div class="wb-panel ${activeTab === "prompt" ? "active" : ""}" data-panel="prompt">
              <div class="skill-install-hint">
                <span>直接貼入 <strong>Google AI Studio → System instructions</strong> 即可立即對話測試。</span>
                <a href="https://aistudio.google.com/" target="_blank" rel="noopener noreferrer">開啟 Google AI Studio ↗</a>
              </div>
              <pre class="code-frame">${escapeHtml(c.system_prompt)}</pre>
            </div>

            <div class="wb-panel ${activeTab === "skill" ? "active" : ""}" data-panel="skill">
              <div class="skill-install-hint">
                <span>安裝路徑：<code>.agent/skills/${escapeHtml(c.slug)}/SKILL.md</code></span>
                <div class="wb-actions">
                  <button type="button" class="btn btn-ghost" data-action="copy-skill">複製 SKILL.md 全文</button>
                  <a class="btn btn-ghost" href="${escapeHtml(skillGithubUrl)}" target="_blank" rel="noopener noreferrer">GitHub 原檔 ↗</a>
                </div>
              </div>
              <pre class="code-frame">${escapeHtml(c.skill_md)}</pre>
            </div>

            <div class="wb-panel ${activeTab === "drill" ? "active" : ""}" data-panel="drill">
              <div class="drill-grid">
                <div class="drill-box">
                  <h4>模擬實戰輸入：${escapeHtml(c.practice_drill?.scenario_title || "實戰演練")}</h4>
                  <pre class="drill-input">${escapeHtml(c.practice_drill?.sample_input || "")}</pre>
                  <button type="button" class="btn btn-ghost" data-action="copy-drill">一鍵複製模擬輸入資料</button>
                </div>
                <div class="drill-box">
                  <h4>演練驗收檢核清單</h4>
                  <ul class="checklist-items">${checklistHtml}</ul>
                  <textarea class="drill-notes" data-note-slug="${escapeHtml(c.slug)}" placeholder="記錄您今天套用自身情境實測後的心得、調整參數或改進想法（自動儲存於瀏覽器本機）...">${escapeHtml(savedNote)}</textarea>
                  <div class="drill-footer">
                    <span class="source-meta">本機自動儲存</span>
                    <button type="button" class="btn ${isDone ? "btn-outline" : "btn-teal"}" data-action="toggle-done">
                      ${isDone ? "取消完成標記" : "✓ 標記本案例實作完成"}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </article>
      `;
    }).join("");

    bindCardEvents(list);
  }

  function bindCardEvents(list) {
    const bySlug = Object.fromEntries(list.map((c) => [c.slug, c]));
    document.querySelectorAll(".case-card").forEach((card) => {
      const slug = card.dataset.slug;
      const item = bySlug[slug];
      if (!item) return;

      card.querySelectorAll(".wb-tab").forEach((tabBtn) => {
        tabBtn.addEventListener("click", () => {
          const target = tabBtn.dataset.tab;
          state.activeTabBySlug[slug] = target;
          card.querySelectorAll(".wb-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === target));
          card.querySelectorAll(".wb-panel").forEach((p) => p.classList.toggle("active", p.dataset.panel === target));
        });
      });

      card.querySelector('[data-action="copy-prompt"]')?.addEventListener("click", () => {
        copyText(item.system_prompt, `${item.country}・${item.industry} System Prompt`);
      });

      card.querySelector('[data-action="copy-skill"]')?.addEventListener("click", () => {
        copyText(item.skill_md, `${item.slug}/SKILL.md`);
      });

      card.querySelector('[data-action="download-skill"]')?.addEventListener("click", () => {
        downloadFile(`${item.slug}-SKILL.md`, item.skill_md);
      });

      card.querySelector('[data-action="copy-drill"]')?.addEventListener("click", () => {
        copyText(item.practice_drill?.sample_input || "", "模擬實戰輸入資料");
      });

      card.querySelector('[data-action="toggle-done"]')?.addEventListener("click", () => {
        state.practice.done[slug] = !state.practice.done[slug];
        savePractice();
        updateStats();
        renderBriefing();
        renderCases();
        showToast(state.practice.done[slug] ? "太棒了！已完成本案例實作打卡" : "已取消完成標記");
      });

      card.querySelectorAll('input[data-check-key]').forEach((cb) => {
        cb.addEventListener("change", () => {
          state.practice.checks[cb.dataset.checkKey] = cb.checked;
          savePractice();
        });
      });

      card.querySelector('textarea[data-note-slug]')?.addEventListener("input", (e) => {
        state.practice.notes[slug] = e.target.value;
        savePractice();
      });
    });
  }

  function buildEditionMarkdown(ed) {
    if (!ed) return "";
    const parts = [
      `# 🌐 每日全球 AI Agent 實戰點子｜${ed.date}`,
      `> ${ed.title}`,
      "",
      `- **跨國五城五業精選**：${ed.summary}`,
      `- **今日實作建議**：${ed.practice_recommendation}`,
      "",
    ];
    ed.cases.forEach((c, i) => {
      parts.push(
        `## ${i + 1}. ${c.flag} ${c.country}・${c.city}｜${c.role_title}`,
        `- 出處：[${c.source.title}](${c.source.url})（${c.source.publisher} · ${c.source.date}）`,
        `- 社群熱議（${c.social_buzz.platforms.join(" / ")}）：${c.social_buzz.summary}`,
        `- 成效：${c.impact_metric}`,
        "",
        "```markdown",
        c.system_prompt.trim(),
        "```",
        ""
      );
    });
    return parts.join("\n");
  }

  function bindGlobalControls() {
    document.getElementById("search-input").addEventListener("input", (e) => {
      state.search = e.target.value;
      renderCases();
    });

    document.getElementById("filter-industry").addEventListener("change", (e) => {
      state.industry = e.target.value;
      renderCases();
    });

    document.getElementById("filter-platform").addEventListener("change", (e) => {
      state.platform = e.target.value;
      renderCases();
    });

    document.getElementById("filter-unpracticed").addEventListener("change", (e) => {
      state.unpracticedOnly = e.target.checked;
      renderCases();
    });

    document.getElementById("btn-expand-all").addEventListener("click", () => {
      getFilteredCases().forEach((c) => { state.activeTabBySlug[c.slug] = "skill"; });
      renderCases();
      showToast("已全部切換至 Antigravity SKILL.md 分頁");
    });

    document.getElementById("btn-prompt-all").addEventListener("click", () => {
      getFilteredCases().forEach((c) => { state.activeTabBySlug[c.slug] = "prompt"; });
      renderCases();
      showToast("已全部切換至 System Prompt 分頁");
    });

    document.getElementById("btn-copy-edition-md").addEventListener("click", () => {
      const ed = getCurrentEdition() || state.data?.editions?.[0];
      if (!ed) return;
      copyText(buildEditionMarkdown(ed), `${ed.date} 完整 Markdown 戰報`);
    });
  }

  async function init() {
    initTheme();
    bindGlobalControls();
    try {
      const resp = await fetch("data/editions.json", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();

      const paramDate = new URLSearchParams(window.location.search).get("date");
      const validDates = new Set(state.data.editions.map((e) => e.date));
      state.activeDate = paramDate && validDates.has(paramDate)
        ? paramDate
        : state.data.editions[0]?.date || "ALL";

      updateStats();
      populateFilters();
      renderEditionRail();
      renderBriefing();
      renderCases();
    } catch (err) {
      document.getElementById("briefing-title").textContent = "載入資料失敗";
      document.getElementById("cases-container").innerHTML =
        `<div class="empty-state">無法讀取 <code>data/editions.json</code>（${escapeHtml(err.message)}）。若在本機預覽，請使用本地靜態伺服器開啟。</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
