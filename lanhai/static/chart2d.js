/* LANHAI 2D tactical chart — offline canvas, same data as the 3D globe. */

const DEG = Math.PI / 180;

export class Chart2D {
  constructor(container, opts = {}) {
    this.container = container;
    this.onPick = opts.onPick || (() => {});
    this.layers = { seaAreas: true, zones: true, tracks: true, vessels: true, features: true, grid: false, labels: true, weather: false };
    this.selected = null;
    this.playhead = null;
    this.data = null;
    this.view = { lon: 113.8, lat: 11.4, span: 15.5 };
    this.drag = null;
    this.moved = 0;
    this.init();
  }

  init() {
    this.canvas = document.createElement("canvas");
    this.canvas.className = "chart-canvas";
    this.container.appendChild(this.canvas);
    this.ctx = this.canvas.getContext("2d");
    this.bind();
    this.resize();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(this.container);
    this.draw();
  }

  setData(data) { this.data = data; this.draw(); }
  setLayers(layers) { Object.assign(this.layers, layers); this.draw(); }
  setSelected(selected) { this.selected = selected; this.draw(); }
  setPlayhead(t) { this.playhead = t; this.draw(); }
  focus(lat, lon, span = 7) {
    this.view.lat = lat; this.view.lon = lon; this.view.span = span; this.draw();
  }

  resize() {
    const r = this.container.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.w = Math.max(1, r.width); this.h = Math.max(1, r.height);
    this.canvas.width = Math.floor(r.width * dpr);
    this.canvas.height = Math.floor(r.height * dpr);
    this.canvas.style.width = r.width + "px";
    this.canvas.style.height = r.height + "px";
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.dpr = dpr;
    this.draw();
  }

