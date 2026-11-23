/* LANHAI — SPA controller. Offline, dependency-free. */
import { Globe3D } from "./globe3d.js";
import { Chart2D } from "./chart2d.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const icon = (name) => `<svg><use href="#i-${name}"/></svg>`;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const fmt1 = (v) => (Number.isFinite(Number(v)) ? Number(v).toFixed(1) : "—");
const pct = (v) => `${Math.round(Number(v) || 0)}%`;

const TIER = {
  severe: { label: "严重", color: "#ff5a4f" },
  high: { label: "高", color: "#f08a4b" },
  elevated: { label: "较高", color: "#e8b45a" },
  attention: { label: "关注", color: "#48b7c8" },
  low: { label: "低", color: "#6f9e86" },
};
const CAT = {
  coast_guard: "海警 / 执法", navy: "海军", fishing: "渔船", research: "调查船",
  merchant: "商船", unknown: "不明", sar: "搜救",
};
const DOMAIN = { physical: "物理域", cognitive: "认知域", fusion: "融合" };
const ACTION_LABELS = {
  observe_record: "观察取证", hail_identify: "识别喊话", warning_broadcast: "警告广播",
  intercept_stop: "拦阻停船", board_inspect: "登临检查", expel: "驱离", seize_detain: "扣押",
  monitor_warship: "军舰监视", cues_communicate: "CUES通信", rescue: "海上救助",
  pollution_response: "污染处置", public_evidence_package: "证据包发布",
  legal_position_brief: "法律简报", ship_to_ship_message: "舷对舷信息",
  third_party_observer: "第三方观察", hotline_deescalation: "热线降级",
  fact_check_response: "事实更正", after_action_transparency: "行动后报告",
  fisher_safety_notice: "渔民安全通告",
};
const ZONE_COLORS = { territorial: "#35d6c8", contiguous: "#e7b45b", eez: "#5ba7e8", disputed: "#e57b62", eez_claim: "#6d9dc7", high_seas: "#7f93a8" };

const state = {
  data: null,
  mapData: null,
  globe: null,
  chart: null,
  view: "map",
  mode: "overview",
  mapMode: "3d",
  selected: { type: "feature", id: "F-RENAI" },
  selectedIncident: null,
  currentPlan: null,
  plans: [],
  role: "commander",
  playhead: 14 / 24,
  playing: false,
  playTimer: null,
  layers: { seaAreas: true, zones: true, tracks: true, vessels: true, features: true, grid: false, labels: true, weather: false },
  vesselFilter: "all",
  vesselTab: "demo",
  vesselQuery: "",
  featureQuery: "",
  featureStatus: "all",
  legalTab: "rules",
  legalZone: "all",
  actionSelection: {},
  commandResults: [],
  commandTimer: null,
  health: null,
  taskBrief: null,
  taskResult: null,
  agents: null,
  taskHistory: [],
  taskRunning: false,
  arch: null,
  warnings: null,
  archLoading: false,
  warningsLoading: false,
};

/* ------------------------------------------------------------------ util */
function api(path, opts = {}) {
  const headers = { "X-LANHAI-Role": state.role, ...(opts.headers || {}) };
  if (opts.body) headers["Content-Type"] = "application/json";
  return fetch(path, { ...opts, headers }).then(async (res) => {
    const text = await res.text();
    let data = {};
    try { data = text ? JSON.parse(text) : {}; } catch { data = { error: text }; }
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  });
}
function toast(msg, type = "ok", ms = 3600) {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  $("#toastWrap").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 250); }, ms);
}
function download(name, data, type = "application/json") {
  const blob = new Blob([typeof data === "string" ? data : JSON.stringify(data, null, 2)], { type });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function timeOf(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false });
  } catch { return "—"; }
}
function dateOf(iso) {
  if (!iso) return "—";
  try { return new Date(iso).toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }); }
  catch { return "—"; }
}
function flagName(code) {
  return state.data?.countries?.find((c) => c.id === code)?.name || code || "—";
}
function featureName(id) { return state.data?.features?.find((f) => f.id === id)?.name_zh || id || "—"; }
function vesselName(id) { return state.data?.vessels?.find((v) => v.id === id)?.name || id || "—"; }
function incidentById(id) { return state.data?.incidents?.find((i) => i.id === id); }
function classById(id) { return state.data?.vessel_classes?.find((c) => c.id === id); }
function controllerBadge(f) {
  if (!f.controller || f.controller === "NONE") return `<span class="badge">无人驻守</span>`;
  if (f.controller === "UNKNOWN") return `<span class="badge amber">控制方未标注</span>`;
  return `<span class="badge teal">实际控制：${esc(f.controller_name)}</span>`;
}
function selectedItem() {
  if (!state.data) return null;
  if (state.selected.type === "vessel") return state.data.vessels.find((v) => v.id === state.selected.id);
  if (state.selected.type === "incident") return state.data.incidents.find((i) => i.id === state.selected.id);
  return state.data.features.find((f) => f.id === state.selected.id);
}
function renderObjectPicker() {
  const el = $("#objectPicker");
  if (!el || !state.data) return;
  const opt = (type, id, label) => `<option value="${esc(type)}:${esc(id)}">${esc(label)}</option>`;
  const features = [...state.data.features].sort((a, b) => (a.data_status === "curated" ? -1 : 1) - (b.data_status === "curated" ? -1 : 1) || a.name_zh.localeCompare(b.name_zh, "zh"));
  const html = [
    `<optgroup label="岛礁 / 地名（${features.length}）">`,
    ...features.map((f) => opt("feature", f.id, `${f.name_zh}${f.name_en ? " · " + f.name_en : ""}`)),
    `</optgroup>`,
    `<optgroup label="演示舰船（${state.data.vessels.length}）">`,
    ...state.data.vessels.map((v) => opt("vessel", v.id, `${v.name} · ${v.id}`)),
    `</optgroup>`,
    `<optgroup label="事件（${state.data.incidents.length}）">`,
    ...state.data.incidents.map((i) => opt("incident", i.id, `${i.title} · ${i.assessment.tier}`)),
    `</optgroup>`,
  ].join("");
  el.innerHTML = html;
  el.value = `${state.selected.type}:${state.selected.id}`;
}
function selectRailObject(value) {
  const idx = value.indexOf(":");
  if (idx < 0) return;
  const type = value.slice(0, idx), id = value.slice(idx + 1);
  if (type === "feature") { navigate("map", "focus"); selectFeature(id, { open: true, focus: true }); }
  else if (type === "vessel") { navigate("map", "focus"); selectVessel(id, { open: true, focus: true }); }
  else if (type === "incident") { navigate("incidents"); selectIncident(id); }
}
function sparkline(points, color = "#48d6c8", w = 72, h = 18) {
  if (!points || points.length < 2) return "";
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const dx = x1 - x0 || 1, dy = y1 - y0 || 1;
  const path = points.map((p, i) => `${i ? "L" : "M"}${((p[0] - x0) / dx * (w - 2) + 1).toFixed(1)},${(h - 2 - (p[1] - y0) / dy * (h - 4)).toFixed(1)}`).join(" ");
  return `<svg class="mini-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="${path}" fill="none" stroke="${color}" stroke-width="1.2" opacity=".9"/></svg>`;
}
function trackSpark(track, color = "#48d6c8") {
  if (!track?.points?.length) return "";
  const sampled = track.points.filter((_, i) => i % 3 === 0 || i === track.points.length - 1);
  return sparkline(sampled.map((p) => [p.lon, p.lat]), color, 58, 16);
}
function toneClass(t) { return t <= -0.35 ? "red" : t >= 0.15 ? "green" : "amber"; }

/* ------------------------------------------------------------------ boot */
async function boot() {
  try {
    $("#app").classList.remove("hidden");
    const [data, world, region] = await Promise.all([
      api("/api/bootstrap"),
      fetch("/geo/world.json").then((r) => r.json()).catch(() => ({ land: [] })),
      fetch("/geo/region.json").then((r) => r.json()).catch(() => ({ land: [], countries: [], reefs: [] })),
    ]);
    state.data = data;
    state.mapData = { world, region };
    state.plans = data.plans || [];
    state.selectedIncident = data.incidents?.[0]?.id || null;
    state.selected = { type: "feature", id: data.features?.some((f) => f.id === "F-RENAI") ? "F-RENAI" : (data.features?.[0]?.id || "F-RENAI") };
    renderAll();
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    initMap();
    setTimeout(() => $("#boot").classList.add("done"), 350);
    setTimeout(() => $("#boot").remove(), 1000);
  } catch (err) {
    console.error(err);
    $(".boot-sub").textContent = "后端未连接或数据加载失败：" + err.message;
    $(".boot-note").textContent = "请确认 python -m lanhai.server 已启动";
  }
}

/* ------------------------------------------------------------------ map */
async function initMap() {
  const payload = mapPayload();
  try {
    state.globe = new Globe3D($("#globeHost"), {
      onPick: onMapPick,
      onFail: () => setMapMode("2d"),
    });
    state.globe.setData(payload);
    state.globe.setSelected(selectedForMap());
    state.globe.setLayers(state.layers);
    state.chart = new Chart2D($("#chartHost"), { onPick: onMapPick });
    state.chart.setData(payload);
    state.chart.setSelected(selectedForMap());
    state.chart.setLayers(state.layers);
    state.globe.focus(12.5, 113.5, 2.42);
    state.chart.focus(12.2, 114.0, 12.0);
  } catch (err) {
    console.error("map init failed", err);
    toast("3D 地图初始化失败，已切换 2D 战术图", "err");
    setMapMode("2d");
  }
  bindMapControls();
  setMapMode("3d");
  setPlayhead(14 / 24);
  const params = new URLSearchParams(location.search);
  const requested = params.get("view");
  if (requested && $("#view-" + requested)) {
    if (params.get("mode") === "focus") navigate("map", "focus");
    else navigate(requested, params.get("mode") || "overview");
    if (params.get("tab")) { state.legalTab = params.get("tab"); renderLegal(); }
    if (params.get("map") === "2d") setMapMode("2d");
    if (params.get("vessel") === "reference") { state.vesselTab = "reference"; renderVessels(); }
    if (params.get("feature")) selectFeature(params.get("feature"), { open: params.get("drawer") === "1", focus: true });
    if (params.get("task")) loadTask(params.get("task"));
  }
}
function mapPayload() {
  const d = state.data;
  return {
    ...state.mapData,
    features: d.features,
    seaAreas: d.sea_areas,
    grid: d.grid,
    vessels: d.vessels,
    tracks: d.tracks,
    weather: d.weather,
    incidents: d.incidents,
  };
}
function selectedForMap() {
  if (state.selected.type === "incident") return null;
  const item = selectedItem();
  if (!item) return null;
  if (state.selected.type === "vessel") return { type: "vessel", id: item.id, name: item.name };
  return {
    type: "feature", id: item.id, name: item.name_zh, lat: item.lat, lon: item.lon,
    rings: item.rings, controller: item.controller,
  };
}
function onMapPick({ type, id }) {
  if (type === "feature") {
    selectFeature(id, { open: true, focus: false });
  } else if (type === "vessel") {
    selectVessel(id, { open: true, focus: false });
  }
}
function bindMapControls() {
  $("#viewToggle").addEventListener("click", (e) => {
    const b = e.target.closest("[data-map]");
    if (b) setMapMode(b.dataset.map);
  });
  $("#layerBtn").addEventListener("click", () => $("#layerPanel").classList.toggle("hidden"));
  $("#layerClose").addEventListener("click", () => $("#layerPanel").classList.add("hidden"));
  $$("#layerPanel [data-layer]").forEach((input) => {
    input.checked = !!state.layers[input.dataset.layer];
    input.addEventListener("change", () => {
      state.layers[input.dataset.layer] = input.checked;
      state.globe?.setLayers(state.layers);
      state.chart?.setLayers(state.layers);
    });
  });
  $("#zoomIn").addEventListener("click", () => {
    if (state.mapMode === "3d" && state.globe) state.globe.targetDist = Math.max(1.35, state.globe.targetDist * 0.88);
    if (state.mapMode === "2d" && state.chart) { state.chart.view.span = Math.max(1.2, state.chart.view.span * 0.8); state.chart.draw(); }
  });
  $("#zoomOut").addEventListener("click", () => {
    if (state.mapMode === "3d" && state.globe) state.globe.targetDist = Math.min(5.8, state.globe.targetDist * 1.14);
    if (state.mapMode === "2d" && state.chart) { state.chart.view.span = Math.min(45, state.chart.view.span * 1.25); state.chart.draw(); }
  });
  $("#resetView").addEventListener("click", () => focusPreset("scs"));
  $("#focusBtn").addEventListener("click", () => focusPreset("nansha"));
  $("#playBtn").addEventListener("click", togglePlay);
  $("#liveBtn").addEventListener("click", () => { stopPlay(); setPlayhead(14 / 24); });
  $("#timeSlider").addEventListener("input", (e) => { stopPlay(); setPlayhead(Number(e.target.value) / 100); });
  $("#quickPlan").addEventListener("click", quickPlan);
  $("#quickLegal").addEventListener("click", () => navigate("legal"));
  $("#mapRail").addEventListener("click", (e) => {
    const t = e.target.closest("[data-incident]");
    if (t) { navigate("incidents"); selectIncident(t.dataset.incident); }
    const a = e.target.closest("[data-area-focus]");
    if (a) { navigate("map", "focus"); setTimeout(() => focusArea(a.dataset.areaFocus), 120); }
    const f = e.target.closest("[data-feature-focus]");
    if (f) selectFeature(f.dataset.featureFocus, { open: true, focus: true });
  });
}
function setMapMode(mode) {
  state.mapMode = mode;
  $$("#viewToggle button").forEach((b) => b.classList.toggle("active", b.dataset.map === mode));
  $("#globeHost").classList.toggle("hidden", mode !== "3d");
  $("#chartHost").classList.toggle("hidden", mode !== "2d");
  setTimeout(() => {
    if (mode === "3d") state.globe?.resize();
    else state.chart?.resize();
  }, 30);
}
function focusPreset(name) {
  const presets = {
    scs: [12.5, 113.5, 2.25, 15.5],
    nansha: [10.4, 114.3, 1.85, 6.5],
    xisha: [16.4, 112.0, 1.95, 5.2],
    huangyan: [15.15, 117.75, 1.65, 3.4],
    zengmi: [4.4, 112.4, 1.7, 4.8],
    wanan: [8.0, 109.6, 1.6, 3.8],
  };
  const p = presets[name] || presets.scs;
  state.globe?.focus(p[0], p[1], p[2]);
  state.chart?.focus(p[0], p[1], p[3]);
}
function focusArea(id) {
  const a = state.data.sea_areas.find((x) => x.id === id);
  if (!a) return;
  let lat = 0, lon = 0;
  for (const p of a.polygon) { lat += p[1]; lon += p[0]; }
  lat /= a.polygon.length; lon /= a.polygon.length;
  state.globe?.focus(lat, lon, 1.7);
  state.chart?.focus(lat, lon, 4.2);
  toast(`已聚焦 ${a.name} · ${a.code}`);
}
function setPlayhead(v) {
  state.playhead = clamp(v, 0, 1);
  const slider = $("#timeSlider");
  if (slider) slider.value = Math.round(state.playhead * 100);
  const minutes = Math.min(23 * 60 + 59, Math.round(state.playhead * 24 * 60));
  const hh = String(Math.floor(minutes / 60)).padStart(2, "0");
  const mm = String(minutes % 60).padStart(2, "0");
  if ($("#timeLabel")) $("#timeLabel").textContent = `${hh}:${mm}`;
  state.globe?.setPlayhead(state.playhead);
  state.chart?.setPlayhead(state.playhead);
}
function togglePlay() {
  if (state.playing) stopPlay();
  else {
    state.playing = true;
    if (state.playhead >= 14 / 24 - 0.01) setPlayhead(0);
    $("#playBtn").innerHTML = icon("pause");
    state.playTimer = setInterval(() => {
      setPlayhead(state.playhead + 0.0035);
      if (state.playhead >= 1) stopPlay();
    }, 90);
  }
}
function stopPlay() {
  state.playing = false;
  clearInterval(state.playTimer);
  state.playTimer = null;
  const b = $("#playBtn");
  if (b) b.innerHTML = icon("play");
}

/* ------------------------------------------------------------------ selection */
function selectFeature(id, { open = false, focus = false } = {}) {
  const f = state.data.features.find((x) => x.id === id);
  if (!f) return;
  state.selected = { type: "feature", id };
  state.globe?.setSelected(selectedForMap());
  state.chart?.setSelected(selectedForMap());
  renderSelectedCard();
  renderBreadcrumb();
  renderObjectPicker();
  if (focus) {
    state.globe?.focus(f.lat, f.lon, 1.55);
    state.chart?.focus(f.lat, f.lon, 2.8);
  }
  if (open) { renderRailObjectDetail(); revealRailDetail(); }
}
function selectVessel(id, { open = false, focus = false } = {}) {
  const v = state.data.vessels.find((x) => x.id === id);
  if (!v) return;
  state.selected = { type: "vessel", id };
  state.globe?.setSelected(selectedForMap());
  state.chart?.setSelected(selectedForMap());
  renderSelectedCard();
  renderBreadcrumb();
  renderObjectPicker();
  if (focus && v.position) {
    state.globe?.focus(v.position.lat, v.position.lon, 1.55);
    state.chart?.focus(v.position.lat, v.position.lon, 2.8);
  }
  if (open) { renderRailObjectDetail(); revealRailDetail(); }
}

