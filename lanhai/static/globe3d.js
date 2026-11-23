/* LANHAI 3D WebGIS globe — dependency-free WebGL, offline vector textures.
   Public Natural Earth vectors are preprocessed into /geo/*.json. */

const DEG = Math.PI / 180;
const DETAIL_BBOX = [103.0, -3.0, 128.0, 26.0];

function mat4Identity() {
  return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
}
function perspective(fovy, aspect, near, far) {
  const f = 1 / Math.tan(fovy / 2);
  const nf = 1 / (near - far);
  return new Float32Array([
    f / aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far + near) * nf, -1,
    0, 0, 2 * far * near * nf, 0,
  ]);
}
function lookAt(eye, center, up) {
  const z = norm(sub(eye, center));
  const x = norm(cross(up, z));
  const y = cross(z, x);
  return new Float32Array([
    x[0], y[0], z[0], 0,
    x[1], y[1], z[1], 0,
    x[2], y[2], z[2], 0,
    -dot(x, eye), -dot(y, eye), -dot(z, eye), 1,
  ]);
}
function mul(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    }
  }
  return o;
}
function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
function norm(a) { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }
function vec(lat, lon, alt = 0) {
  const p = lat * DEG, t = lon * DEG;
  const r = 1 + alt;
  return [Math.cos(p) * Math.sin(t) * r, Math.sin(p) * r, Math.cos(p) * Math.cos(t) * r];
}
function project(vp, p, w, h) {
  const x = vp[0] * p[0] + vp[4] * p[1] + vp[8] * p[2] + vp[12];
  const y = vp[1] * p[0] + vp[5] * p[1] + vp[9] * p[2] + vp[13];
  const z = vp[2] * p[0] + vp[6] * p[1] + vp[10] * p[2] + vp[14];
  const ww = vp[3] * p[0] + vp[7] * p[1] + vp[11] * p[2] + vp[15];
  return { x: (x / ww * 0.5 + 0.5) * w, y: (-y / ww * 0.5 + 0.5) * h, z: z / ww, w: ww };
}
function isVisible(cam, p) {
  const n = norm(p);
  const toCam = norm(sub(cam, p));
  return dot(n, toCam) > 0.02;
}

function createTexture(gl, canvas) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.generateMipmap(gl.TEXTURE_2D);
  return tex;
}

