/* NEXUS Global Intelligence dashboard module.
 * Mount with NexusGlobalIntelligence.mount({root, workspaceId, apiBase}).
 * The API contract is documented in docs/global-intelligence-api.md.
 */
(() => {
  "use strict";
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const number = (value) => value === null || value === undefined || value === "" ? "—" : Number.isFinite(Number(value))
    ? new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(Number(value))
    : "—";
  const pct = (value) => value === null || value === undefined || value === "" ? "—" : Number.isFinite(Number(value)) ? `${Number(value) > 0 ? "+" : ""}${Number(value).toFixed(1)}%` : "—";
  const safeUrl = (value) => {
    try { const url = new URL(value); return ["https:", "http:"].includes(url.protocol) ? url.href : ""; }
    catch { return ""; }
  };

  function render(root, data, onSelect, approvals = []) {
    const regions = Array.isArray(data.regions) ? data.regions : [];
    const trends = Array.isArray(data.trends) ? data.trends : [];
    const total = trends.length;
    const countries = new Set(trends.map((t) => t.country_code).filter(Boolean)).size;
    const sources = new Set(trends.map((t) => t.source).filter(Boolean)).size;
    const categories = [...new Set(trends.map((t) => t.category).filter(Boolean))].sort();
    const cards = trends.map((trend, index) => {
      const url = safeUrl(trend.source_url);
      const approval = (Array.isArray(approvals) ? approvals : []).find((item) =>
        String(item.topic || "").trim().toLocaleLowerCase() === String(trend.topic || "").trim().toLocaleLowerCase() &&
        String(item.region || "GLOBAL").toUpperCase() === String(trend.country_code || "GLOBAL").toUpperCase() &&
        String(item.category || "").trim().toLocaleLowerCase() === String(trend.category || "").trim().toLocaleLowerCase() &&
        String(item.source_name || "").trim().toLocaleLowerCase() === String(trend.source || "").trim().toLocaleLowerCase() &&
        String(item.source_url || "") === String(trend.source_url || "")
      );
      const approvalPending = approval?.status === "pending";
      const sourceStatusLabel = trend.source_status === "success" ? "출처 정상" : trend.source_status === "failed" ? "출처 수집 실패" : "출처 상태 미확인";
      const actionLabel = approvalPending ? "1차 승인 대기" : approval?.status === "approved" ? "Studio에서 제작" : "1차 승인 요청";
      const delta = Number(trend.velocity_pct);
      const direction = Number.isFinite(delta) ? (delta >= 0 ? "up" : "down") : "flat";
      return `<article class="ngi-trend" data-index="${index}">
        <div class="ngi-trend-top"><span class="ngi-country">${esc(trend.country_code || "GLOBAL")}</span><span class="ngi-source">${esc(trend.source || "Unknown source")}</span></div>
        <h3>${esc(trend.topic || "Untitled trend")}</h3>
        <p>${esc(trend.category || "카테고리 데이터 미수집")} · ${sourceStatusLabel}${trend.stale ? " · 이전 관측" : ""}</p>
        <div class="ngi-signal"><strong>${number(trend.source_score)}</strong><span>${esc(trend.source_score_label || "원천 점수")} · 출처 내 순위 ${number(trend.source_rank)}</span><b class="ngi-${direction}">${pct(trend.velocity_pct)}</b></div>
        <div class="ngi-card-actions"><button type="button" data-select="${index}" aria-label="${esc(actionLabel)}: ${esc(trend.topic || "트렌드")}" ${approvalPending ? "disabled" : ""}>${actionLabel}</button>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : ""}</div>
      </article>`;
    }).join("");
    root.innerHTML = `
      <section class="ngi-shell" aria-label="Global intelligence dashboard">
        <header class="ngi-header"><div><span class="ngi-kicker">NEXUS / SIGNAL INTELLIGENCE</span><h2>Global Trend Radar</h2><p>국가별 신호를 비교하고 승인된 트렌드만 제작으로 전달합니다.</p></div><span class="ngi-live">${esc(data.as_of || "Latest available snapshot")}</span></header>
        <div class="ngi-kpis"><div><small>DISCOVERED SIGNALS</small><strong>${number(total)}</strong></div><div><small>COUNTRIES</small><strong>${number(countries)}</strong></div><div><small>SOURCES</small><strong>${number(sources)}</strong></div><div><small>REGIONS</small><strong>${number(regions.length)}</strong></div></div>
        <div class="ngi-toolbar"><label>국가 <select data-filter="country"><option value="">전체 국가</option>${[...new Set(trends.map(t=>t.country_code).filter(Boolean))].sort().map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select></label><label>카테고리 <select data-filter="category" ${categories.length ? "" : "disabled"}><option value="">${categories.length ? "전체 카테고리" : "카테고리 데이터 미수집"}</option>${categories.map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select></label><span>${number(total)} signals · source-backed</span></div>
        <div class="ngi-grid">${cards || '<div class="ngi-empty">표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.</div>'}</div>
        <footer class="ngi-foot">추정치가 아닌 API가 제공한 지표만 표시합니다. 데이터가 없는 항목은 대시(—)로 표시합니다.</footer>
      </section>`;
    const applyFilters = () => {
      const country = root.querySelector('[data-filter="country"]').value;
      const category = root.querySelector('[data-filter="category"]').value;
      root.querySelectorAll(".ngi-trend").forEach((card) => {
        const item = trends[Number(card.dataset.index)];
        card.hidden = Boolean((country && item.country_code !== country) || (category && item.category !== category));
      });
    };
    root.querySelectorAll("[data-filter]").forEach((el) => el.addEventListener("change", applyFilters));
    root.querySelectorAll("[data-select]").forEach((el) => el.addEventListener("click", () => onSelect?.(trends[Number(el.dataset.select)])));
  }

  async function mount({ root, workspaceId, accessToken, apiBase = "", onSelect, approvals = [] }) {
    if (!root || !workspaceId || !accessToken) throw new Error("root, workspaceId and accessToken are required");
    root.innerHTML = '<div class="ngi-loading" role="status">글로벌 트렌드 데이터를 불러오는 중…</div>';
    try {
      const response = await fetch(`${apiBase}/api/hosted/workspaces/${encodeURIComponent(workspaceId)}/intelligence`, {
        credentials: "include", headers: { Accept: "application/json", Authorization: `Bearer ${accessToken}` }
      });
      if (!response.ok) throw new Error(`Intelligence API returned ${response.status}`);
      const data = await response.json();
      if (!Array.isArray(data.trends)) throw new Error("Invalid intelligence response");
      render(root, data, (trend) => {
        root.dispatchEvent(new CustomEvent("nexus:trend-selected", { bubbles: true, detail: { trend } }));
        if (typeof onSelect === "function") onSelect(trend);
      }, approvals);
      return data;
    } catch (error) {
      root.innerHTML = `<div class="ngi-error" role="alert"><strong>트렌드 데이터를 불러오지 못했습니다.</strong><p>${esc(error.message)}</p><button type="button" data-retry>다시 시도</button></div>`;
      root.querySelector("[data-retry]")?.addEventListener("click", () => mount({ root, workspaceId, accessToken, apiBase, onSelect, approvals }));
      throw error;
    }
  }
  window.NexusGlobalIntelligence = { mount, render };
})();