/* ------------------------------------------------------------------ overview */
function renderAll() {
  if (!state.data) return;
  renderStats();
  renderMapLabels();
  renderSelectedCard();
  renderRailObjectDetail();
  renderContextRail();
  renderThreatList();
  renderAreaList();
  renderFreshness();
  renderBreadcrumb();
  renderObjectPicker();
  renderRailWarnings();
  renderRailSystem();
  refreshRailContext();
  renderFeatures();
  renderVessels();
  renderIncidents();
  renderLegal();
  renderCognitive();
  renderPlans();
  renderTask();
  renderData();
  renderPlanButtons();
}
function renderStats() {
  const s = state.data.stats;
  const set = (sel, v) => { const el = $(sel); if (el) el.textContent = v; };
  set("#kpiVessels", s.vessels_active);
  set("#kpiIncidents", s.incidents_active);
  set("#kpiHigh", s.high_risk);
  set("#kpiSources", s.sources);
  set("#refTotal", s.reference_vessels || 0);
  set("#kpiIncidentsSub", `${s.incidents_total} TOTAL`);
  set("#kpiWx", `WX ${String(s.weather_mode || "cached").toUpperCase()}`);
  set("#miniHigh", `${s.high_risk}/${s.incidents_total}`);
  set("#miniVessels", `${s.vessels_active}/${s.vessels_total}`);
  set("#miniEvidence", "86%");
  $("#miniHighBar").style.width = pct(s.high_risk / Math.max(1, s.incidents_total) * 100);
  $("#miniVesselBar").style.width = pct(s.vessels_active / Math.max(1, s.vessels_total) * 100);
  $("#miniEvidenceBar").style.width = "86%";
  $("#wxMode").textContent = String(s.weather_mode || "cached").toUpperCase();
  const liveNews = (state.data.cognitive?.posts || []).some((p) => !p.synthetic);
  $("#newsMode").textContent = liveNews ? "LIVE" : "CACHE";
  $$("[data-count='features']").forEach((e) => (e.textContent = s.features_total));
  $$("[data-count='vessels']").forEach((e) => (e.textContent = s.vessels_total));
  $$("[data-count='incidents']").forEach((e) => (e.textContent = s.incidents_total));
  $$("[data-count='rules']").forEach((e) => (e.textContent = s.rules));
  $$("[data-count='narratives']").forEach((e) => (e.textContent = s.narratives));
  $$("[data-count='sources']").forEach((e) => (e.textContent = s.sources));
  const d = new Date(state.data.meta.now);
  $("#clock").textContent = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  $("#clockOffset").textContent = "T+14:00";
}
function renderMapLabels() {
  const s = state.data.stats;
  $("#mapSub").textContent = `3D WebGIS · ${s.sea_areas} 个海区 · ${s.features_total} 个岛礁 · ${s.vessels_total} 艘演示舰船`;
}
function renderSelectedCard() {
  const el = $("#selectedCard");
  if (!el) return;
  const item = selectedItem();
  if (!item) { el.innerHTML = '<div class="muted tiny">未选择对象</div>'; return; }
  if (state.selected.type === "incident") {
    const a = item.assessment;
    el.innerHTML = `
      <div class="sc-top">
        <div><div class="sc-kicker">INCIDENT / ${esc(item.id)}</div><h3>${esc(item.title)}</h3><div class="sc-en">${esc(item.feature?.name_zh || "—")}</div></div>
        <span class="badge ${a.tier_key === "severe" ? "red" : "amber"}">${esc(a.tier)}</span>
      </div>
      <div class="sc-badges"><span class="badge blue">${esc(a.zone.short)}</span><span class="badge">${esc(a.confidence)}</span><span class="badge amber">升级 ${a.escalation_risk}</span></div>
      <div class="sc-grid">
        <div><span>威胁评分</span><b>${a.score} / 100</b></div>
        <div><span>主目标</span><b>${esc(item.primary_vessel?.name || "—")}</b></div>
        <div><span>AIS</span><b>${a.ais_on ? "ON" : "OFF"}</b></div>
        <div><span>叙事压力</span><b>${a.narrative_pressure}</b></div>
      </div>
      <div class="sc-note">${esc(item.summary)}</div>
      <div class="sc-actions"><button data-open-incident="${esc(item.id)}">打开事件</button><button data-incident-plan="${esc(item.id)}">生成方案</button></div>`;
    el.onclick = (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.openIncident) { navigate("incidents"); selectIncident(b.dataset.openIncident); }
      if (b.dataset.incidentPlan) { navigate("incidents"); selectIncident(b.dataset.incidentPlan); setTimeout(() => quickPlan(), 80); }
    };
    return;
  }
  if (state.selected.type === "feature") {
    const f = item;
    const c = controllerBadge(f);
    el.innerHTML = `
      <div class="sc-top">
        <div><div class="sc-kicker">FEATURE / ${esc(f.type)}</div><h3>${esc(f.name_zh)}</h3><div class="sc-en">${esc(f.name_en)}</div></div>
        <span class="badge ${f.strategic_value === "高" ? "red" : "amber"}">${esc(f.strategic_value)}价值</span>
      </div>
      <div class="sc-badges">${c}<span class="badge blue">${esc(f.entitlement_label)}</span><span class="badge">主张方 ${esc(f.claimants.length)}</span></div>
      <div class="sc-grid">
        <div><span>坐标</span><b>${Math.abs(f.lat).toFixed(2)}°${f.lat >= 0 ? "N" : "S"} ${Math.abs(f.lon).toFixed(2)}°${f.lon >= 0 ? "E" : "W"}</b></div>
        <div><span>关联事件</span><b>${f.incident_ids.length}</b></div>
        <div><span>邻近舰船</span><b>${f.nearby_vessel_ids.length}</b></div>
        <div><span>海区</span><b>${esc(f.sea_area?.name || "—")}</b></div>
      </div>
      <div class="sc-note">${esc(f.note)}</div>
      <div class="sc-actions"><button data-feature-focus="${esc(f.id)}">聚焦</button><button data-open-feature="${esc(f.id)}">详情</button></div>`;
  } else {
    const v = item;
    const cls = v.class_ref || {};
    el.innerHTML = `
      <div class="sc-top">
        <div><div class="sc-kicker">VESSEL / ${esc(v.id)}</div><h3>${esc(v.name)}</h3><div class="sc-en">${esc(v.name_en)}</div></div>
        <span class="cat-tag ${esc(v.category)}">${esc(CAT[v.category] || v.category)}</span>
      </div>
      <div class="sc-badges"><span class="badge" style="color:${esc(v.country_color)};border-color:${esc(v.country_color)}55">${esc(v.country_name)}</span><span class="badge">${esc(v.operator)}</span><span class="badge blue">${esc(v.zone?.short || "—")}</span></div>
      <div class="sc-grid">
        <div><span>舰级</span><b>${esc(cls.name || v.class_name)}</b></div>
        <div><span>排水量</span><b>${cls.displacement_t ? cls.displacement_t.toLocaleString() + " t" : "—"}</b></div>
        <div><span>位置</span><b>${v.position ? `${v.position.lat.toFixed(2)}, ${v.position.lon.toFixed(2)}` : "—"}</b></div>
        <div><span>最近岛礁</span><b>${esc(v.nearest_feature?.name || "—")} ${v.nearest_distance_nm ? v.nearest_distance_nm + " nm" : ""}</b></div>
      </div>
      <div class="sc-note">${esc(v.mission)}</div>
      <div class="sc-actions"><button data-vessel-focus="${esc(v.id)}">聚焦</button><button data-open-vessel="${esc(v.id)}">详情</button></div>`;
  }
  el.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.openFeature) selectFeature(b.dataset.openFeature, { open: true });
    if (b.dataset.openVessel) selectVessel(b.dataset.openVessel, { open: true });
    if (b.dataset.featureFocus) selectFeature(b.dataset.featureFocus, { open: false, focus: true });
    if (b.dataset.vesselFocus) selectVessel(b.dataset.vesselFocus, { open: false, focus: true });
  };
}
function renderRailObjectDetail() {
  const el = $("#railObjectDetail");
  const item = selectedItem();
  if (!el) return;
  if (!item) {
    el.innerHTML = `<div class="tiny">点击中央地图、表格或上方对象目录，详情将在此动态展开。</div>`;
    return;
  }
  if (state.selected.type === "feature") {
    const f = item;
    const incidents = state.data.incidents.filter((i) => i.feature_id === f.id);
    const nearby = (f.nearby_vessel_ids || []).map((id) => state.data.vessels.find((v) => v.id === id)).filter(Boolean);
    const rings = (f.rings || []).map((r) => `<span class="badge ${r.claim_based ? "amber" : "teal"}">${r.radius_nm} nm ${esc(r.zone)}${r.claim_based ? " · 争议" : ""}</span>`).join("") || `<span class="badge amber">无主张环</span>`;
    el.innerHTML = `
      <div class="rail-detail-section"><h4>地理与法律属性</h4>
        <div class="rail-kv">
          <div><span>类型</span><b>${esc(f.type)}</b></div>
          <div><span>海区</span><b>${esc(f.sea_area?.name || "—")}</b></div>
          <div><span>公开控制</span><b>${esc(f.controller_name || "未标注")}</b></div>
          <div><span>主张方</span><b>${esc((f.claimant_names || []).join(" / ") || "未标注")}</b></div>
          <div><span>坐标</span><b>${Math.abs(f.lat).toFixed(3)}°${f.lat >= 0 ? "N" : "S"} ${Math.abs(f.lon).toFixed(3)}°${f.lon >= 0 ? "E" : "W"}</b></div>
          <div><span>置信度</span><b>${esc(f.confidence ?? "—")} · ${esc(f.data_status || "curated")}</b></div>
        </div>
        <div class="sc-badges" style="margin-top:4px"><span class="badge blue">${esc(f.entitlement_label)}</span><span class="badge amber">${esc(f.strategic_value)}价值</span></div>
        <div class="rail-detail-note">${esc(f.entitlement_basis || "")}</div>
        <div class="sc-badges" style="margin-top:4px">${rings}</div>
      </div>
      <div class="rail-detail-section"><h4>设施与活动</h4><div class="rail-detail-note">${esc(f.facilities || "无公开设施记录")}</div><div class="rail-detail-note warn">${esc(f.note || "")}</div></div>
      <div class="rail-detail-section"><h4>关联事件 · ${incidents.length}</h4>
        <div class="rail-rel-list">${incidents.length ? incidents.map((i) => `<button type="button" class="rail-rel" data-select-incident="${esc(i.id)}"><b>${esc(i.title)}</b><em>${i.assessment.score} · ${esc(i.assessment.tier)}</em></button>`).join("") : `<div class="tiny">暂无关联事件${f.data_status === "osm_public" ? "（OSM 公共地名）" : ""}</div>`}</div>
      </div>
      <div class="rail-detail-section"><h4>邻近舰船 · ${nearby.length}</h4>
        <div class="rail-rel-list">${nearby.length ? nearby.map((v) => `<button type="button" class="rail-rel" data-select-vessel="${esc(v.id)}"><b>${esc(v.name)}</b><em>${v.nearest_distance_nm ?? "—"} nm</em></button>`).join("") : `<div class="tiny">30 海里内无演示目标</div>`}</div>
      </div>
      <div class="rail-detail-actions">
        <button type="button" data-rail-action="plan">生成方案</button>
        <button type="button" data-rail-action="legal">查看法律</button>
        <button type="button" data-rail-action="warning">相关预警</button>
        <button type="button" data-link-view="features" data-link-hash="featureTable">岛礁库</button>
      </div>`;
  } else if (state.selected.type === "vessel") {
    const v = item;
    const cls = v.class_ref || {};
    const incidents = state.data.incidents.filter((i) => (i.vessel_ids || []).includes(v.id));
    el.innerHTML = `
      <div class="rail-detail-section"><h4>舰船属性</h4>
        <div class="rail-kv">
          <div><span>类别</span><b>${esc(CAT[v.category] || v.category)}</b></div>
          <div><span>船旗</span><b>${esc(v.country_name)}</b></div>
          <div><span>操作方</span><b>${esc(v.operator)}</b></div>
          <div><span>舰级</span><b>${esc(cls.name || v.class_name)}</b></div>
          <div><span>位置</span><b>${v.position ? `${v.position.lat.toFixed(2)}, ${v.position.lon.toFixed(2)}` : "—"}</b></div>
          <div><span>状态</span><b>${esc(v.status)}</b></div>
          <div><span>最近岛礁</span><b>${esc(v.nearest_feature?.name || "—")}</b></div>
          <div><span>距离</span><b>${v.nearest_distance_nm ?? "—"} nm</b></div>
        </div>
        <div class="rail-detail-note">${esc(v.mission || "")}</div>
        <div class="sc-badges" style="margin-top:4px">${(cls.capabilities || []).slice(0, 4).map((x) => `<span class="badge teal">${esc(x)}</span>`).join("")}</div>
        <div class="sc-badges" style="margin-top:3px">${(cls.constraints || []).slice(0, 3).map((x) => `<span class="badge amber">${esc(x)}</span>`).join("")}</div>
      </div>
      <div class="rail-detail-section"><h4>轨迹 / ${esc(v.track_summary?.points || 0)} 点</h4>
        <div class="rail-kv"><div><span>AIS 缺失</span><b>${v.track_summary?.ais_gaps ?? "—"}</b></div><div><span>平均航速</span><b>${v.track_summary?.avg_sog ?? "—"} kn</b></div></div>
        <div class="rail-detail-note warn">演示合成轨迹，不是真实 AIS；不得作为真实部署证据。</div>
      </div>
      <div class="rail-detail-section"><h4>关联事件 · ${incidents.length}</h4>
        <div class="rail-rel-list">${incidents.length ? incidents.map((i) => `<button type="button" class="rail-rel" data-select-incident="${esc(i.id)}"><b>${esc(i.title)}</b><em>${i.assessment.score} · ${esc(i.assessment.tier)}</em></button>`).join("") : `<div class="tiny">暂无关联事件</div>`}</div>
      </div>
      <div class="rail-detail-actions">
        <button type="button" data-rail-action="plan">关联方案</button>
        <button type="button" data-rail-action="legal">查看法律</button>
        <button type="button" data-link-view="vessels" data-link-hash="vesselTable">舰船库</button>
        <button type="button" data-rail-action="focus">聚焦地图</button>
      </div>`;
  } else {
    const i = item;
    const a = i.assessment;
    const factors = (a.factors || []).slice(0, 5);
    const rec = i.legal?.recommended || [];
    el.innerHTML = `
      <div class="rail-detail-section"><h4>威胁评估</h4>
        <div class="rail-kv">
          <div><span>评分</span><b>${a.score} / 100</b></div>
          <div><span>等级</span><b>${esc(a.tier)}</b></div>
          <div><span>海域</span><b>${esc(a.zone.short)}</b></div>
          <div><span>置信度</span><b>${esc(a.confidence)}</b></div>
          <div><span>升级风险</span><b>${a.escalation_risk}</b></div>
          <div><span>叙事压力</span><b>${a.narrative_pressure}</b></div>
          <div><span>AIS</span><b>${a.ais_on ? "ON" : "OFF"}</b></div>
          <div><span>海况</span><b>${a.weather?.wave_height_m ?? "—"} m</b></div>
        </div>
        <div class="rail-detail-note">${esc(i.summary || a.summary || "")}</div>
      </div>
      <div class="rail-detail-section"><h4>主要因子</h4>
        <div class="rail-rel-list">${factors.map((f) => `<div class="rail-rel"><b>${esc(f.label || f.name || "—")}</b><em>${f.value ?? f.points ?? ""}</em></div>`).join("") || `<div class="tiny">—</div>`}</div>
      </div>
      <div class="rail-detail-section"><h4>法律措施 · ${rec.length}</h4>
        <div class="rail-rel-list">${rec.slice(0, 4).map((x) => `<div class="rail-rel"><b>${esc(x.action_label || x.action)}</b><em>${esc(x.status || x.condition || "")}</em></div>`).join("") || `<div class="tiny">暂无推荐措施</div>`}</div>
      </div>
      <div class="rail-detail-section"><h4>关联对象</h4>
        <div class="rail-rel-list">
          ${i.feature ? `<button type="button" class="rail-rel" data-select-feature="${esc(i.feature_id)}"><b>${esc(i.feature.name_zh)}</b><em>岛礁</em></button>` : ""}
          ${i.primary_vessel ? `<button type="button" class="rail-rel" data-select-vessel="${esc(i.primary_vessel.id)}"><b>${esc(i.primary_vessel.name)}</b><em>目标</em></button>` : ""}
        </div>
      </div>
      <div class="rail-detail-actions">
        <button type="button" data-rail-action="incident">打开事件</button>
        <button type="button" data-rail-action="plan">生成方案</button>
        <button type="button" data-rail-action="legal">法律选项</button>
        <button type="button" data-link-view="warnings">预警中心</button>
      </div>`;
  }
}
function revealRailDetail() {
  setTimeout(() => $("#railObjectDetail")?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 60);
}
function renderThreatList() {
  const el = $("#threatList");
  if (!el) return;
  const items = [...state.data.incidents].sort((a, b) => b.assessment.score - a.assessment.score).slice(0, 6);
  $("#railThreatCount").textContent = `${items.length} / ${state.data.incidents.length}`;
  el.innerHTML = items.map((i) => {
    const a = i.assessment;
    return `<button class="threat-item ${state.selectedIncident === i.id ? "active" : ""}" data-incident="${esc(i.id)}">
      <span class="threat-score" style="color:${a.color}">${Math.round(a.score)}<small>${esc(a.tier)}</small></span>
      <span class="threat-copy"><b>${esc(i.title)}</b><span>${esc(i.feature?.name_zh || "—")} · ${esc(a.zone.short)}</span></span>
      <span class="threat-tag">${esc((i.primary_vessel?.flag) || "—")}</span>
    </button>`;
  }).join("");
}
function renderAreaList() {
  const el = $("#areaList");
  if (!el) return;
  const areas = [...state.data.sea_areas].sort((a, b) => (a.risk === "高" ? -1 : 1) - (b.risk === "高" ? -1 : 1)).slice(0, 6);
  el.innerHTML = areas.map((a) => `<button class="area-item" data-area-focus="${esc(a.id)}">
    <i style="--c:${esc(a.color)}"></i><b>${esc(a.name)}</b><em>${esc(a.code)} · ${esc(a.risk)}</em>
  </button>`).join("");
}
function renderFreshness() {
  const el = $("#freshness");
  if (!el) return;
  const w = state.data.weather;
  const src = state.data.sources;
  const gd = src.find((s) => s.id === "S-GDELT");
  el.innerHTML = `
    <button type="button" class="fresh-row" data-link-view="data" title="打开数据治理"><i></i><b>Open-Meteo Marine</b><em>${esc(w.mode?.toUpperCase() || "CACHED")} · ${timeOf(w.generated_at)} ↗</em></button>
    <button type="button" class="fresh-row" data-link-view="data" title="打开数据治理"><i style="background:${gd?.status === "live_optional" ? "#e8b45a" : "#48d6c8"}"></i><b>GDELT / RSS</b><em>${esc(gd?.status || "CACHE")} ↗</em></button>
    <button type="button" class="fresh-row" data-link-view="data" title="打开数据治理"><i style="background:#e8b45a"></i><b>AIS 轨迹</b><em>SYNTHETIC · 24H ↗</em></button>
    <button type="button" class="fresh-row" data-link-view="data" title="打开数据治理"><i></i><b>Natural Earth</b><em>OFFLINE · 10M ↗</em></button>
    <button type="button" class="fresh-row" data-link-view="legal" title="打开法律规则"><i></i><b>法律文本</b><em>BUNDLED · STATIC ↗</em></button>`;
}