function drawLand(ctx, rings, w, h, fill, stroke, lw = 1) {
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  for (const ring of rings || []) {
    if (!ring || ring.length < 3) continue;
    ctx.beginPath();
    for (let i = 0; i < ring.length; i++) {
      const x = (ring[i][0] + 180) / 360 * w;
      const y = (90 - ring[i][1]) / 180 * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  }
}
function drawRegionLand(ctx, rings, w, h, fill, stroke, lw = 1) {
  const [lon0, lat0, lon1, lat1] = DETAIL_BBOX;
  for (const ring of rings || []) {
    if (!ring || ring.length < 3) continue;
    ctx.beginPath();
    for (let i = 0; i < ring.length; i++) {
      const x = (ring[i][0] - lon0) / (lon1 - lon0) * w;
      const y = (lat1 - ring[i][1]) / (lat1 - lat0) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  }
}

function buildBaseTexture(world) {
  const w = 4096, h = 2048;
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, "#061521");
  g.addColorStop(0.45, "#082130");
  g.addColorStop(0.55, "#0a2533");
  g.addColorStop(1, "#061521");
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  // ocean texture: subtle broad bands
  for (let i = 0; i < 28; i++) {
    const y = Math.random() * h;
    ctx.fillStyle = `rgba(32,92,110,${0.012 + Math.random() * 0.018})`;
    ctx.fillRect(0, y, w, 1 + Math.random() * 10);
  }
  // graticule
  ctx.strokeStyle = "rgba(96,170,190,.095)";
  ctx.lineWidth = 1;
  for (let lon = -180; lon <= 180; lon += 15) {
    const x = (lon + 180) / 360 * w;
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  }
  for (let lat = -75; lat <= 75; lat += 15) {
    const y = (90 - lat) / 180 * h;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
  }
  // shallow shelf halo
  ctx.save();
  ctx.shadowColor = "rgba(42,150,160,.35)";
  ctx.shadowBlur = 18;
  drawLand(ctx, world.land, w, h, "#14313a", "rgba(92,190,176,.38)", 1.1);
  ctx.restore();
  drawLand(ctx, world.land, w, h, "#173b3b", "rgba(107,214,192,.55)", 1.2);
  // ice caps soft edge
  ctx.fillStyle = "rgba(210,235,240,.08)";
  ctx.fillRect(0, 0, w, h * 0.035);
  ctx.fillRect(0, h * 0.965, w, h * 0.035);
  return canvas;
}

function buildDetailTexture(region) {
  const w = 2048, h = 2048;
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  const [lon0, lat0, lon1, lat1] = DETAIL_BBOX;
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, "#0a2634");
  g.addColorStop(0.5, "#0c3040");
  g.addColorStop(1, "#092432");
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  // graticule
  ctx.strokeStyle = "rgba(90,170,190,.10)";
  ctx.lineWidth = 1;
  for (let lon = Math.ceil(lon0); lon <= lon1; lon += 1) {
    const x = (lon - lon0) / (lon1 - lon0) * w;
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  }
  for (let lat = Math.ceil(lat0); lat <= lat1; lat += 1) {
    const y = (lat1 - lat) / (lat1 - lat0) * h;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
  }
  // shelf / shallow banks as translucent radial blobs around reef clusters
  ctx.save();
  ctx.globalCompositeOperation = "screen";
  for (const [lat, lon, r] of [[16.1, 112.0, 0.6], [10.2, 114.2, 0.9], [9.7, 115.8, 0.7], [8.3, 113.5, 0.6], [7.4, 113.8, 0.5], [15.8, 114.3, 0.8], [11.2, 116.8, 0.6]]) {
    const x = (lon - lon0) / (lon1 - lon0) * w;
    const y = (lat1 - lat) / (lat1 - lat0) * h;
    const rr = r / (lon1 - lon0) * w;
    const rg = ctx.createRadialGradient(x, y, 0, x, y, rr);
    rg.addColorStop(0, "rgba(38,126,136,.20)");
    rg.addColorStop(1, "rgba(38,126,136,0)");
    ctx.fillStyle = rg;
    ctx.beginPath(); ctx.arc(x, y, rr, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
  // land with strong coastline
  drawRegionLand(ctx, region.land, w, h, "#1b403d", "rgba(126,226,200,.72)", 1.2);
  // country lines
  for (const c of region.countries || []) {
    for (const ring of c.rings || []) {
      ctx.beginPath();
      for (let i = 0; i < ring.length; i++) {
        const x = (ring[i][0] - lon0) / (lon1 - lon0) * w;
        const y = (lat1 - ring[i][1]) / (lat1 - lat0) * h;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = "rgba(111,172,188,.36)";
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }
  // reefs / shoals
  for (const reef of region.reefs || []) {
    if (!reef || reef.length < 2) continue;
    ctx.beginPath();
    for (let i = 0; i < reef.length; i++) {
      const x = (reef[i][0] - lon0) / (lon1 - lon0) * w;
      const y = (lat1 - reef[i][1]) / (lat1 - lat0) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = "rgba(226,184,96,.65)";
    ctx.lineWidth = 1.1;
    ctx.stroke();
  }
  return canvas;
}

export class Globe3D {
  constructor(container, opts = {}) {
    this.container = container;
    this.opts = opts;
    this.onPick = opts.onPick || (() => {});
    this.layers = { seaAreas: true, zones: true, tracks: true, vessels: true, features: true, grid: false, labels: true, weather: false };
    this.selected = null;
    this.data = null;
    this.playhead = null;
    this.playing = false;
    this.time = 0;
    this.dragging = false;
    this.moved = 0;
    this.last = { x: 0, y: 0 };
    this.yaw = 114 * DEG;
    this.pitch = 12 * DEG;
    this.dist = 2.42;
    this.targetYaw = this.yaw;
    this.targetPitch = this.pitch;
    this.targetDist = this.dist;
    this.pointScale = 1;
    this.visible = true;
    this.init();
  }

  init() {
    this.canvas = document.createElement("canvas");
    this.canvas.className = "globe-canvas";
    this.canvas.setAttribute("aria-label", "南海三维海区态势图");
    this.container.appendChild(this.canvas);
    this.labelLayer = document.createElement("div");
    this.labelLayer.className = "globe-labels";
    this.container.appendChild(this.labelLayer);
    this.hud = document.createElement("div");
    this.hud.className = "globe-hud";
    this.hud.innerHTML = `<div class="compass"><span>N</span><i></i></div><div class="globe-scale"><b>南海</b><span>SCS · 3D WEBGIS</span></div>`;
    this.container.appendChild(this.hud);

    const gl = this.canvas.getContext("webgl", { antialias: true, alpha: true, preserveDrawingBuffer: true });
    if (!gl) {
      this.container.classList.add("webgl-failed");
      this.container.innerHTML = '<div class="gl-fallback">当前浏览器未启用 WebGL，请切换至 2D 战术图。</div>';
      if (this.opts.onFail) this.opts.onFail();
      return;
    }
    this.gl = gl;
    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    this.progSphere = this.program(`
      attribute vec3 aPos; attribute vec2 aUV;
      uniform mat4 uVP;
      varying vec2 vUV; varying vec3 vN; varying vec3 vWorld;
      void main(){
        vUV = aUV; vN = normalize(aPos); vWorld = aPos;
        gl_Position = uVP * vec4(aPos, 1.0);
      }`, `
      precision highp float;
      uniform sampler2D uBase; uniform sampler2D uDetail; uniform float uDetailOn;
      varying vec2 vUV; varying vec3 vN; varying vec3 vWorld;
      void main(){
        vec3 col = texture2D(uBase, vUV).rgb;
        float lon = vUV.x * 360.0 - 180.0;
        float lat = vUV.y * 180.0 - 90.0;
        vec2 duv = vec2((lon - 103.0) / 25.0, (lat + 3.0) / 29.0);
        float inside = step(0.0, duv.x) * step(duv.x, 1.0) * step(0.0, duv.y) * step(duv.y, 1.0);
        float feather = smoothstep(0.0, 0.035, min(min(duv.x, 1.0 - duv.x), min(duv.y, 1.0 - duv.y)));
        vec3 detail = texture2D(uDetail, duv).rgb;
        col = mix(col, detail, inside * feather * uDetailOn);
        vec3 L = normalize(vec3(-0.45, 0.55, 0.75));
        float ndl = max(dot(normalize(vN), L), 0.0);
        col *= (0.70 + 0.42 * ndl);
        vec3 V = normalize(vec3(0.0, 0.0, 3.2) - vWorld);
        float rim = pow(1.0 - max(dot(normalize(vN), V), 0.0), 2.4);
        col += vec3(0.07, 0.23, 0.30) * rim;
        float ocean = smoothstep(0.02, 0.28, col.b - col.r);
        vec3 H = normalize(L + V);
        float spec = pow(max(dot(normalize(vN), H), 0.0), 56.0) * ocean;
        col += vec3(0.42, 0.70, 0.82) * spec * 0.55;
        gl_FragColor = vec4(col, 1.0);
      }`, ["aPos", "aUV"]);
    this.progLine = this.program(`
      attribute vec3 aPos; uniform mat4 uVP;
      void main(){ gl_Position = uVP * vec4(aPos, 1.0); }`, `
      precision mediump float; uniform vec4 uColor;
      void main(){ gl_FragColor = uColor; }`, ["aPos"]);
    this.progArea = this.program(`
      attribute vec3 aPos; attribute vec3 aColor; attribute float aAlpha;
      uniform mat4 uVP; varying vec3 vColor; varying float vAlpha;
      void main(){ vColor=aColor; vAlpha=aAlpha; gl_Position = uVP * vec4(aPos, 1.0); }`, `
      precision mediump float; varying vec3 vColor; varying float vAlpha;
      void main(){ gl_FragColor = vec4(vColor, vAlpha); }`, ["aPos", "aColor", "aAlpha"]);
    this.progPoint = this.program(`
      attribute vec3 aPos; attribute vec3 aColor; attribute float aSize; attribute float aKind; attribute float aHeading; attribute float aSelected;
      uniform mat4 uVP; uniform float uPointScale; uniform float uPulse;
      varying vec3 vColor; varying float vKind; varying float vHeading; varying float vSelected; varying float vPulse;
      void main(){
        vec4 p = uVP * vec4(aPos, 1.0);
        gl_Position = p;
        float atten = clamp(2.1 / max(1.0, p.w), 0.45, 1.35);
        gl_PointSize = clamp(aSize * uPointScale * atten, 4.0, 34.0);
        vColor = aColor; vKind = aKind; vHeading = aHeading; vSelected = aSelected; vPulse = uPulse;
      }`, `
      precision mediump float;
      varying vec3 vColor; varying float vKind; varying float vHeading; varying float vSelected; varying float vPulse;
      void main(){
        vec2 p = gl_PointCoord * 2.0 - 1.0;
        p.y = -p.y;
        if (vKind < 0.5) {
          float d = length(p);
          float ring = smoothstep(0.98, 0.84, d) - smoothstep(0.72, 0.58, d);
          float core = smoothstep(0.46, 0.25, d);
          float pulse = smoothstep(0.56 + 0.06 * vPulse, 0.50 + 0.06 * vPulse, d) - smoothstep(0.46 + 0.06 * vPulse, 0.40 + 0.06 * vPulse, d);
          float a = ring * 0.95 + core + pulse * vSelected * 0.45;
          if (a < 0.02) discard;
          gl_FragColor = vec4(vColor, a);
        } else {
          float c = cos(vHeading), s = sin(vHeading);
          vec2 q = vec2(p.x * c - p.y * s, p.x * s + p.y * c);
          float body = step(0.0, 0.78 - q.y) * step(abs(q.x) * 1.45, 0.78 - q.y);
          float edge = step(0.0, 0.82 - q.y) * step(abs(q.x) * 1.45, 0.82 - q.y) - body;
          float glow = smoothstep(0.95, 0.35, length(p)) * 0.24;
          float a = body * 0.95 + edge * 0.7 + glow + vSelected * step(length(p), 0.92) * 0.10;
          if (a < 0.03) discard;
          gl_FragColor = vec4(vColor, a);
        }
      }`, ["aPos", "aColor", "aSize", "aKind", "aHeading", "aSelected"]);
    this.sphere = this.makeSphere(160, 320);
    this.empty = gl.createBuffer();
    this.bindEvents();
    this.resize();
    this.loop = this.loop.bind(this);
    this.raf = requestAnimationFrame(this.loop);
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(this.container);
  }

  program(vs, fs, attrs) {
    const gl = this.gl;
    const sh = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const out = { p, a: {}, u: {} };
    for (const a of attrs) out.a[a] = gl.getAttribLocation(p, a);
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) {
      const info = gl.getActiveUniform(p, i);
      out.u[info.name] = gl.getUniformLocation(p, info.name);
    }
    return out;
  }

  makeSphere(latSeg, lonSeg) {
    const pos = [], uv = [], idx = [];
    for (let y = 0; y <= latSeg; y++) {
      const lat = 90 - y * 180 / latSeg;
      for (let x = 0; x <= lonSeg; x++) {
        const lon = -180 + x * 360 / lonSeg;
        const v = vec(lat, lon, 0);
        pos.push(v[0], v[1], v[2]);
        uv.push((lon + 180) / 360, (lat + 90) / 180);
      }
    }
    for (let y = 0; y < latSeg; y++) {
      for (let x = 0; x < lonSeg; x++) {
        const a = y * (lonSeg + 1) + x;
        const b = a + lonSeg + 1;
        idx.push(a, b, a + 1, b, b + 1, a + 1);
      }
    }
    const gl = this.gl;
    const vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pos), gl.STATIC_DRAW);
    const ubo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, ubo);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(uv), gl.STATIC_DRAW);
    const ibo = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
    return { vbo, ubo, ibo, count: idx.length };
  }

  setData(data) {
    this.data = data;
    if (!this.gl) return;
    this.baseTex = createTexture(this.gl, buildBaseTexture(data.world || { land: [] }));
    const region = data.region || { land: [], countries: [], reefs: [] };
    this.detailTex = createTexture(this.gl, buildDetailTexture(region));
    this.buildStatic();
    this.buildLabels();
    this.buildMarkers();
    this.buildTracks();
  }

  setLayers(layers) {
    Object.assign(this.layers, layers);
    this.buildStatic();
    this.buildMarkers();
    this.buildTracks();
    this.buildLabels();
  }

  setSelected(selected) {
    this.selected = selected;
    this.buildStatic();
    this.buildMarkers();
    this.buildLabels();
    this.updateSelectionHud();
  }

  setPlayhead(t) {
    this.playhead = t == null ? null : Math.max(0, Math.min(1, t));
    this.buildTracks();
    this.buildMarkers();
  }

  focus(lat, lon, dist = 2.15) {
    this.targetYaw = lon * DEG;
    this.targetPitch = Math.max(-75, Math.min(75, lat)) * DEG;
    this.targetDist = dist;
  }

  resize() {
    if (!this.gl) return;
    const r = this.container.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.w = Math.max(1, Math.floor(r.width * dpr));
    this.h = Math.max(1, Math.floor(r.height * dpr));
    this.canvas.width = this.w; this.canvas.height = this.h;
    this.canvas.style.width = r.width + "px";
    this.canvas.style.height = r.height + "px";
    this.dpr = dpr;
    this.pointScale = Math.min(2.2, Math.max(0.8, r.height / 720)) * dpr;
    this.gl.viewport(0, 0, this.w, this.h);
  }

  bindEvents() {
    const c = this.canvas;
    c.addEventListener("pointerdown", (e) => {
      this.dragging = true; this.moved = 0;
      this.last = { x: e.clientX, y: e.clientY };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      if (!this.dragging) return;
      const dx = e.clientX - this.last.x;
      const dy = e.clientY - this.last.y;
      this.moved += Math.abs(dx) + Math.abs(dy);
      this.targetYaw -= dx * 0.0045;
      this.targetPitch = Math.max(-75 * DEG, Math.min(75 * DEG, this.targetPitch + dy * 0.0042));
      this.last = { x: e.clientX, y: e.clientY };
    });
    c.addEventListener("pointerup", (e) => {
      if (this.dragging && this.moved < 5) this.pick(e);
      this.dragging = false;
    });
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.targetDist = Math.max(1.35, Math.min(5.8, this.targetDist * (1 + Math.sign(e.deltaY) * 0.08)));
    }, { passive: false });
    c.addEventListener("dblclick", (e) => this.pick(e, true));
    this.labelLayer.addEventListener("click", (e) => {
      const el = e.target.closest("[data-kind]");
      if (el) this.onPick({ type: el.dataset.kind, id: el.dataset.id });
    });
  }

  pick(e, focus = false) {
    if (!this.lastProjection) return;
    const rect = this.canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    let best = null, bestD = 18;
    for (const item of this.lastProjection) {
      const d = Math.hypot(mx - item.x, my - item.y);
      if (d < bestD) { best = item; bestD = d; }
    }
    if (best) {
      this.onPick({ type: best.type, id: best.id });
      if (focus && best.type === "feature") this.focus(best.lat, best.lon, 1.8);
    }
  }

  updateSelectionHud() {
    const sel = this.selected;
    this.hud.querySelector(".globe-scale").innerHTML = sel && sel.type === "feature"
      ? `<b>${sel.name || "岛礁"}</b><span>${sel.lat ? `${Math.abs(sel.lat).toFixed(2)}°${sel.lat >= 0 ? "N" : "S"} · ${Math.abs(sel.lon).toFixed(2)}°${sel.lon >= 0 ? "E" : "W"}` : ""}</span>`
      : `<b>南海</b><span>SCS · 3D WEBGIS</span>`;
  }

  /* -------------------------------------------------------------- static layers */
  buildStatic() {
    if (!this.gl || !this.data) return;
    this.staticLines = [];
    const add = (points, color, alpha = 1, mode = "line_strip", layer = "other") => {
      if (!points || points.length < 2) return;
      this.staticLines.push({ points, color, alpha, mode, layer });
    };
    // sea areas
    if (this.layers.seaAreas) {
      for (const a of this.data.seaAreas || []) {
        const ring = (a.polygon || []).map(([lon, lat]) => vec(lat, lon, 0.002));
        if (ring.length > 2) {
          add([...ring, ring[0]], hex(a.color || "#3ba7b0"), 0.5, "line_strip", "area");
        }
      }
    }
    // grid
    if (this.layers.grid) {
      for (const g of this.data.grid || []) {
        const [x0, y0, x1, y1] = g.bbox;
        add([vec(y0, x0, 0.0015), vec(y0, x1, 0.0015), vec(y1, x1, 0.0015), vec(y1, x0, 0.0015), vec(y0, x0, 0.0015)], [0.28, 0.62, 0.68], 0.26, "line_strip", "grid");
      }
    }
    // selected feature rings
    if (this.layers.zones && this.selected && this.selected.type === "feature" && this.selected.rings) {
      for (const ring of this.selected.rings) {
        const pts = (ring.geometry || []).map(([lon, lat]) => vec(lat, lon, 0.004));
        if (pts.length > 2) add([...pts, pts[0]], hex(ring.color), ring.radius_nm >= 200 ? 0.42 : 0.9, "line_strip", "zone");
      }
    }
    // weather arrows
    if (this.layers.weather && this.data.weather) {
      for (const p of this.data.weather.points || []) {
        const cur = p.current || {};
        const h = Number(cur.wave_height_m || 1);
        const col = h >= 3 ? [1, 0.42, 0.32] : h >= 2 ? [0.95, 0.71, 0.38] : [0.36, 0.78, 0.78];
        const brg = Number(cur.wave_direction_deg || 45);
        const a = vec(p.lat, p.lon, 0.02);
        const b = vec(p.lat + Math.cos(brg * DEG) * 0.45, p.lon + Math.sin(brg * DEG) * 0.45, 0.02);
        add([a, b], col, 0.9, "lines", "weather");
      }
    }
    // upload lazily: store raw arrays, draw in loop using cached buffers
    this.staticBuffers = this.staticLines.map((l) => {
      const data = [];
      for (const p of l.points) data.push(p[0], p[1], p[2]);
      const buf = this.gl.createBuffer();
      this.gl.bindBuffer(this.gl.ARRAY_BUFFER, buf);
      this.gl.bufferData(this.gl.ARRAY_BUFFER, new Float32Array(data), this.gl.STATIC_DRAW);
      return { ...l, buf, count: l.points.length };
    });
    this.buildAreaFill();
  }

  buildAreaFill() {
    const gl = this.gl;
    if (this.areaVBO) gl.deleteBuffer(this.areaVBO);
    this.areaVBO = null; this.areaCount = 0;
    if (!this.layers.seaAreas) return;
    const verts = [];
    for (const a of this.data.seaAreas || []) {
      const ring = a.polygon || [];
      if (ring.length < 3) continue;
      let lat = 0, lon = 0;
      for (const p of ring) { lon += p[0]; lat += p[1]; }
      lat /= ring.length; lon /= ring.length;
      const c = vec(lat, lon, 0.001);
      for (let i = 0; i < ring.length; i++) {
        const p1 = vec(ring[i][1], ring[i][0], 0.001);
        const p2 = vec(ring[(i + 1) % ring.length][1], ring[(i + 1) % ring.length][0], 0.001);
        const col = hex(a.color || "#3ba7b0");
        for (const p of [c, p1, p2]) verts.push(p[0], p[1], p[2], col[0], col[1], col[2], 0.055);
      }
    }
    if (!verts.length) return;
    this.areaVBO = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.areaVBO);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
    this.areaCount = verts.length / 7;
  }

  /* -------------------------------------------------------------- labels */
  buildLabels() {
    if (!this.labelLayer) return;
    this.labelLayer.innerHTML = "";
    this.labelEls = [];
    if (!this.data || !this.layers.labels) return;
    const add = (kind, id, text, sub, color, lat, lon, priority) => {
      const el = document.createElement("button");
      el.className = `globe-label ${kind}`;
      el.dataset.kind = kind; el.dataset.id = id;
      el.innerHTML = `<i style="--c:${color || "#6ad6c7"}"></i><b>${text}</b>${sub ? `<span>${sub}</span>` : ""}`;
      el.style.display = "none";
      this.labelLayer.appendChild(el);
      this.labelEls.push({ el, kind, id, lat, lon, priority });
    };
    if (this.layers.features) {
      for (const f of this.data.features || []) {
        const selected = this.selected && this.selected.type === "feature" && this.selected.id === f.id;
        if (f.strategic_value !== "高" && !selected) continue;
        add("feature", f.id, f.name_zh, f.controller === "NONE" ? "无人驻守" : (f.controller_name || ""), f.controller_color, f.lat, f.lon, selected ? 4 : (f.strategic_value === "高" ? 3 : 1));
      }
    }
    if (this.layers.seaAreas) {
      for (const a of this.data.seaAreas || []) {
        let lat = 0, lon = 0;
        for (const p of a.polygon || []) { lon += p[0]; lat += p[1]; }
        if (!(a.polygon || []).length) continue;
        add("area", a.id, a.name, a.code, a.color, lat / a.polygon.length, lon / a.polygon.length, 0);
      }
    }
    if (this.layers.vessels) {
      for (const v of this.data.vessels || []) {
        const p = v.position || {};
        const selected = this.selected && this.selected.type === "vessel" && this.selected.id === v.id;
        const important = selected || v.category === "navy" || (v.flag === "CHN" && v.category === "coast_guard");
        if (!important) continue;
        add("vessel", v.id, v.name, v.flag, v.country_color, p.lat, p.lon, selected ? 4 : 2);
      }
    }
  }

  /* -------------------------------------------------------------- markers */
  buildMarkers() {
    if (!this.gl || !this.data) return;
    const featureVerts = [], vesselVerts = [];
    if (this.layers.features) {
      for (const f of this.data.features || []) {
        const col = hex(f.controller_color || "#6ad6c7");
        const p = vec(f.lat, f.lon, 0.008);
        const selected = this.selected && this.selected.type === "feature" && this.selected.id === f.id ? 1 : 0;
        const size = selected ? 15 : (f.strategic_value === "高" ? 10 : 7);
        featureVerts.push(p[0], p[1], p[2], col[0], col[1], col[2], size, 0, 0, selected);
      }
    }
    if (this.layers.vessels) {
      for (const v of this.data.vessels || []) {
        const pos = this.vesselPosition(v);
        if (!pos) continue;
        const col = hex(v.country_color || "#9bb3c4");
        const p = vec(pos.lat, pos.lon, 0.012);
        const selected = this.selected && this.selected.type === "vessel" && this.selected.id === v.id ? 1 : 0;
        const heading = (pos.cog_deg || 0) * DEG;
        vesselVerts.push(p[0], p[1], p[2], col[0], col[1], col[2], selected ? 14 : 8, 1, heading, selected);
      }
    }
    this.featureCount = featureVerts.length / 10;
    this.vesselCount = vesselVerts.length / 10;
    this.featureVBO = this.uploadPoints(featureVerts, this.featureVBO);
    this.vesselVBO = this.uploadPoints(vesselVerts, this.vesselVBO);
  }

  uploadPoints(arr, old) {
    const gl = this.gl;
    if (old) gl.deleteBuffer(old);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.STATIC_DRAW);
    return buf;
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

  /* -------------------------------------------------------------- tracks */
  buildTracks() {
    if (!this.gl || !this.data) return;
    for (const t of this.trackBuffers || []) this.gl.deleteBuffer(t.buf);
    this.trackBuffers = [];
    if (!this.layers.tracks) return;
    const gl = this.gl;
    for (const v of this.data.vessels || []) {
      const tr = (this.data.tracks || {})[v.id];
      if (!tr || !tr.points || tr.points.length < 2) continue;
      const n = tr.points.length;
      const upto = this.playhead == null ? n : Math.max(2, Math.floor(this.playhead * (n - 1)) + 1);
      const data = [];
      for (let i = 0; i < upto; i++) {
        const p = vec(tr.points[i].lat, tr.points[i].lon, 0.006);
        data.push(p[0], p[1], p[2]);
      }
      const buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
      const c = hex(v.country_color || "#8aa0b4");
      this.trackBuffers.push({ buf, count: data.length / 3, color: c, alpha: this.playhead == null ? 0.22 : 0.55 });
    }
  }

  /* -------------------------------------------------------------- loop */
  loop(now) {
    this.raf = requestAnimationFrame(this.loop);
    if (!this.gl || !this.data) return;
    this.time = now / 1000;
    // smooth camera
    this.yaw += (this.targetYaw - this.yaw) * 0.11;
    this.pitch += (this.targetPitch - this.pitch) * 0.11;
    this.dist += (this.targetDist - this.dist) * 0.11;
    const cam = [Math.cos(this.pitch) * Math.sin(this.yaw) * this.dist,
                 Math.sin(this.pitch) * this.dist,
                 Math.cos(this.pitch) * Math.cos(this.yaw) * this.dist];
    const view = lookAt(cam, [0, 0, 0], [0, 1, 0]);
    const proj = perspective(42 * DEG, this.w / this.h, 0.01, 60);
    const vp = mul(proj, view);
    this.lastProjection = [];
    const gl = this.gl;
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    // sphere
    gl.useProgram(this.progSphere.p);
    gl.uniformMatrix4fv(this.progSphere.u.uVP, false, vp);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.baseTex);
    gl.uniform1i(this.progSphere.u.uBase, 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.detailTex);
    gl.uniform1i(this.progSphere.u.uDetail, 1);
    gl.uniform1f(this.progSphere.u.uDetailOn, 1);
    this.bindAttr(this.sphere.vbo, this.progSphere.a.aPos, 3);
    this.bindAttr(this.sphere.ubo, this.progSphere.a.aUV, 2);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.sphere.ibo);
    gl.drawElements(gl.TRIANGLES, this.sphere.count, gl.UNSIGNED_SHORT, 0);

    // area fills (separate vertex-color program)
    if (this.areaVBO) {
      gl.useProgram(this.progArea.p);
      gl.uniformMatrix4fv(this.progArea.u.uVP, false, vp);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.areaVBO);
      gl.enableVertexAttribArray(this.progArea.a.aPos);
      gl.vertexAttribPointer(this.progArea.a.aPos, 3, gl.FLOAT, false, 28, 0);
      gl.enableVertexAttribArray(this.progArea.a.aColor);
      gl.vertexAttribPointer(this.progArea.a.aColor, 3, gl.FLOAT, false, 28, 12);
      gl.enableVertexAttribArray(this.progArea.a.aAlpha);
      gl.vertexAttribPointer(this.progArea.a.aAlpha, 1, gl.FLOAT, false, 28, 24);
      gl.drawArrays(gl.TRIANGLES, 0, this.areaCount);
    }
    // simple line program
    gl.useProgram(this.progLine.p);
    gl.uniformMatrix4fv(this.progLine.u.uVP, false, vp);
    // static lines
    for (const l of this.staticBuffers || []) {
      if (l.layer === "zone" && !this.layers.zones) continue;
      gl.bindBuffer(gl.ARRAY_BUFFER, l.buf);
      gl.enableVertexAttribArray(this.progLine.a.aPos);
      gl.vertexAttribPointer(this.progLine.a.aPos, 3, gl.FLOAT, false, 0, 0);
      gl.uniform4f(this.progLine.u.uColor, l.color[0], l.color[1], l.color[2], l.alpha);
      gl.drawArrays(l.mode === "lines" ? gl.LINES : gl.LINE_STRIP, 0, l.count);
    }
    // tracks
    for (const t of this.trackBuffers) {
      gl.bindBuffer(gl.ARRAY_BUFFER, t.buf);
      gl.enableVertexAttribArray(this.progLine.a.aPos);
      gl.vertexAttribPointer(this.progLine.a.aPos, 3, gl.FLOAT, false, 0, 0);
      gl.uniform4f(this.progLine.u.uColor, t.color[0], t.color[1], t.color[2], t.alpha);
      gl.drawArrays(gl.LINE_STRIP, 0, t.count);
    }

    // markers
    gl.useProgram(this.progPoint.p);
    gl.uniformMatrix4fv(this.progPoint.u.uVP, false, vp);
    gl.uniform1f(this.progPoint.u.uPointScale, this.pointScale);
    gl.uniform1f(this.progPoint.u.uPulse, (Math.sin(this.time * 3) + 1) / 2);
    this.drawPoints(this.featureVBO, this.featureCount);
    this.drawPoints(this.vesselVBO, this.vesselCount);

    // update labels and projection cache
    this.updateLabels(vp, cam);
  }

  drawPoints(buf, count) {
    if (!buf || !count) return;
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    const stride = 10 * 4;
    const set = (name, size, offset) => {
      const loc = this.progPoint.a[name];
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, stride, offset);
    };
    set("aPos", 3, 0);
    set("aColor", 3, 12);
    set("aSize", 1, 24);
    set("aKind", 1, 28);
    set("aHeading", 1, 32);
    set("aSelected", 1, 36);
    gl.drawArrays(gl.POINTS, 0, count);
  }

  bindAttr(buf, loc, size) {
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
  }

  updateLabels(vp, cam) {
    if (!this.labelEls) return;
    const w = this.container.clientWidth, h = this.container.clientHeight;
    const used = [];
    const items = [];
    for (const l of this.labelEls) {
      const p = vec(l.lat, l.lon, 0.02);
      if (!isVisible(cam, p)) { l.el.style.display = "none"; continue; }
      const s = project(vp, p, w, h);
      if (s.x < -40 || s.x > w + 40 || s.y < -20 || s.y > h + 20) { l.el.style.display = "none"; continue; }
      items.push({ l, s });
      if (l.kind === "feature") this.lastProjection.push({ x: s.x, y: s.y, type: "feature", id: l.id, lat: l.lat, lon: l.lon });
      if (l.kind === "vessel") this.lastProjection.push({ x: s.x, y: s.y, type: "vessel", id: l.id, lat: l.lat, lon: l.lon });
    }
    items.sort((a, b) => b.l.priority - a.l.priority);
    const isFocus = this.dist < 2.7;
    for (const { l, s } of items) {
      if (l.kind === "area" && !this.layers.seaAreas) { l.el.style.display = "none"; continue; }
      if (l.kind === "vessel" && !this.layers.vessels) { l.el.style.display = "none"; continue; }
      if (l.kind === "feature" && !this.layers.features) { l.el.style.display = "none"; continue; }
      if (l.kind === "area" && !isFocus) { l.el.style.display = "none"; continue; }
      if (l.priority < 2 && !isFocus && l.kind !== "feature") { l.el.style.display = "none"; continue; }
      let collide = false;
      for (const u of used) {
        if (Math.abs(s.x - u.x) < 62 && Math.abs(s.y - u.y) < 19) { collide = true; break; }
      }
      if (collide) { l.el.style.display = "none"; continue; }
      used.push(s);
      l.el.style.display = "flex";
      l.el.style.transform = `translate(-50%,-50%) translate(${s.x}px, ${s.y}px)`;
      l.el.style.zIndex = String(l.priority);
    }
  }
}

function hex(c) {
  if (Array.isArray(c)) return c;
  const s = String(c || "#6ad6c7").replace("#", "");
  const v = s.length === 3 ? s.split("").map((x) => x + x).join("") : s;
  const n = parseInt(v, 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}