  bind() {
    const c = this.canvas;
    c.addEventListener("pointerdown", (e) => {
      this.drag = { x: e.clientX, y: e.clientY, lon: this.view.lon, lat: this.view.lat };
      this.moved = 0;
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      if (!this.drag) return;
      const dx = e.clientX - this.drag.x, dy = e.clientY - this.drag.y;
      this.moved += Math.abs(dx) + Math.abs(dy);
      const perPx = this.spanLon() / this.w;
      this.view.lon = this.drag.lon - dx * perPx;
      this.view.lat = this.drag.lat + dy * perPx;
      this.draw();
    });
    c.addEventListener("pointerup", (e) => {
      if (this.drag && this.moved < 5) this.pick(e);
      this.drag = null;
    });
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      const factor = Math.exp(Math.sign(e.deltaY) * 0.12);
      this.view.span = Math.max(1.2, Math.min(45, this.view.span * factor));
      this.draw();
    }, { passive: false });
  }

  spanLon() { return this.view.span; }
  spanLat() { return this.view.span * this.h / this.w; }

  project(lat, lon) {
    const lon0 = this.view.lon - this.spanLon() / 2;
    const lat1 = this.view.lat + this.spanLat() / 2;
    return {
      x: (lon - lon0) / this.spanLon() * this.w,
      y: (lat1 - lat) / this.spanLat() * this.h,
    };
  }
  unproject(x, y) {
    const lon0 = this.view.lon - this.spanLon() / 2;
    const lat1 = this.view.lat + this.spanLat() / 2;
    return { lon: lon0 + x / this.w * this.spanLon(), lat: lat1 - y / this.h * this.spanLat() };
  }

  vesselPosition(v) {
    if (this.playhead == null) return v.position || null;
    const tr = (this.data.tracks || {})[v.id];
    if (!tr || !tr.points || !tr.points.length) return v.position || null;
    const n = tr.points.length - 1;
    const x = this.playhead * n;
    const i = Math.floor(x), f = x - i;
    const a = tr.points[i], b = tr.points[Math.min(n, i + 1)];
    return { lat: a.lat + (b.lat - a.lat) * f, lon: a.lon + (b.lon - a.lon) * f, cog_deg: a.cog_deg, sog_kn: a.sog_kn, ais: a.ais };
  }

  draw() {
    if (!this.ctx) return;
    const ctx = this.ctx, w = this.w, h = this.h;
    this.hit = [];
    ctx.clearRect(0, 0, w, h);
    const bg = ctx.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, "#06141e"); bg.addColorStop(0.55, "#082230"); bg.addColorStop(1, "#06141e");
    ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
    this.drawGrid(ctx, w, h);
    this.drawSeaAreas(ctx, w, h);
    this.drawLand(ctx, w, h);
    if (this.selected && this.selected.type === "feature") this.drawZones(ctx, w, h);
    if (this.layers.grid) this.drawOperationalGrid(ctx, w, h);
    if (this.layers.tracks) this.drawTracks(ctx, w, h);
    if (this.layers.weather) this.drawWeather(ctx, w, h);
    if (this.layers.features) this.drawFeatures(ctx, w, h);
    if (this.layers.vessels) this.drawVessels(ctx, w, h);
    this.drawChrome(ctx, w, h);
  }

  drawGrid(ctx, w, h) {
    ctx.strokeStyle = "rgba(95,165,185,.09)";
    ctx.lineWidth = 1;
    const step = this.view.span > 16 ? 4 : this.view.span > 7 ? 2 : 1;
    const tl = this.unproject(0, 0), br = this.unproject(w, h);
    for (let lon = Math.ceil(tl.lon / step) * step; lon <= br.lon; lon += step) {
      const p = this.project(tl.lat, lon);
      ctx.beginPath(); ctx.moveTo(p.x, 0); ctx.lineTo(p.x, h); ctx.stroke();
      if (this.layers.labels) {
        ctx.fillStyle = "rgba(110,155,170,.55)"; ctx.font = "10px 'JetBrains Mono', Consolas, monospace";
        ctx.fillText(`${lon.toFixed(0)}°E`, p.x + 3, 14);
      }
    }
    for (let lat = Math.ceil(br.lat / step) * step; lat <= tl.lat; lat += step) {
      const p = this.project(lat, tl.lon);
      ctx.beginPath(); ctx.moveTo(0, p.y); ctx.lineTo(w, p.y); ctx.stroke();
      if (this.layers.labels) {
        ctx.fillStyle = "rgba(110,155,170,.55)"; ctx.font = "10px 'JetBrains Mono', Consolas, monospace";
        ctx.fillText(`${lat.toFixed(0)}°N`, 4, p.y - 3);
      }
    }
  }

  pathRing(ctx, ring) {
    if (!ring || ring.length < 3) return false;
    const p0 = this.project(ring[0][1], ring[0][0]);
    ctx.beginPath(); ctx.moveTo(p0.x, p0.y);
    for (let i = 1; i < ring.length; i++) {
      const p = this.project(ring[i][1], ring[i][0]);
      ctx.lineTo(p.x, p.y);
    }
    ctx.closePath();
    return true;
  }

  drawLand(ctx, w, h) {
    const region = this.data && this.data.region;
    if (!region) return;
    for (const ring of region.land || []) {
      if (this.pathRing(ctx, ring)) {
        ctx.fillStyle = "#173b3a"; ctx.fill();
        ctx.strokeStyle = "rgba(117,217,196,.55)"; ctx.lineWidth = 1;
        ctx.stroke();
      }
    }
    for (const c of region.countries || []) {
      for (const ring of c.rings || []) {
        if (this.pathRing(ctx, ring)) {
          ctx.strokeStyle = "rgba(105,165,180,.26)"; ctx.lineWidth = 1; ctx.stroke();
        }
      }
    }
  }

  drawSeaAreas(ctx, w, h) {
    if (!this.layers.seaAreas || !this.data) return;
    for (const a of this.data.seaAreas || []) {
      if (!this.pathRing(ctx, a.polygon)) continue;
      ctx.fillStyle = hexa(a.color || "#3ba7b0", 0.032); ctx.fill();
      ctx.strokeStyle = hexa(a.color || "#3ba7b0", 0.42); ctx.lineWidth = 1.1; ctx.stroke();
      if (this.layers.labels && this.view.span < 18) {
        let lat = 0, lon = 0;
        for (const p of a.polygon) { lat += p[1]; lon += p[0]; }
        const p = this.project(lat / a.polygon.length, lon / a.polygon.length);
        ctx.fillStyle = hexa(a.color || "#3ba7b0", 0.9);
        ctx.font = "600 10px 'Noto Sans SC', 'Microsoft YaHei UI', sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(a.name, p.x, p.y);
        ctx.font = "9px 'JetBrains Mono', Consolas, monospace";
        ctx.fillStyle = "rgba(155,190,200,.6)";
        ctx.fillText(a.code, p.x, p.y + 12);
        ctx.textAlign = "left";
      }
    }
  }

  drawZones(ctx, w, h) {
    if (!this.layers.zones) return;
    const f = this.selected;
    for (const ring of f.rings || []) {
      if (!ring.geometry) continue;
      if (this.pathRing(ctx, ring.geometry)) {
        ctx.strokeStyle = hexa(ring.color, ring.radius_nm >= 200 ? 0.38 : 0.9);
        ctx.setLineDash(ring.claim_based ? [5, 4] : []);
        ctx.lineWidth = ring.radius_nm >= 200 ? 1 : 1.5;
        ctx.stroke();
        ctx.setLineDash([]);
      }
    }
  }

  drawOperationalGrid(ctx, w, h) {
    if (!this.data) return;
    for (const g of this.data.grid || []) {
      const [x0, y0, x1, y1] = g.bbox;
      const p = this.project(y1, x0);
      const q = this.project(y0, x1);
      ctx.strokeStyle = "rgba(72,150,165,.20)"; ctx.lineWidth = 0.7;
      ctx.strokeRect(p.x, p.y, q.x - p.x, q.y - p.y);
      if (this.view.span < 12) {
        ctx.fillStyle = "rgba(87,155,170,.45)";
        ctx.font = "8px 'JetBrains Mono', monospace";
        ctx.fillText(g.id, p.x + 3, p.y + 10);
      }
    }
  }

  drawTracks(ctx, w, h) {
    if (!this.data) return;
    for (const v of this.data.vessels || []) {
      const tr = (this.data.tracks || {})[v.id];
      if (!tr || !tr.points || tr.points.length < 2) continue;
      const n = tr.points.length;
      const upto = this.playhead == null ? n : Math.max(2, Math.floor(this.playhead * (n - 1)) + 1);
      ctx.beginPath();
      for (let i = 0; i < upto; i++) {
        const p = this.project(tr.points[i].lat, tr.points[i].lon);
        if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
      }
      ctx.strokeStyle = hexa(v.country_color || "#8aa0b4", this.playhead == null ? 0.18 : 0.55);
      ctx.lineWidth = 1.1; ctx.stroke();
      if (this.playhead == null) {
        const last = tr.points[n - 1];
        const p = this.project(last.lat, last.lon);
        ctx.fillStyle = hexa(v.country_color || "#8aa0b4", 0.35);
        ctx.beginPath(); ctx.arc(p.x, p.y, 1.6, 0, Math.PI * 2); ctx.fill();
      }
    }
  }

  drawWeather(ctx, w, h) {
    if (!this.data || !this.data.weather) return;
    for (const point of this.data.weather.points || []) {
      const cur = point.current || {};
      const wave = Number(cur.wave_height_m || 1);
      const col = wave >= 3 ? "#ff6b5e" : wave >= 2 ? "#e8b45a" : "#4fd1c5";
      const p = this.project(point.lat, point.lon);
      const brg = Number(cur.wave_direction_deg || 45) * DEG;
      const len = 12 + wave * 3;
      ctx.strokeStyle = hexa(col, 0.8); ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(p.x, p.y);
      ctx.lineTo(p.x + Math.sin(brg) * len, p.y - Math.cos(brg) * len); ctx.stroke();
      ctx.fillStyle = col; ctx.font = "9px 'JetBrains Mono', monospace";
      ctx.fillText(`${wave.toFixed(1)}m`, p.x + 5, p.y - 6);
    }
  }

  drawFeatures(ctx, w, h) {
    if (!this.data) return;
    this.hit = [];
    const features = [...(this.data.features || [])].sort((a, b) => (a.strategic_value === "高" ? 0 : 1) - (b.strategic_value === "高" ? 0 : 1));
    for (const f of features) {
      const p = this.project(f.lat, f.lon);
      if (p.x < -20 || p.x > w + 20 || p.y < -20 || p.y > h + 20) continue;
      const col = f.controller_color || "#6ad6c7";
      const size = f.strategic_value === "高" ? 6 : 4;
      const sel = this.selected && this.selected.type === "feature" && this.selected.id === f.id;
      if (sel) {
        ctx.strokeStyle = col; ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(p.x, p.y, size + 6, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(Math.PI / 4);
      ctx.fillStyle = hexa(col, f.controller === "NONE" ? 0.35 : 0.9);
      ctx.strokeStyle = hexa(col, 0.9); ctx.lineWidth = 1;
      ctx.fillRect(-size / 2, -size / 2, size, size); ctx.strokeRect(-size / 2, -size / 2, size, size);
      ctx.restore();
      this.hit.push({ x: p.x, y: p.y, type: "feature", id: f.id, lat: f.lat, lon: f.lon });
      if (this.layers.labels && (this.view.span < 9 || f.strategic_value === "高" || (this.selected && this.selected.type === "feature" && this.selected.id === f.id))) {
        ctx.fillStyle = "rgba(214,235,235,.9)";
        ctx.font = `${f.strategic_value === "高" ? "600 10px" : "9px"} 'Noto Sans SC', 'Microsoft YaHei UI', sans-serif`;
        ctx.fillText(f.name_zh, p.x + 8, p.y + 3);
      }
    }
  }

  drawVessels(ctx, w, h) {
    if (!this.data) return;
    for (const v of this.data.vessels || []) {
      const pos = this.vesselPosition(v);
      if (!pos) continue;
      const p = this.project(pos.lat, pos.lon);
      if (p.x < -20 || p.x > w + 20 || p.y < -20 || p.y > h + 20) continue;
      const col = v.country_color || "#9bb3c4";
      const sel = this.selected && this.selected.type === "vessel" && this.selected.id === v.id;
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate((pos.cog_deg || 0) * DEG);
      ctx.beginPath(); ctx.moveTo(0, -6); ctx.lineTo(4.2, 5); ctx.lineTo(0, 3); ctx.lineTo(-4.2, 5); ctx.closePath();
      ctx.fillStyle = col; ctx.fill();
      ctx.strokeStyle = sel ? "#fff" : hexa(col, 0.9); ctx.lineWidth = sel ? 1.5 : 0.8; ctx.stroke();
      ctx.restore();
      this.hit.push({ x: p.x, y: p.y, type: "vessel", id: v.id, lat: pos.lat, lon: pos.lon });
      if (this.layers.labels && this.view.span < 10) {
        ctx.fillStyle = "rgba(220,235,235,.85)"; ctx.font = "9px 'Noto Sans SC', sans-serif";
        ctx.fillText(v.name, p.x + 7, p.y - 4);
      }
    }
  }

  drawChrome(ctx, w, h) {
    // scale bar
    const nmPerPx = this.spanLon() * 60 * Math.cos(this.view.lat * DEG) / w;
    const barNm = [10, 20, 50, 100, 200].find((x) => x / nmPerPx > 70 && x / nmPerPx < 180) || 50;
    const px = barNm / nmPerPx;
    ctx.strokeStyle = "rgba(160,205,210,.65)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(w - 30 - px, h - 24); ctx.lineTo(w - 30, h - 24); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(w - 30 - px, h - 28); ctx.lineTo(w - 30 - px, h - 20); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(w - 30, h - 28); ctx.lineTo(w - 30, h - 20); ctx.stroke();
    ctx.fillStyle = "rgba(170,210,215,.75)"; ctx.font = "9px 'JetBrains Mono', monospace";
    ctx.fillText(`${barNm} nm`, w - 30 - px / 2 - 14, h - 30);
    // north arrow
    ctx.save(); ctx.translate(24, 30);
    ctx.strokeStyle = "rgba(120,210,200,.8)"; ctx.fillStyle = "rgba(120,210,200,.85)";
    ctx.beginPath(); ctx.moveTo(0, -12); ctx.lineTo(5, 6); ctx.lineTo(0, 2); ctx.lineTo(-5, 6); ctx.closePath(); ctx.fill();
    ctx.font = "9px 'JetBrains Mono', monospace"; ctx.fillText("N", -3, -16);
    ctx.restore();
  }

  pick(e) {
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    let best = null, bestD = 14;
    for (const hit of this.hit || []) {
      const d = Math.hypot(mx - hit.x, my - hit.y);
      if (d < bestD) { best = hit; bestD = d; }
    }
    if (best) this.onPick({ type: best.type, id: best.id });
  }
}

function hexa(c, a = 1) {
  const s = String(c || "#6ad6c7").replace("#", "");
  const v = s.length === 3 ? s.split("").map((x) => x + x).join("") : s;
  const n = parseInt(v, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