/* ------------------------------------------------------------------ features */
function renderFeatures() {
  const tbody = $("#featureTable tbody");
  if (!tbody) return;
  const q = state.featureQuery.toLowerCase();
  const all = state.data.features || [];
  const curated = all.filter((f) => f.data_status !== "osm_public").length;
  $("#featureTotal").textContent = all.length;
  $("#featureCurated").textContent = curated;
  $("#featureOsm").textContent = all.length - curated;
  $$("#featureFilters [data-feature-status]").forEach((b) => b.classList.toggle("active", b.dataset.featureStatus === state.featureStatus));
  const rows = all.filter((f) => {
    if (state.featureStatus === "curated" && f.data_status === "osm_public") return false;
    if (state.featureStatus === "osm_public" && f.data_status !== "osm_public") return false;
    if (!q) return true;
    return `${f.name_zh} ${f.name_en} ${f.id} ${(f.claimant_names || []).join(" ")}`.toLowerCase().includes(q);
  });
  $("#featureCount").textContent = `${rows.length} / ${all.length} 条记录`;
  tbody.innerHTML = rows.map((f) => {
    const osm = f.data_status === "osm_public";
    const c = f.controller === "UNKNOWN" ? "未标注" : (f.controller === "NONE" ? "无人驻守" : f.controller_name);
    return `<tr data-feature="${esc(f.id)}">
      <td><div class="cell-target"><i class="flag-dot" style="--c:${esc(f.controller_color || "#708090")}"></i><div><b>${esc(f.name_zh)}</b><span>${esc(f.name_en)} · ${esc(f.id)}</span></div></div></td>
      <td><span class="cat-tag ${osm ? "unknown" : "coast_guard"}">${esc(f.type)}</span></td>
      <td class="mono">${Math.abs(f.lat).toFixed(2)}°${f.lat >= 0 ? "N" : "S"}<br><span class="tiny">${Math.abs(f.lon).toFixed(2)}°${f.lon >= 0 ? "E" : "W"}</span></td>
      <td>${esc(c)}</td>
      <td><span class="tiny">${esc((f.claimant_names || []).join(" / ") || "OSM 未标注")}</span></td>
      <td><span class="badge ${osm ? "amber" : "blue"}">${esc(f.entitlement_label)}</span></td>
      <td><span class="badge ${osm ? "amber" : "teal"}">${osm ? "OSM 地名" : "人工整理"}</span></td>
      <td>${f.incident_ids?.length || 0}</td>
      <td><span class="mini-bar"><i style="width:${Math.round((f.confidence || 0) * 100)}%;background:${osm ? "var(--amber)" : "var(--teal)"}"></i></span><br><span class="tiny">${Math.round((f.confidence || 0) * 100)}%</span></td>
      <td>${icon("chevron")}</td>
    </tr>`;
  }).join("") || `<tr><td colspan="10"><div class="empty-state" style="height:160px">没有匹配记录</div></td></tr>`;
  tbody.onclick = (e) => {
    const tr = e.target.closest("tr[data-feature]");
    if (tr) selectFeature(tr.dataset.feature, { open: true, focus: true });
  };
}

/* ------------------------------------------------------------------ vessels */
function renderVessels() {
  const tbody = $("#vesselTable tbody");
  if (!tbody) return;
  $$("#vesselTabs [data-vessel-tab]").forEach((b) => b.classList.toggle("active", b.dataset.vesselTab === state.vesselTab));
  $("#vesselFilters").style.display = state.vesselTab === "demo" ? "" : "none";
  $("#vesselTable thead").innerHTML = state.vesselTab === "reference"
    ? "<tr><th>公开参考舰</th><th>操作方 / 船旗</th><th>类别</th><th>舰级参考</th><th>排水量 / 尺度</th><th>服役 / 公开</th><th>数据状态</th><th>来源</th><th></th></tr>"
    : "<tr><th>目标</th><th>操作方 / 船旗</th><th>类别</th><th>舰级</th><th>当前位置</th><th>最近岛礁</th><th>海域</th><th>轨迹</th><th></th></tr>";
  if (state.vesselTab === "reference") return renderReferenceVessels(tbody);
  const q = state.vesselQuery.toLowerCase();
  const rows = state.data.vessels.filter((v) => {
    if (state.vesselFilter !== "all" && v.category !== state.vesselFilter) return false;
    if (!q) return true;
    return `${v.name} ${v.name_en} ${v.id} ${v.operator} ${v.country_name} ${v.class_name}`.toLowerCase().includes(q);
  });
  $("#vesselCount").textContent = `${rows.length} / ${state.data.vessels.length} 个目标`;
  tbody.innerHTML = rows.map((v) => {
    const pos = v.position || {};
    const zc = ZONE_COLORS[v.zone?.key] || "#8aa0b4";
    return `<tr data-vessel="${esc(v.id)}">
      <td><div class="cell-target"><i class="flag-dot" style="--c:${esc(v.country_color)}"></i><div><b>${esc(v.name)}</b><span>${esc(v.id)} · ${esc(v.callsign)}</span></div></div></td>
      <td><span class="status-label"><i style="background:${esc(v.country_color)}"></i>${esc(v.operator)}</span><br><span class="tiny">${esc(v.country_name)} · ${esc(v.flag)}</span></td>
      <td><span class="cat-tag ${esc(v.category)}">${esc(CAT[v.category] || v.category)}</span></td>
      <td><span class="tiny">${esc(v.class_name)}</span></td>
      <td class="mono">${pos.lat ? pos.lat.toFixed(2) + "°N" : "—"}<br><span class="tiny">${pos.lon ? pos.lon.toFixed(2) + "°E" : "—"}</span></td>
      <td>${esc(v.nearest_feature?.name || "—")}<br><span class="tiny">${v.nearest_distance_nm ?? "—"} nm</span></td>
      <td><span class="zone-pill" style="--c:${zc}"><i style="--c:${zc}"></i>${esc(v.zone?.short || "—")}</span></td>
      <td>${trackSpark(state.data.tracks[v.id], v.country_color)}</td>
      <td>${icon("chevron")}</td>
    </tr>`;
  }).join("") || `<tr><td colspan="9"><div class="empty-state" style="height:160px">没有匹配目标</div></td></tr>`;
  tbody.onclick = (e) => {
    const tr = e.target.closest("tr[data-vessel]");
    if (tr) selectVessel(tr.dataset.vessel, { open: true, focus: true });
  };
  $$("#vesselFilters [data-filter]").forEach((b) => {
    b.classList.toggle("active", b.dataset.filter === state.vesselFilter);
  });
}
function renderReferenceVessels(tbody) {
  const q = state.vesselQuery.toLowerCase();
  const rows = (state.data.reference_vessels || []).filter((v) => {
    if (!q) return true;
    return `${v.name} ${v.name_en} ${v.hull} ${v.operator} ${v.country_name} ${v.class_name}`.toLowerCase().includes(q);
  });
  $("#vesselCount").textContent = `${rows.length} / ${(state.data.reference_vessels || []).length} 艘公开参考舰`;
  tbody.innerHTML = rows.map((v) => `<tr data-reference="${esc(v.id)}">
    <td><div class="cell-target"><i class="flag-dot" style="--c:${esc(v.country_color)}"></i><div><b>${esc(v.name)}</b><span>${esc(v.hull)} · ${esc(v.id)}</span></div></div></td>
    <td><span class="status-label"><i style="background:${esc(v.country_color)}"></i>${esc(v.operator)}</span><br><span class="tiny">${esc(v.country_name)} · ${esc(v.flag)}</span></td>
    <td><span class="cat-tag ${esc(v.category)}">${esc(CAT[v.category] || v.category)}</span></td>
    <td><span class="tiny">${esc(v.class_name)}</span></td>
    <td class="mono">${v.displacement_t?.toLocaleString() || "—"} t<br><span class="tiny">${v.length_m || "—"} m</span></td>
    <td><span class="tiny">${esc(v.commissioned || "—")}</span></td>
    <td><span class="badge teal">公开参考</span><br><span class="tiny">${Math.round((v.confidence || 0) * 100)}% 置信</span></td>
    <td><a class="tiny" href="${esc(v.source_url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">官方来源 ↗</a></td>
    <td>${icon("chevron")}</td>
  </tr>`).join("") || `<tr><td colspan="9"><div class="empty-state" style="height:160px">没有匹配的公开参考舰</div></td></tr>`;
  tbody.onclick = (e) => {
    if (e.target.closest("a")) return;
    const tr = e.target.closest("tr[data-reference]");
    if (tr) openReferenceDrawer(tr.dataset.reference);
  };
}
function openReferenceDrawer(id) {
  const v = (state.data.reference_vessels || []).find((x) => x.id === id);
  if (!v) return;
  const cls = v.class_ref || {};
  const html = `
    <div class="drawer-section"><div class="sc-badges"><span class="cat-tag ${esc(v.category)}">${esc(CAT[v.category] || v.category)}</span><span class="badge" style="color:${esc(v.country_color)}">${esc(v.country_name)}</span><span class="badge teal">PUBLIC REFERENCE</span><span class="badge amber">NO LIVE TRACK</span></div>
    <p style="margin-top:8px">${esc(v.note)}</p></div>
    <div class="drawer-section"><h4>公开舰体资料</h4><div class="kv-grid">
      <div class="kv"><span>舰名</span><b>${esc(v.name)}</b></div><div class="kv"><span>舷号</span><b>${esc(v.hull)}</b></div>
      <div class="kv"><span>操作方</span><b>${esc(v.operator)}</b></div><div class="kv"><span>舰级参考</span><b>${esc(v.class_name)}</b></div>
      <div class="kv"><span>排水量</span><b>${v.displacement_t?.toLocaleString() || "—"} t</b></div><div class="kv"><span>尺度</span><b>${v.length_m || "—"} × ${v.beam_m || "—"} m</b></div>
      <div class="kv"><span>最大航速</span><b>${v.max_speed_kn || "—"} kn</b></div><div class="kv"><span>服役/公开时间</span><b>${esc(v.commissioned || "—")}</b></div>
      <div class="kv"><span>数据状态</span><b>公开参考，无实时轨迹</b></div><div class="kv"><span>置信度</span><b>${Math.round((v.confidence || 0) * 100)}%</b></div>
    </div></div>
    <div class="drawer-section"><h4>能力与公开配置</h4><div class="sc-badges">${(cls.capabilities || []).map((x) => `<span class="badge teal">${esc(x)}</span>`).join("")}</div><div class="sc-badges" style="margin-top:4px">${(cls.constraints || []).map((x) => `<span class="badge amber">${esc(x)}</span>`).join("")}</div><p class="tiny" style="margin-top:6px">${esc(cls.armament_public || "公开配置摘要未收录")}</p></div>
    <div class="drawer-section"><h4>来源</h4><p class="tiny">${esc(v.source_url)}</p><div class="sc-actions"><a class="ghost-btn" href="${esc(v.source_url)}" target="_blank" rel="noopener">${icon("external")}打开官方来源</a></div></div>
    <div class="plan-warning">这是公开参考目录，不是实时编成或部署信息。没有轨迹、任务状态或武器运用数据；不得据此推断真实部署。</div>`;
  openDrawer("PUBLIC REFERENCE / HULL", v.name, html);
}
/* ------------------------------------------------------------------ drawer */
function openDrawer(kicker, title, html) {
  $("#drawerKicker").textContent = kicker;
  $("#drawerTitle").textContent = title;
  $("#drawerBody").innerHTML = html;
  $("#drawer").classList.remove("hidden");
  $("#drawerScrim").classList.remove("hidden");
  $("#drawerBody").scrollTop = 0;
}
function closeDrawer() {
  $("#drawer").classList.add("hidden");
  $("#drawerScrim").classList.add("hidden");
}

/* ------------------------------------------------------------------ incidents */
function renderIncidents() {
  const list = $("#incidentList");
  if (!list) return;
  const items = [...state.data.incidents].sort((a, b) => b.assessment.score - a.assessment.score);
  list.innerHTML = items.map((i) => {
    const a = i.assessment;
    return `<button class="incident-card ${state.selectedIncident === i.id ? "active" : ""}" data-incident="${esc(i.id)}">
      <div class="ic-top"><span class="ic-title">${esc(i.title)}</span><span class="ic-score" style="color:${a.color}">${Math.round(a.score)}</span></div>
      <div class="ic-sub"><i class="dot" style="background:${a.color}"></i>${esc(a.tier)} · ${esc(a.zone.short)} · ${esc(i.feature?.name_zh || "—")} · ${esc(i.primary_vessel?.name || "—")}</div>
      <div class="ic-sub">证据 ${i.evidence_count} · 叙事 ${i.narrative_count} · 置信度 ${a.confidence}%</div>
      <div class="ic-factors">${a.factors.slice(0, 6).map((f) => `<i><b style="display:block;height:100%;background:${a.color};width:${Math.min(100, f.points / f.max * 100)}%"></b></i>`).join("")}</div>
    </button>`;
  }).join("");
  list.onclick = (e) => {
    const b = e.target.closest("[data-incident]");
    if (b) selectIncident(b.dataset.incident);
  };
  if (!state.selectedIncident) state.selectedIncident = items[0]?.id || null;
  renderIncidentDetail();
}
function selectIncident(id) {
  state.selectedIncident = id;
  const inc = incidentById(id);
  if (inc) {
    state.selected = { type: "incident", id };
    state.globe?.setSelected(null);
    state.chart?.setSelected(null);
  }
  $$("#incidentList .incident-card").forEach((x) => x.classList.toggle("active", x.dataset.incident === id));
  renderIncidentDetail();
  renderSelectedCard();
  renderObjectPicker();
  renderBreadcrumb();
  renderRailObjectDetail();
  revealRailDetail();
}
function defaultActions(inc) {
  const rec = inc.legal.recommended || [];
  const phys = rec.filter((x) => x.domain === "physical").slice(0, 3).map((x) => x.action);
  const cog = rec.filter((x) => x.domain === "cognitive").slice(0, 3).map((x) => x.action);
  if (!phys.length) phys.push("observe_record");
  if (!cog.length) cog.push("public_evidence_package");
  return [...new Set([...phys, ...cog])];
}
function actionSelection(inc) {
  if (!state.actionSelection[inc.id]) state.actionSelection[inc.id] = new Set(defaultActions(inc));
  return state.actionSelection[inc.id];
}
function renderIncidentDetail() {
  const el = $("#incidentDetail");
  if (!el) return;
  const inc = incidentById(state.selectedIncident);
  if (!inc) {
    el.innerHTML = '<div class="empty-state"><svg><use href="#i-alert"/></svg><b>选择左侧事件</b><span>查看威胁因子、海域法律属性与可选执法措施。</span></div>';
    return;
  }
  const a = inc.assessment, f = inc.feature;
  const selected = actionSelection(inc);
  const actions = [...(inc.legal.recommended || []), ...(inc.legal.conditional || [])];
  const uniq = [];
  const seen = new Set();
  for (const x of actions) { if (!seen.has(x.action)) { seen.add(x.action); uniq.push(x); } }
  el.innerHTML = `
    <div class="detail-head">
      <div><div class="eyebrow">${esc(inc.id)} · ${esc(inc.status.toUpperCase())}</div><h2>${esc(inc.title)}</h2><div class="ic-sub" style="margin-top:4px"><span class="zone-pill" style="--c:${a.color}"><i style="--c:${a.color}"></i>${esc(a.zone.label)}</span><span class="badge ${a.zone.claim_based ? "amber" : "teal"}">${a.zone.claim_based ? "主张性 / 需法律审查" : "制度性海域"}</span></div></div>
      <div class="detail-score"><b style="color:${a.color}">${Math.round(a.score)}</b><span>${esc(a.tier)} · 置信度 ${a.confidence}%</span></div>
    </div>
    <p class="tiny" style="line-height:1.6;margin-bottom:10px">${esc(inc.summary)}</p>
    <div class="detail-grid">
      <div class="detail-card"><h4>威胁因子 / EXPLAINABLE</h4>
        ${a.factors.map((x) => `<div class="factor-row"><span>${esc(x.label)}</span><div class="bar"><i style="width:${Math.min(100, x.points / x.max * 100)}%;background:${a.color}"></i></div><b>${x.points}/${x.max}</b></div><div class="factor-detail">${esc(x.detail)}</div>`).join("")}
        <div class="divider"></div><p class="tiny">${esc(a.method)}</p><p class="tiny" style="color:var(--amber)">${esc(a.caveat)}</p>
      </div>
      <div>
        <div class="detail-card"><h4>目标与海域</h4>
          <div class="kv-grid">
            <div class="kv"><span>主目标</span><b>${esc(inc.primary_vessel?.name || "—")}</b></div>
            <div class="kv"><span>类别 / 船旗</span><b>${esc(CAT[inc.primary_vessel?.category] || "—")} · ${esc(flagName(inc.primary_vessel?.flag))}</b></div>
            <div class="kv"><span>最近岛礁</span><b>${esc(f?.name_zh || "—")}</b></div>
            <div class="kv"><span>距离</span><b>${a.distance_nm ?? "—"} nm</b></div>
            <div class="kv"><span>岛礁属性</span><b>${esc(f?.entitlement_label || "—")}</b></div>
            <div class="kv"><span>浪高 / 周期</span><b>${fmt1(a.weather?.wave_height_m)} m / ${fmt1(a.weather?.wave_period_s)} s</b></div>
            <div class="kv"><span>叙事压力</span><b>${a.narrative_pressure}/100 · ${a.linked_posts.length} 条</b></div>
            <div class="kv"><span>升级风险</span><b style="color:${a.escalation_risk >= 60 ? "var(--red)" : "var(--amber)"}">${a.escalation_risk}/100</b></div>
          </div>
          <div class="evidence-chips">${(inc.source_ids || []).map((s) => `<span>${esc(s)}</span>`).join("")}<span>${esc(inc.sensitivity)}敏感度</span></div>
        </div>
        <div class="detail-card" style="margin-top:7px"><h4>证据链</h4>
          <div class="evidence-chips">${["AIS/雷达航迹", "光电录像", "VHF录音", "哈希时间线", "来源交叉验证"].map((x) => `<span>${esc(x)}</span>`).join("")}</div>
          <p class="tiny" style="margin-top:6px">公开来源 + 合成场景；证据数量 ${inc.evidence_count}。现场行动前需补齐原始文件与第三方核验。</p>
        </div>
      </div>
    </div>
    <div class="detail-card" style="margin-top:9px"><h4>可选执法措施 / LEGAL OPTIONS <span class="tiny" style="color:var(--muted-2)">勾选后生成双域编组</span></h4>
      <div class="action-list">
        ${uniq.map((x) => `<label class="action-row"><input type="checkbox" data-action="${esc(x.action)}" ${selected.has(x.action) ? "checked" : ""} style="accent-color:var(--teal);margin-top:2px"><div style="flex:1"><b>${esc(x.rule.title)}</b><span>${esc(x.rule.conditions)}</span><div class="rule-meta"><span class="badge ${x.eligibility === "conditional" ? "amber" : "teal"}">${x.eligibility === "conditional" ? "条件适用" : "推荐"}</span><span class="badge">${esc(DOMAIN[x.domain] || x.domain)}</span><span class="badge">${esc(x.review)}</span></div>${x.caution ? `<span style="color:var(--amber);display:block;margin-top:3px">${esc(x.caution)}</span>` : ""}</div></label>`).join("")}
      </div>
      <div class="detail-actions"><button class="primary-btn" id="incidentPlanBtn" ${state.role === "observer" ? "disabled" : ""}>${icon("plan")}生成联合方案</button><button class="ghost-btn" id="incidentLegalBtn">查看完整规则</button><button class="ghost-btn" id="incidentFocusBtn">聚焦地图</button><button class="ghost-btn" id="incidentDrawerBtn">岛礁详情</button></div>
    </div>
    ${a.linked_posts.length ? `<div class="detail-card" style="margin-top:9px"><h4>关联叙事 / CROSS-MODAL</h4><div class="correlation-list">${a.linked_posts.slice(0, 5).map((p) => `<div class="correlation-item"><div><b>${esc(p.title)}</b><span>${esc(p.outlet)} · ${esc(p.country)} · 语调 ${p.tone.toFixed(2)}</span></div><div class="tiny">${esc((p.narrative_ids || []).join(" / "))}</div><div class="corr-score">${p.synthetic ? "SIM" : "LIVE"}</div></div>`).join("")}</div></div>` : ""}
  `;
  el.querySelectorAll("[data-action]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const set = actionSelection(inc);
      if (cb.checked) set.add(cb.dataset.action); else set.delete(cb.dataset.action);
    });
  });
  $("#incidentPlanBtn").onclick = () => generatePlan(inc.id, [...actionSelection(inc)]);
  $("#incidentLegalBtn").onclick = () => { state.legalZone = inc.assessment.zone.key === "eez" ? "eez" : inc.assessment.zone.key; navigate("legal"); };
  $("#incidentFocusBtn").onclick = () => { navigate("map", "focus"); if (f) selectFeature(f.id, { open: false, focus: true }); };
  $("#incidentDrawerBtn").onclick = () => { if (f) { navigate("map", "focus"); selectFeature(f.id, { open: true, focus: true }); } };
}

