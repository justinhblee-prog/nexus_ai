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
  // External source anchors must not expose credentials or ambiguous URL parsing.
  const safeUrl = (value) => {
    if (typeof value !== "string" || !value || value.trim() !== value || /[\s\\]/.test(value)) return "";
    try {
      const url = new URL(value);
      if (!["https:", "http:"].includes(url.protocol) || !url.hostname
        || url.username || url.password) return "";
      return url.href;
    } catch { return ""; }
  };
  const coverageLabel = (status) => ({
    observed: "실제 신호 관측", scanned_no_signals: "수집 완료 · 신호 없음",
    source_failed: "소스 수집 실패", not_observed: "아직 미관측"
  })[status] || "상태 미확인";

  function render(root, data, onSelect, pipeline = {}, selectedRegion = "", onRegionSelect) {
    const trends = Array.isArray(data.trends) ? data.trends : [];
    const coverage = Array.isArray(data.country_coverage) ? data.country_coverage : [];
    const crossMarket = Array.isArray(data.cross_market_topics) ? data.cross_market_topics : [];
    const categories = Array.isArray(data.category_summary) ? data.category_summary : [];
    const scanCandidate = data.fallback_scan || data.scan;
    const scan = scanCandidate && typeof scanCandidate === "object" ? scanCandidate : {};
    const sourceSummary = scan.source_summary && typeof scan.source_summary === "object" ? scan.source_summary : {};
    const sourceEntries = Object.entries(sourceSummary).filter(([, details]) => details && typeof details === "object");
    const failedSourceEntries = sourceEntries.filter(([, details]) => details.status === "failed");
    const fallbackScannedRegions = Array.isArray(data.fallback_scanned_regions) ? data.fallback_scanned_regions : [];
    const fallbackRegions = Array.isArray(data.fallback_regions) ? data.fallback_regions : [];
    const fallbackRegionNote = fallbackScannedRegions.length ? `<p class="ngi-disclaimer">이번 요청에서 검사한 시장: ${fallbackScannedRegions.map(esc).join(" · ")}${fallbackRegions.length ? ` · 대체 수집 대상: ${fallbackRegions.map(esc).join(" · ")}` : ""}</p>` : "";

    const sourceHealthPanel = (sourceEntries.length || scan.status) ? `<section class="ngi-section" aria-label="Public feed health">
      <div class="ngi-section-head"><div><span class="ngi-kicker">COLLECTOR HEALTH</span><h3>공개 피드 수집 상태</h3></div>
        <span class="ngi-health-state ngi-health-${esc(scan.status || "unknown")}">${esc(scan.status || "상태 미확인")}</span></div>
      <div class="ngi-health-metrics"><div><small>성공 소스</small><strong>${number(scan.successful_sources ?? sourceEntries.filter(([, item]) => item.status === "success").length)}</strong></div>
        <div><small>실패 소스</small><strong>${number(scan.failed_sources ?? failedSourceEntries.length)}</strong></div>
        <div><small>수집 신호</small><strong>${number(scan.item_count ?? trends.length)}</strong></div></div>
      ${fallbackRegionNote}\n      ${failedSourceEntries.length ? `<div class="ngi-health-failures" role="status"><strong>확인 필요한 소스</strong>${failedSourceEntries.map(([name, item]) => `<span><b>${esc(name)}</b> · ${esc(item.region || "지역 미확인")} · ${esc(item.error || "수집 실패")}</span>`).join("")}</div>` : '<p class="ngi-disclaimer">이번 수집 기록에 등록된 피드 실패가 없습니다. 이는 소스의 상시 가용성을 보장하지 않습니다.</p>'}
    </section>` : "";
    const timeline = (Array.isArray(data.global_timeseries) ? data.global_timeseries : [])
      .filter((point) => point && /^\d{4}-\d{2}-\d{2}$/.test(String(point.date || ""))
        && Number.isFinite(Number(point.observation_count)) && Number(point.observation_count) >= 0)
      .slice(-14);
    const timelineChart = timeline.length ? (() => {
      const width = 720, top = 18, bottom = 142, height = bottom - top;
      const maxValue = Math.max(1, ...timeline.map((point) => Number(point.observation_count)));
      const x = (index) => timeline.length === 1 ? width / 2 : index * width / (timeline.length - 1);
      const y = (point) => bottom - Number(point.observation_count) / maxValue * height;
      const coordinates = timeline.map((point, index) => ({ x: x(index), y: y(point), point }));
      const line = coordinates.map((point, index) => `${index ? "L" : "M"}${point.x.toFixed(1)} ${point.y.toFixed(1)}`).join(" ");
      return `<svg class="ngi-timeline-svg" viewBox="0 0 720 190" role="img" aria-label="날짜별 전체 시장 관측 건수">
        <line x1="0" y1="18" x2="720" y2="18" class="ngi-chart-grid"/><line x1="0" y1="80" x2="720" y2="80" class="ngi-chart-grid"/><line x1="0" y1="142" x2="720" y2="142" class="ngi-chart-grid"/>
        <polygon points="${coordinates.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ")} 720,142 0,142" class="ngi-timeline-area"/>
        <path d="${line}" class="ngi-timeline-line"/>
        ${coordinates.map(({x:cx,y:cy,point}) => `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4" class="ngi-timeline-dot"><title>${esc(point.date)} · ${number(point.observation_count)} observations</title></circle>`).join("")}
        ${[0, Math.floor((timeline.length - 1) / 2), timeline.length - 1].filter((index, position, values) => values.indexOf(index) === position).map((index) => `<text x="${x(index).toFixed(1)}" y="174" text-anchor="${index === 0 ? "start" : index === timeline.length - 1 ? "end" : "middle"}" class="ngi-chart-label">${esc(timeline[index].date.slice(5))}</text>`).join("")}
      </svg>`;
    })() : '<div class="ngi-empty">실제 관측 이력이 쌓이면 날짜별 글로벌 추이가 표시됩니다. 아직 그래프를 만들 관측 데이터가 없습니다.</div>';
    const global = data.global_summary || {};
    const visibleTrendCount = trends.length;
    const total = Number(global.display_signal_count ?? global.observed_signal_count ?? visibleTrendCount);
    const countries = Number(global.display_market_count ?? global.observed_market_count ?? new Set(trends.map((t) => t.country_code).filter(Boolean)).size);
    const configured = Number(global.configured_market_count ?? coverage.length);
    const sources = Number(global.display_source_count ?? global.observed_source_count ?? new Set(trends.map((t) => t.source).filter(Boolean)).size);
    const coveragePct = global.display_coverage_pct ?? global.coverage_pct;
    const cards = trends.map((trend, index) => {
      const url = safeUrl(trend.source_url);
      const delta = Number(trend.velocity_pct);
      const direction = Number.isFinite(delta) ? (delta >= 0 ? "up" : "down") : "flat";
      return `<article class="ngi-trend" data-index="${index}">
        <div class="ngi-trend-top"><span class="ngi-country">${esc(trend.country_code || "GLOBAL")}</span><span class="ngi-source">${esc(trend.source || "Unknown source")}</span></div>
        <h3>${esc(trend.topic || "Untitled trend")}</h3>
        <p>${esc(trend.category || "카테고리 미분류")} · ${esc(trend.source_status || "출처 상태 미확인")}${trend.stale ? " · 이전 관측" : ""}</p>
        <div class="ngi-signal"><strong>${number(trend.source_score)}</strong><span>${esc(trend.source_score_label || "source score")} · rank ${number(trend.source_rank)}</span><b class="ngi-${direction}">${pct(trend.velocity_pct)}</b></div>
        <div class="ngi-card-actions"><button type="button" data-select="${index}" aria-label="1차 승인 요청: ${esc(trend.topic || "트렌드")}">1차 승인 요청</button>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : ""}</div>
      </article>`;
    }).join("");
    const marketCoordinates = {
      US:[-98,39],CA:[-106,57],MX:[-102,23],BR:[-52,-10],AR:[-64,-34],CL:[-71,-33],CO:[-74,4],
      GB:[-3,55],IE:[-8,53],FR:[2,46],DE:[10,51],ES:[-4,40],IT:[12,42],NL:[5,52],BE:[4,51],CH:[8,47],AT:[14,47],DK:[9,56],NO:[8,62],SE:[15,62],FI:[26,64],PL:[19,52],PT:[-8,39],TR:[35,39],IL:[35,31],RU:[90,60],
      ZA:[25,-29],NG:[8,9],EG:[30,26],AE:[54,24],SA:[45,24],IN:[79,22],PK:[69,30],BD:[90,24],
      CN:[104,35],JP:[138,37],KR:[128,36],TW:[121,24],HK:[114,22],SG:[104,1],MY:[102,4],TH:[101,15],VN:[108,16],PH:[122,12],ID:[118,-2],KE:[38,0],
      AU:[134,-25],NZ:[174,-41]
    };
    const mapPoints = coverage.map((country) => {
      const code = String(country.region || "").toUpperCase();
      const coordinates = marketCoordinates[code];
      if (!coordinates) return null;
      const x = 20 + (coordinates[0] + 180) / 360 * 960;
      const y = 18 + (90 - coordinates[1]) / 180 * 464;
      const status = country.coverage_status || "not_observed";
      return { code, name: country.name || code, x, y, status, signals: Number(country.signal_count || 0) };
    }).filter(Boolean);
    const mapMarkup = `<section class="ngi-section ngi-market-map" aria-label="Interactive world market map">
      <div class="ngi-section-head"><div><span class="ngi-kicker">GLOBAL MARKET MAP</span><h3>국가별 시장 신호 지도</h3><p class="ngi-disclaimer">국가별 관측 지점을 선택하면 해당 시장의 트렌드로 이동합니다.</p></div><span>${number(mapPoints.length)}개 시장 표시</span></div>
      <div class="ngi-map-frame"><svg class="ngi-world-map" viewBox="0 0 1000 500" role="group" aria-label="국가별 트렌드 관측 지도">
        <defs><pattern id="ngi-map-grid" width="50" height="50" patternUnits="userSpaceOnUse"><path d="M50 0H0V50" class="ngi-map-gridline" fill="none"/></pattern></defs>
        <rect width="1000" height="500" fill="url(#ngi-map-grid)"/>
        <g class="ngi-landmass">
          <path d="M75 103l35-35 62-20 42 17 29 37-12 28-37 8-12 30-29 9-12 35-34 2-22-24-37-7-20-31 11-31zM185 236l35 12 23 35-5 39-24 45-18 57-25-20-9-50-24-45 12-39zM420 92l35-28 53 2 21 21 48-4 36 19 47-7 45 16 38-4 35 21-5 22-45 7-22 27-36 1-23 24-38-4-20-21-33 6-26-19-34 4-26-22-39 7-21-25-29 2-19-21zM486 214l41-13 35 16 18 39-13 37-20 34-13 53-25 38-26-26-8-49-24-40 6-49zM715 310l37-12 52 8 34 31-19 30-54 8-38-22zM830 380l43-7 33 17-14 21-44 2z" />
          <path d="M350 74l21-12 18 9-7 22-23 8zM900 145l24-9 19 16-12 24-26-6z" />
        </g>
        <g class="ngi-map-points">${mapPoints.map((point) => `<g class="ngi-map-point is-${esc(point.status)}${point.code === selectedRegion ? " is-selected" : ""}" data-map-country="${esc(point.code)}" role="button" tabindex="0" aria-label="${esc(point.name)} 시장 선택 · ${number(point.signals)}개 신호" transform="translate(${point.x.toFixed(1)} ${point.y.toFixed(1)})"><circle class="ngi-map-pulse" r="13"/><circle class="ngi-map-dot" r="6"/><text x="10" y="-9">${esc(point.code)}</text><title>${esc(point.name)} · ${number(point.signals)} signals · ${esc(coverageLabel(point.status))}</title></g>`).join("")}</g>
      </svg></div>
      <div class="ngi-map-legend"><span class="is-observed">관측 신호 있음</span><span class="is-failed">수집 실패</span><span class="is-idle">미관측 / 대기</span></div>
      <div class="ngi-map-detail" data-map-detail aria-live="polite">지도에서 국가를 선택하면 해당 국가의 수집 결과와 트렌드 목록을 확인할 수 있습니다.</div>
    </section>`;
    const jobs = Array.isArray(pipeline.jobs) ? pipeline.jobs : [];
    const overview = pipeline.overview && typeof pipeline.overview === "object" ? pipeline.overview : {};
    const approvals = Array.isArray(pipeline.trendApprovals) ? pipeline.trendApprovals : [];
    const pendingDiscovery = approvals.filter((item) => item.status === "pending").length;
    const pendingReview = jobs.filter((job) => job.stage === "review_pending" && job.approval_status === "pending").length;
    const publishedJobs = jobs.filter((job) => job.stage === "published").length;
    const failedJobs = jobs.filter((job) => ["failed", "error"].includes(String(job.stage || "").toLowerCase())).length;
    const productionJobs = jobs.filter((job) => !["review_pending", "published", "failed", "error", "cancelled"].includes(String(job.stage || "").toLowerCase())).length;
    const pipelineStages = [
      ["DISCOVERY","트렌드 승인 대기",pendingDiscovery,"discovery"],
      ["PRODUCTION","제작 진행 / 대기",productionJobs,"production"],
      ["REVIEW","최종 검토 대기",pendingReview,"review"],
      ["PUBLISHED","게시 완료",Math.max(publishedJobs, Number(overview.published_count || 0)),"published"]
    ];
    const recentJobs = jobs.slice(0,4).map((job) => {
      const stage = String(job.stage || "unknown");
      const title = job.title || job.topic || "제목 미정";
      const statusLabel = stage === "review_pending" ? "최종 검토 대기" : stage === "published" ? "게시 완료" : stage === "failed" ? "실패" : stage === "queued" ? "제작 대기" : stage;
      return `<div class="ngi-pipeline-job"><span class="ngi-job-state state-${esc(stage)}"></span><div><strong>${esc(title)}</strong><small>${esc(statusLabel)}</small></div></div>`;
    }).join("");
    const pipelineMarkup = `<section class="ngi-section ngi-pipeline" aria-label="Production pipeline status">
      <div class="ngi-section-head"><div><span class="ngi-kicker">WORKFLOW CONTROL</span><h3>전체 작업 진행 현황</h3><p class="ngi-disclaimer">워크스페이스 작업 API와 승인 목록 기준</p></div><span>${number(overview.job_count ?? jobs.length)}개 작업</span></div>
      <div class="ngi-pipeline-flow">${pipelineStages.map(([key,label,count,slug],index)=>`<div class="ngi-pipeline-stage stage-${slug}"><small>${key}</small><strong>${number(count)}</strong><span>${label}</span></div>${index<3?'<i class="ngi-pipeline-arrow" aria-hidden="true">›</i>':''}`).join("")}</div>
      <div class="ngi-pipeline-footer"><span>수집·제작 실패 <b>${number(failedJobs)}</b></span><span>검수 대기 <b>${number(pendingReview)}</b></span><span>승인 요청 <b>${number(pendingDiscovery)}</b></span><button type="button" class="ngi-approval-link" data-open-operations>승인·전결 관리 ↗</button></div>
      <div class="ngi-pipeline-recent">${recentJobs || '<p class="ngi-empty">연결된 제작 작업이 없습니다. 트렌드를 선택해 제작 흐름을 시작하세요.</p>'}</div>
    </section>`;
    const countryCards = coverage.map((country) => {
      const status = country.coverage_status || "not_observed";
      const statusClass = status === "observed" ? "is-observed" : status === "source_failed" ? "is-failed" : "is-idle";
      return `<article class="ngi-market ${statusClass}">
        <div class="ngi-market-head"><strong>${esc(country.name || country.region)}</strong><span>${esc(country.region)}</span></div>
        <b class="ngi-market-count">${number(country.signal_count || 0)} <small>signals</small></b>
        <div class="ngi-market-meta"><span>${number(country.successful_source_count || 0)}/${number(country.configured_source_count || 0)} sources</span><span>${number(country.stale_signal_count || 0)} stale</span></div>
        <small class="ngi-market-status">${coverageLabel(status)}</small>
      </article>`;
    }).join("");
    const overlapCards = crossMarket.slice(0, 8).map((item) =>
      `<button type="button" class="ngi-overlap" data-cross-topic="${esc(item.topic)}" aria-label="확산 트렌드 승인 요청: ${esc(item.topic)}"><strong>${esc(item.topic)}</strong><span>${number(item.market_count)}개 시장 · ${number(item.source_count)}개 출처</span><small>${(Array.isArray(item.regions) ? item.regions : []).map(esc).join(" · ")}</small></button>`
    ).join("");
    const crossMarketMarkup = `<section class="ngi-section ngi-cross-market" aria-label="Cross market topics">
      <div class="ngi-section-head"><div><span class="ngi-kicker">GLOBAL RISING SIGNALS</span><h3>국가 간 확산 트렌드</h3><p class="ngi-disclaimer">플랫폼 점수를 합산하지 않고 실제 관측 시장과 출처 수로 표시합니다.</p></div></div>
      <div class="ngi-overlap-grid">${overlapCards || '<div class="ngi-empty">여러 국가에서 공통으로 관측된 트렌드가 아직 없습니다.</div>'}</div>
    </section>`;
    const maxCategorySignals = Math.max(1, ...categories.map((item) => Number(item.signal_count) || 0));
    const categoryRows = categories.slice(0, 8).map((item) => {
      const count = Number(item.signal_count) || 0;
      const width = Math.max(0, Math.min(100, count / maxCategorySignals * 100));
      return `<div class="ngi-category"><div class="ngi-category-top"><strong>${esc(item.category === "Unclassified" ? "미분류" : item.category)}</strong><span>${number(count)} signals · ${number(item.market_count)} markets</span></div><div class="ngi-category-track"><i style="width:${width.toFixed(1)}%"></i></div></div>`;
    }).join("");
    root.innerHTML = `
      <section class="ngi-shell" aria-label="Global intelligence dashboard">
        <header class="ngi-header"><div><span class="ngi-kicker">NEXUS / SIGNAL INTELLIGENCE</span><h2>Global Command Center</h2><p>국가별 신호와 수집 상태를 한눈에 비교하고 승인된 트렌드만 제작으로 전달합니다.</p></div><span class="ngi-live">${esc(data.as_of || "관측 시각 없음 · 데이터 대기 중")}</span></header>
        <div class="ngi-kpis"><div><small>DISCOVERED SIGNALS</small><strong>${number(total)}</strong></div><div><small>OBSERVED MARKETS</small><strong>${number(countries)} <em>/ ${number(configured)}</em></strong></div><div><small>OBSERVED SOURCES</small><strong>${number(sources)}</strong></div><div><small>MARKET COVERAGE</small><strong>${pct(coveragePct)}</strong></div></div>
        <div class="ngi-map-intelligence">${mapMarkup}${crossMarketMarkup}</div>
        ${pipelineMarkup}
        <section class="ngi-section ngi-timeline" aria-label="Global observation timeline">
          <div class="ngi-section-head"><div><span class="ngi-kicker">GLOBAL SIGNAL MOMENTUM</span><h3>글로벌 관측 추이</h3><p class="ngi-disclaimer">실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다.</p></div>
            <span>${timeline.length ? `${number(timeline.length)}일 관측 이력` : "이력 대기 중"}</span></div>
          ${timelineChart}
        </section>
        <section class="ngi-section" aria-label="Country coverage"><div class="ngi-section-head"><div><span class="ngi-kicker">MARKET INTELLIGENCE</span><h3>국가별 수집 현황</h3></div><span>${number(countries)} / ${number(configured)} markets observed</span></div>
          <div class="ngi-market-grid">${countryCards || '<div class="ngi-empty">국가별 커버리지 데이터가 없습니다.</div>'}</div>
          <p class="ngi-disclaimer">${esc(global.coverage_note || "미관측 국가는 트렌드가 없다는 뜻이 아닙니다. 실제 수집 결과가 있는 시장만 관측 국가로 집계합니다.")}</p>
        </section>
        ${sourceHealthPanel}
                ${categoryRows ? `<section class="ngi-section" aria-label="Category intelligence"><div class="ngi-section-head"><div><span class="ngi-kicker">CONTENT LANDSCAPE</span><h3>카테고리별 신호 분포</h3></div><span>상위 ${number(Math.min(8, categories.length))}개 카테고리</span></div><div class="ngi-category-grid">${categoryRows}</div></section>` : ""}

        <div class="ngi-section-head ngi-trend-heading"><div><span class="ngi-kicker">SOURCE-BACKED DISCOVERY</span><h3>수집된 트렌드 신호</h3></div><span>${number(total)} signals</span></div>
        <div class="ngi-toolbar"><label>국가 <select data-filter="country"><option value="">전체 국가</option>${[...new Set([...trends.map(t=>t.country_code), ...coverage.map(country => country.region)].filter(Boolean).map(code => String(code).toUpperCase()))].sort().map(c=>`<option value="${esc(c)}"${c === selectedRegion ? " selected" : ""}>${esc(c)}</option>`).join("")}</select></label><label>카테고리 <select data-filter="category"><option value="">전체 카테고리</option>${[...new Set(trends.map(t=>t.category).filter(Boolean))].sort().map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select></label><span class="ngi-filter-summary" aria-live="polite"></span><button type="button" class="ngi-filter-reset" data-reset hidden>필터 초기화</button></div>
        <div class="ngi-grid">${cards || '<div class="ngi-empty">표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.</div>'}<div class="ngi-filter-empty" role="status" hidden>조건에 맞는 트렌드가 없습니다. 필터를 변경하거나 초기화하세요.</div></div>
        <footer class="ngi-foot">국가별 미관측은 트렌드 부재를 의미하지 않습니다. 출처별 점수와 순위는 서로 다른 소스 간 직접 비교하지 않습니다.</footer>
      </section>`;
    const countryFilter = root.querySelector('[data-filter="country"]');
    const categoryFilter = root.querySelector('[data-filter="category"]');
    const filterSummary = root.querySelector(".ngi-filter-summary");
    const resetFilters = root.querySelector("[data-reset]");
    const filterEmpty = root.querySelector(".ngi-filter-empty");
    const applyFilters = () => {
      const country = countryFilter.value;
      const category = categoryFilter.value;
      let visible = 0;
      root.querySelectorAll(".ngi-trend").forEach((card) => {
        const item = trends[Number(card.dataset.index)];
        card.hidden = Boolean((country && item.country_code !== country) || (category && item.category !== category));
        if (!card.hidden) visible += 1;
      });
      filterSummary.textContent = `${number(visible)}개 표시 / 조회된 ${number(trends.length)}개 · 전체 관측 ${number(total)}개`;
      resetFilters.hidden = !country && !category;
      filterEmpty.hidden = trends.length === 0 || visible > 0;
    };
    countryFilter.addEventListener("change", () => { applyFilters(); onRegionSelect?.(countryFilter.value); });
    categoryFilter.addEventListener("change", applyFilters);
    resetFilters.addEventListener("click", () => {
      countryFilter.value = "";
      categoryFilter.value = "";
      applyFilters();
      onRegionSelect?.("");
    });
    applyFilters();
    root.querySelectorAll("[data-select]").forEach((el) => el.addEventListener("click", () => onSelect?.(trends[Number(el.dataset.select)])));
    root.querySelectorAll("[data-cross-topic]").forEach((el) => {
      const relatedTrend = trends.find((trend) => String(trend.topic || "").trim() === el.dataset.crossTopic);
      el.disabled = !relatedTrend;
      if (relatedTrend) el.addEventListener("click", () => onSelect?.(relatedTrend));
      else el.title = "승인 요청에 필요한 개별 출처 신호가 아직 없습니다.";
    });
  }

  async function mount({ root, workspaceId, accessToken, apiBase = "", onSelect, onNavigate, pipeline = {} }) {
    if (!root || !workspaceId || !accessToken) throw new Error("root, workspaceId and accessToken are required");
    const baseUrl = apiBase + "/api/hosted/workspaces/" + encodeURIComponent(workspaceId) + "/intelligence";
    const selectTrend = (trend) => {
      root.dispatchEvent(new CustomEvent("nexus:trend-selected", { bubbles: true, detail: { trend } }));
      if (typeof onSelect === "function") onSelect(trend);
    };
    const load = async (region = "") => {
      root.innerHTML = '<div class="ngi-loading" role="status">글로벌 트렌드 데이터를 불러오는 중…</div>';
      try {
        const url = new URL(baseUrl, window.location.origin);
        if (region) url.searchParams.set("region", region);
        const response = await fetch(url.toString(), {
          credentials: "include", headers: { Accept: "application/json", Authorization: "Bearer " + accessToken }
        });
        if (!response.ok) throw new Error("Intelligence API returned " + response.status);
        const data = await response.json();
        if (!Array.isArray(data.trends)) throw new Error("Invalid intelligence response");
        render(root, data, selectTrend, pipeline, region, (nextRegion) => load(nextRegion));
        root.querySelector("[data-open-operations]")?.addEventListener("click", () => onNavigate?.("operations"));
        const detail = root.querySelector("[data-map-detail]");
        const market = (data.country_coverage || []).find((item) => String(item.region || "").toUpperCase() === region);
        if (region && market && detail) {
          detail.textContent = (market.name || region) + " · " + number(market.signal_count || 0) + "개 신호 · 소스 " + number(market.successful_source_count || 0) + "/" + number(market.configured_source_count || 0) + " 성공 · " + coverageLabel(market.coverage_status || "not_observed");
        }
        root.querySelectorAll("[data-map-country]").forEach((point) => {
          const selectCountry = () => load(point.dataset.mapCountry);
          point.addEventListener("click", selectCountry);
          point.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectCountry(); }
          });
        });
        return data;
      } catch (error) {
        root.innerHTML = '<div class="ngi-error" role="alert"><strong>트렌드 데이터를 불러오지 못했습니다.</strong><p>' + esc(error.message) + '</p><button type="button" data-retry>다시 시도</button></div>';
        root.querySelector("[data-retry]")?.addEventListener("click", () => load(region));
        throw error;
      }
    };
    return load("");
  }
  window.NexusGlobalIntelligence = { mount, render };
})();