/* ------------------------------------------------------------------ legal */
function renderLegal() {
  const bands = $("#zoneBands");
  if (!bands) return;
  const rules = state.data.legal.rules;
  const zones = [
    { key: "territorial", code: "TS", label: "领海", range: "0–12 nm", color: "#35d6c8", desc: "主权及于水域、海床与底土；外国船舶享有无害通过权。" },
    { key: "contiguous", code: "CZ", label: "毗连区", range: "12–24 nm", color: "#e7b45b", desc: "防止和惩治海关、财政、移民、卫生等特定违法行为。" },
    { key: "eez", code: "EEZ", label: "专属经济区", range: "24–200 nm", color: "#5ba7e8", desc: "资源、科研、环保的主权权利与管辖权；顾及其他国家航行自由。" },
    { key: "high_seas", code: "HS", label: "公海", range: "> 200 nm", color: "#7f93a8", desc: "公海自由与船旗国专属管辖；登临权限于特定情形。" },
  ];
  bands.innerHTML = zones.map((z) => `<div class="zone-band" style="--c:${z.color}"><span>${z.range}</span><b>${z.label}</b><em>${z.desc}</em><div class="zone-code">${z.code} · ${rules.filter((r) => r.zone === z.key).length} RULES</div></div>`).join("");
  $$("#legalTabs button").forEach((b) => b.classList.toggle("active", b.dataset.legalTab === state.legalTab));
  const content = $("#legalContent");
  if (state.legalTab === "rules") {
    const filter = state.legalZone;
    const filtered = rules.filter((r) => filter === "all" || r.zone === filter || r.zone === "any");
    content.innerHTML = `
      <div class="filter-group" style="margin-bottom:8px">
        ${[["all", "全部"], ["territorial", "领海"], ["contiguous", "毗连区"], ["eez", "EEZ"], ["high_seas", "公海"], ["any", "跨海域/认知"]].map(([k, l]) => `<button class="chip ${filter === k ? "active" : ""}" data-legal-zone="${k}">${l}</button>`).join("")}
      </div>
      <div class="rule-grid">${filtered.map((r) => `<div class="rule-card" data-rule="${esc(r.id)}">
        <div class="rule-top"><h4>${esc(r.title)}</h4><span class="action-id">${esc(r.id)}</span></div>
        <div class="rule-meta"><span class="badge ${r.domain === "cognitive" ? "amber" : "teal"}">${esc(DOMAIN[r.domain] || r.domain)}</span><span class="badge">${esc(r.zone)}</span><span class="badge">威胁 ≥ ${r.threat_min}</span></div>
        <p>${esc(r.conditions)}</p>
        <div class="article-list">${(r.legal_basis || []).slice(0, 2).map((x) => `<span>${esc(x)}</span>`).join("")}</div>
      </div>`).join("")}</div>`;
    content.onclick = (e) => {
      const z = e.target.closest("[data-legal-zone]");
      if (z) { state.legalZone = z.dataset.legalZone; renderLegal(); return; }
      const r = e.target.closest("[data-rule]");
      if (r) openRuleDrawer(r.dataset.rule);
    };
  } else if (state.legalTab === "instruments") {
    content.innerHTML = `<div class="instrument-list">${state.data.legal.instruments.map((i) => `<div class="instrument-card">
      <div class="inst-top"><h4>${esc(i.title)}</h4><span class="badge teal">${esc(i.short)}</span></div>
      <p>${esc(i.note)}</p>
      <div class="inst-meta">${esc(i.publisher)} · 通过 ${esc(i.adopted)} · 生效 ${esc(i.in_force)}</div>
      <div class="article-list">${(i.key_articles || []).slice(0, 6).map((a) => `<span>${esc(a.ref)} ${esc(a.topic)}</span>`).join("")}</div>
      <div class="sc-actions"><a href="${esc(i.url)}" target="_blank" rel="noopener" class="ghost-btn" style="flex:1;justify-content:center">${icon("external")}官方来源</a>${(i.local_files || []).map((f) => `<a href="${esc(f.path)}" target="_blank" rel="noopener" class="ghost-btn">${icon("download")}${esc(f.language.toUpperCase())} PDF</a>`).join("")}</div>
    </div>`).join("")}</div>`;
  } else if (state.legalTab === "documents") {
    content.innerHTML = `<div class="instrument-list">${(state.data.legal.documents || []).map((d) => `<div class="instrument-card">
      <div class="inst-top"><h4>${esc(d.title)}</h4><span class="badge teal">${esc(d.language.toUpperCase())} · LOCAL PDF</span></div>
      <p>${esc(d.note)}</p>
      <div class="inst-meta">${(d.bytes / 1024).toFixed(0)} KB · SHA-256 ${esc(d.sha256.slice(0, 24))}…</div>
      <div class="sc-actions"><a class="ghost-btn" href="${esc(d.path)}" target="_blank" rel="noopener">${icon("download")}本地全文</a><a class="ghost-btn" href="${esc(d.source_url)}" target="_blank" rel="noopener">${icon("external")}联合国官方</a></div>
    </div>`).join("") || '<div class="empty-state" style="height:200px">暂无本地全文；请运行 tools/fetch_legal_docs.py</div>'}</div>`;
  } else {
    content.innerHTML = `<div class="prohibited-list">${state.data.legal.prohibited.map((p) => `<div class="prohibited-item"><b>${esc(p.id)}</b><span><b>${esc(p.title)}</b>${esc(p.reason)}</span></div>`).join("")}</div>`;
  }
}
function openRuleDrawer(id) {
  const r = state.data.legal.rules.find((x) => x.id === id);
  if (!r) return;
  const html = `
    <div class="drawer-section"><div class="sc-badges"><span class="badge ${r.domain === "cognitive" ? "amber" : "teal"}">${esc(DOMAIN[r.domain] || r.domain)}</span><span class="badge">${esc(r.zone)}</span><span class="badge">威胁 ${r.threat_min}–${r.threat_max}</span><span class="badge amber">${esc(r.authority)}</span></div></div>
    <div class="drawer-section"><h4>适用条件</h4><p>${esc(r.conditions)}</p></div>
    <div class="drawer-section"><h4>约束 / CONSTRAINTS</h4><p style="color:var(--amber)">${esc(r.constraints)}</p></div>
    <div class="drawer-section"><h4>法律依据</h4><div class="article-list">${(r.legal_basis || []).map((x) => `<span>${esc(x)}</span>`).join("")}</div></div>
    <div class="drawer-section"><h4>证据要求</h4><div class="sc-badges">${(r.evidence || []).map((x) => `<span class="badge">${esc(x)}</span>`).join("")}</div></div>
    <div class="drawer-section"><h4>升级 / 降级</h4><p>${esc(r.escalation)}</p></div>
    <div class="plan-warning">规则是辅助选项，不构成执法命令。具体行动必须由有权机关结合海域属性、目标身份、船旗国立场与现场安全逐案审查。</div>`;
  openDrawer("LEGAL RULE / " + r.id, r.title, html);
}
$("#legalTabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-legal-tab]");
  if (b) { state.legalTab = b.dataset.legalTab; renderLegal(); }
});

/* ------------------------------------------------------------------ cognitive */
function renderCognitive() {
  if (!$("#cogNarratives")) return;
  const c = state.data.cognitive;
  const narratives = [...c.narratives].sort((a, b) => b.volume - a.volume);
  const posts = c.posts;
  const avgTone = posts.reduce((s, p) => s + p.tone, 0) / Math.max(1, posts.length);
  const top = c.correlation.rows[0];
  $("#cogNarratives").textContent = narratives.length;
  $("#cogPosts").textContent = posts.length;
  $("#cogTone").textContent = avgTone.toFixed(2);
  $("#cogTop").textContent = top ? Math.round(top.correlation) : "—";
  $("#cogRisk").textContent = `${Math.min(100, Math.round(posts.filter((p) => p.synthetic).length / Math.max(1, posts.length) * 70 + 20))}%`;
  $("#narrativeBars").innerHTML = narratives.map((n) => `<div class="narrative-row" data-narrative="${esc(n.id)}">
    <div class="nr-title">${esc(n.title)}<span>${esc(n.frame)} · ${n.source_count} sources</span></div>
    <div class="nr-bar"><i style="width:${Math.min(100, n.volume)}%;background:${n.tone < -0.3 ? "linear-gradient(90deg,rgba(255,107,94,.35),#ff6b5e)" : "linear-gradient(90deg,rgba(232,180,90,.35),#e8b45a)"}"></i></div>
    <div class="nr-tone" style="color:${n.tone < -0.3 ? "var(--red)" : n.tone > 0.1 ? "var(--green)" : "var(--amber)"}">${n.tone.toFixed(2)}</div>
  </div>`).join("");
  $("#correlationList").innerHTML = c.correlation.rows.slice(0, 6).map((r) => {
    const pts = r.timeline.map((x) => [Number(x.hour.slice(0, 2)), x.count]);
    return `<div class="correlation-item"><div><b>${esc(r.incident_title)}</b><span>${esc(r.feature_name || "—")} · ${r.post_count} 条 · 语调 ${r.avg_tone.toFixed(2)}</span></div>${sparkline(pts.length > 1 ? pts : [[0, 0], [1, 1]], "#e8b45a")}<div class="corr-score">${Math.round(r.correlation)}</div></div>`;
  }).join("");
  $("#graphMeta").textContent = `${c.graph.metrics.nodes} nodes · ${c.graph.metrics.edges} edges`;
  $("#messageDrafts").innerHTML = `
    <div class="draft"><b>事实卡（草案）</b>时间、坐标、目标、行为与法律依据；附原始影像与 AIS 时间线；标注尚未核实的信息。中英双语，30 分钟内发布。</div>
    <div class="draft"><b>法律问答（草案）</b>说明海域属性、UNCLOS 条款与国内法章节；并列呈现各方立场；不把国内法直接等同于国际法。</div>
    <div class="draft"><b>第三方观察（草案）</b>邀请中立媒体/学者观察关键节点；明确安全边界；不选择性展示；观察结果与官方叙述不一致时公开更正。</div>`;
  requestAnimationFrame(drawGraph);
}
function drawGraph() {
  const canvas = $("#graphCanvas");
  if (!canvas || !state.data) return;
  const wrap = canvas.parentElement;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const w = Math.max(200, wrap.clientWidth - 20), h = 250;
  canvas.width = w * dpr; canvas.height = h * dpr;
  canvas.style.width = w + "px"; canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const nodes = state.data.cognitive.graph.nodes.map((n, i) => ({
    ...n,
    x: w / 2 + Math.cos(i * 2.399) * (30 + (i * 37) % 90),
    y: h / 2 + Math.sin(i * 2.399) * (20 + (i * 53) % 70),
    vx: 0, vy: 0,
  }));
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const edges = state.data.cognitive.graph.edges.map((e) => ({ ...e, a: byId.get(e.source), b: byId.get(e.target) })).filter((e) => e.a && e.b);
  for (let it = 0; it < 110; it++) {
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y;
        const d2 = dx * dx + dy * dy || 0.01;
        if (d2 < 9000) {
          const f = 24 / d2;
          dx *= f; dy *= f;
          a.vx += dx; a.vy += dy; b.vx -= dx; b.vy -= dy;
        }
      }
    }
    for (const e of edges) {
      const dx = e.b.x - e.a.x, dy = e.b.y - e.a.y;
      const d = Math.hypot(dx, dy) || 1;
      const f = (d - 68) * 0.0016;
      e.a.vx += dx / d * f * 10; e.a.vy += dy / d * f * 10;
      e.b.vx -= dx / d * f * 10; e.b.vy -= dy / d * f * 10;
    }
    for (const n of nodes) {
      n.vx += (w / 2 - n.x) * 0.0009;
      n.vy += (h / 2 - n.y) * 0.0009;
      n.x += clamp(n.vx, -4, 4); n.y += clamp(n.vy, -4, 4);
      n.vx *= 0.82; n.vy *= 0.82;
      n.x = clamp(n.x, 16, w - 16); n.y = clamp(n.y, 14, h - 14);
    }
  }
  const color = { narrative: "#e8b45a", post: "#5aa7ff", feature: "#6ad6c7", vessel: "#75d6a3", country: "#b58cff", source: "#7f9baa", incident: "#ff6b5e" };
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "rgba(3,12,18,.45)"; ctx.fillRect(0, 0, w, h);
  for (const e of edges) {
    ctx.strokeStyle = e.type === "frames" ? "rgba(232,180,90,.18)" : "rgba(120,180,190,.10)";
    ctx.lineWidth = e.type === "frames" ? 0.8 : 0.5;
    ctx.beginPath(); ctx.moveTo(e.a.x, e.a.y); ctx.lineTo(e.b.x, e.b.y); ctx.stroke();
  }
  for (const n of nodes) {
    const r = n.type === "narrative" || n.type === "incident" ? 4.2 : 2.6;
    ctx.fillStyle = color[n.type] || "#7f9baa";
    ctx.globalAlpha = n.type === "post" ? 0.6 : 0.9;
    ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, Math.PI * 2); ctx.fill();
    ctx.globalAlpha = 1;
  }
  const labeled = [...nodes].sort((a, b) => (b.weighted_degree || 0) - (a.weighted_degree || 0)).slice(0, 10);
  ctx.font = "9px 'Noto Sans SC', sans-serif"; ctx.fillStyle = "rgba(214,235,235,.82)";
  for (const n of labeled) {
    const label = String(n.label).length > 18 ? String(n.label).slice(0, 17) + "…" : String(n.label);
    ctx.fillText(label, n.x + 6, n.y - 4);
  }
}

/* ------------------------------------------------------------------ plans */
function renderPlans() {
  const list = $("#plansList");
  if (!list) return;
  const plans = state.plans || [];
  if (!plans.length) {
    list.innerHTML = `<div class="empty-state" style="height:240px"><svg><use href="#i-plan"/></svg><b>暂无方案</b><span>从事件威胁或地图对象生成。</span></div>`;
  } else {
    list.innerHTML = plans.map((p) => `<button class="plan-list-item ${state.currentPlan?.id === p.id ? "active" : ""}" data-plan="${esc(p.id)}">
      <div class="pl-top"><b>${esc(p.id)}</b><span class="badge ${p.status === "approved" ? "teal" : p.status === "rejected" ? "red" : "amber"}">${esc(p.status.toUpperCase())}</span></div>
      <h4>${esc(incidentById(p.incident_id)?.title || p.incident_id)}</h4>
      <div class="pl-meta"><span>v${p.version}</span><span>${dateOf(p.updated_at || p.created_at)}</span><span>${esc(p.created_by)}</span></div>
    </button>`).join("");
    list.onclick = (e) => {
      const b = e.target.closest("[data-plan]");
      if (b) loadPlan(b.dataset.plan);
    };
  }
  if (state.currentPlan) renderPlanDetail(state.currentPlan);
  else if (plans.length && !state.currentPlan) loadPlan(plans[0].id);
}
async function loadPlan(id) {
  try {
    const d = await api(`/api/plans/${encodeURIComponent(id)}`);
    state.currentPlan = d.plan;
    renderPlans();
    renderPlanDetail(d.plan);
  } catch (err) { toast(err.message, "err"); }
}
function renderPlanDetail(plan) {
  const el = $("#planDetail");
  if (!el || !plan) return;
  const e = plan.effects;
  const tasksByPhase = (pid) => (plan.tasks || []).filter((t) => t.phase === pid);
  const statusColor = plan.status === "approved" ? "var(--teal)" : plan.status === "rejected" ? "var(--red)" : "var(--amber)";
  el.innerHTML = `
    <div class="plan-head"><div><div class="eyebrow">JOINT PLAN / ${esc(plan.incident_id)}</div><h2>${esc(plan.incident_title)}</h2><div class="plan-id">${esc(plan.id)} · v${plan.version}</div><div class="plan-sub">生成 ${esc(dateOf(plan.created_at))} · 角色 ${esc(plan.created_by)} · 合成演练</div></div>
      <div class="plan-status"><b style="color:${statusColor}">${esc(plan.status.toUpperCase())}</b><span>${plan.approved_by ? "批准 " + esc(plan.approved_by) : "等待人工审查"}</span></div></div>
    <div class="plan-summary">${esc(plan.summary)}</div>
    <div class="effect-strip">
      <div class="effect-cell"><span>物理效果</span><b>${e.physical_effect}</b></div>
      <div class="effect-cell"><span>认知效果</span><b>${e.cognitive_effect}</b></div>
      <div class="effect-cell teal"><span>合法性</span><b>${e.legitimacy}</b></div>
      <div class="effect-cell teal"><span>一致性</span><b>${e.coherence}</b></div>
      <div class="effect-cell red"><span>升级风险</span><b>${e.escalation_risk}</b></div>
      <div class="effect-cell amber"><span>协同指数</span><b>${e.synergy_index}</b></div>
    </div>
    <div class="plan-section"><h4>双域编组 <span class="badge teal">PHYSICAL × COGNITIVE</span></h4><div class="sc-badges">${(plan.selected_actions?.physical || []).map((a) => `<span class="badge blue">${esc(ACTION_LABELS[a] || a)}</span>`).join("")}${(plan.selected_actions?.cognitive || []).map((a) => `<span class="badge amber">${esc(ACTION_LABELS[a] || a)}</span>`).join("")}</div><p class="tiny" style="margin-top:5px">${esc(e.interpretation)}</p></div>
    <div class="plan-section"><h4>阶段与任务 <span class="badge">${(plan.tasks || []).length} TASKS</span></h4><div class="phase-list">
      ${(plan.phases || []).map((p) => `<div class="phase-block"><div class="phase-head"><b>${esc(p.id)}</b><span>${esc(p.name)}</span><em>${p.start_min} → ${p.end_min} min</em></div>
        ${tasksByPhase(p.id).map((t) => `<div class="task-row"><span class="task-domain ${esc(t.domain)}">${esc(DOMAIN[t.domain] || t.domain)}</span><div><b>${esc(t.title)}</b><span>${esc(t.detail)}</span>${t.caution ? `<span style="color:var(--amber)">${esc(t.caution)}</span>` : ""}</div><span class="task-owner">${esc(t.owner)}</span><span class="task-time">${timeOf(t.start)}<br>${esc(t.gate)}</span></div>`).join("")}
      </div>`).join("")}
    </div></div>
    <div class="plan-section"><h4>双域融合机制</h4><div class="fusion-grid">${plan.fusion_mechanisms.map((f) => `<div class="fusion-item"><b>${esc(f.name)}</b><span>${esc(f.detail)}</span></div>`).join("")}</div></div>
    <div class="plan-section"><h4>决策闸门</h4><div class="gate-cards">${plan.decision_gates.map((g) => `<div class="gate-card"><b>${esc(g.gate)}</b><span>${esc(g.name)}</span><em>${esc(g.when)} · ${esc(g.owner)}</em></div>`).join("")}</div></div>
    <div class="plan-section"><h4>效果指标</h4><div class="kv-grid">${plan.metrics.map((m) => `<div class="kv"><span>${esc(m.label)}</span><b>${m.value}${esc(m.unit)} <em class="tiny" style="color:var(--muted-2);font-style:normal">目标 ${m.target}${esc(m.unit)}</em></b></div>`).join("")}</div></div>
    <div class="plan-section"><h4>约束与情报缺口</h4><div class="fusion-grid"><div class="fusion-item"><b>约束</b><span>${plan.constraints.map(esc).join("<br>")}</span></div><div class="fusion-item"><b>情报缺口</b><span>${plan.intelligence_gaps.map(esc).join("<br>")}</span></div></div></div>
    <div class="plan-actions">
      ${plan.status === "draft" && state.role !== "observer" ? `<button class="primary-btn" id="approvePlanBtn">${icon("check")}提交批准</button><button class="ghost-btn" id="rejectPlanBtn">驳回</button>` : ""}
      <a class="ghost-btn" href="/api/plans/${encodeURIComponent(plan.id)}.md" target="_blank">${icon("download")}Markdown</a>
      <a class="ghost-btn" href="/api/export/plans/${encodeURIComponent(plan.id)}.json" target="_blank">${icon("download")}JSON</a>
      <button class="ghost-btn" id="printPlanBtn">打印</button>
    </div>
    <div class="plan-warning">${esc(plan.disclaimer)}</div>`;
  $("#approvePlanBtn")?.addEventListener("click", () => decidePlan(plan.id, "approved"));
  $("#rejectPlanBtn")?.addEventListener("click", () => decidePlan(plan.id, "rejected"));
  $("#printPlanBtn")?.addEventListener("click", () => window.print());
}
async function decidePlan(id, decision) {
  try {
    const d = await api(`/api/plans/${encodeURIComponent(id)}/decision`, {
      method: "POST", body: JSON.stringify({ decision, note: decision === "approved" ? "人工审查通过（演示）" : "退回修改（演示）" }),
    });
    state.currentPlan = d.plan;
    toast(d.note || "已更新");
    await refreshPlans();
    renderPlanDetail(d.plan);
    await refreshAudit();
  } catch (err) { toast(err.message, "err"); }
}
async function refreshPlans() {
  try {
    const d = await api("/api/plans");
    state.plans = d.plans || [];
    renderPlans();
  } catch (err) { toast(err.message, "err"); }
}
async function generatePlan(incidentId, actions = null, options = {}) {
  try {
    const body = { incident_id: incidentId, options };
    if (actions?.length) body.actions = actions;
    const d = await api("/api/plans", { method: "POST", body: JSON.stringify(body) });
    state.currentPlan = d.plan;
    await refreshPlans();
    navigate("plans");
    renderPlanDetail(d.plan);
    await refreshAudit();
    toast(`已生成 ${d.plan.id} · 协同指数 ${d.plan.effects.synergy_index}`);
  } catch (err) { toast(err.message, "err", 5200); }
}
function planForFeature(id) {
  const inc = state.data.incidents.filter((i) => i.feature_id === id).sort((a, b) => b.assessment.score - a.assessment.score)[0];
  if (!inc) return toast("该岛礁暂无关联事件，无法生成方案", "err");
  generatePlan(inc.id, defaultActions(inc));
}
function planForVessel(id) {
  const inc = state.data.incidents.filter((i) => i.vessel_ids.includes(id)).sort((a, b) => b.assessment.score - a.assessment.score)[0];
  if (!inc) return toast("该舰船暂无关联事件，无法生成方案", "err");
  generatePlan(inc.id, defaultActions(inc));
}

/* ------------------------------------------------------------------ architecture */
const ONTO_LABELS = {
  feature: "岛礁", vessel: "演示舰船", reference_vessel: "公开参考舰", vessel_class: "舰级",
  incident: "事件", country: "国家/地区", sea_area: "海区", legal_rule: "法律规则",
  legal_instrument: "法律文本", narrative: "叙事", post: "报道", source: "来源",
};
const ONTO_LINKS = {
  feature: ["features", "overview", ""], vessel: ["vessels", "overview", ""],
  reference_vessel: ["vessels", "overview", "reference"], vessel_class: ["vessels", "overview", ""],
  incident: ["incidents", "overview", ""], country: ["features", "overview", ""],
  sea_area: ["map", "overview", ""], legal_rule: ["legal", "overview", ""],
  legal_instrument: ["legal", "overview", ""], narrative: ["cognitive", "overview", ""],
  post: ["cognitive", "overview", ""], source: ["data", "overview", ""],
};
const ACTION_LINKS = {
  assess_incident: ["incidents", ""], select_legal_options: ["legal", ""],
  generate_plan: ["plans", ""], refresh_data: ["data", ""],
  extend_object_type: ["arch", "ontologyPanel"],
};
const FUNCTION_LINKS = {
  situation_summary: ["map", ""], feature_context: ["features", ""], vessel_context: ["vessels", ""],
  threat_ranking: ["incidents", ""], legal_options: ["legal", ""], warning_scan: ["warnings", ""],
  narrative_context: ["cognitive", ""], evidence_gaps: ["incidents", ""],
  redteam_review: ["incidents", ""], search: ["features", ""], report_brief: ["plans", ""],
};
async function renderArchitecture(force = false) {
  if (!state.data) return;
  if (state.archLoading) return;
  if (state.arch && !force) return renderArchitectureView();
  state.archLoading = true;
  const box = $("#archResult");
  if (box) box.innerHTML = `<div class="panel-card"><div class="tiny">正在装载四层架构状态…</div></div>`;
  try {
    const [arch, schema, agents, skills, orchs, runs, warn, biz] = await Promise.all([
      api("/api/v2/architecture"),
      api("/api/v2/ontology/schema"),
      api("/api/v2/agents"),
      api("/api/v2/skills"),
      api("/api/v2/orchestrations"),
      api("/api/v2/runs"),
      api("/api/v2/business/warnings"),
      api("/api/v2/business/overview"),
    ]);
    state.arch = { arch, schema, agents, skills: skills.skills || [], orchs: orchs.orchestrations || [], runs: runs.runs || [], warn, biz };
    state.warnings = warn;
    renderArchitectureView();
    if (state.view === "arch") renderContextRail("arch");
  } catch (err) {
    toast("四层架构接口不可用：" + err.message, "err", 6000);
    if (box) box.innerHTML = `<div class="panel-card"><div class="tiny">v2 分层接口未就绪；请重启服务。</div></div>`;
  } finally {
    state.archLoading = false;
  }
}
function renderArchitectureView() {
  const a = state.arch;
  if (!a) return;
  const { arch, schema, agents, skills, orchs, runs, warn, biz } = a;
  const layer = Object.fromEntries((arch.layers || []).map((x) => [x.id, x]));
  $("#archVersion").textContent = `v${arch.version} · FOUR LAYERS`;
  $("#archData").textContent = `${layer.data?.objects ?? "—"} objects · ${layer.data?.sources ?? "—"} sources`;
  $("#archOntology").textContent = `${layer.ontology?.object_types ?? "—"} types · ${layer.ontology?.objects ?? "—"} objects · ${layer.ontology?.links ?? "—"} links`;
  $("#archAgent").textContent = `${layer.agent?.agents ?? "—"} agents · ${layer.agent?.skills ?? "—"} skills · ${layer.agent?.orchestrations ?? "—"} DAGs`;
  $("#archBusiness").textContent = `${layer.business?.services ?? "—"} services · ${layer.business?.warnings?.total ?? warn.counts?.total ?? "—"} warnings`;
  $("#ontologyMeta").textContent = `${schema.version} · ${schema.counts.objects} objects / ${schema.counts.links} links`;
  $("#ontologySummary").innerHTML = `<span class="badge teal">${schema.object_types.length} OBJECT TYPES</span><span class="badge blue">${schema.link_types.length} LINK TYPES</span><span class="badge amber">${schema.actions.length} ACTIONS</span><span class="badge">${schema.functions.length} FUNCTIONS</span><span class="badge">${schema.rules.length} RULES</span>`;
  $("#ontologyTypes").innerHTML = schema.object_types.map((t) => {
    const l = ONTO_LINKS[t.name] || ["arch", "overview", ""];
    return `<button type="button" class="onto-type" data-link-view="${l[0]}" data-link-mode="${l[1]}" data-link-hash="${l[2]}" ${l[2] === "reference" ? 'data-link-vessel="reference"' : ""} title="打开 ${esc(t.label)}"><span>${esc(t.name)} · ${esc(t.label)}</span><b>${esc(ONTO_LABELS[t.name] || t.label)}</b><em>${schema.counts.objects_by_type[t.name] || 0}<small>↗</small></em></button>`;
  }).join("");
  $("#ontologyActions").innerHTML = schema.actions.map((x) => {
    const l = ACTION_LINKS[x.id] || ["arch", "ontologyPanel"];
    return `<button type="button" class="onto-link" data-link-view="${l[0]}" data-link-hash="${l[1]}" title="打开动作工作区"><b>${esc(x.id)}</b> ${esc(x.label)}</button>`;
  }).join("") + schema.functions.map((x) => {
    const l = FUNCTION_LINKS[x.id] || ["arch", "ontologyPanel"];
    return `<button type="button" class="onto-link" data-link-view="${l[0]}" data-link-hash="${l[1]}" title="打开函数结果页"><b>fn:${esc(x.id)}</b> ${esc(x.label)}</button>`;
  }).join("");
  $("#agentLayerMeta").textContent = `${agents.agents.length} AGENTS · LLM ${agents.llm_available ? "READY" : "RULE FALLBACK"}`;
  $("#archAgents").innerHTML = agents.agents.map((x) => `<button type="button" class="arch-agent" data-link-view="task" data-link-hash="agentRoster" title="打开智能体编队"><div><b>${esc(x.name)}</b><span>${esc((x.capabilities || []).join(" / ") || "通用")}</span></div><div style="text-align:right"><span class="mode ${x.mode}">${esc(x.mode.toUpperCase())}</span><br><span>${esc(x.model)} ↗</span></div></button>`).join("");
  $("#skillMeta").textContent = `${skills.length} LOADED`;
  $("#archSkills").innerHTML = skills.slice(0, 15).map((s) => `<button type="button" class="skill-row" data-link-view="task" data-link-hash="agentRoster" title="在智能任务中使用该 SKILL"><div><b>${esc(s.name)}</b><span>${esc(s.id)} · ${esc(s.kind)}:${esc(s.target)}</span></div><em>${esc(s.safety || "read_only")} ↗</em></button>`).join("");
  $("#orchList").innerHTML = orchs.map((o) => `<div class="orch-row"><div><b>${esc(o.name)}</b><span>${esc(o.description)}</span></div><button data-orch-run="${esc(o.id)}">运行</button></div>`).join("");
  $("#runMeta").textContent = `${runs.length} RUNS`;
  $("#runList").innerHTML = runs.length ? runs.slice(0, 8).map((r) => `<button type="button" class="run-row" data-run-id="${esc(r.id)}" title="查看运行详情"><b>${esc(r.id)}</b><span>${esc(r.orchestration_id)}</span><span class="st ${esc(r.status)}">${esc(r.status)} ↗</span></button>`).join("") : `<div class="tiny">尚无编排运行。</div>`;
  const sc = biz.situation?.stats || state.data.stats;
  $("#businessGrid").innerHTML = `
    <button type="button" class="biz-card" data-link-view="map" title="打开态势总览"><span>态势</span><b>${sc?.vessels_total ?? "—"}</b><em>演示目标 · ${sc?.features_total ?? "—"} 岛礁 ↗</em></button>
    <button type="button" class="biz-card" data-link-view="incidents" title="打开事件与威胁"><span>威胁</span><b>${biz.threat?.high ?? "—"}</b><em>高风险 · ${biz.threat?.total ?? "—"} 事件 ↗</em></button>
    <button type="button" class="biz-card" data-link-view="warnings" title="打开预警中心"><span>预警</span><b>${warn.counts?.total ?? "—"}</b><em>${warn.counts?.high ?? 0} high · ${warn.counts?.medium ?? 0} medium ↗</em></button>
    <button type="button" class="biz-card" data-link-view="legal" title="打开法律规则"><span>法律</span><b>${state.data.legal?.rules?.length ?? "—"}</b><em>规则 · ${state.data.legal?.instruments?.length ?? "—"} 文本 ↗</em></button>
    <button type="button" class="biz-card" data-link-view="cognitive" title="打开认知态势"><span>认知</span><b>${state.data.cognitive?.narratives?.length ?? "—"}</b><em>叙事 · ${state.data.cognitive?.posts?.length ?? "—"} 报道 ↗</em></button>
    <button type="button" class="biz-card" data-link-view="plans" title="打开联合方案"><span>方案</span><b>${biz.plans ?? "—"}</b><em>已生成联合方案 ↗</em></button>`;
  const portLinks = { data: ["data", ""], ontology: ["arch", "ontologyPanel"], agents: ["arch", "agentPanel"], business: ["arch", "businessPanel"] };
  $("#interfaceGrid").innerHTML = Object.entries(arch.interfaces || {}).map(([k, v]) => {
    const l = portLinks[k] || ["arch", ""];
    return `<button type="button" class="interface-item" data-link-view="${l[0]}" data-link-hash="${l[1]}" title="打开 ${k} 层"><b>${esc(k)}_port ↗</b><span>${v.map(esc).join(" · ")}</span></button>`;
  }).join("");
  const box = $("#archResult");
  if (box) box.innerHTML = `<div class="panel-card"><div class="panel-head"><b>层间契约</b><span>ISOLATION / ELASTICITY</span></div><div class="interface-grid"><div class="interface-item"><b>DataPort</b><span>snapshot · normalize · validate · refresh</span></div><div class="interface-item"><b>OntologyPort</b><span>schema · objects · actions · functions · rules</span></div><div class="interface-item"><b>AgentPort</b><span>agents · skills · orchestrate · runs</span></div><div class="interface-item"><b>BusinessPort</b><span>situation · threat · warning · legal · cognitive · plan</span></div></div></div>`;
  renderRailSystem();
  updateWarningBadge();
}
async function runOrchestration(id) {
  try {
    const d = await api(`/api/v2/orchestrations/${encodeURIComponent(id)}/run`, {
      method: "POST", body: JSON.stringify({ context: {} }),
    });
    const run = d.run;
    const steps = (run.steps || []).map((s) => `<div class="task-agent-row"><b>${esc(s.node)}</b><span class="tag ${s.status === "ok" ? "rule" : "llm"}">${esc(s.status)}</span><span>${esc(s.skill)} · ${s.duration_ms}ms${s.error ? " · " + esc(s.error) : ""}</span></div>`).join("");
    const resultHtml = `<div class="panel-card"><div class="panel-head"><b>编排运行 ${esc(run.id)}</b><span>${esc(run.status.toUpperCase())} · ${run.steps.length} STEPS</span></div><div class="task-agent-log">${steps}</div><div class="plan-warning">${esc(run.boundary)}</div></div>`;
    toast(`编排完成：${run.status} · ${run.steps.length} 步`);
    await renderArchitecture(true);
    const box = $("#archResult");
    if (box) box.innerHTML = resultHtml;
  } catch (err) { toast("编排运行失败：" + err.message, "err", 6000); }
}
function updateWarningBadge() {
  const c = state.warnings?.counts?.total;
  $$("[data-count='warnings']").forEach((e) => { if (c != null) e.textContent = c; });
}
async function renderWarnings(force = false) {
  if (!state.data || state.warningsLoading) return;
  if (state.warnings && !force) return renderWarningsView();
  state.warningsLoading = true;
  try {
    const d = await api("/api/v2/business/warnings");
    state.warnings = d;
    renderWarningsView();
  } catch (err) { toast("预警服务不可用：" + err.message, "err"); }
  finally { state.warningsLoading = false; }
}
function renderWarningsView() {
  const w = state.warnings;
  if (!w) return;
  $("#warningMeta").textContent = `${w.counts?.total || 0} WARNINGS · ${w.generated_at ? timeOf(w.generated_at) : "—"}`;
  $("#warningSummary").innerHTML = `
    <div class="warning-metric red"><span>严重</span><b>${w.counts?.severe ?? 0}</b><em>SEVERE</em></div>
    <div class="warning-metric amber"><span>高</span><b>${w.counts?.high ?? 0}</b><em>HIGH</em></div>
    <div class="warning-metric teal"><span>中 / 提示</span><b>${(w.counts?.medium ?? 0) + (w.counts?.info ?? 0)}</b><em>MEDIUM / INFO</em></div>
    <div class="warning-metric"><span>总计</span><b>${w.counts?.total ?? 0}</b><em>TRIGGERS</em></div>`;
  $("#warningList").innerHTML = (w.items || []).map((x) => `<button class="warning-card ${esc(x.severity)}" data-warning-incident="${esc(x.incident_id || "")}">
    <span class="warning-sev">${esc((x.severity || "").toUpperCase())}</span>
    <span class="warning-copy"><b>${esc(x.title || x.type)}</b><span>${esc(x.message)}</span><em>${esc(x.recommendation || "")} · ${esc(x.feature || "")} ${esc(x.zone || "")} ${x.score ? "· 威胁 " + x.score : ""}</em></span>
    <span class="warning-time">${esc(x.time ? timeOf(x.time) : "")}</span>
  </button>`).join("") || `<div class="empty-state" style="height:220px">当前没有触发预警。</div>`;
  renderRailWarnings();
  if (state.view === "warnings") renderContextRail("warnings");
  updateWarningBadge();
}

/* ------------------------------------------------------------------ data */
function renderData() {
  if (!$("#sourceList")) return;
  const sources = [...state.data.sources].sort((a, b) => b.reliability - a.reliability);
  $("#sourceList").innerHTML = sources.map((s) => {
    const inner = `<b>${esc(s.name)}</b><span class="src-org">${esc(s.org)}</span><span class="src-type">${esc(s.type)} · ${esc(s.coverage)}</span><span class="src-status ${esc(s.status)}">${esc(s.status)}${s.url ? " ↗" : ""}</span>`;
    return s.url ? `<a class="source-row" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer" title="打开来源：${esc(s.name)}">${inner}</a>` : `<div class="source-row">${inner}</div>`;
  }).join("");
  const stats = state.data.stats;
  const v = state.data.validation || {};
  const ds = state.data.data_status || {};
  const livePosts = v.counts?.live_posts ?? 0;
  const syntheticPosts = v.counts?.synthetic_posts ?? state.data.cognitive?.posts?.length ?? 0;
  const wxAge = v.freshness?.weather_age_hours;
  if ($("#dataSummary")) {
    $("#dataSummary").innerHTML = `
      <div class="data-metric"><span>数据版本</span><b title="${esc(v.version?.version || "")}">${esc((v.version?.version || "—").replace("sha256:", "").slice(0, 12))}</b></div>
      <div class="data-metric"><span>记录总数</span><b>${stats.features_total + stats.vessels_total + stats.reference_vessels + stats.incidents_total}</b></div>
      <div class="data-metric"><span>校验结果</span><b class="${v.ok ? "ok" : "bad"}">${esc(v.overall || "UNKNOWN")}</b></div>
      <div class="data-metric"><span>海况时效</span><b class="${wxAge == null ? "warn" : wxAge > 12 ? "bad" : "ok"}">${wxAge == null ? "—" : wxAge + " h"}</b></div>
      <div class="data-metric"><span>新闻 LIVE / DEMO</span><b class="${livePosts ? "ok" : "warn"}">${livePosts} / ${syntheticPosts}</b></div>
      <div class="data-metric"><span>最近全量刷新</span><b class="${ds?.partial ? "warn" : ds?.ok ? "ok" : "bad"}">${esc(ds ? (ds.partial ? "PARTIAL" : ds.ok ? "OK" : "ERROR") : "未执行")} ${ds?.finished_at ? dateOf(ds.finished_at) : ""}</b></div>`;
  }
  if ($("#validationSummary")) {
    const issues = v.issues || [];
    $("#validationMeta").textContent = `${v.errors || 0} ERRORS · ${v.warnings || 0} WARNINGS · ${v.version?.files?.length || 0} FILES`;
    $("#validationSummary").innerHTML = `<div class="validation-summary"><span class="badge ${v.ok ? "teal" : "red"}">${v.ok ? "SCHEMA / REFS / HASH OK" : "HAS ERRORS"}</span><span class="badge">坐标与引用检查</span><span class="badge">UNCLOS 文件 SHA-256</span><span class="badge amber">OSM 记录不推断主权</span>${livePosts ? `<span class="badge teal">LIVE NEWS ${livePosts}</span>` : `<span class="badge amber">仅演示新闻</span>`}</div>`;
    $("#validationList").innerHTML = issues.length ? issues.slice(0, 18).map((x) => `<div class="validation-item"><span class="sev ${esc(x.severity)}">${esc(x.severity.toUpperCase())}</span><b>${esc(x.collection)} / ${esc(x.id || "—")}</b><span>${esc(x.message)}</span></div>`).join("") : `<div class="tiny" style="color:var(--green)">未发现 schema、坐标、引用或哈希问题。</div>`;
  }
  $("#healthGrid").innerHTML = `
    <div class="health-cell"><span>数据版本</span><b>${esc((v.version?.version || "—").replace("sha256:", "").slice(0, 14))}</b></div>
    <div class="health-cell"><span>轨迹点</span><b>${stats.track_points.toLocaleString()}</b></div>
    <div class="health-cell"><span>海况模式</span><b>${esc((state.data.weather.mode || "cached").toUpperCase())}</b></div>
    <div class="health-cell"><span>校验</span><b>${v.ok ? "PASS" : "CHECK"}</b></div>
    <div class="health-cell"><span>方案数</span><b>${state.data.counts?.plans ?? 0}</b></div>
    <div class="health-cell"><span>任务数</span><b>${state.data.counts?.tasks ?? 0}</b></div>`;
  $("#healthMeta").textContent = `UPDATED ${timeOf(state.data.updated_at)}`;
  const audit = state.data.audit || [];
  $("#auditMeta").textContent = `SHA-256 · ${state.data.audit_integrity?.entries ?? audit.length} ENTRIES · ${state.data.audit_integrity?.ok ? "OK" : "CHECK"}`;
  $("#auditList").innerHTML = audit.length ? audit.slice(0, 14).map((a) => `<div class="audit-row"><span class="seq">#${a.seq}</span><span class="act">${esc(a.action)} <em style="font-style:normal;color:var(--muted-2)">${esc(a.object_id)}</em></span><span class="hash">${esc(a.hash.slice(0, 14))}…</span><span class="tiny">${timeOf(a.ts)}</span></div>`).join("") : `<div class="tiny" style="padding:10px">尚无审计记录。生成或批准方案后写入哈希链。</div>`;
  const runs = state.data.ingest_runs || [];
  $("#ingestList").innerHTML = runs.length ? runs.slice(0, 10).map((r) => `<div class="ingest-row"><i style="background:${r.status === "ok" ? "var(--green)" : r.status === "partial" ? "var(--amber)" : "var(--red)"}"></i><b>${esc(r.source_id)}</b><span>${esc(r.status)} · ${timeOf(r.ts)}</span></div>`).join("") : `<div class="tiny" style="padding:10px">尚未执行实时采集。</div>`;
  $("#boundaryText").textContent = state.data.meta.data_boundary;
}
async function refreshWeather() {
  try {
    const d = await api("/api/ingest/weather", { method: "POST", body: "{}" });
    state.data.weather = d.weather;
    state.data.stats.weather_mode = d.weather.mode;
    state.globe?.setData(mapPayload());
    state.chart?.setData(mapPayload());
    renderStats(); renderFreshness(); renderData();
    toast(`海况已刷新 · ${d.weather.mode.toUpperCase()} · 最大浪高 ${fmt1(d.weather.summary.max_wave_m)} m`);
    await refreshAudit();
  } catch (err) { toast(err.message, "err", 5200); }
}
async function refreshNews() {
  try {
    const d = await api("/api/ingest/news", { method: "POST", body: JSON.stringify({ query: "South China Sea", limit: 20 }) });
    await reload();
    toast(`新闻抓取完成：新增 ${d.added} 条，拉取 ${d.fetched} 条`);
  } catch (err) {
    toast("新闻抓取失败：" + err.message, "err", 6500);
    await refreshAudit();
  }
}
async function refreshAllData() {
  const btn = $("#refreshAll");
  if (!btn) return;
  btn.disabled = true;
  const old = btn.innerHTML;
  btn.innerHTML = `${icon("clock")}更新中…`;
  try {
    const d = await api("/api/data/refresh", { method: "POST", body: JSON.stringify({ news: true }) });
    await reload();
    const v = d.validation || {};
    const errs = d.status?.errors || [];
    toast(`全量更新${errs.length ? "部分完成" : "完成"}：校验 ${v.overall || "—"} · 新闻新增 ${d.status?.news?.added ?? 0} · 海况 ${d.status?.weather?.mode || "—"}${errs.length ? " · " + errs.join(" / ") : ""}`,
      errs.length ? "err" : "ok", 8000);
  } catch (err) {
    toast("全量更新失败：" + err.message, "err", 7000);
  } finally {
    btn.disabled = false;
    btn.innerHTML = old;
  }
}
async function validateData() {
  try {
    const d = await api("/api/data/validate");
    state.data.validation = d;
    renderData();
    toast(`校验完成：${d.overall} · ${d.errors} errors / ${d.warnings} warnings`, d.ok ? "ok" : "err");
  } catch (err) { toast(err.message, "err"); }
}
async function reload() {
  const data = await api("/api/bootstrap");
  const keep = state.selected;
  state.data = data;
  state.plans = data.plans || [];
  state.selected = keep;
  state.globe?.setData(mapPayload());
  state.chart?.setData(mapPayload());
  renderAll();
}
async function refreshAudit() {
  try {
    const d = await api("/api/audit");
    state.data.audit = d.audit;
    state.data.audit_integrity = d.integrity;
    state.data.counts = { ...(state.data.counts || {}), audit: d.audit.length };
    renderData();
  } catch {}
}

/* ------------------------------------------------------------------ task workbench */
const TASK_EXAMPLES = {
  "仁爱礁": "针对仁爱礁补给编队，生成未来24小时联合执法方案。避免登临，优先取证和降级，中英双语，并邀请第三方观察。",
  "铁线礁": "针对铁线礁登礁活动，生成12小时取证与法律澄清方案，避免武力，优先监视、证据包和热线沟通。",
  "万安滩": "评估万安滩调查船作业风险，生成48小时监视与外交沟通方案，避免登临，要求中英双语法律简报。",
  "黄岩岛": "针对黄岩岛渔船群聚集，生成护渔与航行安全方案，优先喊话、取证、渔民安全通告和热线降级。",
  "外军": "对外军驱逐舰中沙以东通过，生成监视伴航与CUES沟通方案，不得登临，配置热线、法律简报和第三方观察。",
};
function getTaskOptions() {
  const constraints = $$("#taskConstraints input:checked").map((x) => x.value);
  return {
    risk_tolerance: $("#taskRisk").value,
    time_window_hours: Number($("#taskWindow").value),
    language: $("#taskLanguage").value,
    constraints,
  };
}
function renderTask() {
  if (!$("#view-task")) return;
  if (!$("#taskInput").value && !state.taskResult) $("#taskInput").value = TASK_EXAMPLES["仁爱礁"];
  $("#taskRunHint").textContent = `角色：${$("#role").selectedOptions[0].textContent} · 服务端校验写权限`;
  if (state.taskBrief) renderTaskBrief(state.taskBrief, $("#taskParse"));
  if (state.taskResult) renderTaskResult(state.taskResult);
  renderAgentRoster();
  renderTaskHistory();
  refreshAgents();
  refreshTaskHistory();
}
async function refreshAgents() {
  try {
    const d = await api("/api/agents");
    state.agents = d;
    renderAgentRoster();
  } catch (err) { /* task page remains usable with rule fallback */ }
}
function renderAgentRoster() {
  const el = $("#agentRoster");
  if (!el) return;
  const status = state.agents;
  if (!status) { el.innerHTML = `<div class="tiny">正在读取智能体绑定…</div>`; return; }
  const agents = status.agents || [];
  const llm = agents.filter((a) => a.mode === "llm").length;
  $("#agentRosterMeta").textContent = `${llm}/${agents.length} LLM · ${agents.length - llm} RULE`;
  $("#agentModeChip").textContent = status.llm_available ? `LLM READY · ${llm} AGENTS` : "RULE ENGINE · LLM NOT CONFIGURED";
  el.innerHTML = agents.map((a) => `<div class="agent-card">
    <div class="ac-top"><b>${esc(a.name)}</b><span class="ac-mode ${esc(a.mode)}">${esc(a.mode === "llm" ? "LLM" : "RULE")}</span></div>
    <span>${esc(a.provider)} · ${esc(a.model)}</span><span>${esc(a.status === "ready" ? "已连接" : a.reason || "规则回退")}</span>
  </div>`).join("");
}
async function refreshTaskHistory() {
  try {
    const d = await api("/api/tasks");
    state.taskHistory = d.tasks || [];
    renderTaskHistory();
  } catch { }
}
function renderTaskHistory() {
  const el = $("#taskHistory");
  if (!el) return;
  const tasks = state.taskHistory || [];
  $("#taskHistoryMeta").textContent = `${tasks.length} RUNS`;
  el.innerHTML = tasks.length ? tasks.slice(0, 8).map((t) => `<button class="task-history-item" data-task-id="${esc(t.id)}"><b>${esc(t.id)} · ${esc(t.status)}</b><span>${esc(t.user_input)}</span></button>`).join("") : `<div class="tiny">尚无任务。运行一次多智能体任务后会在此留档。</div>`;
}
function renderTaskBrief(brief, target) {
  if (!target || !brief) return;
  const constraintLabels = {
    avoid_boarding: "避免登临", avoid_force: "避免武力", minimize_escalation: "优先降级",
    preserve_evidence: "证据先行", third_party: "第三方观察", bilingual: "中英双语",
    no_publicity: "暂不公开", daylight: "白天实施", short_window: "压缩窗口",
  };
  target.innerHTML = `<div class="brief-grid">
    <div class="brief-item"><span>目标</span><b>${esc(brief.target_label || "—")}</b></div>
    <div class="brief-item"><span>意图</span><b>${esc(brief.intent)}</b></div>
    <div class="brief-item"><span>时间窗</span><b>${brief.time_window_hours} 小时</b></div>
    <div class="brief-item"><span>风险偏好</span><b>${esc(brief.risk_tolerance)}</b></div>
    <div class="brief-item"><span>语言</span><b>${esc(brief.language)}</b></div>
    <div class="brief-item"><span>目标摘要</span><b>${esc(brief.objective_text)}</b></div>
  </div>
  <div class="sc-badges">${(brief.constraints || []).map((c) => `<span class="badge teal">${esc(constraintLabels[c] || c)}</span>`).join("")}</div>
  ${(brief.questions || []).length ? `<div class="brief-questions">${brief.questions.map(esc).join("<br>")}</div>` : `<div class="tiny" style="margin-top:6px;color:var(--green)">未发现必须澄清的冲突；可以运行。</div>`}`;
}
async function parseTask() {
  const text = $("#taskInput").value.trim();
  if (!text) return toast("请先输入任务需求", "err");
  try {
    const d = await api("/api/tasks/parse", { method: "POST", body: JSON.stringify({ text }) });
    state.taskBrief = d.brief;
    renderTaskBrief(d.brief, $("#taskParse"));
    toast("任务解析完成");
  } catch (err) { toast(err.message, "err"); }
}
async function runTask() {
  const text = $("#taskInput").value.trim();
  if (!text) return toast("请先输入任务需求", "err");
  if (state.role === "observer") return toast("观察员角色只读；请切换为参谋/法制/指挥员", "err");
  if (state.taskRunning) return;
  state.taskRunning = true;
  const btn = $("#runTaskBtn");
  btn.disabled = true;
  btn.innerHTML = `${icon("clock")}智能体运行中…`;
  try {
    const d = await api("/api/tasks", { method: "POST", body: JSON.stringify({ text, options: getTaskOptions() }) });
    state.taskResult = d.task;
    state.taskBrief = d.task.brief;
    state.currentPlan = d.task.plan;
    renderTaskBrief(d.task.brief, $("#taskParse"));
    renderTaskResult(d.task);
    await refreshTaskHistory();
    await refreshPlans();
    toast(`任务完成 · ${d.task.id} · 协同指数 ${d.task.plan.effects.synergy_index}`);
  } catch (err) {
    toast(err.message, "err", 6500);
  } finally {
    state.taskRunning = false;
    btn.disabled = false;
    btn.innerHTML = `运行多智能体${icon("spark")}`;
  }
}
function renderTaskResult(task) {
  const el = $("#taskResult");
  if (!el) return;
  const plan = task.plan;
  const e = plan.effects;
  const modeCounts = (task.agents || []).reduce((acc, a) => { acc[a.mode] = (acc[a.mode] || 0) + 1; return acc; }, {});
  el.innerHTML = `
    <div class="panel-card">
      <div class="task-result-head"><div><div class="eyebrow">TASK RUN / ${esc(task.id)}</div><h2>${esc(task.brief?.target_label || task.incident_id)} · 联合任务简报</h2><div class="tiny">${esc(dateOf(task.created_at))} · ${esc(task.created_by)} · ${esc(plan.id)}</div></div><span class="badge ${task.status === "completed" ? "teal" : "amber"}">${esc(task.status.toUpperCase())}</span></div>
      <div class="task-summary">${esc(task.summary || plan.summary)}</div>
      <div class="brief-grid">
        <div class="brief-item"><span>事件</span><b>${esc(task.incident_id)}</b></div>
        <div class="brief-item"><span>时间窗</span><b>${esc(plan.time_window_hours || 24)} 小时</b></div>
        <div class="brief-item"><span>物理域</span><b>${esc((plan.selected_actions?.physical || []).map((a) => ACTION_LABELS[a] || a).join(" / "))}</b></div>
        <div class="brief-item"><span>认知域</span><b>${esc((plan.selected_actions?.cognitive || []).map((a) => ACTION_LABELS[a] || a).join(" / "))}</b></div>
      </div>
      <div class="effect-strip">
        <div class="effect-cell"><span>物理效果</span><b>${e.physical_effect}</b></div>
        <div class="effect-cell"><span>认知效果</span><b>${e.cognitive_effect}</b></div>
        <div class="effect-cell teal"><span>合法性</span><b>${e.legitimacy}</b></div>
        <div class="effect-cell teal"><span>一致性</span><b>${e.coherence}</b></div>
        <div class="effect-cell red"><span>升级风险</span><b>${e.escalation_risk}</b></div>
        <div class="effect-cell amber"><span>协同指数</span><b>${e.synergy_index}</b></div>
      </div>
      <div class="task-agent-log">
        ${(task.agents || []).map((a) => `<div class="task-agent-row"><b>${esc(a.name)}</b><span class="tag ${esc(a.mode)}">${esc(a.mode === "llm" ? "LLM" : "RULE")}</span><span>${esc(a.summary)}<em>${esc(a.provider)} · ${esc(a.model)} · ${a.duration_ms}ms${a.advisory ? " · 已附模型建议" : ""}</em></span></div>`).join("")}
      </div>
      <div class="plan-section"><h4>红队审查 <span class="badge ${task.redteam?.length ? "amber" : "teal"}">${task.redteam?.length || 0} ISSUES</span></h4><div class="redteam-list">${(task.redteam || []).map((r) => `<div class="redteam-item ${esc(r.level)}"><b>${esc(r.level.toUpperCase())}</b><span><b>${esc(r.issue)}</b><br>${esc(r.suggestion)}</span></div>`).join("") || '<div class="tiny">未发现需要人工关注的红队问题。</div>'}</div></div>
      ${plan.timeline_note ? `<div class="plan-warning">${esc(plan.timeline_note)}</div>` : ""}
      <div class="task-result-actions"><button class="primary-btn" id="openTaskPlan">打开完整联合方案</button><a class="ghost-btn" href="/api/plans/${encodeURIComponent(plan.id)}.md" target="_blank">${icon("download")}Markdown</a><a class="ghost-btn" href="/api/export/plans/${encodeURIComponent(plan.id)}.json" target="_blank">${icon("download")}JSON</a><span class="tiny" style="margin-left:auto">LLM ${modeCounts.llm || 0} · RULE ${modeCounts.rule || 0}</span></div>
      <div class="plan-warning">${esc(task.disclaimer)}</div>
    </div>`;
  $("#openTaskPlan")?.addEventListener("click", () => { navigate("plans"); loadPlan(plan.id); });
}
async function loadTask(id) {
  try {
    const d = await api(`/api/tasks/${encodeURIComponent(id)}`);
    state.taskResult = d.task;
    state.taskBrief = d.task.brief;
    state.currentPlan = d.task.plan;
    navigate("task");
    renderTaskResult(d.task);
    renderTaskBrief(d.task.brief, $("#taskParse"));
  } catch (err) { toast(err.message, "err"); }
}

/* ------------------------------------------------------------------ command */
function openCommand() {
  $("#command").classList.remove("hidden");
  $("#commandInput").value = "";
  $("#commandResults").innerHTML = `<div class="tiny" style="padding:12px">输入岛礁、舰船、事件、法规关键词…</div>`;
  setTimeout(() => $("#commandInput").focus(), 20);
}
function closeCommand() { $("#command").classList.add("hidden"); }
async function runSearch(q) {
  if (!q.trim()) return;
  try {
    const d = await api("/api/search?q=" + encodeURIComponent(q));
    state.commandResults = d.results || [];
    $("#commandResults").innerHTML = state.commandResults.length ? state.commandResults.map((r, i) => `<button class="command-result ${i === 0 ? "active" : ""}" data-result="${i}"><span class="cr-type">${esc(r.type)}</span><b>${esc(r.label)}</b><span>${esc(r.sub || "")}</span></button>`).join("") : `<div class="tiny" style="padding:12px">无匹配结果</div>`;
  } catch (err) { toast(err.message, "err"); }
}
function goResult(r) {
  closeCommand();
  if (r.type === "feature") { navigate("map", "focus"); selectFeature(r.id, { open: true, focus: true }); }
  else if (r.type === "vessel") { navigate("map", "focus"); selectVessel(r.id, { open: true, focus: true }); }
  else if (r.type === "incident") { navigate("incidents"); selectIncident(r.id); }
  else if (r.type === "narrative") { navigate("cognitive"); }
  else if (r.type === "rule") { navigate("legal"); state.legalZone = "all"; state.legalTab = "rules"; renderLegal(); setTimeout(() => openRuleDrawer(r.id), 80); }
  else { navigate("map", "overview"); }
}

/* ------------------------------------------------------------------ navigation */
const VIEW_META = {
  map: { group: "态势感知", label: "态势总览", icon: "i-globe" },
  arch: { group: "系统", label: "分层架构", icon: "i-grid" },
  features: { group: "数据与本体", label: "岛礁库", icon: "i-target" },
  task: { group: "智能任务", label: "任务工作台", icon: "i-spark" },
  vessels: { group: "数据与本体", label: "舰船本体", icon: "i-ship" },
  incidents: { group: "业务", label: "事件与威胁", icon: "i-alert" },
  warnings: { group: "业务", label: "预警中心", icon: "i-alert" },
  legal: { group: "规则与方案", label: "法律规则", icon: "i-scale" },
  cognitive: { group: "规则与方案", label: "认知态势", icon: "i-broadcast" },
  plans: { group: "规则与方案", label: "联合方案", icon: "i-plan" },
  data: { group: "系统", label: "数据治理", icon: "i-db" },
};
const RAIL_META = {
  map: { eyebrow: "CONTEXT RAIL / WATCH SUMMARY", title: "态势与上下文" },
  arch: { eyebrow: "ARCHITECTURE CONTEXT", title: "架构上下文" },
  features: { eyebrow: "GAZETTEER CONTEXT", title: "岛礁上下文" },
  task: { eyebrow: "AGENT / SKILL CONTEXT", title: "任务智能上下文" },
  vessels: { eyebrow: "FLEET CONTEXT", title: "舰船上下文" },
  incidents: { eyebrow: "THREAT CONTEXT", title: "事件与法律上下文" },
  warnings: { eyebrow: "WARNING CONTEXT", title: "预警上下文" },
  legal: { eyebrow: "LEGAL CONTEXT", title: "法律上下文" },
  cognitive: { eyebrow: "NARRATIVE CONTEXT", title: "认知上下文" },
  plans: { eyebrow: "PLAN CONTEXT", title: "方案上下文" },
  data: { eyebrow: "DATA GOVERNANCE CONTEXT", title: "数据上下文" },
};
function railBlock(title, meta, body) {
  return `<div class="rail-context-block"><div class="rail-context-head"><b>${esc(title)}</b><span>${esc(meta)}</span></div>${body}</div>`;
}
function railLink(label, view, hash = "") {
  return `<button type="button" class="rail-context-link" data-link-view="${esc(view)}" ${hash ? `data-link-hash="${esc(hash)}"` : ""}>${label}<span>↗</span></button>`;
}
function renderContextRail(view = state.view) {
  const box = $("#railPageContext");
  if (!box || !state.data) return;
  const meta = RAIL_META[view] || RAIL_META.map;
  $("#railEyebrow").textContent = meta.eyebrow;
  $("#railTitle").textContent = meta.title;
  const ds = state.data;
  const a = state.arch?.arch || state.railArch;
  const layer = a ? Object.fromEntries((a.layers || []).map((x) => [x.id, x])) : {};
  const w = state.warnings;
  let html = "";
  if (view === "map") {
    const top = [...ds.incidents].sort((x, y) => y.assessment.score - x.assessment.score)[0];
    html += railBlock("态势推荐", "RECOMMENDED", `
      <div class="rail-context-note">最高威胁：<b>${esc(top?.title || "—")}</b> · ${top?.assessment?.score ?? "—"} 分</div>
      <div class="rail-context-links">
        <button type="button" class="rail-context-link" data-rail-incident="${esc(top?.id || "")}">打开最高威胁<span>↗</span></button>
        ${railLink("预警中心", "warnings")}
        ${railLink("智能任务", "task")}
      </div>`);
  } else if (view === "arch") {
    const run = (state.arch?.runs || [])[0];
    const layerBtn = (k, hash) => `<button type="button" class="rail-health" data-link-view="${hash ? "arch" : "data"}" ${hash ? `data-link-hash="${hash}"` : ""}><b>${esc(k.toUpperCase())}</b><span>${layer[k]?.objects ?? layer[k]?.skills ?? layer[k]?.services ?? "—"}</span></button>`;
    html += railBlock("层健康", "FOUR LAYERS", `<div class="rail-health-list">${layerBtn("data")}${layerBtn("ontology", "ontologyPanel")}${layerBtn("agent", "agentPanel")}${layerBtn("business", "businessPanel")}</div><div class="rail-context-note">对象 ${layer.ontology?.objects ?? "—"} · 关系 ${layer.ontology?.links ?? "—"} · SKILL ${layer.agent?.skills ?? "—"}</div>`);
    html += railBlock("最近编排", "RECENT RUN", run ? `<button type="button" class="rail-context-link" data-rail-run="${esc(run.id)}"><b>${esc(run.id)}</b><span>${esc(run.status)} ↗</span></button>` : `<div class="rail-context-note">暂无运行记录。</div>`);
    html += railBlock("推荐操作", "NEXT", `<div class="rail-context-links"><button type="button" class="rail-context-link" data-rail-orch="orch.watch_cycle">运行值班编排<span>↗</span></button>${railLink("智能任务", "task")}${railLink("预警中心", "warnings")}</div>`);
  } else if (view === "features") {
    const high = ds.features.filter((x) => x.strategic_value === "高" && x.data_status !== "osm_public").slice(0, 3);
    html += railBlock("岛礁数据", "GAZETTEER", `<div class="rail-context-kpis"><div><b>${ds.stats.features_total}</b><span>全部</span></div><div><b>${ds.stats.features_curated}</b><span>人工整理</span></div><div><b>${ds.stats.features_osm}</b><span>OSM</span></div></div>`);
    html += railBlock("推荐关注", "PRIORITY", `<div class="rail-context-links">${high.map((x) => `<button type="button" class="rail-context-link" data-rail-feature="${esc(x.id)}">${esc(x.name_zh)}<span>${esc(x.strategic_value)} ↗</span></button>`).join("")}${railLink("数据治理", "data")}</div>`);
  } else if (view === "task") {
    const run = (state.arch?.runs || [])[0];
    html += railBlock("智能体与能力", "AGENT / SKILL", `<div class="rail-context-kpis"><div><b>${layer.agent?.agents ?? 8}</b><span>Agents</span></div><div><b>${layer.agent?.skills ?? 15}</b><span>SKILL</span></div><div><b>${layer.agent?.orchestrations ?? 4}</b><span>DAG</span></div></div><div class="rail-context-note">模型：${layer.agent?.llm_available ? "LLM 可用" : "RULE 回退"} · 运行 ${layer.agent?.runs ?? 0}</div>`);
    html += railBlock("推荐操作", "NEXT", `<div class="rail-context-links">${railLink("查看架构", "arch", "agentPanel")}${run ? `<button type="button" class="rail-context-link" data-rail-run="${esc(run.id)}">最近运行 ${esc(run.status)}<span>↗</span></button>` : ""}${railLink("预警中心", "warnings")}</div>`);
  } else if (view === "vessels") {
    const high = [...ds.vessels].sort((x, y) => (y.risk_score || 0) - (x.risk_score || 0)).slice(0, 3);
    html += railBlock("编成概览", "FLEET", `<div class="rail-context-kpis"><div><b>${ds.stats.vessels_total}</b><span>演示</span></div><div><b>${ds.stats.reference_vessels}</b><span>参考舰</span></div><div><b>${ds.stats.vessel_classes ?? 28}</b><span>舰级</span></div></div><div class="rail-context-note">演示轨迹为合成，不代表真实 AIS 或部署。</div>`);
    html += railBlock("推荐关注", "CONTACTS", `<div class="rail-context-links">${high.map((x) => `<button type="button" class="rail-context-link" data-rail-vessel="${esc(x.id)}">${esc(x.name)}<span>${esc(x.country_name)} ↗</span></button>`).join("")}${railLink("公开参考舰", "vessels")}</div>`);
  } else if (view === "incidents") {
    const ranks = {};
    ds.incidents.forEach((i) => { ranks[i.assessment.tier] = (ranks[i.assessment.tier] || 0) + 1; });
    const top = [...ds.incidents].sort((x, y) => y.assessment.score - x.assessment.score).slice(0, 3);
    html += railBlock("威胁分级", "THREAT", `<div class="rail-context-kpis">${Object.entries(ranks).slice(0, 3).map(([k, v]) => `<div><b>${v}</b><span>${esc(k)}</span></div>`).join("")}</div><div class="rail-context-links">${top.map((i) => `<button type="button" class="rail-context-link" data-rail-incident="${esc(i.id)}">${esc(i.title)}<span>${i.assessment.score} ↗</span></button>`).join("")}</div>`);
    html += railBlock("推荐补充", "NEXT", `<div class="rail-context-links">${railLink("预警中心", "warnings")}${railLink("法律规则", "legal")}${railLink("任务工作台", "task")}</div>`);
  } else if (view === "warnings") {
    const items = (w?.items || []).slice(0, 4);
    html += railBlock("预警分级", "WARNING", `<div class="rail-context-kpis"><div><b>${w?.counts?.severe ?? 0}</b><span>严重</span></div><div><b>${w?.counts?.high ?? 0}</b><span>高</span></div><div><b>${w?.counts?.total ?? 0}</b><span>总计</span></div></div><div class="rail-context-note">预警是审查触发器，不是行动命令。</div>`);
    html += railBlock("最高优先级", "TOP TRIGGERS", `<div class="rail-context-links">${items.map((x) => `<button type="button" class="rail-context-link" data-rail-warning="${esc(x.incident_id || "")}">${esc(x.title || x.type)}<span>${esc((x.severity || "").toUpperCase())} ↗</span></button>`).join("")}</div>`);
  } else if (view === "legal") {
    const rules = ds.legal?.rules?.length ?? ds.stats.rules;
    const inst = ds.legal?.instruments?.length ?? 15;
    html += railBlock("法律库", "LEGAL", `<div class="rail-context-kpis"><div><b>${rules}</b><span>规则</span></div><div><b>${inst}</b><span>文本</span></div><div><b>${ds.legal?.prohibited?.length ?? 8}</b><span>禁止</span></div></div><div class="rail-context-note">法律摘要为章节级参考，具体条文以官方文本为准。</div>`);
    html += railBlock("推荐补充", "NEXT", `<div class="rail-context-links">${railLink("相关事件", "incidents")}${railLink("预警中心", "warnings")}${railLink("联合方案", "plans")}</div>`);
  } else if (view === "cognitive") {
    const live = ds.cognitive?.counts?.live ?? 0;
    const syn = ds.cognitive?.counts?.synthetic ?? 0;
    html += railBlock("叙事态势", "NARRATIVE", `<div class="rail-context-kpis"><div><b>${ds.cognitive?.counts?.narratives ?? 9}</b><span>叙事</span></div><div><b>${live}</b><span>LIVE</span></div><div><b>${syn}</b><span>DEMO</span></div></div><div class="rail-context-note">LIVE 与 DEMO 分开显示，不把合成示例标成实时。</div>`);
    html += railBlock("推荐补充", "NEXT", `<div class="rail-context-links">${railLink("预警中心", "warnings")}${railLink("相关事件", "incidents")}${railLink("数据治理", "data")}</div>`);
  } else if (view === "plans") {
    html += railBlock("方案概览", "PLAN", `<div class="rail-context-kpis"><div><b>${state.plans.length}</b><span>方案</span></div><div><b>${ds.stats.incidents_total}</b><span>事件</span></div><div><b>4</b><span>闸门</span></div></div><div class="rail-context-note">方案必须经法制审核与指挥员批准，协同指数不是胜率。</div>`);
    html += railBlock("推荐补充", "NEXT", `<div class="rail-context-links">${railLink("事件与威胁", "incidents")}${railLink("法律规则", "legal")}${railLink("任务工作台", "task")}</div>`);
  } else if (view === "data") {
    const v = ds.validation || {};
    html += railBlock("数据校验", "VALIDATION", `<div class="rail-context-kpis"><div><b class="${v.ok ? "ok" : "bad"}">${v.ok ? "OK" : "CHECK"}</b><span>校验</span></div><div><b>${v.errors ?? 0}</b><span>错误</span></div><div><b>${v.warnings ?? 0}</b><span>告警</span></div></div><div class="rail-context-note">${esc((v.version?.version || "—").replace("sha256:", "").slice(0, 18))} · ${v.version?.files?.length || 0} 文件</div>`);
    html += railBlock("推荐操作", "NEXT", `<div class="rail-context-links"><button type="button" class="rail-context-link" data-rail-refresh="weather">刷新海况<span>↗</span></button>${railLink("来源列表", "data")}${railLink("岛礁库", "features")}</div>`);
  }
  box.innerHTML = html || railBlock("页面上下文", "CONTEXT", `<div class="rail-context-note">当前页面暂无额外上下文。</div>`);
  const showObject = ["map", "features", "vessels", "incidents"].includes(view);
  const showThreat = ["map", "incidents"].includes(view);
  const showWarnings = ["map", "features", "vessels", "incidents"].includes(view);
  const showAreas = view === "map";
  $$(".rail-object-context").forEach((el) => { el.style.display = showObject ? "" : "none"; });
  $$(".rail-threat-context").forEach((el) => { el.style.display = showThreat ? "" : "none"; });
  $$(".rail-warning-context").forEach((el) => { el.style.display = showWarnings ? "" : "none"; });
  $$(".rail-area-context").forEach((el) => { el.style.display = showAreas ? "" : "none"; });
}

function renderBreadcrumb() {
  const box = $("#breadcrumb");
  if (!box) return;
  const meta = VIEW_META[state.view] || VIEW_META.map;
  const parts = [
    `<button data-crumb="map"><svg><use href="#i-globe"/></svg>总览</button>`,
    `<span class="crumb-sep">›</span>`,
    `<button data-crumb="${esc(state.view || "map")}" class="crumb-current">${esc(meta.group)} / ${esc(meta.label)}</button>`,
  ];
  let objectLabel = null;
  if (state.view === "incidents" && state.selectedIncident) {
    objectLabel = incidentById(state.selectedIncident)?.title;
  } else if (["map", "features", "vessels"].includes(state.view) && state.selected?.type === "feature") {
    objectLabel = state.data?.features?.find((x) => x.id === state.selected.id)?.name_zh;
  } else if (["map", "vessels"].includes(state.view) && state.selected?.type === "vessel") {
    objectLabel = state.data?.vessels?.find((x) => x.id === state.selected.id)?.name;
  }
  if (objectLabel) parts.push(`<span class="crumb-sep">›</span><span class="crumb-object">${esc(objectLabel)}</span>`);
  box.innerHTML = parts.join("");
}
function renderRailWarnings() {
  const box = $("#railWarnings");
  if (!box) return;
  const w = state.warnings;
  const items = (w?.items || []).slice(0, 4);
  $("#railWarningCount").textContent = w?.counts?.total != null ? `${w.counts.total} TRIGGERS` : "—";
  box.innerHTML = items.length ? items.map((x) => `<button class="rail-warning ${esc(x.severity)}" data-warning-incident="${esc(x.incident_id || "")}"><i></i><span><b>${esc(x.title || x.type)}</b><span>${esc(x.type)} · ${esc(x.zone || "")}</span></span><em>${esc((x.severity || "").toUpperCase())}</em></button>`).join("") : `<div class="tiny">暂无预警。</div>`;
}
function renderRailSystem() {
  const box = $("#railSystem");
  if (!box) return;
  const a = state.arch?.arch || state.railArch;
  const layer = a ? Object.fromEntries((a.layers || []).map((x) => [x.id, x])) : null;
  const stats = state.data?.stats || {};
  box.innerHTML = `
    <button type="button" class="rail-stat" data-link-view="data" title="打开数据治理"><span>数据对象</span><b>${layer?.data?.objects ?? stats.features_total ?? "—"} ↗</b></button>
    <button type="button" class="rail-stat" data-link-view="arch" data-link-hash="ontologyPanel" title="打开动态本体"><span>本体链接</span><b>${layer?.ontology?.links ?? "—"} ↗</b></button>
    <button type="button" class="rail-stat" data-link-view="arch" data-link-hash="agentPanel" title="打开 Agent / SKILL"><span>SKILL</span><b>${layer?.agent?.skills ?? "—"} ↗</b></button>
    <button type="button" class="rail-stat" data-link-view="warnings" title="打开预警中心"><span>预警</span><b>${state.warnings?.counts?.total ?? "—"} ↗</b></button>`;
}
async function refreshRailContext() {
  if (!state.data) return;
  try {
    const [w, a] = await Promise.all([api("/api/v2/business/warnings"), api("/api/v2/architecture")]);
    state.warnings = w;
    state.railArch = a;
    renderRailWarnings();
    renderRailSystem();
    updateWarningBadge();
  } catch { renderRailWarnings(); renderRailSystem(); }
}

function navigate(view, mode = "overview", hash = "") {
  if (!state.data) return;
  state.view = view;
  if (view === "map") state.mode = mode;
  $$(".view").forEach((v) => v.classList.remove("active"));
  const target = $("#view-" + view);
  if (target) target.classList.add("active");
  renderBreadcrumb();
  renderContextRail(view);
  try {
    const params = new URLSearchParams();
    params.set("view", view);
    if (view === "map" && mode !== "overview") params.set("mode", mode);
    history.replaceState(null, "", "?" + params.toString() + (hash ? "#" + hash : ""));
  } catch {}
  const mapView = $("#view-map");
  if (view === "map") mapView.classList.toggle("focus", mode === "focus");
  $$(".nav-item").forEach((b) => {
    const same = b.dataset.view === view && (view !== "map" || b.dataset.mode === mode);
    b.classList.toggle("active", same);
  });
  $("#layerPanel")?.classList.add("hidden");
  if (view === "map") {
    $("#mapEyebrow").textContent = mode === "focus" ? "3D SEA AREA / DETAIL" : "OPERATIONAL PICTURE / SCS";
    $("#mapTitle").textContent = mode === "focus" ? "南海海区详图" : "南海联合执法态势";
    setTimeout(() => { state.globe?.resize(); state.chart?.resize(); }, 40);
  }
  if (view === "cognitive") setTimeout(drawGraph, 60);
  if (view === "features") renderFeatures();
  if (view === "arch") renderArchitecture();
  if (view === "warnings") renderWarnings();
  if (view === "task") { renderTask(); refreshAgents(); }
  if (view === "plans") renderPlans();
  if (view === "data") { renderData(); refreshHealthMeta(); }
  if (view === "incidents") renderIncidentDetail();
}
async function refreshHealthMeta() {
  try {
    const d = await api("/api/health");
    state.health = d;
    $("#healthMeta").textContent = `PID ${d.pid} · UP ${Math.round(d.uptime_s)}s · ${d.audit.ok ? "AUDIT OK" : "AUDIT CHECK"}`;
  } catch {}
}

/* ------------------------------------------------------------------ info links */
async function showRunDetail(runId) {
  try {
    const d = await api(`/api/v2/runs/${encodeURIComponent(runId)}`);
    const run = d.run;
    const steps = (run.steps || []).map((s) => `<div class="task-agent-row"><b>${esc(s.node)}</b><span class="tag ${s.status === "ok" ? "rule" : "llm"}">${esc(s.status)}</span><span>${esc(s.skill)} · ${s.duration_ms}ms${s.error ? " · " + esc(s.error) : ""}</span></div>`).join("");
    openDrawer("ORCHESTRATION RUN", run.id, `
      <div class="drawer-meta"><span class="badge teal">${esc(run.status)}</span><span class="badge">${esc(run.orchestration_id)}</span><span class="badge">${esc(run.actor)}</span></div>
      <div class="task-summary">${esc(run.boundary || "编排运行记录")}</div>
      <div class="task-agent-log">${steps}</div>
      <div class="tiny">${esc(run.started_at || "")} → ${esc(run.finished_at || "")} · ${run.steps?.length || 0} steps · ${run.errors?.length || 0} errors</div>`);
  } catch (err) { toast("运行详情加载失败：" + err.message, "err"); }
}
function bindInfoLinks() {
  document.addEventListener("click", (e) => {
    const run = e.target.closest("[data-run-id]");
    if (run) { e.preventDefault(); showRunDetail(run.dataset.runId); return; }
    const el = e.target.closest("[data-link-view]");
    if (!el) return;
    e.preventDefault();
    const view = el.dataset.linkView;
    const mode = el.dataset.linkMode || "overview";
    const hash = el.dataset.linkHash || "";
    navigate(view, mode, hash);
    if (el.dataset.linkVessel) {
      state.vesselTab = el.dataset.linkVessel;
      renderVessels();
    }
    if (hash) setTimeout(() => {
      const target = document.getElementById(hash);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 120);
  });
}

/* ------------------------------------------------------------------ bindings */
function bindGlobal() {
  $("#nav").addEventListener("click", (e) => {
    const b = e.target.closest(".nav-item");
    if (b) navigate(b.dataset.view, b.dataset.mode || "overview");
  });
  $("#role").addEventListener("change", (e) => {
    state.role = e.target.value;
    document.body.dataset.role = state.role;
    toast(`角色切换为 ${e.target.selectedOptions[0].textContent}；服务端将校验写权限`, state.role === "observer" ? "err" : "ok");
    renderPlanButtons();
    if ($("#view-task").classList.contains("active")) renderTask();
  });
  $("#breadcrumb").addEventListener("click", (e) => {
    const b = e.target.closest("[data-crumb]");
    if (b) navigate(b.dataset.crumb);
  });
  $("#objectPicker").addEventListener("change", (e) => selectRailObject(e.target.value));
  $("#railPageContext").addEventListener("click", (e) => {
    const feature = e.target.closest("[data-rail-feature]");
    if (feature) { navigate("map", "focus"); selectFeature(feature.dataset.railFeature, { open: true, focus: true }); return; }
    const vessel = e.target.closest("[data-rail-vessel]");
    if (vessel) { navigate("map", "focus"); selectVessel(vessel.dataset.railVessel, { open: true, focus: true }); return; }
    const inc = e.target.closest("[data-rail-incident]");
    if (inc && inc.dataset.railIncident) { navigate("incidents"); selectIncident(inc.dataset.railIncident); return; }
    const warn = e.target.closest("[data-rail-warning]");
    if (warn && warn.dataset.railWarning) { navigate("incidents"); selectIncident(warn.dataset.railWarning); return; }
    const run = e.target.closest("[data-rail-run]");
    if (run) { showRunDetail(run.dataset.railRun); return; }
    const orch = e.target.closest("[data-rail-orch]");
    if (orch) { runOrchestration(orch.dataset.railOrch); return; }
    const refresh = e.target.closest("[data-rail-refresh]");
    if (refresh) {
      refresh.disabled = true;
      api("/api/v2/data/refresh", { method: "POST", body: JSON.stringify({ news: false }) })
        .then(() => reload())
        .then(() => toast("海况已刷新"))
        .catch((err) => toast("刷新失败：" + err.message, "err"))
        .finally(() => { refresh.disabled = false; });
    }
  });
  $("#railObjectDetail").addEventListener("click", (e) => {
    const ship = e.target.closest("[data-select-vessel]");
    if (ship) { navigate("map", "focus"); selectVessel(ship.dataset.selectVessel, { open: true, focus: true }); return; }
    const inc = e.target.closest("[data-select-incident]");
    if (inc) { navigate("incidents"); selectIncident(inc.dataset.selectIncident); return; }
    const feature = e.target.closest("[data-select-feature]");
    if (feature) { navigate("map", "focus"); selectFeature(feature.dataset.selectFeature, { open: true, focus: true }); return; }
    const b = e.target.closest("[data-rail-action]");
    if (!b || !state.selected) return;
    const type = state.selected.type, id = state.selected.id;
    if (b.dataset.railAction === "focus") {
      if (type === "feature") selectFeature(id, { focus: true });
      else if (type === "vessel") selectVessel(id, { focus: true });
      else navigate("incidents");
    } else if (b.dataset.railAction === "plan") {
      if (type === "feature") planForFeature(id);
      else if (type === "vessel") planForVessel(id);
      else { const item = incidentById(id); if (item) generatePlan(item.id, defaultActions(item)); }
    } else if (b.dataset.railAction === "legal") navigate("legal");
    else if (b.dataset.railAction === "warning") navigate("warnings");
    else if (b.dataset.railAction === "incident") { navigate("incidents"); selectIncident(id); }
  });
  $("#railObjectActions").addEventListener("click", (e) => {
    const b = e.target.closest("[data-object-action]");
    if (!b || !state.selected) return;
    const type = state.selected.type, id = state.selected.id;
    if (b.dataset.objectAction === "focus") {
      if (type === "feature") selectFeature(id, { focus: true });
      else if (type === "vessel") selectVessel(id, { focus: true });
      else navigate("incidents");
    } else if (b.dataset.objectAction === "detail") {
      if (type === "feature") selectFeature(id, { open: true });
      else if (type === "vessel") selectVessel(id, { open: true });
      else navigate("incidents");
    } else if (b.dataset.objectAction === "plan") {
      if (type === "feature") planForFeature(id);
      else if (type === "vessel") planForVessel(id);
      else { const inc = incidentById(id); if (inc) generatePlan(inc.id, defaultActions(inc)); }
    } else if (b.dataset.objectAction === "legal") navigate("legal");
  });
  $("#railNav").addEventListener("click", (e) => {
    const b = e.target.closest("[data-go]");
    if (b) navigate(b.dataset.go);
  });
  $("#railWarnings").addEventListener("click", (e) => {
    const b = e.target.closest("[data-warning-incident]");
    if (b && b.dataset.warningIncident) { navigate("incidents"); selectIncident(b.dataset.warningIncident); }
  });
  $("#searchBtn").addEventListener("click", openCommand);
  $("#command").addEventListener("click", (e) => { if (e.target.id === "command") closeCommand(); });
  $("#commandInput").addEventListener("input", (e) => {
    clearTimeout(state.commandTimer);
    state.commandTimer = setTimeout(() => runSearch(e.target.value), 180);
  });
  $("#commandResults").addEventListener("click", (e) => {
    const b = e.target.closest("[data-result]");
    if (b) goResult(state.commandResults[Number(b.dataset.result)]);
  });
  $("#commandInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && state.commandResults[0]) goResult(state.commandResults[0]);
    if (e.key === "Escape") closeCommand();
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCommand(); }
    if (e.key === "Escape") { closeCommand(); closeDrawer(); }
  });
  $("#drawerClose").addEventListener("click", closeDrawer);
  $("#drawerScrim").addEventListener("click", closeDrawer);
  $("#featureSearch").addEventListener("input", (e) => { state.featureQuery = e.target.value; renderFeatures(); });
  $("#featureFilters").addEventListener("click", (e) => {
    const b = e.target.closest("[data-feature-status]");
    if (b) { state.featureStatus = b.dataset.featureStatus; renderFeatures(); }
  });
  $("#vesselSearch").addEventListener("input", (e) => { state.vesselQuery = e.target.value; renderVessels(); });
  $("#vesselFilters").addEventListener("click", (e) => {
    const b = e.target.closest("[data-filter]");
    if (b) { state.vesselFilter = b.dataset.filter; renderVessels(); }
  });
  $("#vesselTabs").addEventListener("click", (e) => {
    const b = e.target.closest("[data-vessel-tab]");
    if (b) { state.vesselTab = b.dataset.vesselTab; renderVessels(); }
  });
  $("#vesselExport").addEventListener("click", () => download("lanhai-vessels.json", {
    generated_at: new Date().toISOString(),
    notice: "Demo contacts are synthetic; reference hulls are public-reference records without live tracks.",
    demo_vessels: state.data.vessels,
    reference_vessels: state.data.reference_vessels || [],
  }));
  $("#newPlanBtn").addEventListener("click", () => navigate("incidents"));
  $("#refreshArch").addEventListener("click", () => renderArchitecture(true));
  $("#runWatchBtn").addEventListener("click", () => runOrchestration("orch.watch_cycle"));
  $("#orchList").addEventListener("click", (e) => {
    const b = e.target.closest("[data-orch-run]");
    if (b) runOrchestration(b.dataset.orchRun);
  });
  $("#refreshWarnings").addEventListener("click", () => renderWarnings(true));
  $("#warningList").addEventListener("click", (e) => {
    const b = e.target.closest("[data-warning-incident]");
    if (b && b.dataset.warningIncident) { navigate("incidents"); selectIncident(b.dataset.warningIncident); }
  });
  $("#parseTaskBtn").addEventListener("click", parseTask);
  $("#runTaskBtn").addEventListener("click", runTask);
  $("#taskExamples").addEventListener("click", (e) => {
    const b = e.target.closest("[data-task-example]");
    if (!b) return;
    const key = b.dataset.taskExample;
    $("#taskInput").value = TASK_EXAMPLES[key] || "";
    $("#taskInput").focus();
  });
  $("#taskHistory").addEventListener("click", (e) => {
    const b = e.target.closest("[data-task-id]");
    if (b) loadTask(b.dataset.taskId);
  });
  $("#refreshWeather").addEventListener("click", refreshWeather);
  $("#refreshNews").addEventListener("click", refreshNews);
  $("#refreshAll").addEventListener("click", refreshAllData);
  $("#validateData").addEventListener("click", validateData);
  $("#mapHint").addEventListener("click", () => {});
}
function renderPlanButtons() {
  const disabled = state.role === "observer";
  $$("#quickPlan,#newPlanBtn,#incidentPlanBtn").forEach((b) => { if (b) b.disabled = disabled; });
}
function quickPlan() {
  if (state.selected.type === "vessel") return planForVessel(state.selected.id);
  return planForFeature(state.selected.id);
}

/* ------------------------------------------------------------------ start */
bindGlobal();
bindInfoLinks();
boot();
