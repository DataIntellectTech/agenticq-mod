/* agenticq 2026 - Governed KDB-X Intelligence Cockpit (zero dependencies, strict CSP safe) */

const $ = (id) => document.getElementById(id);

// The agent runs on the server (the edge's agent): this page asks it a question on the websocket and
// shows each step as it is told of it - tool calls and results, the answer, the report, the check.

/* ------------------------------------------------------------------ icons (inline SVG, CSP safe) */

const ICON_PATHS = {
  panel: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 3v18"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M19 10v1a7 7 0 0 1-14 0v-1"/><path d="M12 18v4"/>',
  micOff: '<path d="m2 2 20 20"/><path d="M18.89 13.23A7.12 7.12 0 0 0 19 12v-2"/><path d="M5 10v2a7 7 0 0 0 12 5"/><path d="M15 9.34V5a3 3 0 0 0-5.68-1.33"/><path d="M9 9v3a3 3 0 0 0 5.12 2.12"/><path d="M12 19v3"/>',
  phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
  phoneOff: '<path d="M10.68 13.31a16 16 0 0 0 3.41 2.6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7 2 2 0 0 1 1.72 2v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.42 19.42 0 0 1-3.33-2.67m-2.67-3.34a19.79 19.79 0 0 1-3.07-8.63A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91"/><path d="M22 2 2 22"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  volume: '<path d="M11 5 6 9H2v6h4l5 4V5Z"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="7.5"/><path d="m20.5 20.5-4.2-4.2"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  lock: '<rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  arrowUp: '<path d="m5 12 7-7 7 7M12 19V5"/>',
  arrowRight: '<path d="M5 12h14M13 5l7 7-7 7"/>',
  arrowDown: '<path d="M12 5v14M19 12l-7 7-7-7"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  chart: '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  receipt: '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8M12 17.5v-11"/>',
  map: '<path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/><path d="M15 5.764v15M9 3.236v15"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  checks: '<path d="M18 6 7 17l-5-5M22 10l-7.5 7.5L13 16"/>',
  gauge: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  book: '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  copy: '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  thumbUp: '<path d="M7 10v12M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>',
  flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1zM4 22v-7"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  save: '<path d="M12 10v6M9 13h6"/><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
  eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
  trending: '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"/><path d="M16 7h6v6"/>',
  compass: '<circle cx="12" cy="12" r="10"/><path d="m16.24 7.76-2.12 6.36-6.36 2.12 2.12-6.36z"/>',
  chevRight: '<path d="m9 18 6-6-6-6"/>',
  chevDown: '<path d="m6 9 6 6 6-6"/>',
  cpu: '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
  sparkles: '<path d="M9.94 15.5A2 2 0 0 0 8.5 14.06l-6.13-1.58a.5.5 0 0 1 0-.96L8.5 9.94A2 2 0 0 0 9.94 8.5l1.58-6.14a.5.5 0 0 1 .96 0l1.58 6.14a2 2 0 0 0 1.44 1.44l6.14 1.58a.5.5 0 0 1 0 .96l-6.14 1.58a2 2 0 0 0-1.44 1.44l-1.58 6.14a.5.5 0 0 1-.96 0z"/>',
  zap: '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
};

function icon(name, cls = "") {
  const p = ICON_PATHS[name] || ICON_PATHS.zap;
  return `<i data-icon="${name}"${cls ? ` class="${cls}"` : ""}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg></i>`;
}

function hydrateIcons(root = document) {
  root.querySelectorAll("i[data-icon]:empty").forEach((el) => {
    const p = ICON_PATHS[el.dataset.icon];
    if (p) el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  });
}

const TOOL_ICONS = { dryrun: "shield", plan: "map", terms: "search", query: "terminal", term: "book", validate: "wrench", estimate: "gauge", explain: "info", check: "checks", brief: "database", receipt: "receipt", save: "save" };

function promptIcon(tag) {
  const k = String(tag || "").split(/[\s·]/)[0].toLowerCase();
  return ({ reliability: "activity", anomaly: "alert", fleet: "chart", governance: "shield", execution: "gauge", surveillance: "eye", market: "trending", explore: "compass" })[k] || "sparkles";
}

function liveHtml(label) {
  return `<div class="live-status"><span class="pulse-ring"></span><span class="shimmer">${esc(label)}</span></div>`;
}

function fmtDur(ms) {
  if (!Number.isFinite(ms) || ms < 0) return "";
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)} s`;
}

const state = {
  info: null,
  user: null,
  primer: "",
  describe: null,
  sessionId: null,
  sessions: [],
  messages: [],
  receipts: [],
  turnResults: new Map(),
  vizEnabled: localStorage.getItem("qsp_chat_viz") !== "off",
  busy: false,
  abort: null,
  usage: { prompt: 0, cached: 0, completion: 0, turns: 0 },
  cmdIdx: 0,
  cmdItems: [],
};

/* ------------------------------------------------------------------ channel */

const channel = {
  ws: null,
  nextId: 1,
  waiting: new Map(),
  opening: null,

  setWsBadge(live) {
    const el = $("wsStatus");
    if (!el) return;
    el.classList.toggle("live", live);
    el.querySelector(".ws-label").textContent = live ? "LIVE" : "HTTP";
  },

  open() {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) return Promise.resolve(this.ws);
    if (this.opening) return this.opening;
    const url = (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/";
    this.opening = new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.onopen = () => { ws.send(JSON.stringify({op:"monitors"})); this.ws = ws; this.opening = null; this.setWsBadge(true); resolve(ws); };
      ws.onerror = () => { this.opening = null; this.setWsBadge(false); reject(new Error("cannot open websocket")); };
      ws.onclose = (ev) => {
        // 4401: the sign-in has expired
        if (ev.code === 4401) { location.href = "/signin"; return; }
        this.ws = null;
        this.setWsBadge(false);
        scheduleReconnect();
        for (const [, w] of this.waiting) w.reject(new Error("connection to agenticq closed"));
        this.waiting.clear();
      };
      ws.onmessage = (ev) => {
        let m;
        try { m = JSON.parse(ev.data); } catch { return; }
        if (m.op==="monitors") {receiveMonitors(m.data);return;}
        const w = this.waiting.get(m.id);
        if (!w) return;
        // a step of a request still running: the agent's events
        if (m.event) { if (w.onEvent) w.onEvent(m.event, m.data); return; }
        this.waiting.delete(m.id);
        if (m.ok) w.resolve(m.data); else w.reject(new Error(m.error || "agenticq refused"));
      };
    });
    return this.opening;
  },

  async send(msg, signal, onEvent) {
    const ws = await this.open();
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.waiting.set(id, { resolve, reject, onEvent });
      if (signal) signal.addEventListener("abort", () => {
        // the server stops the agent; this request is done with now
        if (msg.op === "agent") try { ws.send(JSON.stringify({ op: "cancel", target: id })); } catch {}
        if (this.waiting.delete(id)) reject(Object.assign(new Error("Stopped."), { name: "AbortError" }));
      });
      ws.send(JSON.stringify({ id, ...msg }));
    });
  },
};

async function qApi(call, args = {}, signal) {
  const a = { ...args };
  if (state.sessionId && !("session" in a)) a.session = state.sessionId;
  try {
    return await channel.send({ op: "api", call, args: a }, signal);
  } catch (err) {
    if (err.name === "AbortError") throw err;
    if (!channel.ws) {
      const res = await fetch(`/api/${call}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(a),
      });
      const payload = await res.json();
      if (!payload.ok) throw new Error(payload.error || "agenticq refused");
      return payload.data;
    }
    throw err;
  }
}

async function ensureSession() {
  if (state.sessionId) return state.sessionId;
  state.sessionId = await qApi("open", { client: "browser", model: activeModel() });
  return state.sessionId;
}

/* ------------------------------------------------------------------ formatting & export */

function esc(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function rowsOf(res) {
  return Array.isArray(res.result) ? res.result : Array.isArray(res.data) ? res.data : [];
}

function fmtNum(n) {
  if (n == null || Number.isNaN(Number(n))) return "";
  return Number(n).toLocaleString();
}

function fmtCompact(v, unit = "") {
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v ?? "");
  const a = Math.abs(n);
  let s;
  if (a >= 1e9) s = (n / 1e9).toFixed(2) + "B";
  else if (a >= 1e6) s = (n / 1e6).toFixed(2) + "M";
  else if (a >= 1e4) s = (n / 1e3).toFixed(1) + "k";
  else if (Number.isInteger(n)) s = n.toLocaleString();
  else s = Number(n.toPrecision(4)).toString();
  return unit ? `${s} ${unit}` : s;
}

function toCsv(res) {
  const cols = res.columns || [];
  const rows = rowsOf(res);
  const q = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [cols.map(q).join(","), ...rows.map((r) => cols.map((c) => q(r[c])).join(","))].join("\n") + "\n";
}

function downloadText(filename, text, mime = "text/plain;charset=utf-8") {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ------------------------------------------------------------------ markdown */

function formatLatex(raw) {
  let s = esc(raw.trim());
  // unwrap \text{...}, \mathrm{...}, \operatorname{...}, \mathbf{...}
  for (let k = 0; k < 3; k++) {
    s = s.replace(/\\(?:text|mathrm|operatorname|mathbf|mathit|textbf)\{([^{}]*)\}/g, "$1");
    s = s.replace(/\\frac\{([^{}]*)\}\{([^{}]*)\}/g, "($1) / ($2)");
  }
  s = s
    .replace(/\\(?:left|right)\s*/g, "")
    .replace(/\\[,;:!]/g, " ")
    .replace(/\\times\b/g, " × ")
    .replace(/\\cdot\b/g, " · ")
    .replace(/\\div\b/g, " ÷ ")
    .replace(/\\pm\b/g, " ± ")
    .replace(/\\(?:leq|le)\b/g, " ≤ ")
    .replace(/\\(?:geq|ge)\b/g, " ≥ ")
    .replace(/\\neq\b/g, " ≠ ")
    .replace(/\\approx\b/g, " ≈ ")
    .replace(/\\(?:rightarrow|to)\b/g, " → ")
    .replace(/\\sum\b/g, "∑")
    .replace(/\\prod\b/g, "∏")
    .replace(/\\Delta\b/g, "Δ")
    .replace(/\\sigma\b/g, "σ")
    .replace(/\\mu\b/g, "μ")
    .replace(/\\alpha\b/g, "α")
    .replace(/\\beta\b/g, "β")
    .replace(/\\%/g, "%")
    .replace(/\\_/g, "_")
    .replace(/_\{([^{}]*)\}/g, "<sub>$1</sub>")
    .replace(/\^\{([^{}]*)\}/g, "<sup>$1</sup>")
    .replace(/([A-Za-z0-9)])_([A-Za-z0-9+-]+)/g, "$1<sub>$2</sub>")
    .replace(/([A-Za-z0-9)])\^([A-Za-z0-9+-]+)/g, "$1<sup>$2</sup>")
    .replace(/\s{2,}/g, " ")
    .trim();
  return s;
}

// code spans in a line of text s, each replaced by keep(html). A run of n backticks opens a span
// that only a run of exactly n closes, so ``a `b`` holds a backtick, as CommonMark has it. q's
// symbols are written with backticks, and models escape them inside a single-backtick span
// (`side=\`buy`): there \` is taken as a backtick too. An escaped backtick outside a span is a
// literal one, and a run that nothing closes is literal text
function codeSpans(s, keep) {
  let out = "", i = 0;
  while (i < s.length) {
    if (s[i] === "\\" && s[i + 1] === "`") { out += keep("`"); i += 2; continue; }
    if (s[i] !== "`") { out += s[i++]; continue; }
    let n = 0;
    while (s[i + n] === "`") n++;
    let j = i + n, code = "", closed = false;
    while (j < s.length) {
      if (n === 1 && s[j] === "\\" && s[j + 1] === "`") { code += "`"; j += 2; continue; }
      if (s[j] === "`") {
        let m = 0;
        while (s[j + m] === "`") m++;
        if (m === n) { closed = true; j += m; break; }
        code += s.substr(j, m); j += m; continue;
      }
      code += s[j++];
    }
    if (!closed) { out += keep("`".repeat(n)); i += n; continue; }
    if (code.length > 2 && code[0] === " " && code[code.length - 1] === " " && code.trim()) code = code.slice(1, -1);
    out += keep(`<code>${esc(code)}</code>`);
    i = j;
  }
  return out;
}

// a list's items, as {ind, ord, text}, nested by indentation: an item indented further than the
// first belongs to the item before it
function renderList(items, inline) {
  const base = items[0].ind, tag = items[0].ord ? "ol" : "ul";
  let html = `<${tag}>`, k = 0;
  while (k < items.length) {
    const it = items[k++], kids = [];
    while (k < items.length && items[k].ind > base) kids.push(items[k++]);
    html += `<li>${inline(it.text)}${kids.length ? renderList(kids, inline) : ""}</li>`;
  }
  return html + `</${tag}>`;
}

const LIST_ITEM = /^(\s*)([-*+]|\d+\.)\s+(.*)$/;

function renderMarkdown(src) {
  if (!src) return "";
  const blocks = [];
  let text = src.replace(/```([\w-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
    const idx = blocks.length;
    blocks.push(`<pre><code class="lang-${esc(lang)}">${esc(code.replace(/\n$/, ""))}</code></pre>`);
    return `\u0000CODE${idx}\u0000`;
  });
  // Display math blocks \[ ... \] or $$ ... $$
  text = text.replace(/\\\[([\s\S]*?)\\\]|\$\$([\s\S]*?)\$\$/g, (_, a, b) => {
    const idx = blocks.length;
    blocks.push(`<div class="math-block">${formatLatex(a ?? b)}</div>`);
    return `\n\u0000CODE${idx}\u0000\n`;
  });

  const lines = text.split("\n");
  const out = [];
  let i = 0;

  // inline markup. Maths and code are taken out first and put back last, so emphasis never reaches
  // inside them: q's * is multiplication, and price*size is not italics
  const inline = (s) => {
    const kept = [];
    const keep = (html) => { kept.push(html); return `\u0000K${kept.length - 1}\u0000`; };
    let t = s.replace(/\\\(([^]*?)\\\)/g, (_, expr) => keep(`<span class="math">${formatLatex(expr)}</span>`));
    t = codeSpans(t, keep);
    let r = esc(t);
    r = r.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    // *x* is emphasis only standing apart from a word: a*b*c is arithmetic
    r = r.replace(/(^|[^*\w])\*(?![\s*])([^*\n]*?[^\s*])\*(?![\w*])/g, "$1<em>$2</em>");
    return r.replace(/\u0000K(\d+)\u0000/g, (_, idx) => kept[Number(idx)]);
  };

  while (i < lines.length) {
    const line = lines[i];
    const cm = line.match(/^\u0000CODE(\d+)\u0000$/);
    if (cm) { out.push(blocks[Number(cm[1])]); i++; continue; }
    if (!line.trim()) { i++; continue; }
    const hm = line.match(/^(#{1,4})\s+(.*)$/);
    if (hm) { out.push(`<h${hm[1].length}>${inline(hm[2])}</h${hm[1].length}>`); i++; continue; }
    if (line.includes("|") && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
      const splitRow = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
      const headers = splitRow(line);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) { rows.push(splitRow(lines[i])); i++; }
      out.push("<div class=\"md-table\"><table><thead><tr>" + headers.map((h) => `<th>${inline(h)}</th>`).join("") + "</tr></thead><tbody>" +
        rows.map((r) => "<tr>" + headers.map((_, idx) => `<td>${inline(r[idx] || "")}</td>`).join("") + "</tr>").join("") +
        "</tbody></table></div>");
      continue;
    }
    if (LIST_ITEM.test(line)) {
      const items = [];
      while (i < lines.length && LIST_ITEM.test(lines[i])) {
        const m = lines[i].match(LIST_ITEM);
        items.push({ ind: m[1].replace(/\t/g, "    ").length, ord: /\d/.test(m[2]), text: m[3] });
        i++;
      }
      out.push(renderList(items, inline));
      continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4})\s+/.test(lines[i]) && !LIST_ITEM.test(lines[i]) &&
      !/^\u0000CODE\d+\u0000$/.test(lines[i])) {
      para.push(lines[i]); i++;
    }
    out.push(`<p>${inline(para.join("\n")).replace(/\n/g, "<br>")}</p>`);
  }
  return out.join("\n").replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => blocks[Number(idx)]);
}

/* ------------------------------------------------------------------ interactive result tables */

function mountResultTable(container, res) {
  const cols = res.columns || [];
  const allRows = rowsOf(res);
  if (!cols.length || !allRows.length) {
    container.innerHTML = `<div class="muted mono" style="font-size:12px">0 rows returned</div>`;
    return;
  }
  const numTypes = new Set(["h", "i", "j", "e", "f"]);
  const types = res.types || [];
  const trunc = res.truncated ? ` (showing ${allRows.length} of ${fmtNum(res.rows)} rows)` : ` (${fmtNum(res.rows)} rows)`;

  container.innerHTML = `
    <div class="tbl-head-row">
      <div class="tool-label">Result${trunc}</div>
      <div class="tbl-tools">
        ${allRows.length > 8 ? `<input type="text" class="tbl-filter" placeholder="Filter rows…" />` : ""}
        ${res.receipt?.id && state.describe?.export ? `<button type="button" class="btn-xs save-ws-btn" title="Save to workspace with receipt">${icon("save")}Save</button>` : ""}
        <button type="button" class="btn-xs csv-export-btn" title="Download CSV">${icon("download")}CSV</button>
      </div>
    </div>
    <div class="tbl-wrap"><table class="res-tbl"><thead><tr></tr></thead><tbody></tbody></table></div>
  `;

  let sortCol = null, sortDir = 1, filterQ = "";
  const theadTr = container.querySelector("thead tr");
  const tbody = container.querySelector("tbody");

  const render = () => {
    let rows = allRows;
    if (filterQ) {
      const f = filterQ.toLowerCase();
      rows = rows.filter((r) => cols.some((c) => String(r[c] ?? "").toLowerCase().includes(f)));
    }
    if (sortCol !== null) {
      rows = [...rows].sort((a, b) => {
        const av = a[sortCol], bv = b[sortCol];
        const an = Number(av), bn = Number(bv);
        if (Number.isFinite(an) && Number.isFinite(bn)) return (an - bn) * sortDir;
        return String(av ?? "").localeCompare(String(bv ?? "")) * sortDir;
      });
    }
    theadTr.innerHTML = cols.map((c, idx) => {
      const arrow = sortCol === c ? (sortDir === 1 ? " ▲" : " ▼") : "";
      return `<th data-col="${esc(c)}" title="Click to sort · type: ${esc(types[idx] || "")}">${esc(c)}${arrow}</th>`;
    }).join("");
    tbody.innerHTML = rows.map((r) => "<tr>" + cols.map((c, idx) => {
      const v = r[c];
      const isNum = typeof v === "number" || numTypes.has(types[idx]);
      return `<td class="${isNum ? "num" : ""}">${esc(v === null || v === undefined ? "" : String(v))}</td>`;
    }).join("") + "</tr>").join("");
  };

  theadTr.addEventListener("click", (e) => {
    const th = e.target.closest("th[data-col]");
    if (!th) return;
    const col = th.dataset.col;
    if (sortCol === col) sortDir *= -1; else { sortCol = col; sortDir = 1; }
    render();
  });

  const filterInp = container.querySelector(".tbl-filter");
  if (filterInp) filterInp.addEventListener("input", (e) => { filterQ = e.target.value.trim(); render(); });

  container.querySelector(".csv-export-btn")?.addEventListener("click", () =>
    downloadText(`result-${Date.now()}.csv`, toCsv(res), "text/csv;charset=utf-8")
  );
  render();
}

/* ------------------------------------------------------------------ tool cards */

function createToolCard(name, args) {
  const details = document.createElement("details");
  details.className = "tool-card";
  const preview = args && args.query ? args.query : Object.keys(args || {}).length ? JSON.stringify(args) : "";
  details.dataset.t0 = String(performance.now());
  details.innerHTML = `
    <summary>
      ${icon(TOOL_ICONS[name] || "zap", "tool-ico")}
      <span class="tool-name">${esc(name)}</span>
      <span class="tool-preview">${esc(preview)}</span>
      <span class="tool-meta"></span>
      <span class="pill pill-accent">RUNNING</span>
      ${icon("chevRight", "tool-chev")}
    </summary>
    <div class="tool-body">${liveHtml("executing through qsp…")}</div>
  `;
  return details;
}

function refusalHtml(args, d) {
  const fixes = Array.isArray(d.fixes) ? d.fixes : [];
  const dym = Array.isArray(d.didyoumean) ? d.didyoumean : [];
  const tw = Array.isArray(d.tableswith) ? d.tableswith : [];
  return `
    ${args?.query ? `<div><div class="tool-label">Query sent</div><div class="q-block">${esc(args.query)}</div></div>` : ""}
    ${d.step ? `<div><div class="tool-label">Failed at ${d.step === "final" ? "the final line" : "step " + esc(String(d.step))} · line ${esc(String(d.line ?? ""))}${Array.isArray(d.steps) && d.steps.length ? ` · ${d.steps.length} step${d.steps.length === 1 ? "" : "s"} before it ran` : " · nothing ran"}</div><div class="q-block">${esc(d.statement || "")}</div></div>` : ""}
    <div><div class="tool-label">Refused · ${esc(d.code || "")} · ${esc(d.kind || "")}</div><div class="q-block refusal">${esc(d.reason || "")}</div></div>
    ${d.repeat ? `<div class="muted mono" style="font-size:11.5px">this exact query was refused earlier in this chat</div>` : ""}
    ${fixes.map((f) => `<div><div class="tool-label">Fix offered, allowed by qsp: ${esc(f.what || "")}</div><div class="q-block rewritten">${esc(f.query)}</div></div>`).join("")}
    ${tw.length ? `<div class="muted mono" style="font-size:11.5px">${esc(d.subject || "")} is a column of ${esc(tw.join(", "))}: join it in</div>` : ""}
    ${dym.length ? `<div class="muted mono" style="font-size:11.5px">did you mean: ${esc(dym.join(", "))}</div>` : ""}
  `;
}

function wireSave(card, d) {
  const b = card.querySelector(".save-ws-btn");
  if (!b) return;
  b.addEventListener("click", async () => {
    const name = prompt("Save to your workspace as (letters, digits, _ - .):", `result-${Date.now()}`);
    if (!name) return;
    try {
      await qApi("save", { receipt: d.receipt.id, name, formats: ["csv"] });
      b.textContent = "Saved";
      b.disabled = true;
      await loadFiles();
    } catch (err) {
      appendError(`Could not save: ${err.message}`);
    }
  });
}

function updateToolCard(card, name, args, ok, d) {
  const pill = card.querySelector("summary .pill");
  const body = card.querySelector(".tool-body");
  const meta = card.querySelector(".tool-meta");
  if (meta && !card.dataset.replay && card.dataset.t0) meta.textContent = fmtDur(performance.now() - Number(card.dataset.t0));

  if (!ok) {
    pill.className = "pill pill-bad";
    pill.textContent = "ERROR";
    card.open = true;
    body.innerHTML = `
      ${args?.query ? `<div><div class="tool-label">Query sent</div><div class="q-block">${esc(args.query)}</div></div>` : ""}
      <div><div class="tool-label">Error</div><div class="q-block refusal">${esc(typeof d === "string" ? d : d?.reason || d?.error || JSON.stringify(d))}</div></div>
    `;
    return;
  }

  if ((name === "query" || name === "term") && d && d.status) {
    if (d.status !== "ok") {
      pill.className = "pill pill-bad";
      pill.textContent = (d.fixes || []).length ? "REFUSED · FIX" : "REFUSED";
      body.innerHTML = refusalHtml(args, d);
      return;
    }
    pill.className = "pill pill-ok";
    const applied = Array.isArray(d.applied) ? d.applied : [];
    pill.textContent = `${applied.length ? "AUTOFIXED · " : ""}${fmtNum(d.rows)} rows`;
    const sent = args?.query || (name === "term" ? `${args.term} ${JSON.stringify(args.args || {})}` : "");
    const notes = Array.isArray(d.notes) ? d.notes : [];
    body.innerHTML = `
      <div><div class="tool-label">Query sent</div><div class="q-block">${esc(sent)}</div></div>
      ${applied.map((a) => `<div><div class="tool-label">Auto-fixed: ${esc(a.what)}</div><div class="q-block rewritten">${esc(a.to)}</div></div>`).join("")}
      ${d.rewritten ? `<div><div class="tool-label">Executed by qsp</div><div class="q-block rewritten">${esc(d.rewritten)}</div></div>` : ""}
      ${notes.map((n) => `<div class="viz-callout tone-warn compact"><strong>Sanity hint</strong> ${esc(n)}</div>`).join("")}
      <div class="tbl-mount"></div>
      ${d.receipt?.id ? `<div class="muted mono" style="font-size:11px">receipt <a href="#" class="receipt-link" data-receipt="${esc(d.receipt.id)}">${esc(d.receipt.id)}</a>${d.receipt.sig ? " · signed" : ""}</div>` : ""}
    `;
    mountResultTable(body.querySelector(".tbl-mount"), d);
    wireSave(card, d);
    return;
  }

  if (name === "dryrun" && d && Array.isArray(d.steps)) {
    // a dry run: each step validated, then sized - nothing ran. Refused, it says where and why
    const ref = d.refused;
    const big = d.steps.filter((s) => s.estimate?.verdict === "toobig");
    pill.className = d.ok ? "pill pill-ok" : "pill pill-bad";
    pill.textContent = d.ok ? `PASSED · ${d.steps.length} step${d.steps.length === 1 ? "" : "s"}`
      : ref ? `REFUSED · ${ref.step === "final" ? "last line" : ref.step}` : `TOO BIG · ${big.map((s) => s.step).join(", ")}`;
    const mark = (s) => (s.code === "blocked" ? `<span class="dr-mark dr-blocked" title="blocked by a refused step">·</span>`
      : !s.allowed ? `<span class="dr-mark dr-bad">✕</span>` : s.estimate?.verdict === "toobig" ? `<span class="dr-mark dr-bad">▲</span>` : `<span class="dr-mark dr-ok">✓</span>`);
    const size = (s) => (s.estimate ? `${esc(s.estimate.verdict || "")}${Number.isFinite(s.estimate.rows) ? ` · ${fmtNum(s.estimate.rows)} rows` : ""}` : "");
    body.innerHTML = `
      ${ref ? `<div class="viz-callout tone-bad compact"><strong>${esc(ref.code || "refused")} · line ${esc(ref.line)}</strong> ${esc(ref.reason || "")}</div>` : ""}
      ${big.length ? `<div class="viz-callout tone-warn compact"><strong>Too big to run</strong> ${esc((big[0].estimate?.advice || [])[0] || "")}</div>` : ""}
      <div class="dr-steps">${d.steps.map((s) => `<div class="dr-step${!s.allowed && s.code !== "blocked" ? " bad" : ""}">${mark(s)}<span class="dr-name">${esc(s.step)}</span><code class="dr-stmt">${esc(s.statement || "")}</code><span class="dr-size">${s.code === "blocked" ? "blocked" : size(s)}</span></div>`).join("")}</div>
      ${ref && (ref.fixes || []).length ? `<div><div class="tool-label">qsp offers a fix</div><div class="q-block rewritten">${esc(ref.fixes[0].script || ref.fixes[0].query)}</div></div>` : ""}
      <div class="muted mono" style="font-size:11px">dry run: checked and sized, nothing ran</div>`;
    return;
  }

  if (name === "plan") {
    pill.className = d.answerable ? "pill pill-ok" : "pill pill-warn";
    pill.textContent = d.answerable ? "ANSWERABLE" : "BLOCKED";
    const rows = (d.verdicts || []).map((v) => `<tr><td>${esc(v.need)}</td><td>${esc(v.verdict)}</td><td>${esc(v.detail)}</td></tr>`).join("");
    body.innerHTML = `
      <div class="tbl-wrap"><table class="res-tbl"><thead><tr><th>need</th><th>verdict</th><th>detail</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${(d.terms || []).length ? `<div class="muted mono" style="font-size:11.5px">matching terms (${d.terms.length}): ${esc(d.terms.map((t) => t.term).join(", "))}</div>` : ""}
    `;
    return;
  }

  if (name === "terms") {
    const list = Array.isArray(d) ? d : [];
    pill.className = "pill pill-ok";
    pill.textContent = `${list.length} TERM${list.length === 1 ? "" : "S"}`;
    body.innerHTML = list.length
      ? `<div class="tbl-wrap"><table class="res-tbl"><thead><tr><th>term</th><th>meaning</th><th>params</th></tr></thead><tbody>` +
        list.map((t) => `<tr><td class="mono">${esc(t.term)}</td><td>${esc(t.meaning || "")}</td><td class="mono">${esc(Array.isArray(t.params) ? t.params.join(", ") : (t.params || ""))}</td></tr>`).join("") +
        `</tbody></table></div>`
      : `<div class="muted mono" style="font-size:12px">No matching terms found.</div>`;
    return;
  }

  if (name === "check") {
    const sm = d.summary || {};
    pill.className = sm.unsupported ? "pill pill-warn" : "pill pill-ok";
    pill.textContent = `TRACED ${(sm.matched || 0) + (sm.derived || 0)}/${sm.numbers || 0}`;
    body.innerHTML = `<div class="q-block">${esc(JSON.stringify(d.summary || d, null, 2))}</div>`;
    return;
  }

  if (name === "estimate") {
    const v = d.verdict || "ok";
    pill.className = v === "fits" ? "pill pill-ok" : v === "large" ? "pill pill-warn" : "pill pill-bad";
    pill.textContent = v.toUpperCase();
    body.innerHTML = `<div class="q-block">${esc(JSON.stringify(d, null, 2))}</div>`;
    return;
  }

  pill.className = "pill pill-ok";
  pill.textContent = "OK";
  const txt = typeof d === "string" ? d : JSON.stringify(d, null, 2);
  body.innerHTML = `<div class="q-block">${esc(txt.length > 5000 ? txt.slice(0, 5000) + "\n… (truncated)" : txt)}</div>`;
}

/* ------------------------------------------------------------------ messages & empty hero */

function appendUserMessage(text, spoken = null) {
  clearEmptyState();
  const el = document.createElement("div");
  el.className = "msg msg-user";
  // said, not typed: marked so - on a call, the question is the voice's relay of what was said, and
  // what was said is shown under it
  const heard = spoken?.saidAs && spoken.saidAs.trim() !== text.trim()
    ? `<div class="msg-heard" title="What you said on the call; above, the question the voice put to the analyst">you said “${esc(spoken.saidAs)}”</div>` : "";
  const how = spoken ? (spoken.via === "call" ? "Asked on the call" : "Spoken") : "";
  el.innerHTML = `
    <div class="msg-role">${spoken ? `<span class="msg-spoken" title="${how}">${icon(spoken.via === "call" ? "phone" : "mic")}</span>` : ""}<span>${esc(state.user)}</span></div>
    <div class="msg-bubble">${esc(text)}${heard}</div>
  `;
  $("messages").appendChild(el);
  scrollBottom(true);
}

function createAssistantTurn(modelLabel = activeModel()) {
  clearEmptyState();
  const el = document.createElement("div");
  el.className = "msg msg-assistant";
  el.innerHTML = `
    <div class="msg-role"><span class="msg-avatar" aria-hidden="true"></span><span class="who">agenticq</span><span class="pill pill-muted">${esc(modelLabel)}</span><span class="msg-time"></span></div>
    <div class="tool-stack"></div>
    <div class="msg-bubble md hidden"></div>
    <div class="turn-actions hidden"></div>
  `;
  $("messages").appendChild(el);
  scrollBottom(true);
  return {
    el,
    tools: el.querySelector(".tool-stack"),
    bubble: el.querySelector(".msg-bubble"),
    actions: el.querySelector(".turn-actions"),
    time: el.querySelector(".msg-time"),
  };
}

function setLiveStatus(turn, label) {
  turn.bubble.classList.remove("hidden");
  turn.bubble.innerHTML = liveHtml(label);
}

function attachTurnActions(turn, question, answerText, executedQueries, sources) {
  if (!answerText) return;
  const actions = turn.actions;
  actions.classList.remove("hidden");
  actions.innerHTML = `
    <span class="check-badge check-muted">checking numbers…</span>
    <button type="button" class="btn-xs copy-md-btn" title="Copy Markdown">${icon("copy")}<span class="lbl">Copy</span></button>
    <button type="button" class="btn-xs fb-up-btn" title="Helpful answer">${icon("thumbUp")}<span class="lbl">Helpful</span></button>
    <button type="button" class="btn-xs fb-down-btn" title="Flag issue">${icon("flag")}<span class="lbl">Flag</span></button>
  `;

  if (sources?.size) {
    const challenge = document.createElement("button");
    challenge.type = "button";
    challenge.className = "btn-xs room-launch";
    challenge.innerHTML = icon("activity")+"Challenge";
    challenge.onclick = () => Findings.open(sources, question);
    actions.insertBefore(challenge, actions.querySelector(".copy-md-btn"));
  }
  const copyBtn = actions.querySelector(".copy-md-btn");
  copyBtn.addEventListener("click", async () => {
    const lbl = copyBtn.querySelector(".lbl");
    try {
      await navigator.clipboard.writeText(answerText);
      lbl.textContent = "Copied";
      copyBtn.classList.add("active-ok");
      setTimeout(() => { lbl.textContent = "Copy"; copyBtn.classList.remove("active-ok"); }, 1400);
    } catch {
      downloadText(`agenticq-answer-${Date.now()}.md`, answerText, "text/markdown;charset=utf-8");
    }
  });

  const upBtn = actions.querySelector(".fb-up-btn");
  const downBtn = actions.querySelector(".fb-down-btn");
  const submitFeedback = async (rating, comment = "") => {
    try {
      await qApi("feedback", { rating, comment, question, answer: answerText, queries: executedQueries });
      if (rating === "up") { upBtn.classList.add("active-ok"); upBtn.querySelector(".lbl").textContent = "Thanks"; downBtn.classList.remove("active-bad"); }
      else { downBtn.classList.add("active-bad"); downBtn.querySelector(".lbl").textContent = "Logged"; upBtn.classList.remove("active-ok"); }
    } catch (err) { appendError(`Could not save feedback: ${err.message}`); }
  };

  upBtn.addEventListener("click", () => submitFeedback("up"));
  downBtn.addEventListener("click", () => {
    if (actions.querySelector(".fb-comment-row")) return;
    const row = document.createElement("div");
    row.className = "fb-comment-row";
    row.innerHTML = `<input type="text" placeholder="What was wrong?" /><button type="button" class="btn-xs">Submit</button>`;
    const inp = row.querySelector("input");
    const send = async () => { await submitFeedback("down", inp.value.trim()); row.remove(); };
    row.querySelector("button").addEventListener("click", send);
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); send(); } });
    actions.appendChild(row);
    inp.focus();
  });
}

function appendError(text) {
  clearEmptyState();
  const el = document.createElement("div");
  el.className = "msg msg-error";
  el.innerHTML = `<div class="msg-bubble">${icon("alert")}<span>${esc(text)}</span></div>`;
  $("messages").appendChild(el);
  scrollBottom(true);
}

function clearEmptyState() {
  const es = $("messages").querySelector(".empty-state");
  if (es) es.remove();
}

function starterPrompts() {
  const tabs = Array.isArray(state.describe?.tabs) ? state.describe.tabs : [];
  const tblNames = new Set(tabs.map((t) => t.tbl));
  const t0 = tabs.find((t) => t.partition && state.describe?.shape?.[t.tbl]?.dates);
  const d = t0 ? state.describe.shape[t0.tbl].dates.last : "the latest date";
  const out = [];
  if (tblNames.has("telemetry") && tblNames.has("faults")) {
    out.push({ tag: "Reliability · Paradox", label: `Which manufacturer has the highest fault rate after adjusting for wind conditions?`, text: `Across 2026.10.01 to 2026.10.10, which turbine manufacturer looks worst on raw fault rate - and is that fair once we control for calm vs gale wind regimes?` });
    out.push({ tag: "Anomaly · Predictive", label: `Which turbine showed early signs of gearbox failure?`, text: `On 2026.10.07 and 2026.10.08, which turbine showed rising gearbox temperature and vibration before a critical fault? Track its hourly gearboxTempC and powerMw.` });
    out.push({ tag: "Fleet · Performance", label: `Which sites beat or missed their capacity targets on ${d}?`, text: `Compare capacity factor vs targetCf across all wind farm sites on ${d}, showing over/under-performance.` });
    out.push({ tag: "Governance · Policy", label: `What data can I access in my role?`, text: `What sites, columns, and cost fields can my role see?` });
    return out;
  }
  if (tblNames.has("orders") && tblNames.has("quotes")) {
    out.push({ tag: "Execution · Paradox", label: `Which algo performs best after adjusting for spread?`, text: `On ${d}, which algo had the worst raw arrival slippage (bps), and which actually wins once reweighted for arrival spread difficulty?` });
  }
  if (tblNames.has("trades") && tblNames.has("quotes")) {
    out.push({ tag: "Surveillance · Markout", label: `Which accounts had the strongest one-minute markout?`, text: `On ${d}, which accounts had the strongest positive 1-minute markout (bps vs fill price)?` });
  }
  if (tblNames.has("trades")) {
    out.push({ tag: "Market · VWAP", text: `What were the VWAP, total volume, and notional by sym on ${d}?` });
  }
  if (!out.length && tabs.length) {
    out.push({ tag: "Explore · Overview", text: `Summarise row counts and key metrics across ${tabs[0].tbl} on ${d}.` });
  }
  out.push({ tag: "Governance · Policy", text: `What tables, columns, row filters, and limits apply to my role?` });
  return out.slice(0, 4);
}

function showEmptyState() {
  const tabs = Array.isArray(state.describe?.tabs) ? state.describe.tabs : [];
  const t0 = tabs.find((t) => t.partition && state.describe?.shape?.[t.tbl]?.dates);
  const dt = t0 ? state.describe.shape[t0.tbl].dates : null;
  const dRange = dt ? `${dt.first} → ${dt.last} (${fmtNum(dt.count)} days)` : "connected";
  const termCount = (state.describe?.terms || []).length;
  const prompts = starterPrompts();

  $("messages").innerHTML = `
    <div class="empty-state">
      <div class="hero-badge">
        <span>${esc(dRange)}</span>
        <span class="sep">·</span>
        <span>${tabs.length} table${tabs.length === 1 ? "" : "s"}</span>
        ${termCount ? `<span class="sep">·</span><span>${termCount} terms</span>` : ""}
      </div>
      <h1 class="hero-title">What would you like to <span class="grad">explore?</span></h1>
      <p class="hero-sub">Ask about your data. Follow each number back to its source.</p>
      <div class="hero-prompts">
        ${prompts.map((p) => `
          <button type="button" class="prompt-card spot" title="${esc(p.text)}" data-prompt="${esc(p.text)}">
            <span class="prompt-ico">${icon(promptIcon(p.tag))}</span>
            <span class="prompt-tag">${esc(p.tag)}</span>
            ${icon("arrowRight", "prompt-arrow")}
            <span class="prompt-text">${esc(p.label || p.text)}</span>
          </button>`).join("")}
      </div>
    </div>
  `;
  $("messages").querySelectorAll(".prompt-card").forEach((b) => {
    b.addEventListener("click", () => {
      if (state.busy) return;
      $("input").value = b.dataset.prompt;
      sendUserMessage();
    });
  });
}

// the conversation follows a turn as it grows only while the reader is at its foot: scrolled up, or
// opening a step's details, they are left where they are (the jump button brings them back)
const follow = { on: true };
function scrollBottom(force = false) {
  const m = $("messages");
  if (force) { follow.on = true; follow.report = null; delete $("jumpBtn").dataset.target; }
  if (!follow.on) { $("jumpBtn").classList.remove("hidden"); return; }
  m.scrollTop = m.scrollHeight;
}
// a finished report is read from its top: brought there if the reader was following, else offered
function scrollToReport(el) {
  const m = $("messages");
  if (!el) return;
  const go = () => {
    const top = el.getBoundingClientRect().top - m.getBoundingClientRect().top + m.scrollTop - 16;
    m.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  };
  follow.on = false;
  if (follow.wasOn !== false) setTimeout(go, 60);         // once its charts have their size
  else { $("jumpBtn").classList.remove("hidden"); $("jumpBtn").dataset.target = "report"; follow.report = go; follow.reportEl = el; }
}

/* ------------------------------------------------------------------ sessions & sidebar */

async function loadSessionsList() {
  try {
    const list = await qApi("sessions", { session: undefined });
    state.sessions = (Array.isArray(list) ? list : []).map((x) => ({ id: x.id, title: x.title || "Untitled chat" }));
  } catch { state.sessions = []; }
  renderSessionsList();
}

async function persistCurrentSession() {
  if (!state.sessionId) return;
  try { state.messages = await qApi("messages", {}); } catch {}
  await loadSessionsList();
}

async function openSession(sid) {
  let msgs;
  try { msgs = await qApi("messages", { session: sid }); }
  catch (err) { appendError(`Could not open chat: ${err.message}`); return; }
  state.sessionId = sid;
  state.messages = Array.isArray(msgs) ? msgs : [];
  state.usage = { prompt: 0, cached: 0, completion: 0, turns: 0 };
  renderUsage();
  renderConversationFromMessages(activeModel());
  renderSessionsList();
}

async function deleteSession(sid) {
  await qApi("close", { session: sid }).catch(() => {});
  state.sessions = state.sessions.filter((x) => x.id !== sid);
  if (sid === state.sessionId) startNewChat();
  renderSessionsList();
}

function renderSessionsList() {
  const el = $("sessionsList");
  const q = ($("chatSearch")?.value || "").trim().toLowerCase();
  const list = q ? state.sessions.filter((s) => s.title.toLowerCase().includes(q)) : state.sessions;
  if (!list.length) {
    el.innerHTML = `<div class="muted" style="font-size:12px;padding:6px">${q ? "No matching chats." : "No saved chats yet."}</div>`;
    return;
  }
  el.innerHTML = "";
  for (const s of list) {
    const item = document.createElement("div");
    item.className = "session-item" + (s.id === state.sessionId ? " active" : "");
    item.innerHTML = `
      ${icon("chat")}
      <span class="session-title" title="${esc(s.title)}">${esc(s.title)}</span>
      <button type="button" class="session-del" title="Close chat">&times;</button>
    `;
    item.addEventListener("click", () => { if (!state.busy) { openSession(s.id); closeMobileSidebar(); } });
    item.querySelector(".session-del").addEventListener("click", (e) => { e.stopPropagation(); if (!state.busy) deleteSession(s.id); });
    el.appendChild(item);
  }
}

async function loadFiles() {
  const el = $("filesList");
  if (!el) return;
  if (!state.info?.workspace) { el.innerHTML = `<div class="muted">No workspace configured on this server.</div>`; return; }
  if (!state.describe?.export) { el.innerHTML = `<div class="muted">Policy does not permit ${esc(state.user)} to export files.</div>`; return; }
  try {
    await ensureSession();
    const files = await qApi("files", {});
    const list = (Array.isArray(files) ? files : []).filter((f) => !String(f.name).endsWith(".receipt.json"));
    if ($("filesCount")) $("filesCount").textContent = list.length ? String(list.length) : "";
    el.innerHTML = list.length
      ? list.map((f) => `<div class="file-item"><a href="/files/${encodeURIComponent(f.name)}" download>${esc(f.name)}</a><span class="muted mono" style="font-size:10.5px">${f.kind === "folder" ? "dir" : fmtNum(f.bytes) + " B"}</span></div>`).join("")
      : `<div class="muted">Nothing saved yet. Click Save on any result table.</div>`;
  } catch (err) { el.innerHTML = `<div class="muted">${esc(err.message)}</div>`; }
}

function renderSidebar() {
  const d = state.describe;
  if (!d) return;
  const tabs = Array.isArray(d.tabs) ? d.tabs : [];
  const termsBadge = $("termsBadge");
  if (termsBadge) termsBadge.textContent = `${(d.terms || []).length} terms`;

  const permEl = $("permSummary");
  permEl.innerHTML = tabs.length
    ? tabs.map((t) => {
        const cols = Array.isArray(t.columns) ? t.columns : [];
        const rows = t.rows || "all rows";
        const isAll = rows === "all rows";
        return `
          <div class="perm-card">
            <div class="perm-head">
              <span class="perm-tbl">${esc(t.tbl)}</span>
              <span class="pill pill-muted">${cols.length} cols${t.partition ? " · " + esc(t.partition) : ""}</span>
            </div>
            <div class="perm-cols">${esc(cols.join(", "))}</div>
            <div class="perm-rows ${isAll ? "all" : ""}">${esc(rows)}</div>
          </div>`;
      }).join("")
    : `<div class="muted">No tables granted to ${esc(state.user)}.</div>`;

  const lim = d.limits || {};
  const fmtBytes = (b) => (b == null ? "none" : b >= 1e6 ? `${(b / 1e6).toFixed(0)} MB` : `${b} B`);
  $("limitsSummary").innerHTML = [
    ["maxrows", lim.maxrows == null ? "none" : fmtNum(lim.maxrows)],
    ["maxsize", fmtBytes(lim.maxsize)],
    ["maxparts", lim.maxpartitions == null ? "none" : lim.maxpartitions],
    ["timeout", lim.timeout_s ? `${lim.timeout_s}s` : "none"],
  ].map(([k, v]) => `<div class="limit-item"><div class="limit-k">${esc(k)}</div><div class="limit-v">${esc(v)}</div></div>`).join("");
}

function renderConversationFromMessages(modelLabel) {
  $("messages").innerHTML = "";
  if (!state.messages.length) { showEmptyState(); return; }
  const toolResults = new Map();
  for (const m of state.messages) if (m.role === "tool" && m.tool_call_id) toolResults.set(m.tool_call_id, m.content);

  let curTurn = null, lastQuestion = "", turnQueries = [], turnResults = new Map();
  for (const m of state.messages) {
    if (m.role === "user") {
      lastQuestion = m.content || "";
      appendUserMessage(lastQuestion);
      curTurn = null;
      turnQueries = [];
      turnResults = new Map();
    } else if (m.role === "assistant") {
      if (!curTurn) curTurn = createAssistantTurn(modelLabel);
      if (Array.isArray(m.tool_calls)) {
        for (const tc of m.tool_calls) {
          const name = tc.function?.name || "";
          let args = {};
          try { args = tc.function?.arguments ? JSON.parse(tc.function.arguments) : {}; } catch {}
          const card = createToolCard(name, args);
          card.dataset.replay = "1";
          curTurn.tools.appendChild(card);
          const raw = toolResults.get(tc.id) || "";
          if (raw.startsWith("error:")) updateToolCard(card, name, args, false, raw.slice(7));
          else {
            let parsed = raw;
            try { parsed = JSON.parse(raw); } catch {}
            updateToolCard(card, name, args, true, parsed);
            if (name === "query" && args.query) turnQueries.push(args.query);
            // the turn's receipted results, kept with its tool calls: what a saved report draws from
            if ((name === "query" || name === "term") && parsed?.status === "ok" && parsed.receipt?.id) {
              turnResults.set(parsed.receipt.id, { columns: parsed.columns || [], types: parsed.types || "", rows: parsed.rows || 0, result: rowsOf(parsed), query: args.query || parsed.rewritten || "" });
            }
          }
        }
      }
      if (m.content) {
        showAnswer(curTurn, m.content, m.report || null, turnResults);
        attachTurnActions(curTurn, lastQuestion, m.content, turnQueries, turnResults);
        const badge = curTurn.actions.querySelector(".check-badge");
        if (badge) badge.textContent = "saved turn";
      }
    }
  }
  scrollBottom(true);
}

/* ------------------------------------------------------------------ LLM loop */

function activeModel() { return $("modelSelect").value; }
function supportsChatCompletionsEffort(model) { return /^(openai\/)?(o1|o3|o4)/i.test(model); }
function updateReasoningVisibility() { $("reasoningCtrl").classList.toggle("hidden", !supportsChatCompletionsEffort(activeModel())); }

function renderUsage() {
  if (!state.usage.turns) { $("usageMeta").textContent = ""; return; }
  $("usageMeta").textContent =
    `${state.usage.turns} calls · in ${fmtNum(state.usage.prompt)}` +
    (state.usage.cached ? ` (${fmtNum(state.usage.cached)} cached)` : "") +
    ` · out ${fmtNum(state.usage.completion)}`;
}

function updateUsage(u, base) {
  if (!u) return;
  state.usage.prompt = base.prompt + (u.prompt_tokens || 0);
  state.usage.cached = base.cached + (u.cached_tokens || 0);
  state.usage.completion = base.completion + (u.completion_tokens || 0);
  state.usage.turns = base.turns + (u.calls || 0);
  renderUsage();
}

// a turn: what is in the box, or {text, via: "mic"|"call", saidAs, onEvent} that was said. A spoken
// question is sent marked heard: the agent reads a misheard word by its sound and the data's names.
// With Speak on, the answer is read out - but not on a call, where the call's voice says it
async function sendUserMessage(said = null) {
  const input = $("input");
  const text = (said ? said.text : input.value).trim();
  if (!text || state.busy) return;
  const voiceMode = said?.via !== "call" && voice.info && voice.speakOn ? "answer" : null;
  if (!(state.info?.models || []).length) {
    appendError("No models configured on this server: give the edge a models file, or set OPENAI_API_KEY.");
    return;
  }

  if (!said) { input.value = ""; autoGrow(input); }
  if (!document.querySelector("#messages .msg-user")) closeSidebar();
  appendUserMessage(text, said);
  if (!call.on) player.stop();          // a new question: the last answer need not finish

  setBusy(true);
  const turn = createAssistantTurn();
  const t0 = performance.now();
  turn.el.classList.add("working");
  const tick = setInterval(() => { turn.time.textContent = fmtDur(performance.now() - t0); }, 100);
  state.abort = new AbortController();
  const executedQueries = [];
  const cards = new Map();
  const base = { ...state.usage };
  state.receipts = [];
  state.turnResults = new Map();
  let finalAnswer = "";

  // each step of the server's agent, as it happens
  const onEvent = (ev, d) => {
    if (ev === "session") state.sessionId = d;
    else if (ev === "status") setLiveStatus(turn, d);
    else if (ev === "stage") onStage(turn, d);
    else if (ev === "usage") updateUsage(d, base);
    else if (ev === "text") {
      if (!d.final || !state.vizEnabled) {
        turn.bubble.classList.remove("hidden");
        turn.bubble.innerHTML = linkReceipts(renderMarkdown(d.content));
      }
    } else if (ev === "tool_call") {
      const card = createToolCard(d.name, d.args || {});
      cards.set(d.id, { card, args: d.args || {} });
      turn.tools.appendChild(card);
      scrollBottom();
    } else if (ev === "tool_result") {
      const c = cards.get(d.id) || { card: createToolCard(d.name, {}), args: {} };
      updateToolCard(c.card, d.name, c.args, d.ok, d.data);
      if ((d.name === "query" || d.name === "term") && d.ok && d.data?.receipt?.id) {
        if (c.args.query) executedQueries.push(c.args.query);
        state.receipts.push(d.data.receipt.id);
        state.turnResults.set(d.data.receipt.id, {
          columns: d.data.columns || [], types: d.data.types || "", rows: d.data.rows || 0,
          result: rowsOf(d.data), query: c.args.query || d.data.rewritten || "",
        });
      }
      scrollBottom();
    } else if (ev === "answer") {
      finalAnswer = d.answer;
      follow.wasOn = follow.on;
      showAnswer(turn, d.answer, d.report, state.turnResults);
      attachTurnActions(turn, text, d.answer, executedQueries, state.turnResults);
      scrollToReport(turn.bubble);
    } else if (ev === "check") showCheck(turn, d);
    else if (ev === "speak") onSpeak(turn, d);
    said?.onEvent?.(ev, d);
  };

  try {
    const r = await channel.send({
      op: "agent", question: text, session: state.sessionId, model: activeModel(),
      report: state.vizEnabled, reasoning: $("reasoningSelect")?.value || null,
      ...(voiceMode ? { voice: voiceMode, voice_name: voice.name || undefined } : {}),
      workspace: said?.via==="call"?Workspace.analyst():undefined,
      ...(said ? { heard: true, style: said.via === "call" ? (said.briefing ? "spoken,briefing" : "spoken") : undefined } : {}),
    }, state.abort.signal, onEvent);
    if (r?.session) state.sessionId = r.session;
    if (!finalAnswer && !r?.answer) appendError("The agent gave no answer.");
    else if (!state.receipts.length) showCheck(turn, null);
    await persistCurrentSession();
  } catch (err) {
    if (err.name === "AbortError") appendError("Stopped.");
    else { appendError(err.message || String(err)); said?.onError?.(err.message || String(err)); }
  } finally {
    clearInterval(tick);
    turn.el.classList.remove("working");
    turn.time.textContent = `${fmtDur(performance.now() - t0)} · ${state.receipts.length} receipt${state.receipts.length === 1 ? "" : "s"}`;
    state.abort = null;
    setBusy(false);
    if (!call.on) input.focus();
  }
}

/* ------------------------------------------------------------------ presentation agent & Apache ECharts 5 */

// a report is made when Visuals is on and the turn has receipted results to draw from
function reportMode() { return state.vizEnabled && state.turnResults && state.turnResults.size > 0; }

// the report is designed on the server, from the analyst's answer and the turn's receipted results

// a strip's KPI figures, shrunk to fit their cards: one size for the strip, so they read as a set,
// down to 16px; a figure still too long for its card shrinks on its own to 12px, then ends in an
// ellipsis (the whole figure in its tooltip). Never one card running into the next. Watched on the
// strip and refitted only when its width changes: the figures' own sizes would loop the observer
function fitKpis(strip) {
  if (!strip.clientWidth || strip._fitW === strip.clientWidth) return;
  strip._fitW = strip.clientWidth;
  const vals = [...strip.querySelectorAll(".kpi-value, .rv3-stat > dd")];
  vals.forEach((el) => { el.style.fontSize = ""; el.title = el.textContent.trim(); });
  const base = vals.length ? parseFloat(getComputedStyle(vals[0]).fontSize) || 25 : 25;
  const fit = (el) => (el.scrollWidth > el.clientWidth && el.clientWidth > 0 ? base * el.clientWidth / el.scrollWidth * 0.98 : base);
  const shared = Math.max(16, Math.floor(Math.min(base, ...vals.map(fit))));
  vals.forEach((el) => { if (shared < base) el.style.fontSize = `${shared}px`; });
  vals.forEach((el) => { if (el.scrollWidth > el.clientWidth) el.style.fontSize = `${Math.max(12, Math.floor(shared * el.clientWidth / el.scrollWidth * 0.98))}px`; });
}
const kpiRO = typeof ResizeObserver !== "undefined" ? new ResizeObserver((entries) => entries.forEach((e) => fitKpis(e.target))) : null;
const watchKpis = (strip) => { if (kpiRO) kpiRO.observe(strip); return strip; };
// the figures are measured in the page's fonts: once they have loaded, measure again
document.fonts?.ready.then(() => document.querySelectorAll(".kpi-strip, .rv3-stats").forEach((s) => { s._fitW = 0; fitKpis(s); }));

const activeCharts = [];
const chartRO = typeof ResizeObserver !== "undefined"
  ? new ResizeObserver((entries) => {
      for (const e of entries) {
        const inst = e.target._ec;
        if (inst && !inst.isDisposed()) { inst.resize(); Workspace.resized(inst); }
      }
    })
  : null;

function chartTheme() {
  const light = document.documentElement.dataset.theme === "light";
  return {
    light,
    text: light ? "#0c0f1f" : "#eceef7",
    muted: light ? "#555e78" : "#a4abc5",
    line: light ? "rgba(16,20,48,0.07)" : "rgba(255,255,255,0.06)",
    line2: light ? "rgba(16,20,48,0.16)" : "rgba(255,255,255,0.14)",
    tipBg: light ? "rgba(255,255,255,0.97)" : "rgba(15,17,25,0.94)",
    cardBg: light ? "#ffffff" : "#0f1119",
    // calm: the accent, then a teal, a slate, an amber, a rose, a blue - distinct without shouting
    palette: light
      ? ["#4f55ee", "#0f9d8f", "#8a94ab", "#d4880f", "#d64569", "#3b82c4"]
      : ["#8d95ff", "#4fd1c1", "#7c8aa5", "#f2b450", "#f0708d", "#62a8e8"],
    ok: light ? "#12a174" : "#3fcf98",
    ok2: light ? "#12a174" : "#3fcf98",
    bad: light ? "#d64569" : "#f0708d",
    bad2: light ? "#d64569" : "#f0708d",
    accent: light ? "#4f55ee" : "#8d95ff",
    accent2: light ? "#7a6ff0" : "#a99cff",
    heat: light ? ["#eef0ff", "#a9adff", "#6b5cf0", "#3b1fa8"] : ["#151a33", "#3a3f9e", "#8d95ff", "#d6b8ff"],
  };
}

function baseChartOpts(t) {
  return {
    backgroundColor: "transparent",
    animationDuration: 520,
    animationEasing: "cubicOut",
    textStyle: { fontFamily: "InterVar, system-ui, sans-serif", color: t.text },
    tooltip: {
      confine: true, backgroundColor: t.tipBg,
      borderColor: t.line2,
      borderWidth: 1,
      padding: [8, 12],
      textStyle: { color: t.text, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12.5 },
      extraCssText: "backdrop-filter:blur(16px);border-radius:12px;box-shadow:0 18px 40px -12px rgba(0,0,0,0.45);",
    },
    toolbox: {
      right: 0, top: -4,
      iconStyle: { borderColor: t.muted },
      emphasis: { iconStyle: { borderColor: t.accent } },
      feature: {
        saveAsImage: { title: "Save PNG", pixelRatio: 2, backgroundColor: t.cardBg },
      },
    },
  };
}

function buildBarOption(c, res, t) {
  const xCols = Array.isArray(c.x) ? c.x : [c.x];
  const yCols = (Array.isArray(c.y) ? c.y : [c.y]).filter((k) => (res.columns || []).includes(k)).slice(0, 5);
  if (!yCols.length) return null;

  let rows = (res.result || []).map((r) => ({
    x: xCols.map((k) => r[k] ?? "").filter((v) => v !== "").join(" · "),
    vals: yCols.map((k) => Number(r[k])),
  })).filter((r) => r.x && r.vals.some(Number.isFinite));
  if (rows.length < 2) return null;

  if (c.sort === "desc") rows.sort((a, b) => (b.vals[0] || 0) - (a.vals[0] || 0));
  else if (c.sort === "asc") rows.sort((a, b) => (a.vals[0] || 0) - (b.vals[0] || 0));
  rows = rows.slice(0, Math.min(Number(c.limit) || 14, 24));

  const horiz = c.horizontal !== false && (rows.length > 6 || yCols.length === 1);
  if (horiz) rows = [...rows].reverse();
  const cats = rows.map((r) => r.x);
  const allVals = rows.flatMap((r) => r.vals).filter(Number.isFinite);
  const hasNeg = Math.min(...allVals) < 0;
  const unit = c.unit ? ` ${c.unit}` : "";

  const series = yCols.map((col, si) => ({
    name: col,
    type: "bar",
    stack: c.stacked ? "total" : undefined,
    barMaxWidth: 26,
    emphasis: { focus: "series" },
    label: yCols.length === 1 ? {
      show: true,
      position: horiz ? "right" : "top",
      color: t.text,
      fontFamily: "JetBrainsMonoVar, monospace",
      fontSize: 11,
      formatter: (p) => fmtCompact(p.value, c.unit || ""),
    } : undefined,
    data: rows.map((r) => {
      const v = r.vals[si];
      if (yCols.length > 1) return Number.isFinite(v) ? v : null;
      const color = hasNeg
        ? (v >= 0
            ? new echarts.graphic.LinearGradient(0, 0, horiz ? 1 : 0, horiz ? 0 : 1, [{ offset: 0, color: t.ok }, { offset: 1, color: t.ok2 }])
            : new echarts.graphic.LinearGradient(0, 0, horiz ? 1 : 0, horiz ? 0 : 1, [{ offset: 0, color: t.bad }, { offset: 1, color: t.bad2 }]))
        : new echarts.graphic.LinearGradient(0, 0, horiz ? 1 : 0, horiz ? 0 : 1, [{ offset: 0, color: t.accent }, { offset: 1, color: t.accent2 }]);
      return {
        value: Number.isFinite(v) ? v : null,
        itemStyle: { color, borderRadius: horiz ? (v >= 0 ? [0, 5, 5, 0] : [5, 0, 0, 5]) : [5, 5, 0, 0] },
      };
    }),
    itemStyle: yCols.length > 1 ? { color: t.palette[si % t.palette.length], borderRadius: c.stacked ? 2 : (horiz ? [0, 4, 4, 0] : [4, 4, 0, 0]) } : undefined,
  }));

  const catAxis = {
    type: "category", data: cats,
    axisLine: { lineStyle: { color: t.line2 } },
    axisTick: { show: false },
    axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, width: 130, overflow: "truncate" },
  };
  const valAxis = {
    type: "value",
    splitLine: { lineStyle: { color: t.line, type: "dashed" } },
    axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, formatter: (v) => fmtCompact(v) },
  };

  return {
    ...baseChartOpts(t),
    tooltip: { ...baseChartOpts(t).tooltip, trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => fmtCompact(v, c.unit || "") },
    legend: yCols.length > 1 ? { top: 0, left: 0, textStyle: { color: t.muted, fontSize: 11.5 }, icon: "roundRect", itemWidth: 10, itemHeight: 10 } : undefined,
    grid: { left: horiz ? 12 : 16, right: horiz ? 68 : 18, top: yCols.length > 1 ? 34 : 24, bottom: 14, containLabel: true },
    xAxis: horiz ? valAxis : catAxis,
    yAxis: horiz ? catAxis : valAxis,
    series,
    _meta: `${rows.length} of ${res.rows} rows${unit ? " ·" + unit : ""}`,
  };
}

function buildLineOption(c, res, t) {
  const ys = (Array.isArray(c.y) ? c.y : [c.y]).filter((k) => (res.columns || []).includes(k)).slice(0, 4);
  if (!ys.length) return null;
  const pts = (res.result || []).slice(0, 150).filter((r) => r[c.x] != null && ys.some((k) => Number.isFinite(Number(r[k]))));
  if (pts.length < 2) return null;

  const xs = pts.map((r) => String(r[c.x]).replace(/^.*T/, "").replace(/^.*D/, "").slice(0, 12));
  // Detect dual-Y need when 2 series differ in magnitude by >4x
  let dualY = false;
  if (ys.length === 2) {
    const m0 = Math.max(...pts.map((r) => Math.abs(Number(r[ys[0]]) || 0)));
    const m1 = Math.max(...pts.map((r) => Math.abs(Number(r[ys[1]]) || 0)));
    if (m0 > 0 && m1 > 0 && Math.max(m0 / m1, m1 / m0) >= 4) dualY = true;
  }

  const series = ys.map((col, si) => {
    const color = t.palette[si % t.palette.length];
    const data = pts.map((r) => { const v = Number(r[col]); return Number.isFinite(v) ? v : null; });
    return {
      name: col,
      type: "line",
      yAxisIndex: dualY && si === 1 ? 1 : 0,
      smooth: 0.28,
      showSymbol: pts.length <= 36,
      symbol: "circle",
      symbolSize: 6,
      lineStyle: { width: 2.5, color },
      itemStyle: { color },
      areaStyle: (c.area !== false && si === 0 && ys.length <= 2) ? {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: color + "44" },
          { offset: 1, color: color + "00" },
        ]),
      } : undefined,
      markPoint: ys.length === 1 && pts.length >= 6 ? {
        symbolSize: 36,
        label: { fontSize: 9.5, fontFamily: "JetBrainsMonoVar, monospace", color: "#fff", formatter: (p) => fmtCompact(p.value) },
        data: [{ type: "max", name: "Max" }, { type: "min", name: "Min" }],
      } : undefined,
      data,
    };
  });

  const makeY = (name) => ({
    type: "value", name: name || "",
    nameTextStyle: { color: t.muted, fontSize: 12, fontFamily: "JetBrainsMonoVar, monospace" },
    scale: true,
    splitLine: { lineStyle: { color: t.line, type: "dashed" } },
    axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, formatter: (v) => fmtCompact(v) },
  });

  const zoom = pts.length > 22;
  return {
    ...baseChartOpts(t),
    tooltip: { ...baseChartOpts(t).tooltip, trigger: "axis", axisPointer: { type: "cross", lineStyle: { color: t.line2 } } },
    legend: ys.length > 1 ? { top: 0, left: 0, textStyle: { color: t.muted, fontSize: 11.5 }, icon: "roundRect", itemWidth: 10, itemHeight: 10 } : undefined,
    grid: { left: 16, right: dualY ? 24 : 34, top: ys.length > 1 ? 38 : 28, bottom: zoom ? 46 : 16, containLabel: true },
    xAxis: {
      type: "category", data: xs, boundaryGap: false,
      axisLine: { lineStyle: { color: t.line2 } },
      axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, hideOverlap: true },
    },
    yAxis: dualY ? [makeY(ys[0]), makeY(ys[1])] : makeY(c.unit || ""),
    dataZoom: zoom ? [
      { type: "inside" },
      { type: "slider", height: 18, bottom: 6, borderColor: t.line, fillerColor: t.accent + "28", handleStyle: { color: t.accent }, textStyle: { color: t.muted, fontSize: 10 } },
    ] : undefined,
    series,
    _meta: `${pts.length} points${dualY ? " · dual-axis" : ""}${c.unit ? " · " + c.unit : ""}`,
  };
}

function buildScatterOption(c, res, t) {
  const pts = (res.result || []).map((r) => ({
    x: Number(r[c.x]), y: Number(r[c.y]),
    sz: c.size ? Number(r[c.size]) : null,
    lbl: c.label ? String(r[c.label] ?? "") : "",
  })).filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y)).slice(0, 150);
  if (pts.length < 2) return null;

  const maxSz = c.size ? Math.max(...pts.map((p) => Math.abs(p.sz || 0)), 1) : 1;
  return {
    ...baseChartOpts(t),
    tooltip: {
      ...baseChartOpts(t).tooltip,
      trigger: "item",
      formatter: (p) => {
        const d = p.data;
        return `${d.lbl ? `<strong>${esc(d.lbl)}</strong><br>` : ""}${esc(c.xLabel || c.x)}: ${fmtCompact(d.value[0])}<br>${esc(c.yLabel || c.y)}: ${fmtCompact(d.value[1])}`;
      },
    },
    grid: { left: 18, right: 24, top: 26, bottom: 24, containLabel: true },
    xAxis: {
      type: "value", name: c.xLabel || c.x, nameLocation: "middle", nameGap: 24, scale: true,
      nameTextStyle: { color: t.muted, fontSize: 11 },
      splitLine: { lineStyle: { color: t.line, type: "dashed" } },
      axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, formatter: (v) => fmtCompact(v) },
    },
    yAxis: {
      type: "value", name: c.yLabel || c.y, scale: true,
      nameTextStyle: { color: t.muted, fontSize: 11 },
      splitLine: { lineStyle: { color: t.line, type: "dashed" } },
      axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 12, formatter: (v) => fmtCompact(v) },
    },
    series: [{
      type: "scatter",
      symbolSize: (d) => c.size && Number.isFinite(d[2]) ? Math.max(8, Math.min(28, 8 + 20 * (Math.abs(d[2]) / maxSz))) : 10,
      itemStyle: { color: t.accent, opacity: 0.85, shadowBlur: 10, shadowColor: t.accent + "66" },
      label: pts.length <= 24 && c.label ? { show: true, position: "right", color: t.muted, fontSize: 10, fontFamily: "JetBrainsMonoVar, monospace", formatter: (p) => p.data.lbl } : undefined,
      data: pts.map((p) => ({ value: [p.x, p.y, p.sz], lbl: p.lbl })),
    }],
    _meta: `${pts.length} points`,
  };
}

function buildHeatmapOption(c, res, t) {
  const rows = (res.result || []).map((r) => ({
    x: String(r[c.x] ?? ""), y: String(r[c.y] ?? ""), v: Number(r[c.value]),
  })).filter((r) => r.x && r.y && Number.isFinite(r.v));
  if (rows.length < 2) return null;

  const xs = [...new Set(rows.map((r) => r.x))];
  const ys = [...new Set(rows.map((r) => r.y))];
  const vals = rows.map((r) => r.v);
  const minV = Math.min(...vals), maxV = Math.max(...vals);

  return {
    ...baseChartOpts(t),
    tooltip: {
      ...baseChartOpts(t).tooltip,
      formatter: (p) => `${esc(xs[p.value[0]])} × ${esc(ys[p.value[1]])}<br><strong>${fmtCompact(p.value[2], c.unit || "")}</strong>`,
    },
    grid: { left: 16, right: 20, top: 24, bottom: 48, containLabel: true },
    xAxis: { type: "category", data: xs, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 11 } },
    yAxis: { type: "category", data: ys, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 11 } },
    visualMap: {
      min: minV, max: maxV === minV ? minV + 1 : maxV, calculable: true, orient: "horizontal", left: "center", bottom: 2, itemHeight: 120, itemWidth: 10,
      textStyle: { color: t.muted, fontSize: 10, fontFamily: "JetBrainsMonoVar, monospace" },
      inRange: { color: t.heat },
    },
    series: [{
      type: "heatmap",
      data: rows.map((r) => {
        const frac = (r.v - minV) / ((maxV - minV) || 1);
        return { value: [xs.indexOf(r.x), ys.indexOf(r.y), r.v], label: { color: t.light ? (frac > 0.42 ? "#fff" : t.text) : (frac > 0.6 ? "#0f1119" : "#fff") } };
      }),
      label: { show: true, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 11, formatter: (p) => fmtCompact(p.value[2]) },
      itemStyle: { borderRadius: 6, borderColor: t.cardBg, borderWidth: 3 },
    }],
    _meta: `${xs.length} × ${ys.length} matrix${c.unit ? " · " + c.unit : ""}`,
  };
}

function buildDonutOption(c, res, t) {
  const rows = (res.result || [])
    .map((r) => ({ name: String(r[c.x] ?? ""), value: Math.abs(Number(r[c.y])) }))
    .filter((r) => r.name && Number.isFinite(r.value) && r.value > 0)
    .sort((a, b) => b.value - a.value).slice(0, 10);
  if (rows.length < 2) return null;

  return {
    ...baseChartOpts(t),
    color: t.palette,
    tooltip: { ...baseChartOpts(t).tooltip, trigger: "item", formatter: (p) => `${esc(p.name)}<br><strong>${fmtCompact(p.value, c.unit || "")}</strong> (${p.percent}%)` },
    legend: { orient: "vertical", right: 8, top: "middle", textStyle: { color: t.muted, fontFamily: "JetBrainsMonoVar, monospace", fontSize: 11 } },
    series: [{
      type: "pie",
      radius: ["48%", "76%"],
      center: ["38%", "52%"],
      itemStyle: { borderRadius: 8, borderColor: t.cardBg, borderWidth: 3 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 13, fontWeight: 700, color: t.text, formatter: "{b}\n{d}%" } },
      data: rows,
    }],
    _meta: `${rows.length} categories`,
  };
}

function buildEChartOption(c, res, t) {
  if (c.type === "bar_chart") return buildBarOption(c, res, t);
  if (c.type === "line_chart") return buildLineOption(c, res, t);
  if (c.type === "scatter_chart") return buildScatterOption(c, res, t);
  if (c.type === "heatmap") return buildHeatmapOption(c, res, t);
  if (c.type === "donut_chart") return buildDonutOption(c, res, t);
  return null;
}

// a number as the table component shows it. f is the presenter's format for its column:
//   int       thousands separators, no decimals          598,525,700
//   num       up to 2 decimals (4 significant below 1)   1,234.57 · 0.003412
//   pct       already a percentage                       27.21%
//   fraction  a share of 1, shown as a percentage        27.2%
//   bps       basis points                               -1.40 bps
//   money     compact with its scale                     $598.53m
// With no format, an integer gets separators and a float up to 2 decimals
function fmtCell(v, f) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !Number.isFinite(n) || typeof v === "boolean") return esc(v ?? "");
  const sep = (x, d) => x.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  const small = (x) => (Math.abs(x) < 1 && x !== 0 ? Number(x.toPrecision(4)).toString() : sep(x, 2));
  switch (f) {
    case "int": return sep(Math.round(n), 0);
    case "pct": return `${sep(n, 2)}%`;
    case "fraction": return `${sep(n * 100, 1)}%`;
    case "bps": return `${sep(n, 2)} bps`;
    case "money": return "$" + fmtCompact(n).replace(/B$/, "bn").replace(/M$/, "m");
    case "num": return small(n);
    default: return Number.isInteger(n) ? sep(n, 0) : small(n);
  }
}

// a column's name as a reader's header: retPct is "Return %", avg_slip "Average slip", n "Count"
const HEADER_WORDS = { pct: "%", percent: "%", ret: "return", rets: "returns", avg: "average", med: "median", abs: "absolute",
  n: "count", cnt: "count", sym: "symbol", px: "price", qty: "quantity", vol: "volume", chg: "change", pnl: "P&L",
  vwap: "VWAP", twap: "TWAP", bps: "bps", id: "ID", num: "number" };
function columnHeader(c) {
  const words = String(c).replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/[_\s]+/g, " ").trim().split(" ")
    .map((w) => HEADER_WORDS[w.toLowerCase()] ?? w.toLowerCase());
  const s = words.join(" ");
  return s ? s[0].toUpperCase() + s.slice(1) : String(c);
}
// a column's format from its name, when nothing chose one: a percentage, basis points, a share of one
function columnFormat(c, rows) {
  const k = String(c);
  if (/pct|percent/i.test(k)) return "pct";
  if (/(^|_|[a-z])bps$|^bps|Bps/.test(k)) return "bps";
  if (/share$|Share$|frac|ratio/i.test(k) && rows.every((r) => r[k] == null || (typeof r[k] === "number" && Math.abs(r[k]) <= 1))) return "fraction";
  return undefined;
}

// a table of receipt res's rows, or pivoted: rows by one column, columns by another, a value in
// each cell. The numbers are the receipt's, formatted here - never retyped by a model
function tableComponentHtml(c, res) {
  const rows = rowsOf(res);
  const fmts = c.formats && typeof c.formats === "object" ? c.formats : {};
  const limit = Math.max(1, Math.min(Number(c.limit) || 25, 100));
  let head, body, numeric;
  const pv = c.pivot;
  if (pv && pv.rows && pv.cols && pv.value && rows.length && [pv.rows, pv.cols, pv.value].every((k) => k in rows[0])) {
    const rk = [...new Set(rows.map((r) => String(r[pv.rows])))].slice(0, limit);
    const ck = [...new Set(rows.map((r) => String(r[pv.cols])))].slice(0, 12);
    const cell = new Map(rows.map((r) => [`${r[pv.rows]}\u0000${r[pv.cols]}`, r[pv.value]]));
    const f = fmts[pv.value];
    head = [pv.rows, ...ck];
    numeric = head.map((_, k) => k > 0);
    body = rk.map((r) => [esc(r), ...ck.map((k) => fmtCell(cell.get(`${r}\u0000${k}`), f))]);
  } else {
    const all = res.columns || Object.keys(rows[0] || {});
    const cols = Array.isArray(c.columns) && c.columns.length ? c.columns.filter((k) => all.includes(k)) : all;
    if (!cols.length) return "";
    let rs = rows;
    if (c.sort && c.sort.col && cols.includes(c.sort.col)) {
      const d = c.sort.dir === "asc" ? 1 : -1;
      rs = [...rows].sort((a, b) => {
        const x = Number(a[c.sort.col]), y = Number(b[c.sort.col]);
        return Number.isFinite(x) && Number.isFinite(y) ? (x - y) * d : String(a[c.sort.col]).localeCompare(String(b[c.sort.col])) * d;
      });
    }
    rs = rs.slice(0, limit);
    head = cols;
    numeric = cols.map((k) => rs.some((r) => typeof r[k] === "number"));
    body = rs.map((r) => cols.map((k) => fmtCell(r[k], fmts[k])));
  }
  const labels = c.labels && typeof c.labels === "object" ? c.labels : {};
  const al = (k) => (numeric[k] ? ' style="text-align:right"' : "");
  return `<div class="md md-table"><table><thead><tr>${head.map((h, k) => `<th${al(k)}>${esc(labels[h] || h)}</th>`).join("")}</tr></thead>` +
    `<tbody>${body.map((r) => `<tr>${r.map((v, k) => `<td${al(k)}>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

// one block of a report, as an element, and what to run once it is on the page (a chart needs its
// size), or null for a block that cannot be drawn - a receipt or a column the results don't have
function buildBlock(c, turnResults) {
  if (!c || typeof c !== "object") return null;
  const div = (cls, html) => { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; return d; };
  if (c.type === "lead" && c.text) return { el: div("report-lead", linkReceipts(renderMarkdown(String(c.text)))) };
  if (c.type === "text" && c.md) return { el: div("report-text", linkReceipts(renderMarkdown(String(c.md)))) };
  if ((c.type === "kpis" || c.type === "kpi_strip") && Array.isArray(c.items) && c.items.length) {
    return { el: watchKpis(div("kpi-strip", c.items.slice(0, 5).map((k) => `
      <div class="kpi-card spot tone-${esc(k.tone || "accent")}">
        <span class="kpi-label">${esc(k.label)}</span>
        <span class="kpi-value">${esc(k.value)}</span>
        ${k.sub ? `<span class="kpi-sub">${esc(k.sub)}</span>` : ""}
      </div>`).join(""))) };
  }
  if (c.type === "callout" && c.text) {
    return { el: div(`viz-callout tone-${esc(c.tone || "info")}`, `${c.title ? `<strong>${esc(c.title)}</strong>` : ""}${esc(c.text)}`) };
  }
  if (c.type === "method" && c.md) {
    const d = document.createElement("details");
    d.className = "report-method";
    d.innerHTML = `<summary>${icon("info")}How this was worked out</summary><div class="report-text">${linkReceipts(renderMarkdown(String(c.md)))}</div>`;
    return { el: d };
  }
  if (!c.receiptId || !turnResults.has(c.receiptId)) return null;
  const res = turnResults.get(c.receiptId);
  const foot = (meta) => `
    <div class="viz-foot">
      <span>${esc(meta)}</span>
      <span>source&nbsp; <a href="#" class="receipt-link" data-receipt="${esc(c.receiptId)}">${esc(c.receiptId.slice(0, 8))}…</a></span>
    </div>`;
  const head = `
    <div class="viz-head">
      <span class="viz-title">${esc(c.title || "Result")}</span>
      ${c.subtitle ? `<span class="viz-sub">${esc(c.subtitle)}</span>` : ""}
    </div>`;
  if (c.type === "table") {
    const html = tableComponentHtml(c, res);
    return html ? { el: div("viz-card spot", head + html + foot(`${fmtNum(res.rows)} rows`)) } : null;
  }
  if (typeof echarts === "undefined") return null;
  const t = chartTheme();
  const opt = buildEChartOption(c, res, t);
  if (!opt) return null;
  const meta = opt._meta || `${fmtNum(res.rows)} rows`;
  delete opt._meta;
  const card = div("viz-card spot", `${head}<div class="echart-box ${c.type === "heatmap" ? "compact" : ""}"></div>${foot(meta)}`);
  return {
    el: card,
    after: () => {
      const box = card.querySelector(".echart-box");
      const inst = echarts.init(box, null, { renderer: "canvas" });
      inst.setOption(opt);
      box._ec = inst;
      if (chartRO) chartRO.observe(box);
      activeCharts.push({ inst, box, c, res });
    },
  };
}

// a report spec's blocks, laid out in container all at once, each fading in after the one before.
// Returns the text a reader reads in it - lead, figures, prose and callouts - for check, or null
// when nothing in it could be drawn
function renderReport(container, spec, turnResults) {
  if (spec && spec.version === 3) return renderReportV3(container, spec, turnResults);
  if (spec && spec.version === 2) return renderReportV2(container, spec, turnResults);
  const blocks = Array.isArray(spec?.blocks) ? spec.blocks.slice(0, 24) : [];
  const built = blocks.map((c) => ({ c, b: buildBlock(c, turnResults) })).filter((x) => x.b);
  if (!built.length) return null;
  const doc = document.createElement("div");
  doc.className = "report";
  built.forEach(({ b }, k) => { b.el.style.setProperty("--i", k); doc.appendChild(b.el); });
  container.innerHTML = "";
  container.appendChild(doc);
  for (const { b } of built) if (b.after) b.after();
  hydrateIcons(doc);
  const words = [];
  for (const { c } of built) {
    if (c.type === "lead") words.push(c.text);
    else if (c.type === "text") words.push(c.md);
    else if (c.type === "callout") words.push([c.title, c.text].filter(Boolean).join(": "));
    else if (c.type === "kpis" || c.type === "kpi_strip") for (const k of c.items) words.push(`${k.label}: ${k.value}${k.sub ? ` (${k.sub})` : ""}`);
  }
  return words.join("\n\n");
}

/* ------------------------------------------------------------------ report v2: the presenter's page
   A title, a subtitle, and sections of rows; each row a 12-column grid of blocks, so prose sits
   beside the chart it explains. Figures in the words are claims, [[c1]]: each shows its text and
   opens its receipt. Charts keep the gradients and the glow, and say what to look at: a takeaway
   title, the categories that matter in the accent and the rest receding, labelled marks on the
   points that matter, reference lines, a caption */

const CLAIM_RE = /\[\[\s*([A-Za-z0-9_.\-]+)\s*\]\]/g;
const MONO = "JetBrainsMonoVar, monospace";

function claimChip(c, id) {
  if (!c) return `<span class="claim missing">${esc(id)}</span>`;
  const rid = c.receipt || "";
  const tip = [c.what || c.column || "", rid ? `receipt ${rid.slice(0, 8)}…` : ""].filter(Boolean).join(" · ");
  return `<a href="#" class="claim receipt-link" data-receipt="${esc(rid)}" title="${esc(tip)}">${esc(c.text)}</a>`;
}
// markdown with its claims as chips
function claimsMd(text, claims) {
  const html = renderMarkdown(String(text || "").replace(CLAIM_RE, (_, id) => `%%CLAIM_${id}%%`));
  return html.replace(/%%CLAIM_([A-Za-z0-9_.\-]+)%%/g, (_, id) => claimChip(claims[id], id));
}
function claimsText(text, claims) {
  return String(text || "").replace(CLAIM_RE, (_, id) => (claims[id] ? claims[id].text : id));
}

// a value as the chart shows it: its column's format, or compact with the unit
function fmtV(v, c, axis = false) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "–";
  if (!axis && c.format) return fmtCell(v, c.format);
  if (c.format === "pct") return `${fmtCompact(v)}%`;
  if (c.format === "fraction") return `${fmtCompact(Number(v) * 100)}%`;
  if (c.format === "money") return "$" + fmtCompact(v).replace(/B$/, "bn").replace(/M$/, "m");
  return fmtCompact(v, axis && String(c.unit || "").length > 4 ? "" : (c.unit || ""));
}
function xLabel(v) { return String(v ?? "").replace(/^\d{4}[.-](\d{2})[.-](\d{2})$/, "$1.$2").replace(/^.*T/, "").replace(/^.*D/, "").slice(0, 16); }
// flat fills: a gradient only for a fade to nothing (the faint wash under a line); a bar is one colour
const grad = (a, b, horiz) => (typeof b === "string" && /^#[0-9a-f]{6}00$/i.test(b)
  ? new echarts.graphic.LinearGradient(0, 0, horiz ? 1 : 0, horiz ? 0 : 1, [{ offset: 0, color: a }, { offset: 1, color: b }])
  : a);
// a chart made calm: no glow at rest - only what the pointer is on lights up - no canvas toolbox (a
// figure has its own PNG button), a lighter tooltip
function calm(o) {
  if (!o) return o;
  const walk = (x, hover) => {
    if (Array.isArray(x)) { for (const y of x) walk(y, hover); return; }
    if (!x || typeof x !== "object" || Object.getPrototypeOf(x) !== Object.prototype) return;
    for (const k of Object.keys(x)) {
      if (hover) { walk(x[k], true); continue; }
      if (k === "emphasis") walk(x[k], true);
      else if (k === "shadowBlur") x[k] = 0;
      else if (k === "shadowColor") x[k] = "transparent";
      else walk(x[k], false);
    }
  };
  walk(o, false);
  // every series glows on hover, in its own colour
  for (const se of [].concat(o.series || [])) {
    if (!se || typeof se !== "object" || ["heatmap", "treemap", "candlestick", "boxplot"].includes(se.type)) continue;
    const em = se.emphasis = { ...(se.emphasis || {}) };
    const glow = alpha(chartTheme().accent, 0.65);
    if (se.type === "line") em.lineStyle = { shadowBlur: 14, shadowColor: glow, ...(em.lineStyle || {}) };
    em.itemStyle = { shadowBlur: 16, shadowColor: glow, ...(em.itemStyle || {}) };
  }
  delete o.toolbox;
  if (o.tooltip) o.tooltip = { ...o.tooltip, extraCssText: "border-radius:8px;box-shadow:0 10px 28px -12px rgba(0,0,0,.4);" };
  o.animationDuration = 420;
  return o;
}
// a price chart gets the board's panes (volume, indicators) when its rows fit them; when they don't -
// a price and volume split by series, an axis that isn't one row per point - it is drawn as it always
// was, never dropped: a report's chart must not vanish because an enhancement couldn't apply
function chartV2(c,res,t) {
  if(!["line","area","combo","candlestick"].includes(c.kind))return calm(buildV2(c,res,t));
  const spec={...c,y:c.y?[].concat(c.y):undefined};
  try {
    Workspace.normalize(spec,res);
    const opt=calm(buildV2(spec,res,t));
    if(opt)Desk.decorate(opt,spec,res);
    if(opt)return opt;
  } catch { /* drawn plainly, below */ }
  return calm(buildV2(c,res,t));
}
const alpha = (hex, a) => (/^#[0-9a-f]{6}$/i.test(hex) ? hex + Math.round(a * 255).toString(16).padStart(2, "0") : hex);

function v2Base(t, c) {
  const b = baseChartOpts(t);
  return {
    ...b,
    animationDuration: 640,
    tooltip: { ...b.tooltip, trigger: "axis", confine: true, axisPointer: { type: "line", lineStyle: { color: t.line2, width: 1 } },
               valueFormatter: (v) => fmtV(v, c) },
  };
}
function v2ValAxis(t, c, extra = {}) {
  return {
    type: "value", splitNumber: 3, scale: !!extra.scale,
    axisLine: { show: false }, axisTick: { show: false },
    splitLine: { lineStyle: { color: t.line, type: [3, 5] } },
    axisLabel: { color: t.muted, fontFamily: MONO, fontSize: 12, formatter: (v) => fmtV(v, c, true) },
    ...extra,
  };
}
function v2CatAxis(t, data, extra = {}) {
  return {
    type: "category", data,
    axisLine: { lineStyle: { color: t.line2 } }, axisTick: { show: false },
    axisLabel: { color: t.muted, fontFamily: MONO, fontSize: 12, hideOverlap: true, width: 120, overflow: "truncate" },
    ...extra,
  };
}
// a reference line at each of refLines, and a dashed zero when the values cross it
function v2MarkLine(t, c, vals, axis) {
  const data = [];
  if (vals.some((v) => v < 0) && vals.some((v) => v > 0)) data.push({ [axis]: 0, label: { show: false }, lineStyle: { color: t.muted, type: [4, 4], width: 1 } });
  for (const r of Array.isArray(c.refLines) ? c.refLines : []) {
    if (!Number.isFinite(Number(r.y))) continue;
    data.push({ [axis]: Number(r.y), lineStyle: { color: t.accent2, type: [6, 4], width: 1.2 },
                label: { show: true, formatter: r.label || fmtV(r.y, c), position: "insideEndTop", color: t.accent2, fontFamily: MONO, fontSize: 10 } });
  }
  return data.length ? { silent: true, symbol: "none", data } : undefined;
}
// the labelled dots: the points that matter
function v2Marks(t, c, xs, ys, horiz = false) {
  const out = [];
  for (const m of Array.isArray(c.marks) ? c.marks.slice(0, 6) : []) {
    let i = -1;
    const finite = ys.map((v) => Number.isFinite(v));
    if (m.at === "max") i = ys.reduce((b, v, k) => (finite[k] && (b < 0 || v > ys[b]) ? k : b), -1);
    else if (m.at === "min") i = ys.reduce((b, v, k) => (finite[k] && (b < 0 || v < ys[b]) ? k : b), -1);
    else if (m.at === "last") i = ys.map((v, k) => (finite[k] ? k : -1)).filter((k) => k >= 0).pop() ?? -1;
    else if (m.at === "first") i = finite.indexOf(true);
    else if (m.x !== undefined) i = xs.findIndex((x) => String(x) === String(m.x));
    if (i < 0) continue;
    const v = ys[i];
    // at either end of a series a centred label would run off the chart: lean it inwards
    const lean = horiz ? {} : i === 0 ? { align: "left", offset: [-6, 0] } : i === ys.length - 1 ? { align: "right", offset: [6, 0] } : {};
    out.push({
      coord: horiz ? [v, i] : [i, v], value: v,
      label: { show: true, ...lean, formatter: `${m.label ? m.label + "  " : ""}${fmtV(v, c)}`, position: horiz ? "right" : "top", distance: 8,
               color: t.text, fontFamily: MONO, fontSize: 12, fontWeight: 600,
               confine: true, backgroundColor: t.tipBg, borderColor: t.line2, borderWidth: 1, borderRadius: 6, padding: [3, 6] },
    });
  }
  return out.length ? {
    symbol: "circle", symbolSize: 9, silent: false,
    itemStyle: { color: t.accent, borderColor: t.cardBg, borderWidth: 2, shadowBlur: 12, shadowColor: alpha(t.accent, 0.8) },
    data: out,
  } : undefined;
}

// rows as series: y columns, or one y split by the series column (long format)
function v2Series(c, res, maxSeries) {
  const rows = rowsOf(res);
  const ys = (Array.isArray(c.y) ? c.y : [c.y]).filter((k) => (res.columns || []).includes(k));
  if (c.series && (res.columns || []).includes(c.series) && ys.length) {
    const xs = [...new Set(rows.map((r) => r[c.x]))];
    const names = [...new Set(rows.map((r) => String(r[c.series])))].slice(0, maxSeries);
    const cell = new Map(rows.map((r) => [`${r[c.x]}\u0000${r[c.series]}`, Number(r[ys[0]])]));
    return { xs, series: names.map((n) => ({ name: n, vals: xs.map((x) => { const v = cell.get(`${x}\u0000${n}`); return Number.isFinite(v) ? v : null; }) })) };
  }
  const xs = rows.map((r) => r[c.x]);
  return { xs, series: ys.slice(0, maxSeries).map((k) => ({ name: k, vals: rows.map((r) => { const v = Number(r[k]); return Number.isFinite(v) ? v : null; }) })) };
}

function v2Bar(c, res, t, horiz) {
  let { xs, series } = v2Series(c, res, 5);
  if (!series.length || xs.length < 2) return null;
  let idx = xs.map((_, i) => i);
  const key = (i) => series[0].vals[i] ?? -Infinity;
  if (c.sort === "desc" || (horiz && c.sort !== "asc" && c.sort !== "none")) idx.sort((a, b) => key(b) - key(a));
  else if (c.sort === "asc") idx.sort((a, b) => key(a) - key(b));
  idx = idx.slice(0, Math.min(Number(c.limit) || 20, 40));
  if (horiz) idx.reverse();
  const cats = idx.map((i) => String(xs[i]));
  const hl = new Set((c.highlight || []).map(String));
  const all = series.flatMap((s) => idx.map((i) => s.vals[i])).filter(Number.isFinite);
  const diverge = all.some((v) => v < 0) && all.some((v) => v > 0);
  const one = series.length === 1;
  const out = series.map((s, si) => ({
    name: s.name, type: "bar", stack: c.stacked ? "total" : undefined,
    barMaxWidth: horiz ? 18 : 30, barCategoryGap: "38%",
    emphasis: { focus: one ? "none" : "series", itemStyle: { shadowBlur: 18, shadowColor: alpha(t.accent, 0.7) } },
    label: one ? { show: true, position: horiz ? "right" : "top", distance: 6, color: t.text, fontFamily: MONO, fontSize: 12,
                   formatter: (p) => fmtV(p.value, c) } : undefined,
    data: idx.map((i, k) => {
      const v = s.vals[i];
      const on = !hl.size || hl.has(cats[k]);
      let color;
      if (!one) color = grad(t.palette[si % t.palette.length], alpha(t.palette[si % t.palette.length], 0.55), horiz);
      else if (!on) color = grad(alpha(t.muted, 0.42), alpha(t.muted, 0.2), horiz);
      else if (diverge) color = v >= 0 ? grad(t.ok, t.ok2, horiz) : grad(t.bad, t.bad2, horiz);
      else color = grad(t.accent, t.accent2, horiz);
      const r = horiz ? (v >= 0 ? [0, 5, 5, 0] : [5, 0, 0, 5]) : (v >= 0 ? [5, 5, 0, 0] : [0, 0, 5, 5]);
      return { value: v, itemStyle: { color, borderRadius: c.stacked ? 2 : r, shadowBlur: on && hl.size ? 10 : 0, shadowColor: alpha(t.accent, 0.5) } };
    }),
    markLine: si === 0 ? v2MarkLine(t, c, all, horiz ? "xAxis" : "yAxis") : undefined,
    markPoint: si === 0 ? v2Marks(t, c, cats, idx.map((i) => s.vals[i]), horiz) : undefined,
  }));
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...base.tooltip, axisPointer: { type: "shadow", shadowStyle: { color: alpha(t.accent, 0.06) } } },
    legend: one ? undefined : { top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 4, textStyle: { color: t.muted, fontSize: 11, fontFamily: MONO } },
    grid: { left: 8, right: horiz ? 56 : 12, top: one ? 22 : 30, bottom: 6, containLabel: true },
    xAxis: horiz ? v2ValAxis(t, c, { axisLabel: { show: false } }) : v2CatAxis(t, cats),
    yAxis: horiz ? v2CatAxis(t, cats, { axisLine: { show: false }, axisLabel: { color: t.text, fontFamily: MONO, fontSize: 12, width: 130, overflow: "truncate" } }) : v2ValAxis(t, c),
    series: out,
    _h: horiz ? Math.max(180, cats.length * 30 + 40) : 0,
  };
}

function v2Line(c, res, t, area) {
  const { xs, series } = v2Series(c, res, 6);
  if (!series.length || xs.length < 2) return null;
  const n = Math.min(xs.length, 2000);
  const cats = xs.slice(0, n).map(xLabel);
  const hl = new Set((c.highlight || []).map(String));
  const many = series.length > 1;
  const all = series.flatMap((s) => s.vals.slice(0, n)).filter(Number.isFinite);
  const out = series.map((s, si) => {
    const on = !hl.size || hl.has(s.name);
    const color = on ? t.palette[si % t.palette.length] : alpha(t.muted, 0.55);
    return {
      name: s.name, type: "line", smooth: c.step ? false : 0.22, step: c.step ? "end" : undefined,
      stack: area && c.stacked ? "total" : undefined, showSymbol: false, symbol: "circle", symbolSize: 7,
      connectNulls: true, z: on ? 3 : 2,
      lineStyle: { width: on ? 2.4 : 1.4, color, shadowBlur: on ? 10 : 0, shadowColor: alpha(color, 0.55) },
      itemStyle: { color, borderColor: t.cardBg, borderWidth: 2 },
      emphasis: { focus: many ? "series" : "none", lineStyle: { width: 3.2, shadowBlur: 18 } },
      areaStyle: (area || !many) && on && si < 3 ? { color: grad(alpha(color, area ? (many ? 0.2 : 0.26) : 0.12), alpha(color, 0), false) } : undefined,
      endLabel: many ? { show: true, formatter: (p) => p.seriesName, color, fontFamily: MONO, fontSize: 12, distance: 6 } : undefined,
      data: s.vals.slice(0, n),
      markLine: si === 0 ? v2MarkLine(t, c, all, "yAxis") : undefined,
      markPoint: v2Marks(t, (c.marks || []).some((m) => !m.series || m.series === s.name) ? { ...c, marks: (c.marks || []).filter((m) => !m.series || m.series === s.name) } : { ...c, marks: [] }, cats, s.vals.slice(0, n)),
    };
  });
  const base = v2Base(t, c);
  return {
    ...base,
    grid: { left: 8, right: many ? 64 : 16, top: (c.marks || []).length ? 34 : 22, bottom: 6, containLabel: true },
    xAxis: v2CatAxis(t, cats, { boundaryGap: false }),
    yAxis: v2ValAxis(t, c, { scale: !area }),
    dataZoom: n > 60 ? [{ type: "inside" }] : undefined,
    series: out,
  };
}

function v2Combo(c, res, t) {
  const rows = rowsOf(res);
  const ys = (c.y || []).filter((k) => (res.columns || []).includes(k));
  if (ys.length !== 2 || rows.length < 2) return null;
  const cats = rows.map((r) => xLabel(r[c.x]));
  const v0 = rows.map((r) => Number(r[ys[0]])), v1 = rows.map((r) => Number(r[ys[1]]));
  const lc = t.palette[1];
  const base = v2Base(t, c);
  const secondary = { ...c, format: "", unit: "" };
  return {
    ...base,
    legend: {
      type: "scroll", top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 4,
      textStyle: { color: t.muted, fontSize: 12, fontFamily: MONO },
      formatter: (name) => name === ys[1] ? name + " (right)" : name + (c.unit ? " (" + c.unit + ")" : "") + " (left)",
    },
    grid: { left: 8, right: 8, top: 30, bottom: 6, containLabel: true },
    xAxis: v2CatAxis(t, cats),
    yAxis: [v2ValAxis(t, c), v2ValAxis(t, secondary, { position: "right", splitLine: { show: false } })],
    series: [
      { name: ys[0], type: "bar", barMaxWidth: 26, data: v0.map((v) => (Number.isFinite(v) ? v : null)),
        itemStyle: { color: grad(t.accent, alpha(t.accent2, 0.7), false), borderRadius: [5, 5, 0, 0] },
        emphasis: { itemStyle: { shadowBlur: 18, shadowColor: alpha(t.accent, 0.7) } },
        markPoint: v2Marks(t, c, cats, v0) },
      { name: ys[1], type: "line", yAxisIndex: 1, tooltip: { valueFormatter: (v) => fmtV(v, secondary) },
        smooth: 0.22, showSymbol: false, data: v1.map((v) => (Number.isFinite(v) ? v : null)),
        lineStyle: { width: 2.4, color: lc, shadowBlur: 10, shadowColor: alpha(lc, 0.55) }, itemStyle: { color: lc } },
    ],
  };
}

function v2Scatter(c, res, t) {
  const y = (c.y || [])[0];
  const pts = rowsOf(res).map((r) => ({ x: Number(r[c.x]), y: Number(r[y]), s: c.size ? Number(r[c.size]) : null, l: c.label ? String(r[c.label] ?? "") : "" }))
    .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y)).slice(0, 400);
  if (pts.length < 2) return null;
  const hl = new Set((c.highlight || []).map(String));
  const maxS = c.size ? Math.max(...pts.map((p) => Math.abs(p.s || 0)), 1) : 1;
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...base.tooltip, trigger: "item", formatter: (p) => `${p.data.l ? `<strong>${esc(p.data.l)}</strong><br>` : ""}${esc(c.x)}: ${fmtV(p.value[0], c)}<br>${esc(y)}: ${fmtV(p.value[1], c)}` },
    grid: { left: 10, right: 18, top: 22, bottom: 26, containLabel: true },
    xAxis: v2ValAxis(t, c, { scale: true, name: c.x, nameLocation: "middle", nameGap: 26, nameTextStyle: { color: t.muted, fontFamily: MONO, fontSize: 12 } }),
    yAxis: v2ValAxis(t, c, { scale: true }),
    series: [{
      type: "scatter",
      symbolSize: (d) => (c.size && Number.isFinite(d[2]) ? 7 + 18 * Math.sqrt(Math.abs(d[2]) / maxS) : 10),
      emphasis: { focus: "self", itemStyle: { shadowBlur: 20, shadowColor: alpha(t.accent, 0.9) } },
      label: pts.length <= 30 && c.label ? { show: true, position: "right", color: t.muted, fontSize: 10, fontFamily: MONO, formatter: (p) => p.data.l } : undefined,
      data: pts.map((p) => {
        const on = !hl.size || hl.has(p.l);
        return { value: [p.x, p.y, p.s], l: p.l, itemStyle: { color: on ? t.accent : alpha(t.muted, 0.45), opacity: 0.9, shadowBlur: on ? 12 : 0, shadowColor: alpha(t.accent, 0.6) } };
      }),
      markLine: v2MarkLine(t, c, pts.map((p) => p.y), "yAxis"),
    }],
  };
}

function v2Heat(c, res, t) {
  const v = (c.y || [])[0];
  const rows = rowsOf(res).map((r) => ({ x: String(r[c.x] ?? ""), y: String(r[c.series] ?? ""), v: Number(r[v]) })).filter((r) => r.x && r.y && Number.isFinite(r.v));
  if (rows.length < 2) return null;
  const xs = [...new Set(rows.map((r) => r.x))], ys = [...new Set(rows.map((r) => r.y))];
  const vals = rows.map((r) => r.v), lo = Math.min(...vals), hi = Math.max(...vals);
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...base.tooltip, trigger: "item", formatter: (p) => `${esc(xs[p.value[0]])} × ${esc(ys[p.value[1]])}<br><strong>${fmtV(p.value[2], c)}</strong>` },
    grid: { left: 8, right: 8, top: 8, bottom: 8, containLabel: true },
    xAxis: v2CatAxis(t, xs.map(xLabel), { axisLine: { show: false }, splitArea: { show: false } }),
    yAxis: v2CatAxis(t, ys, { axisLine: { show: false } }),
    visualMap: { show: false, min: lo, max: hi === lo ? lo + 1 : hi, inRange: { color: t.heat } },
    series: [{
      type: "heatmap",
      data: rows.map((r) => ({ value: [xs.indexOf(r.x), ys.indexOf(r.y), r.v] })),
      label: { show: xs.length * ys.length <= 120, fontFamily: MONO, fontSize: 12, formatter: (p) => fmtV(p.value[2], c, true),
               color: t.light ? t.text : "#fff" },
      itemStyle: { borderRadius: 5, borderColor: t.cardBg, borderWidth: 3 },
      emphasis: { itemStyle: { shadowBlur: 16, shadowColor: alpha(t.accent, 0.8) } },
    }],
    _h: Math.max(200, ys.length * 34 + 60),
  };
}

function v2Donut(c, res, t) {
  const y = (c.y || [])[0];
  const rows = rowsOf(res).map((r) => ({ name: String(r[c.x] ?? ""), value: Math.abs(Number(r[y])) }))
    .filter((r) => r.name && Number.isFinite(r.value) && r.value > 0).sort((a, b) => b.value - a.value).slice(0, 8);
  if (rows.length < 2) return null;
  const hl = new Set((c.highlight || []).map(String));
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...base.tooltip, trigger: "item", formatter: (p) => `${esc(p.name)}<br><strong>${fmtV(p.value, c)}</strong> · ${p.percent}%` },
    legend: { orient: "vertical", right: 4, top: "middle", icon: "circle", itemWidth: 8, itemHeight: 8, textStyle: { color: t.muted, fontFamily: MONO, fontSize: 11 } },
    series: [{
      type: "pie", radius: ["54%", "78%"], center: ["36%", "52%"], padAngle: 2,
      itemStyle: { borderRadius: 7, borderColor: t.cardBg, borderWidth: 2 },
      label: { show: true, position: "center", formatter: () => fmtV(rows.reduce((s, r) => s + r.value, 0), c), color: t.text, fontFamily: MONO, fontSize: 15, fontWeight: 700 },
      emphasis: { scale: true, scaleSize: 6, itemStyle: { shadowBlur: 22, shadowColor: alpha(t.accent, 0.7) },
                  label: { show: true, formatter: (p) => `${p.name}\n${p.percent}%`, fontSize: 13 } },
      data: rows.map((r, i) => ({ ...r, itemStyle: { color: grad(t.palette[i % t.palette.length], alpha(t.palette[i % t.palette.length], 0.7), false),
                                                     opacity: !hl.size || hl.has(r.name) ? 1 : 0.35 } })),
    }],
  };
}

// ---- the kinds beyond the basic eight: price bars, distributions, bridges, comparisons, composition

const finiteRows = (res, ks) => rowsOf(res).filter((r) => ks.every((k) => Number.isFinite(Number(r[k]))));
const itemTip = (base) => ({ ...base.tooltip, trigger: "item", axisPointer: undefined });

function v2Candle(c, res, t) {
  const ks = [c.open, c.high, c.low, c.close];
  const rows = finiteRows(res, ks).slice(0, 2000);
  if (rows.length < 2) return null;
  const cats = rows.map((r) => xLabel(r[c.x]));
  const vol = !!c.volume && (res.columns || []).includes(c.volume);
  const up = t.ok, down = t.bad;
  const base = v2Base(t, c);
  const grid = { left: 8, right: 12, top: 16, containLabel: true };
  return {
    ...base,
    tooltip: { ...base.tooltip, axisPointer: { type: "cross", lineStyle: { color: t.line2 }, label: { backgroundColor: t.tipBg, color: t.text } } },
    grid: vol ? [{ ...grid, height: "60%" }, { ...grid, top: "76%", bottom: 6 }] : { ...grid, bottom: 6 },
    xAxis: vol ? [v2CatAxis(t, cats), v2CatAxis(t, cats, { gridIndex: 1, axisLabel: { show: false } })] : v2CatAxis(t, cats),
    yAxis: vol ? [v2ValAxis(t, c, { scale: true }), v2ValAxis(t, { ...c, format: "int" }, { gridIndex: 1, splitNumber: 2, axisLabel: { show: false }, splitLine: { show: false } })]
               : v2ValAxis(t, c, { scale: true }),
    dataZoom: rows.length > 80 ? [{ type: "inside", xAxisIndex: vol ? [0, 1] : [0] }] : undefined,
    series: [
      { name: "price", type: "candlestick", barMaxWidth: 14,
        data: rows.map((r) => [r[c.open], r[c.close], r[c.low], r[c.high]].map(Number)),
        itemStyle: { color: up, color0: down, borderColor: up, borderColor0: down },
        markLine: v2MarkLine(t, c, rows.map((r) => Number(r[c.close])), "yAxis") },
      ...(vol ? [{ name: c.volume, type: "bar", xAxisIndex: 1, yAxisIndex: 1, barMaxWidth: 14,
                   data: rows.map((r) => ({ value: Number(r[c.volume]), itemStyle: { color: alpha(Number(r[c.close]) >= Number(r[c.open]) ? up : down, 0.45) } })) }] : []),
    ],
    _h: vol ? 340 : 0,
  };
}

function v2Hist(c, res, t) {
  const y = (c.y || [])[0];
  const vals = rowsOf(res).map((r) => Number(r[y])).filter(Number.isFinite);
  if (vals.length < 5) return null;
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const n = Math.max(5, Math.min(Number(c.bins) || Math.min(20, Math.ceil(Math.sqrt(vals.length))), 60));
  const w = (hi - lo) / n || 1;
  const counts = new Array(n).fill(0);
  for (const v of vals) counts[Math.min(n - 1, Math.floor((v - lo) / w))]++;
  const edge = (i) => lo + i * w;
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...base.tooltip, axisPointer: { type: "shadow", shadowStyle: { color: alpha(t.accent, 0.06) } },
               formatter: (ps) => { const i = ps[0].dataIndex; return `${fmtV(edge(i), c)} – ${fmtV(edge(i + 1), c)}<br><strong>${fmtNum(counts[i])}</strong> of ${fmtNum(vals.length)}`; } },
    grid: { left: 8, right: 12, top: 22, bottom: 6, containLabel: true },
    xAxis: v2CatAxis(t, counts.map((_, i) => fmtV(edge(i), c, true))),
    yAxis: v2ValAxis(t, { ...c, format: "int" }),
    series: [{ type: "bar", barCategoryGap: "6%", data: counts,
               itemStyle: { color: grad(t.accent, alpha(t.accent2, 0.6), false), borderRadius: [4, 4, 0, 0] },
               emphasis: { itemStyle: { shadowBlur: 16, shadowColor: alpha(t.accent, 0.7) } } }],
  };
}

function quartiles(a) {
  const s = [...a].sort((x, y) => x - y);
  const q = (p) => { const i = (s.length - 1) * p, lo = Math.floor(i), hi = Math.ceil(i); return s[lo] + (s[hi] - s[lo]) * (i - lo); };
  return [s[0], q(0.25), q(0.5), q(0.75), s[s.length - 1]];
}

function v2Box(c, res, t) {
  const y = (c.y || [])[0];
  const groups = new Map();
  for (const r of rowsOf(res)) {
    const v = Number(r[y]);
    if (!Number.isFinite(v)) continue;
    const k = c.x ? String(r[c.x] ?? "") : y;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(v);
  }
  const keys = [...groups.keys()].filter((k) => groups.get(k).length >= 2).slice(0, 24);
  if (!keys.length) return null;
  const stats = keys.map((k) => quartiles(groups.get(k)));
  const hl = new Set((c.highlight || []).map(String));
  const base = v2Base(t, c);
  const names = ["min", "25%", "median", "75%", "max"];
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => `<strong>${esc(keys[p.dataIndex])}</strong> · ${fmtNum(groups.get(keys[p.dataIndex]).length)} values<br>` +
               stats[p.dataIndex].map((v, i) => `${names[i]}: ${fmtV(v, c)}`).join("<br>") },
    grid: { left: 8, right: 12, top: 16, bottom: 6, containLabel: true },
    xAxis: v2CatAxis(t, keys),
    yAxis: v2ValAxis(t, c, { scale: true }),
    series: [{ type: "boxplot", boxWidth: [10, 38],
               data: stats.map((v, i) => { const on = !hl.size || hl.has(keys[i]); const col = on ? t.accent : t.muted;
                 return { value: v, itemStyle: { color: alpha(col, 0.16), borderColor: col, borderWidth: 1.6, shadowBlur: on && hl.size ? 10 : 0, shadowColor: alpha(col, 0.6) } }; }),
               markLine: v2MarkLine(t, c, stats.flat(), "yAxis") }],
  };
}

function v2Waterfall(c, res, t) {
  const y = (c.y || [])[0];
  const rows = rowsOf(res).map((r) => ({ x: String(r[c.x] ?? ""), v: Number(r[y]) })).filter((r) => r.x && Number.isFinite(r.v)).slice(0, 30);
  if (rows.length < 2) return null;
  let run = 0;
  const steps = rows.map((r) => { const from = run; run += r.v; return { x: r.x, from, to: run, v: r.v, kind: r.v >= 0 ? "up" : "down" }; });
  if (c.total) steps.push({ x: String(c.total), from: 0, to: run, v: run, kind: "total" });
  const color = { up: t.ok, down: t.bad, total: t.accent };
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => { const s = steps[p.dataIndex]; return `${esc(s.x)}<br><strong>${s.kind === "total" ? "" : s.v >= 0 ? "+" : ""}${fmtV(s.v, c)}</strong>${s.kind === "total" ? "" : ` → ${fmtV(s.to, c)}`}`; } },
    grid: { left: 8, right: 12, top: 26, bottom: 6, containLabel: true },
    xAxis: v2CatAxis(t, steps.map((s) => s.x)),
    yAxis: v2ValAxis(t, c),
    series: [{
      type: "custom", encode: { x: 0, y: [1, 2] },
      data: steps.map((s, i) => [i, s.from, s.to]),
      renderItem: (p, api) => {
        const s = steps[p.dataIndex];
        const a = api.coord([api.value(0), api.value(1)]), b = api.coord([api.value(0), api.value(2)]);
        const w = api.size([1, 0])[0] * 0.56, top = Math.min(a[1], b[1]);
        const col = color[s.kind];
        return { type: "group", children: [
          { type: "rect", shape: { x: a[0] - w / 2, y: top, width: w, height: Math.max(1.5, Math.abs(a[1] - b[1])), r: 4 },
            style: { fill: grad(col, alpha(col, 0.62), false), shadowBlur: s.kind === "total" ? 12 : 0, shadowColor: alpha(col, 0.6) } },
          { type: "text", style: { text: `${s.kind === "total" ? "" : s.v >= 0 ? "+" : ""}${fmtV(s.v, c, true)}`, x: a[0], y: top - 4,
              fill: t.text, font: `600 10.5px ${MONO}`, align: "center", verticalAlign: "bottom" } },
        ] };
      },
      markLine: v2MarkLine(t, c, steps.flatMap((s) => [s.from, s.to]), "yAxis"),
    }],
  };
}

function v2Dumbbell(c, res, t) {
  const [a, b] = c.y || [];
  let rows = finiteRows(res, [a, b]).map((r) => ({ x: String(r[c.x] ?? ""), a: Number(r[a]), b: Number(r[b]) })).filter((r) => r.x).slice(0, 30);
  if (rows.length < 2) return null;
  if (c.sort !== "none") rows = [...rows].sort((p, q) => (c.sort === "asc" ? q.b - p.b : p.b - q.b));
  const cats = rows.map((r) => r.x);
  const [ca, cb] = [t.muted, t.accent];
  const base = v2Base(t, c);
  const dot = (name, key, col) => ({ name, type: "scatter", symbolSize: 12, z: 3, data: rows.map((r, i) => [r[key], i]),
    itemStyle: { color: col, borderColor: t.cardBg, borderWidth: 2, shadowBlur: 10, shadowColor: alpha(col, 0.6) } });
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => { const r = rows[p.dataIndex]; return `<strong>${esc(r.x)}</strong><br>${esc(a)}: ${fmtV(r.a, c)}<br>${esc(b)}: ${fmtV(r.b, c)}<br>change: ${r.b - r.a >= 0 ? "+" : ""}${fmtV(r.b - r.a, c)}`; } },
    legend: { top: 0, left: 0, icon: "circle", itemWidth: 8, itemHeight: 8, textStyle: { color: t.muted, fontSize: 11, fontFamily: MONO } },
    grid: { left: 8, right: 16, top: 30, bottom: 6, containLabel: true },
    xAxis: v2ValAxis(t, c, { scale: true }),
    yAxis: v2CatAxis(t, cats, { axisLine: { show: false }, axisLabel: { color: t.text, fontFamily: MONO, fontSize: 12, width: 130, overflow: "truncate" } }),
    series: [
      { type: "custom", z: 1, silent: true, encode: { x: [1, 2], y: 0 }, data: rows.map((r, i) => [i, r.a, r.b]),
        renderItem: (p, api) => { const s = api.coord([api.value(1), api.value(0)]), e = api.coord([api.value(2), api.value(0)]);
          return { type: "line", shape: { x1: s[0], y1: s[1], x2: e[0], y2: e[1] }, style: { stroke: alpha(rows[p.dataIndex].b >= rows[p.dataIndex].a ? t.ok : t.bad, 0.55), lineWidth: 4, lineCap: "round" } }; } },
      dot(a, "a", ca), dot(b, "b", cb),
    ],
    _h: Math.max(180, cats.length * 30 + 60),
  };
}

function v2Radar(c, res, t) {
  const ys = (c.y || []).filter((k) => (res.columns || []).includes(k));
  const rows = finiteRows(res, ys).slice(0, 6);
  if (ys.length < 3 || !rows.length) return null;
  const hl = new Set((c.highlight || []).map(String));
  const indicator = ys.map((k) => { const v = rows.map((r) => Number(r[k])); const hi = Math.max(...v), lo = Math.min(...v);
    return { name: k, max: hi > 0 ? hi * 1.08 : 0, min: lo < 0 ? lo * 1.08 : 0 }; });
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => `<strong>${esc(p.name)}</strong><br>` + ys.map((k, i) => `${esc(k)}: ${fmtV(p.value[i], c)}`).join("<br>") },
    legend: { bottom: 0, left: "center", icon: "circle", itemWidth: 8, itemHeight: 8, textStyle: { color: t.muted, fontSize: 11, fontFamily: MONO } },
    radar: { indicator, shape: "polygon", splitNumber: 4, radius: "62%", center: ["50%", "47%"],
             axisName: { color: t.muted, fontFamily: MONO, fontSize: 12 }, splitLine: { lineStyle: { color: t.line2 } },
             splitArea: { show: false }, axisLine: { lineStyle: { color: t.line } } },
    series: [{ type: "radar", symbol: "circle", symbolSize: 5,
               data: rows.map((r, i) => { const name = String(r[c.x] ?? ""); const on = !hl.size || hl.has(name); const col = on ? t.palette[i % t.palette.length] : t.muted;
                 return { name, value: ys.map((k) => Number(r[k])), lineStyle: { color: col, width: on ? 2.2 : 1.2 }, itemStyle: { color: col },
                          areaStyle: { color: alpha(col, on ? 0.16 : 0.05) } }; }) }],
    _h: 320,
  };
}

function v2Treemap(c, res, t) {
  const y = (c.y || [])[0];
  const rows = rowsOf(res).map((r) => ({ name: String(r[c.x] ?? ""), value: Math.abs(Number(r[y])), parent: c.series ? String(r[c.series] ?? "") : "" }))
    .filter((r) => r.name && Number.isFinite(r.value) && r.value > 0).slice(0, 400);
  if (rows.length < 2) return null;
  const leaf = (r, col) => ({ name: r.name, value: r.value, itemStyle: { color: grad(col, alpha(col, 0.7), false) } });
  let data;
  if (c.series) {
    const parents = [...new Set(rows.map((r) => r.parent))];
    data = parents.map((pn, i) => { const col = t.palette[i % t.palette.length]; const kids = rows.filter((r) => r.parent === pn);
      return { name: pn, value: kids.reduce((s, r) => s + r.value, 0), children: kids.map((r) => leaf(r, col)) }; });
  } else {
    const hl = new Set((c.highlight || []).map(String));
    data = rows.map((r) => leaf(r, !hl.size || hl.has(r.name) ? t.accent : t.muted));
  }
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => `${esc(p.treePathInfo?.slice(1).map((x) => x.name).join(" › ") || p.name)}<br><strong>${fmtV(p.value, c)}</strong>` },
    series: [{ type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, top: 4, left: 0, right: 0, bottom: 0,
               label: { show: true, formatter: (p) => `${p.name}\n${fmtV(p.value, c, true)}`, color: "#fff", fontFamily: MONO, fontSize: 11, lineHeight: 15 },
               upperLabel: c.series ? { show: true, height: 20, color: t.text, fontFamily: MONO, fontSize: 11, fontWeight: 600 } : undefined,
               itemStyle: { borderColor: t.cardBg, borderWidth: 2, gapWidth: 2, borderRadius: 6 },
               levels: c.series ? [{ itemStyle: { borderWidth: 0, gapWidth: 4 } }, { itemStyle: { gapWidth: 2, borderRadius: 5 } }] : undefined,
               data }],
    _h: 300,
  };
}

function v2Funnel(c, res, t) {
  const y = (c.y || [])[0];
  const rows = rowsOf(res).map((r) => ({ name: String(r[c.x] ?? ""), value: Number(r[y]) })).filter((r) => r.name && Number.isFinite(r.value) && r.value >= 0).slice(0, 8);
  if (rows.length < 2) return null;
  const first = rows[0].value || 1;
  const base = v2Base(t, c);
  return {
    ...base,
    tooltip: { ...itemTip(base), formatter: (p) => `${esc(p.name)}<br><strong>${fmtV(p.value, c)}</strong>` +
               (p.dataIndex ? `<br>${(100 * p.value / first).toFixed(1)}% of ${esc(rows[0].name)} · ${(100 * p.value / (rows[p.dataIndex - 1].value || 1)).toFixed(1)}% of the stage before` : "") },
    series: [{ type: "funnel", sort: "none", left: "8%", width: "84%", top: 8, bottom: 8, gap: 3, minSize: "18%",
               label: { show: true, position: "inside", color: "#fff", fontFamily: MONO, fontSize: 11,
                        formatter: (p) => `${p.name}   ${fmtV(p.value, c, true)}${p.dataIndex ? `   ${(100 * p.value / first).toFixed(1)}%` : ""}` },
               itemStyle: { borderColor: t.cardBg, borderWidth: 2 },
               emphasis: { itemStyle: { shadowBlur: 18, shadowColor: alpha(t.accent, 0.7) } },
               data: rows.map((r, i) => ({ ...r, itemStyle: { color: grad(t.palette[i % t.palette.length], alpha(t.palette[i % t.palette.length], 0.7), true) } })) }],
    _h: Math.max(220, rows.length * 44 + 20),
  };
}

function buildV2(c, res, t) {
  switch (c.kind) {
    case "bar": return v2Bar(c, res, t, false);
    case "hbar": return v2Bar(c, res, t, true);
    case "line": return v2Line(c, res, t, false);
    case "area": return v2Line(c, res, t, true);
    case "combo": return v2Combo(c, res, t);
    case "scatter": return v2Scatter(c, res, t);
    case "heatmap": return v2Heat(c, res, t);
    case "donut": return v2Donut(c, res, t);
    case "candlestick": return v2Candle(c, res, t);
    case "histogram": return v2Hist(c, res, t);
    case "boxplot": return v2Box(c, res, t);
    case "waterfall": return v2Waterfall(c, res, t);
    case "dumbbell": return v2Dumbbell(c, res, t);
    case "radar": return v2Radar(c, res, t);
    case "treemap": return v2Treemap(c, res, t);
    case "funnel": return v2Funnel(c, res, t);
    default: return null;
  }
}

function mountChart(box, opt, item) {
  const inst = echarts.init(box, null, { renderer: "canvas" });
  inst.setOption(opt);
  box._ec = inst;
  if (chartRO) chartRO.observe(box);
  activeCharts.push({ inst, box, ...item });
}

function sourceLink(rid) {
  return `<a href="#" class="receipt-link" data-receipt="${esc(rid)}">${esc(rid.slice(0, 8))}…</a>`;
}

// a table v2: sortable, formatted, in-cell bars, highlighted rows, CSV
function tableV2(c, res) {
  const all = res.columns || [];
  const cols = Array.isArray(c.columns) && c.columns.length ? c.columns.filter((k) => all.includes(k)) : all.slice(0, 10);
  if (!cols.length) return null;
  const fmts = c.formats || {}, labels = c.labels || {};
  const limit = Math.max(1, Math.min(Number(c.limit) || 25, 200));
  const bars = new Set((c.bars || []).filter((k) => cols.includes(k)));
  const hlc = c.highlight?.col, hlv = new Set((c.highlight?.values || []).map(String));
  const rows = rowsOf(res);
  const numeric = Object.fromEntries(cols.map((k) => [k, rows.some((r) => typeof r[k] === "number")]));
  const max = Object.fromEntries([...bars].map((k) => [k, Math.max(...rows.map((r) => Math.abs(Number(r[k]) || 0)), 1e-12)]));
  let sort = c.sort && cols.includes(c.sort.col) ? { col: c.sort.col, dir: c.sort.dir === "asc" ? 1 : -1 } : null;
  const el = document.createElement("div");
  el.className = "v2-table md-table";
  const draw = () => {
    let rs = rows;
    if (sort) {
      rs = [...rows].sort((a, b) => {
        const x = Number(a[sort.col]), y = Number(b[sort.col]);
        return (Number.isFinite(x) && Number.isFinite(y) ? x - y : String(a[sort.col]).localeCompare(String(b[sort.col]))) * sort.dir;
      });
    }
    rs = rs.slice(0, limit);
    el.innerHTML = `<table><thead><tr>${cols.map((k) => `<th data-col="${esc(k)}" class="${numeric[k] ? "num" : ""}${sort?.col === k ? (sort.dir > 0 ? " asc" : " desc") : ""}">${esc(labels[k] || k)}</th>`).join("")}</tr></thead>` +
      `<tbody>${rs.map((r) => `<tr class="${hlc && hlv.has(String(r[hlc])) ? "hl" : ""}">${cols.map((k) => {
        const v = fmtCell(r[k], fmts[k]);
        if (bars.has(k) && Number.isFinite(Number(r[k]))) {
          const w = Math.round(100 * Math.abs(Number(r[k])) / max[k]);
          return `<td class="num bar${Number(r[k]) < 0 ? " neg" : ""}" style="--w:${w}%"><span>${v}</span></td>`;
        }
        return `<td class="${numeric[k] ? "num" : ""}">${v}</td>`;
      }).join("")}</tr>`).join("")}</tbody></table>`;
    el.querySelectorAll("th").forEach((th) => th.addEventListener("click", () => {
      const k = th.dataset.col;
      sort = sort?.col === k ? { col: k, dir: -sort.dir } : { col: k, dir: numeric[k] ? -1 : 1 };
      draw();
    }));
  };
  draw();
  return { el, shown: Math.min(rows.length, limit) };
}

function blockV2(b, turnResults, claims) {
  const div = (cls, html) => { const d = document.createElement("div"); d.className = cls; if (html !== undefined) d.innerHTML = html; return d; };
  const t = b.type;
  if (t === "lead" && b.text) return { el: div("report-lead", claimsMd(b.text, claims)) };
  if (t === "text" && b.md) return { el: div("report-text rv2-text", claimsMd(b.md, claims)) };
  if (t === "callout" && (b.text || b.title)) {
    return { el: div(`viz-callout tone-${esc(b.tone || "info")}`, `${b.title ? `<strong>${esc(claimsText(b.title, claims))}</strong>` : ""}${claimsMd(b.text || "", claims).replace(/^<p>|<\/p>$/g, "")}`) };
  }
  if (t === "method" && b.md) {
    const d = document.createElement("details");
    d.className = "report-method";
    d.innerHTML = `<summary>${icon("info")}How this was worked out</summary><div class="report-text">${claimsMd(b.md, claims)}</div>`;
    return { el: d };
  }
  if (t === "kpis" && Array.isArray(b.items) && b.items.length) {
    const wrap = div("kpi-strip");
    const after = [];
    for (const k of b.items.slice(0, 6)) {
      const cl = claims[k.claim];
      const card = div(`kpi-card spot tone-${esc(k.tone || "accent")}`, `
        <span class="kpi-label">${esc(k.label)}</span>
        <span class="kpi-value">${cl ? claimChip(cl, k.claim) : esc(k.value ?? "")}</span>
        ${k.sub ? `<span class="kpi-sub">${claimsMd(k.sub, claims).replace(/^<p>|<\/p>$/g, "")}</span>` : ""}
        ${k.spark ? `<div class="kpi-spark"></div>` : ""}`);
      wrap.appendChild(card);
      const sp = k.spark, res = sp && turnResults.get(sp.receiptId);
      if (res && typeof echarts !== "undefined") {
        after.push(() => {
          const tt = chartTheme();
          const vals = rowsOf(res).map((r) => Number(r[Array.isArray(sp.y) ? sp.y[0] : sp.y])).filter(Number.isFinite);
          if (vals.length < 2) return;
          const tone = { ok: tt.ok, bad: tt.bad, warn: "#f5a524" }[k.tone] || tt.accent;
          mountChart(card.querySelector(".kpi-spark"), {
            animationDuration: 600, grid: { left: 0, right: 0, top: 2, bottom: 0 },
            xAxis: { type: "category", show: false, boundaryGap: false }, yAxis: { type: "value", show: false, scale: true },
            series: [{ type: "line", data: vals, smooth: 0.3, showSymbol: false, lineStyle: { width: 1.8, color: tone, shadowBlur: 8, shadowColor: alpha(tone, 0.6) },
                       areaStyle: { color: grad(alpha(tone, 0.3), alpha(tone, 0), false) } }],
          }, { spark: sp, res, tone: k.tone });
        });
      }
    }
    return { el: watchKpis(wrap), after: () => after.forEach((f) => f()) };
  }
  if (!b.receiptId || !turnResults.has(b.receiptId)) return null;
  const res = turnResults.get(b.receiptId);
  if (t === "table") {
    const tb = tableV2(b, res);
    if (!tb) return null;
    const card = div("viz-card v2-card spot");
    card.innerHTML = `${b.title ? `<div class="v2-head"><span class="v2-title">${esc(claimsText(b.title, claims))}</span></div>` : ""}`;
    card.appendChild(tb.el);
    card.insertAdjacentHTML("beforeend", `<div class="v2-foot"><span class="v2-cap">${tb.shown < (res.rows || 0) ? `${fmtNum(tb.shown)} of ${fmtNum(res.rows)} rows · ` : ""}click a header to sort</span>
      <span class="v2-src"><button type="button" class="btn-xs v2-csv">${icon("download")}CSV</button>source ${sourceLink(b.receiptId)}</span></div>`);
    card.querySelector(".v2-csv")?.addEventListener("click", () => downloadText(`result-${b.receiptId.slice(0, 8)}.csv`, toCsv(res), "text/csv;charset=utf-8"));
    return { el: card };
  }
  if (t !== "chart" || typeof echarts === "undefined") return null;
  const opt = chartV2(b, res, chartTheme());
  if (!opt) return null;
  const h = opt._h || ((b.span || 12) >= 9 ? 300 : 260);
  delete opt._h;
  const card = div("viz-card v2-card spot", `
    <div class="v2-head"><span class="v2-title">${esc(claimsText(b.title || "", claims))}</span>${b.unit ? `<span class="v2-unit">${esc(b.unit)}</span>` : ""}</div>
    <div class="echart-box" style="height:${h}px"></div>
    <div class="v2-foot"><span class="v2-cap">${esc(claimsText(b.caption || "", claims))}</span><span class="v2-src">source ${sourceLink(b.receiptId)}</span></div>`);
  return { el: card, after: () => mountChart(card.querySelector(".echart-box"), opt, { c: b, res, v2: true }) };
}

function renderReportV2(container, spec, turnResults) {
  const claims = spec.claims && typeof spec.claims === "object" ? spec.claims : {};
  const doc = document.createElement("div");
  doc.className = "report rv2";
  const built = [];
  let k = 0;
  if (spec.title) {
    const hd = document.createElement("header");
    hd.className = "rv2-head";
    hd.innerHTML = `<h2 class="rv2-title">${esc(claimsText(spec.title, claims))}</h2>${spec.subtitle ? `<p class="rv2-sub">${esc(claimsText(spec.subtitle, claims))}</p>` : ""}`;
    hd.style.setProperty("--i", k++);
    doc.appendChild(hd);
  }
  let drawn = 0;
  for (const s of (spec.sections || []).slice(0, 12)) {
    const sec = document.createElement("section");
    sec.className = "rv2-sec";
    sec.style.setProperty("--i", k++);
    if (s.heading) sec.insertAdjacentHTML("beforeend", `<h3 class="rv2-h">${esc(claimsText(s.heading, claims))}</h3>`);
    for (const r of (s.rows || []).slice(0, 16)) {
      const row = document.createElement("div");
      row.className = "rv2-row";
      for (const b of (r.blocks || []).slice(0, 4)) {
        const x = blockV2(b, turnResults, claims);
        if (!x) continue;
        x.el.classList.add("rv2-blk");
        x.el.style.setProperty("--span", Math.max(1, Math.min(12, Number(b.span) || 12)));
        row.appendChild(x.el);
        built.push(x);
        drawn++;
      }
      if (row.childElementCount) sec.appendChild(row);
    }
    if (sec.querySelector(".rv2-row")) doc.appendChild(sec);
  }
  if (!drawn) return null;
  container.innerHTML = "";
  container.appendChild(doc);
  for (const x of built) if (x.after) x.after();
  hydrateIcons(doc);
  return doc.textContent;
}

/* ------------------------------------------------------------------ report v3: the designer's document
   An article, as the presenter lays it out (report_doc.py): a headline and a dek, a quiet row of
   headline figures, then the analyst's own words with each figure set beside the paragraphs about it
   - floated right or left so the text wraps around it, or wide between paragraphs - numbered and
   pointed at from the text ("Figure 2"). Charts are calm: flat fills, hairline grids, no glow, the
   accent only on what the paragraph is about. On a narrow screen every figure takes the full width */

const FIGREF_RE = /\[\[\s*fig:([A-Za-z0-9_\-]+)\s*\]\]/g;

// markdown with its figure references as links to the figures
function figMd(md, figs) {
  const html = linkReceipts(renderMarkdown(String(md || "").replace(FIGREF_RE, (_, id) => `%%FIG_${id}%%`)));
  return html.replace(/%%FIG_([A-Za-z0-9_\-]+)%%/g, (_, id) => (figs[id] ? figLink(figs[id]) : ""));
}
function figLink(f, see = false) {
  return `<a href="#" class="fig-ref${see ? " see" : ""}" data-fig="${esc(f.id)}">${see ? "Fig. " : "Figure "}${f.n}</a>`;
}
// html with a pointer to figure f at the end of its last paragraph
function withSee(html, f) {
  const i = html.lastIndexOf("</p>");
  return i < 0 ? `${html}<p>${figLink(f, true)}</p>` : `${html.slice(0, i)} ${figLink(f, true)}${html.slice(i)}`;
}

function figureV3(f, turnResults) {
  const res = turnResults.get(f.receiptId);
  if (!res) return null;
  const fig = document.createElement("figure");
  fig.className = `rv3-fig spot place-${["right", "left", "wide", "column"].includes(f.place) ? f.place : "right"}`;
  fig.dataset.fig = f.id;
  const head = `<figcaption class="rv3-fighead"><span class="rv3-fignum">Figure ${f.n}</span>${f.title ? `<span class="rv3-figtitle">${esc(f.title)}</span>` : ""}</figcaption>`;
  const foot = (tools) => `<div class="rv3-figfoot"><span class="rv3-cap">${esc(f.caption || "")}</span>
    <span class="rv3-src">${tools}<a href="#" class="receipt-link" data-receipt="${esc(f.receiptId)}" title="the signed result this figure draws">receipt ${esc(f.receiptId.slice(0, 8))}</a></span></div>`;
  if (f.kind === "table") {
    const tb = tableV2(f, res);
    if (!tb) return null;
    fig.innerHTML = head;
    fig.appendChild(tb.el);
    const more = tb.shown < (res.rows || 0) ? `<span class="rv3-tool-note">${fmtNum(tb.shown)} of ${fmtNum(res.rows)}</span>` : "";
    fig.insertAdjacentHTML("beforeend", foot(`${more}<button type="button" class="rv3-tool" data-act="csv">CSV</button>`));
    fig.querySelector('[data-act="csv"]').addEventListener("click", () => downloadText(`result-${f.receiptId.slice(0, 8)}.csv`, toCsv(res), "text/csv;charset=utf-8"));
    return { el: fig };
  }
  if (typeof echarts === "undefined") return null;
  const side = f.place === "right" || f.place === "left";
  // beside the text a column chart of more than five categories can't show every label: lay it across
  if (side && f.kind === "bar" && !f.series && (Array.isArray(f.y) ? f.y.length : 1) === 1 && rowsOf(res).length > 5)
    f = { ...f, kind: "hbar", sort: f.sort || "none" };
  const opt = chartV2(f, res, chartTheme());
  if (!opt) return null;
  const h = opt._h ? Math.min(opt._h, side ? 340 : 460) : (side ? 230 : 290);
  delete opt._h;
  fig.innerHTML = `${head}<div class="echart-box" style="height:${h}px"></div>${foot(`<button type="button" class="rv3-tool" data-act="png">PNG</button><button type="button" class="rv3-tool" data-act="csv">CSV</button>`)}`;
  const box = fig.querySelector(".echart-box");
  fig.querySelector('[data-act="csv"]').addEventListener("click", () => downloadText(`result-${f.receiptId.slice(0, 8)}.csv`, toCsv(res), "text/csv;charset=utf-8"));
  fig.querySelector('[data-act="png"]').addEventListener("click", () => {
    const inst = box._ec;
    if (!inst) return;
    const a = document.createElement("a");
    a.href = inst.getDataURL({ pixelRatio: 2, backgroundColor: chartTheme().cardBg });
    a.download = `figure-${f.n}.png`;
    a.click();
  });
  return { el: fig, after: () => mountChart(box, opt, { c: f, res, v2: true }) };
}

function renderReportV3(container, spec, turnResults) {
  const body = Array.isArray(spec.body) ? spec.body.slice(0, 80) : [];
  const figs = {};
  for (const it of body) if (it && it.figure && it.figure.id) figs[it.figure.id] = it.figure;
  const art = document.createElement("article");
  art.className = "report rv3";
  const built = [];
  let k = 0;
  const add = (el) => { el.style.setProperty("--i", k++); art.appendChild(el); };
  if (spec.headline || spec.dek) {
    const hd = document.createElement("header");
    hd.className = "rv3-head";
    const n = turnResults?.size || 0;
    hd.innerHTML = `<div class="rv3-kicker">Brief${n ? ` · ${n} signed result${n === 1 ? "" : "s"}` : ""}</div>
      ${spec.headline ? `<h2 class="rv3-title">${esc(spec.headline)}</h2>` : ""}
      ${spec.dek ? `<p class="rv3-dek">${esc(spec.dek)}</p>` : ""}`;
    add(hd);
  }
  const stats = (Array.isArray(spec.stats) ? spec.stats : []).filter((x) => x && x.label && x.value).slice(0, 4);
  if (stats.length) {
    const dl = document.createElement("dl");
    dl.className = "rv3-stats";
    dl.innerHTML = stats.map((x) => `<div class="rv3-stat spot tone-${esc(x.tone || "accent")}"><dt>${esc(x.label)}</dt><dd>${esc(x.value)}</dd>${x.note ? `<span class="rv3-statnote">${esc(x.note)}</span>` : ""}</div>`).join("");
    add(watchKpis(dl));
  }
  const main = document.createElement("div");
  main.className = "rv3-body";
  let drawn = 0;
  // a figure beside the text is one unit with the paragraphs after it, up to the next figure or
  // heading: its float can't tangle with the next figure's, and balance() can set the two side by side
  let pair = null;
  for (const it of body) {
    if (!it || typeof it !== "object") continue;
    let el = null;
    if (it.figure) {
      const x = figureV3(it.figure, turnResults);
      pair = null;
      if (x) {
        built.push(x);
        if (x.el.classList.contains("place-right") || x.el.classList.contains("place-left")) {
          pair = document.createElement("div");
          pair.className = `rv3-pair side-${x.el.classList.contains("place-left") ? "left" : "right"}`;
          pair.innerHTML = `<div class="rv3-pair-text"></div>`;
          pair.prepend(x.el);
          main.appendChild(pair);
          drawn++;
          continue;
        }
        el = x.el;
      }
    } else if (typeof it.md === "string" && it.md.trim()) {
      let html = figMd(it.md, figs);
      if (it.see && figs[it.see]) html = withSee(html, figs[it.see]);
      el = document.createElement(it.as === "note" ? "aside" : "div");
      el.className = it.as === "note" ? `rv3-note tone-${esc(it.tone || "warn")}` : `rv3-p${it.as === "lead" ? " rv3-lead" : ""}`;
      el.innerHTML = html;
    } else if (typeof it.text === "string" && it.text.trim()) {
      el = document.createElement("div");
      el.className = "rv3-p rv3-own";
      el.innerHTML = figMd(it.text, figs);
    } else if (typeof it.heading === "string" && it.heading.trim()) {
      pair = null;
      el = document.createElement("h3");
      el.className = "rv3-h";
      el.textContent = it.heading;
    } else if (it.note && (it.note.text || it.note.title)) {
      el = document.createElement("aside");
      el.className = `rv3-note tone-${esc(it.note.tone || "info")}`;
      el.innerHTML = `${it.note.title ? `<strong class="rv3-notetitle">${esc(it.note.title)}</strong>` : ""}${figMd(it.note.text || "", figs)}`;
    }
    if (!el) continue;
    // an answer block that is only a heading is a heading: styled as one, and it ends the unit
    if (el.childElementCount === 1 && /^H[1-6]$/.test(el.firstElementChild.tagName)) {
      const h = document.createElement("h3");
      h.className = "rv3-h";
      h.textContent = el.textContent.trim();
      el = h;
    }
    if (el.matches("h3")) pair = null;
    if (pair) pair.querySelector(".rv3-pair-text").appendChild(el);
    else main.appendChild(el);
    drawn++;
  }
  if (!drawn) return null;
  main.querySelectorAll(".rv3-pair").forEach((p) => { if (!p.querySelector(".rv3-pair-text").childElementCount) p.classList.add("no-text"); });
  add(main);
  if (spec.method && String(spec.method).trim()) {
    const d = document.createElement("details");
    d.className = "report-method";
    d.innerHTML = `<summary>${icon("info")}How this was worked out</summary><div class="report-text">${linkReceipts(renderMarkdown(String(spec.method)))}</div>`;
    add(d);
  }
  // a figure reference lights its figure, and takes the reader to it
  const figOf = (a) => art.querySelector(`.rv3-fig[data-fig="${CSS.escape(a.dataset.fig || "")}"]`);
  art.addEventListener("mouseover", (e) => { const a = e.target.closest(".fig-ref"); if (a) figOf(a)?.classList.add("is-pointed"); });
  art.addEventListener("mouseout", (e) => { const a = e.target.closest(".fig-ref"); if (a) figOf(a)?.classList.remove("is-pointed"); });
  art.addEventListener("click", (e) => {
    const a = e.target.closest(".fig-ref");
    if (!a) return;
    e.preventDefault();
    const f = figOf(a);
    if (!f) return;
    f.scrollIntoView({ behavior: "smooth", block: "center" });
    f.classList.remove("is-flash"); void f.offsetWidth; f.classList.add("is-flash");
  });
  container.innerHTML = "";
  container.appendChild(art);
  for (const x of built) if (x.after) x.after();
  hydrateIcons(art);
  balance(art);
  if (typeof ResizeObserver !== "undefined") {
    let w = art.clientWidth, raf = 0;
    new ResizeObserver(() => {
      if (art.clientWidth === w) return;
      w = art.clientWidth;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => balance(art));
    }).observe(art);
  }
  return art.textContent;
}

// each figure-and-paragraphs unit, laid out for the text it has: shorter than the figure, side by
// side with the text centred against it (no hole under a short paragraph); longer, the figure
// floated and the text wrapping around and under it. Too narrow for either, stacked
function balance(art) {
  const narrow = art.clientWidth < 620;
  for (const p of art.querySelectorAll(".rv3-pair")) {
    p.classList.remove("is-balanced");
    if (narrow || p.classList.contains("no-text")) continue;
    const fig = p.querySelector(".rv3-fig"), text = p.querySelector(".rv3-pair-text");
    if (fig && text && text.offsetHeight < fig.offsetHeight * 0.95) p.classList.add("is-balanced");
  }
}

/* ------------------------------------------------------------------ the turn's stages, as they happen
   Answer (the agent, every query dry-run before it runs), Review (a second analyst's verdict - it may
   send the answer back once), Report (the page) */

const STAGE_LABEL = { work: "Answer", review: "Review", report: "Report" };
const STEP_LABEL = { writing: "writing", checking: "checking", fixing: "fixing", running: "running", done: "done", failed: "failed", denied: "not permitted" };

function pipeTrace(turn) {
  if (turn.pipe) return turn.pipe;
  const el = document.createElement("div");
  el.className = "pipe-trace";
  el.innerHTML = `<div class="pipe-stages">${Object.entries(STAGE_LABEL).map(([k, v]) => `<span class="pipe-stage" data-s="${k}"><i></i>${v}</span>`).join("")}</div>
    <div class="pipe-plan hidden"></div><div class="pipe-steps"></div><div class="pipe-review hidden"></div>`;
  turn.tools.before(el);
  turn.pipe = { el, steps: new Map() };
  return turn.pipe;
}

function onStage(turn, d) {
  const p = pipeTrace(turn);
  const key = d.stage === "revision" ? "review" : d.stage;
  const order = Object.keys(STAGE_LABEL);
  const at = order.indexOf(key);
  p.el.querySelectorAll(".pipe-stage").forEach((s, i) => {
    if (i < at && s.dataset.state !== "bad") s.dataset.state = "done";
  });
  const st = p.el.querySelector(`.pipe-stage[data-s="${key}"]`);
  if (st) st.dataset.state = d.status === "done" ? "done" : "active";
  if (d.stage === "plan" && d.status === "done" && d.plan) {
    const pl = p.el.querySelector(".pipe-plan");
    pl.classList.remove("hidden");
    const asm = (d.plan.assumptions || []).slice(0, 4);
    pl.innerHTML = `<div class="pipe-interp">${esc(d.plan.interpretation || "")}</div>${asm.length ? `<ul class="pipe-asm">${asm.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}`;
  }
  if (d.stage === "step" && d.id) {
    let row = p.steps.get(d.id);
    if (!row) {
      row = document.createElement("div");
      row.className = "pipe-step";
      row.innerHTML = `<span class="pipe-sid">${esc(d.id)}</span><span class="pipe-purpose"></span><span class="pipe-chip"></span><span class="pipe-meta"></span>`;
      p.el.querySelector(".pipe-steps").appendChild(row);
      p.steps.set(d.id, row);
    }
    if (d.purpose) row.querySelector(".pipe-purpose").textContent = d.purpose;
    const chip = row.querySelector(".pipe-chip");
    chip.textContent = STEP_LABEL[d.status] || d.status;
    chip.dataset.state = d.status;
    const meta = [];
    if (d.attempt && d.status !== "done") meta.push(`attempt ${d.attempt}`);
    if (d.code) meta.push(d.code);
    if (d.status === "done") meta.push(`${fmtNum(d.rows ?? 0)} rows`, d.attempts > 1 ? `${d.attempts} tries` : "first try");
    if (d.reason && (d.status === "failed" || d.status === "denied")) meta.push(d.reason.slice(0, 90));
    row.querySelector(".pipe-meta").textContent = meta.join(" · ");
  }
  if (d.stage === "review" && d.status === "done") {
    const rv = p.el.querySelector(".pipe-review");
    rv.classList.remove("hidden");
    const issues = (d.issues || []).slice(0, 5);
    rv.innerHTML = `<span class="pipe-chip" data-state="${esc(d.verdict)}">${esc(d.verdict === "pass" ? "reviewed: sound" : d.verdict === "revise" ? "sent back to fix" : "flagged")}</span>` +
      (issues.length ? `<ul class="pipe-issues">${issues.map((i) => `<li class="sev-${esc(i.severity || "low")}">${esc(i.problem || "")}</li>`).join("")}</ul>` : "");
  }
  if (d.stage === "report" && d.status === "done" && st) st.dataset.state = "done";
}

// the analyst's raw answer, kept under the report for anyone who wants to see what it wrote
function rawAnswerHtml(raw) {
  return `<details class="raw-answer"><summary>${icon("terminal")}Analyst's raw answer</summary><div class="report-text">${linkReceipts(renderMarkdown(raw))}</div></details>`;
}

function rethemeCharts() {
  const t = chartTheme();
  for (let i = activeCharts.length - 1; i >= 0; i--) {
    const item = activeCharts[i];
    if (!item.box.isConnected || item.inst.isDisposed()) { activeCharts.splice(i, 1); continue; }
    if (item.spark) continue;      // a sparkline keeps its colour; it has no axes to retheme
    const opt = item.v2 ? chartV2(item.c, item.res, t) : buildEChartOption(item.c, item.res, t);
    if (opt && !["line","area","candlestick","combo"].includes(item.c?.kind) && (item.c?.layers || item.c?.window)) {
      try { Desk.decorate(opt,item.c,item.res); } catch { continue; }
    }
    if (opt) { delete opt._meta; delete opt._h; item.inst.setOption(opt, true); }
  }
}

// a turn's answer, as the user sees it: the report, with the raw answer under it, or the raw
// answer alone when there is no report. Returns the text check should trace
function showAnswer(turn, rawAnswer, spec, turnResults) {
  turn.bubble.classList.remove("hidden");
  // Keep live progress visible until an answer arrives. Preserve an inspected trace.
  if (!turn.trace && (turn.pipe || turn.tools.childElementCount)) {
    const trace = document.createElement("details");
    trace.className = "answer-trace";
    const summary = document.createElement("summary");
    const count = turn.tools.childElementCount;
    summary.textContent = count ? `Execution trace · ${count} step${count === 1 ? "" : "s"}` : "Execution trace";
    trace.open = !!turn.tools.querySelector("details[open], .pill-bad, :focus-within") ||
      !!turn.pipe?.el.querySelector('.pipe-review [data-state]:not([data-state="pass"])');
    trace.append(summary);
    if (turn.pipe) trace.append(turn.pipe.el);
    trace.append(turn.tools);
    turn.actions.after(trace);
    turn.trace = trace;
  }
  turn.bubble.classList.toggle("is-report", false);
  if (spec) {
    const text = renderReport(turn.bubble, spec, turnResults);
    if (text !== null) {
      turn.bubble.classList.add("is-report");
      turn.bubble.insertAdjacentHTML("beforeend", rawAnswerHtml(rawAnswer));
      hydrateIcons(turn.bubble);
      return text;
    }
  }
  turn.bubble.innerHTML = linkReceipts(renderMarkdown(rawAnswer));
  return rawAnswer;
}

/* ------------------------------------------------------------------ receipts & slide-over inspector */

const GUID = /\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b/g;

function linkReceipts(html) {
  return html.replace(GUID, '<a href="#" class="receipt-link" data-receipt="$1">$1</a>');
}

async function openInspector(id) {
  const panel = $("inspector");
  const body = $("inspectorBody");
  $("inspectorTitle").textContent = id;
  panel.classList.remove("hidden");
  body.innerHTML = liveHtml("Verifying receipt with qsp…");

  try {
    await ensureSession();
    const r = await qApi("receipt", { id });
    const rc = r.receipt || {};
    const filters = rc.filter && typeof rc.filter === "object"
      ? Object.entries(rc.filter).map(([t, f]) => `${t}: ${f || "all rows"}`).join("; ") : "";
    const parts = rc.partitions && typeof rc.partitions === "object"
      ? Object.entries(rc.partitions).map(([t, n]) => `${t}: ${n}`).join(", ") : "";
    const statusCls = r.verified ? "ok" : rc.sig ? "bad" : "warn";
    const statusTxt = r.verified ? "Signed & verified by qsp" : rc.sig ? "Signature verification failed" : "Unsigned (no receipt key ring loaded)";
    const statusIco = r.verified ? "shield" : rc.sig ? "alert" : "info";

    body.innerHTML = `
      <div class="ins-banner ${statusCls}">${icon(statusIco)}<span>${statusTxt}</span></div>
      <div class="ins-kv">
        <span class="ins-k">Ran as</span><span class="ins-v mono">${esc(rc.user)}${rc.gateway ? " via " + esc(rc.gateway) : ""}</span>
        <span class="ins-k">Timestamp</span><span class="ins-v mono">${esc(rc.time)}</span>
        <span class="ins-k">Result</span><span class="ins-v mono">${fmtNum(rc.rows)} rows · ${esc((rc.columns || []).join(", "))}</span>
        ${filters ? `<span class="ins-k">Row filter</span><span class="ins-v mono">${esc(filters)}</span>` : ""}
        ${parts ? `<span class="ins-k">Partitions</span><span class="ins-v mono">${esc(parts)}</span>` : ""}
        <span class="ins-k">Hash</span><span class="ins-v mono">${esc(rc.resulthash)}</span>
        <span class="ins-k">Policy</span><span class="ins-v mono">${esc(rc.policy)}</span>
      </div>
      <div><div class="tool-label">Query Asked</div><div class="q-block">${esc(rc.query)}</div></div>
      <div><div class="tool-label">Executed by qsp</div><div class="q-block rewritten">${esc(rc.rewritten)}</div></div>
      ${rc.original ? `<div><div class="tool-label">Original (Auto-fixed: ${esc((rc.fixes || []).join(", "))})</div><div class="q-block">${esc(rc.original)}</div></div>` : ""}
      <div class="muted" style="font-size:11.5px">${r.kept ? "Values kept in qsp memory - every quoted figure can be verified against this receipt." : "Receipt kept without values - save the result to workspace to verify later."}</div>
      ${state.describe?.export ? `<button type="button" class="btn btn-ghost" id="insSaveBtn">Save result to workspace</button>` : ""}
    `;
    $("insSaveBtn")?.addEventListener("click", async () => {
      const name = prompt("Save to workspace as:", `receipt-${id.slice(0, 8)}`);
      if (!name) return;
      try {
        await qApi("save", { receipt: id, name, formats: ["csv"] });
        $("insSaveBtn").textContent = "Saved to workspace ✓";
        $("insSaveBtn").disabled = true;
        await loadFiles();
      } catch (err) { appendError(`Could not save: ${err.message}`); }
    });
  } catch (err) {
    body.innerHTML = `<div class="q-block refusal">${esc(err.message)}</div>`;
  }
}

function showCheck(turn, c) {
  const badge = turn.actions?.querySelector(".check-badge");
  if (!badge) return;
  if (!c) {
    badge.className = "check-badge check-muted";
    badge.textContent = "no results to check";
    return;
  }
  if (c.error) {
    badge.className = "check-badge check-bad";
    badge.textContent = `check failed: ${c.error}`;
    return;
  }
  const sm = c.summary || {};
  const traced = (sm.matched || 0) + (sm.derived || 0);
  const bad = (c.numbers || []).filter((n) => n.verdict === "unsupported").map((n) => n.text);
  badge.className = "check-badge" + (bad.length ? " check-bad" : sm.numbers ? "" : " check-muted");
  badge.textContent = sm.numbers
    ? `${traced}/${sm.numbers} numbers traced` + (bad.length ? ` · unverified: ${bad.slice(0, 4).join(", ")}` : "")
    : "no numbers to verify";
  // a figure no receipt holds is said at the top of a report, where it is read, not only here
  const doc = turn.bubble.querySelector(".report");
  if (doc && bad.length) {
    const u = [...new Set(bad)];
    const warn = document.createElement("div");
    warn.className = doc.classList.contains("rv3") ? "rv3-note tone-bad report-untraced" : "viz-callout tone-bad report-untraced";
    warn.innerHTML = `<strong>${u.length === 1 ? "1 figure isn't" : `${u.length} figures aren't`} in any result</strong>` +
      `${esc(u.slice(0, 6).join(", "))} ${u.length === 1 ? "doesn't" : "don't"} come from a receipted query, so treat ${u.length === 1 ? "it" : "them"} as unverified.`;
    if (doc.classList.contains("rv3")) warn.querySelector("strong").className = "rv3-notetitle";
    doc.querySelector(".report-untraced")?.remove();
    // after the headline, dek and stats: the reader meets the claim before the warning about it
    const after = doc.querySelector(":scope > .rv3-stats") || doc.querySelector(":scope > .rv3-head")
      || doc.querySelector(":scope > .rv2-head, :scope > .report-head, :scope > header");
    if (after) after.after(warn); else doc.prepend(warn);
  }
}

/* ------------------------------------------------------------------ command palette */

function buildCommands() {
  const cmds = [
    { group: "Actions", icon: "plus", title: "New chat", tag: "action", run: () => startNewChat() },
    { group: "Actions", icon: "sparkles", title: `Toggle the report designer (${state.vizEnabled ? "currently on" : "currently off: raw answers"})`, tag: "ui", run: () => $("vizBtn").click() },
    { group: "Actions", icon: document.documentElement.dataset.theme === "light" ? "moon" : "sun", title: "Toggle dark / light theme", tag: "ui", run: () => $("themeBtn").click() },
    { group: "Actions", icon: "panel", title: "Toggle sidebar", tag: "ui", run: () => toggleSidebar() },
    { group: "Navigate", icon: "lock", title: "View policy & granted tables", tag: "sidebar", run: () => switchTab("policy") },
    { group: "Navigate", icon: "folder", title: "View workspace files", tag: "sidebar", run: () => switchTab("files") },
    { group: "Actions", icon: "arrowRight", title: "Send the board on screen to a colleague", tag: "share", run: () => sendBoard() },
  ];
  for (const s of state.sessions.slice(0, 6)) {
    cmds.push({ group: "Recent chats", icon: "chat", title: s.title, tag: "chat", run: () => { if (!state.busy) openSession(s.id); } });
  }
  for (const p of starterPrompts()) {
    cmds.push({ group: "Ask", icon: promptIcon(p.tag), title: p.text, tag: p.tag, run: () => { $("input").value = p.text; sendUserMessage(); } });
  }
  return cmds;
}

function openCmdPalette() {
  $("preferences").hidePopover();
  $("cmdOverlay").classList.remove("hidden");
  $("cmdInput").value = "";
  state.cmdIdx = 0;
  renderCmdList();
  $("cmdInput").focus();
}
function closeCmdPalette() { $("cmdOverlay").classList.add("hidden"); }

function renderCmdList() {
  const q = $("cmdInput").value.trim().toLowerCase();
  state.cmdItems = buildCommands().filter((c) => !q || c.title.toLowerCase().includes(q) || c.tag.toLowerCase().includes(q));
  if (state.cmdIdx >= state.cmdItems.length) state.cmdIdx = 0;
  let lastGroup = null;
  $("cmdList").innerHTML = state.cmdItems.map((c, i) => {
    const head = c.group !== lastGroup ? `<div class="cmd-group">${esc(c.group)}</div>` : "";
    lastGroup = c.group;
    return `${head}
    <div class="cmd-item ${i === state.cmdIdx ? "active" : ""}" data-idx="${i}">
      <span class="cmd-item-ico">${icon(c.icon)}</span>
      <span class="cmd-item-title">${esc(c.title)}</span><span class="cmd-item-tag">${esc(c.tag)}</span>
    </div>`;
  }).join("") || `<div class="muted" style="padding:18px;text-align:center">No matching commands</div>`;
  $("cmdList").querySelector(".cmd-item.active")?.scrollIntoView({ block: "nearest" });
}

/* ------------------------------------------------------------------ global interactions */

document.addEventListener("click", (e) => {
  const a = e.target.closest(".receipt-link");
  if (a) { e.preventDefault(); openInspector(a.dataset.receipt); return; }

  const dl = e.target.closest(".dl-svg-btn");
  if (dl) {
    const svg = dl.closest(".viz-card")?.querySelector("svg");
    if (svg) downloadText(`chart-${Date.now()}.svg`, svg.outerHTML, "image/svg+xml;charset=utf-8");
    return;
  }

  const ci = e.target.closest(".cmd-item");
  if (ci) {
    const item = state.cmdItems[Number(ci.dataset.idx)];
    closeCmdPalette();
    if (item) item.run();
  }
});

// Floating SVG tooltip
const tipEl = $("vizTooltip");
document.addEventListener("mousemove", (e) => {
  const target = e.target.closest?.("[data-tip]");
  if (!target) { tipEl.classList.add("hidden"); return; }
  tipEl.textContent = target.dataset.tip;
  tipEl.classList.remove("hidden");
  tipEl.style.left = Math.min(e.clientX + 14, window.innerWidth - 220) + "px";
  tipEl.style.top = Math.max(10, e.clientY - 34) + "px";
});

document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if ($("cmdOverlay").classList.contains("hidden")) openCmdPalette(); else closeCmdPalette();
    return;
  }
  if (e.key === "Escape") {
    if ($("preferences").matches(":popover-open")) return;
    if (!$("cmdOverlay").classList.contains("hidden")) { closeCmdPalette(); return; }
    if (!$("inspector").classList.contains("hidden")) { $("inspector").classList.add("hidden"); return; }
    if ($("sidebar").classList.contains("mobile-open")) { closeMobileSidebar(); return; }
    if (state.busy && state.abort) state.abort.abort();
  }
});

$("cmdInput").addEventListener("input", () => { state.cmdIdx = 0; renderCmdList(); });
$("cmdInput").addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") { e.preventDefault(); state.cmdIdx = (state.cmdIdx + 1) % Math.max(1, state.cmdItems.length); renderCmdList(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); state.cmdIdx = (state.cmdIdx - 1 + Math.max(1, state.cmdItems.length)) % Math.max(1, state.cmdItems.length); renderCmdList(); }
  else if (e.key === "Enter" && state.cmdItems[state.cmdIdx]) { e.preventDefault(); const it = state.cmdItems[state.cmdIdx]; closeCmdPalette(); it.run(); }
});
$("cmdOverlay").addEventListener("click", (e) => { if (e.target === $("cmdOverlay")) closeCmdPalette(); });
$("cmdBtn").addEventListener("click", openCmdPalette);
$("mobileSearch").addEventListener("click", openCmdPalette);
if (/Mac|iPhone|iPad/.test(navigator.platform)) {
  $("shortcutKey").textContent = "⌘";
  $("cmdBtn").title = "Command palette (⌘K)";
}

// Keep one set of controls so model and voice state survive viewport changes.
const compactHeader = matchMedia("(max-width: 1050px)");
function placeAnswerOptions() {
  if (compactHeader.matches) $("compactOptions").append($("answerOptions"));
  else $("newChatBtn").before($("answerOptions"));
}
compactHeader.addEventListener("change", placeAnswerOptions);
placeAnswerOptions();
$("inspectorClose").addEventListener("click", () => $("inspector").classList.add("hidden"));

const isMobile = () => window.matchMedia("(max-width: 900px)").matches;

function closeMobileSidebar() {
  $("sidebar").classList.remove("mobile-open");
  $("scrim").classList.add("hidden");
}

// out of the way: a chat's first question, or a call, wants the room
function closeSidebar() {
  if (isMobile()) closeMobileSidebar();
  else $("sidebar").classList.add("collapsed");
  setTimeout(() => window.dispatchEvent(new Event("resize")), 320);   // charts refit once it has gone
}

function toggleSidebar(forceOpen = false) {
  const sb = $("sidebar");
  if (isMobile()) {
    const open = forceOpen || !sb.classList.contains("mobile-open");
    sb.classList.toggle("mobile-open", open);
    $("scrim").classList.toggle("hidden", !open);
  } else if (forceOpen) {
    sb.classList.remove("collapsed");
  } else {
    sb.classList.toggle("collapsed");
  }
}

$("scrim").addEventListener("click", closeMobileSidebar);

// Pointer-tracking spotlight on cards
document.addEventListener("pointermove", (e) => {
  const el = e.target.closest?.(".spot");
  if (!el) return;
  const r = el.getBoundingClientRect();
  el.style.setProperty("--mx", `${e.clientX - r.left}px`);
  el.style.setProperty("--my", `${e.clientY - r.top}px`);
}, { passive: true });

// Jump-to-latest button
$("messages").addEventListener("scroll", () => {
  const m = $("messages");
  const gap = m.scrollHeight - m.scrollTop - m.clientHeight;
  if (state.busy) follow.on = gap < 48;              // only a turn in progress is followed
  // the button offers a finished report until its top has been scrolled into view
  if ($("jumpBtn").dataset.target === "report") {
    const r = follow.reportEl?.getBoundingClientRect(), v = m.getBoundingClientRect();
    if (r && r.top > v.top - 8 && r.top < v.bottom - 80) { delete $("jumpBtn").dataset.target; follow.report = null; }
    else return;
  }
  $("jumpBtn").classList.toggle("hidden", gap < 240);
}, { passive: true });
// opening or closing a step's details is reading: stop following
$("messages").addEventListener("click", (e) => {
  if (state.busy && e.target.closest?.(".tool-stack, details, summary")) follow.on = false;
});
$("jumpBtn").addEventListener("click", () => {
  const m = $("messages"), b = $("jumpBtn");
  if (b.dataset.target === "report" && follow.report) { follow.report(); follow.report = null; delete b.dataset.target; return; }
  follow.on = true;
  m.scrollTo({ top: m.scrollHeight, behavior: "smooth" });
});

function switchTab(name) {
  toggleSidebar(true);
  document.querySelectorAll(".side-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".side-pane").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  if (name === "desk") refreshDesk();
  if (name === "files") loadFiles();
}
document.querySelectorAll(".side-tab").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
$("chatSearch")?.addEventListener("input", renderSessionsList);

/* ------------------------------------------------------------------ wiring & init */

function setBusy(v) {
  state.busy = v;
  $("sendBtn").disabled = v;
  $("stopBtn").classList.toggle("hidden", !v);
}

function autoGrow(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 180) + "px";
}

function startNewChat() {
  if (state.busy && state.abort) state.abort.abort();
  state.sessionId = null;
  state.messages = [];
  state.receipts = [];
  state.turnResults = new Map();
  state.usage = { prompt: 0, cached: 0, completion: 0, turns: 0 };
  renderUsage();
  showEmptyState();
  renderSessionsList();
}

function updateVizBtn() {
  const b = $("vizBtn");
  if (!b) return;
  b.classList.toggle("on", state.vizEnabled);
  b.setAttribute("aria-pressed", state.vizEnabled);
}

$("vizBtn").addEventListener("click", () => {
  state.vizEnabled = !state.vizEnabled;
  localStorage.setItem("qsp_chat_viz", state.vizEnabled ? "on" : "off");
  updateVizBtn();
});
$("modelSelect").addEventListener("change", updateReasoningVisibility);
$("newChatBtn").addEventListener("click", startNewChat);
$("sidebarBtn").addEventListener("click", () => toggleSidebar());
$("themeBtn").addEventListener("click", () => {
  const isLight = document.documentElement.dataset.theme === "light";
  if (isLight) { delete document.documentElement.dataset.theme; localStorage.setItem("qsp_chat_theme", "dark"); }
  else { document.documentElement.dataset.theme = "light"; localStorage.setItem("qsp_chat_theme", "light"); }
  rethemeCharts();
});
$("stopBtn").addEventListener("click", () => { if (state.abort) state.abort.abort(); if (!call.on) player.stop(); });
$("composer").addEventListener("submit", (e) => { e.preventDefault(); sendUserMessage(); });
$("input").addEventListener("input", (e) => autoGrow(e.target));
$("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendUserMessage(); } });

/* ------------------------------------------------------------------ voice: the mic, answers read out, a call
 *
 * With the edge's --voice, three ways to talk to the agent - all the chat's own turns, so every
 * answer, table and receipt lands in the chat:
 *   the mic    say a question: it is transcribed and sent, marked heard - the agent reads a misheard
 *              word by its sound and the data's own names
 *   Speak      each answer's spoken lead is read out
 *   the call   GPT-Live, over WebRTC: a voice that listens while it talks and decides itself when to
 *              speak. Anything about the data or the screen it hands to its backend - a Responses
 *              model with the call's tools (show_view, edit_layout, ask_data, ...), which run here:
 *              each result goes back to the backend. ask_data runs as a chat turn here, and its
 *              answer goes to the backend too, which draws what was asked and gives the voice the
 *              figures. This page conducts: it tells the voice what the analyst is doing when there's
 *              a gap worth filling, walks a briefing, relays a live view's changes, and checks the
 *              figures the voice actually said against the call's receipts. */

const voice = {
  info: null,                                    // the server's {voices, voice, speed}; null: voice is off
  speakOn: localStorage.getItem("agq_speak") === "on",
  name: localStorage.getItem("agq_voice") || "",
  speed: parseFloat(localStorage.getItem("agq_voice_speed") || "0") || 0,
  ctx: null, stream: null, mic: null, tap: null, ring: [], taps: new Set(), floor: 0.008,
};

function audioCtx() {
  if (!voice.ctx) voice.ctx = new (window.AudioContext || window.webkitAudioContext)();
  if (voice.ctx.state === "suspended") voice.ctx.resume();
  return voice.ctx;
}

function rms(an) {
  if (!an) return 0;
  const b = an._buf || (an._buf = new Float32Array(an.fftSize));
  an.getFloatTimeDomainData(b);
  let s = 0;
  for (let i = 0; i < b.length; i++) s += b[i] * b[i];
  return Math.sqrt(s / b.length);
}

function analyser(stream) {
  const an = audioCtx().createAnalyser();
  an.fftSize = 1024;
  voice.ctx.createMediaStreamSource(stream).connect(an);
  return an;
}

/* ---------------------------------------------------------------- the mic beside the box */

async function micOn() {
  audioCtx();
  if (voice.stream && voice.stream.getAudioTracks().some((t) => t.readyState === "live")) return;
  voice.stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
  });
  voice.mic = analyser(voice.stream);
  // every sample, kept for a second: by the time speech is told from noise its first syllable has
  // gone by, so a recording starts with the moment before it began
  voice.tap = voice.ctx.createScriptProcessor(2048, 1, 1);
  const keep = Math.ceil(voice.ctx.sampleRate / 2048);
  voice.ring = [];
  voice.tap.onaudioprocess = (e) => {
    const d = new Float32Array(e.inputBuffer.getChannelData(0));
    voice.ring.push(d);
    if (voice.ring.length > keep) voice.ring.shift();
    voice.taps.forEach((f) => f(d));
  };
  const silent = voice.ctx.createGain();
  silent.gain.value = 0;
  voice.ctx.createMediaStreamSource(voice.stream).connect(voice.tap);
  voice.tap.connect(silent);
  silent.connect(voice.ctx.destination);
}

// the browser's recording light goes out when nothing is listening
function micOff() {
  if (dictation) return;
  voice.stream?.getTracks().forEach((t) => t.stop());
  try { voice.tap?.disconnect(); } catch { /* gone */ }
  Object.assign(voice, { stream: null, mic: null, tap: null, ring: [] });
}

// samples as a 16 kHz WAV: what a transcriber wants, and a fraction of the size
function toWav(chunks, rate, to = 16000) {
  const n = chunks.reduce((a, c) => a + c.length, 0);
  const all = new Float32Array(n);
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  const step = rate / to, m = Math.floor(n / step);
  const v = new DataView(new ArrayBuffer(44 + m * 2));
  const str = (at, x) => { for (let i = 0; i < x.length; i++) v.setUint8(at + i, x.charCodeAt(i)); };
  str(0, "RIFF"); v.setUint32(4, 36 + m * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, to, true); v.setUint32(28, to * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, m * 2, true);
  for (let i = 0; i < m; i++) {
    const a = Math.floor(i * step), b = Math.max(a + 1, Math.min(n, Math.floor((i + 1) * step)));
    let sum = 0;
    for (let j = a; j < b; j++) sum += all[j];
    const x = Math.max(-1, Math.min(1, sum / (b - a)));       // averaged over the step: a low-pass, then every step'th
    v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
  }
  return new Blob([v.buffer], { type: "audio/wav" });
}

// one thing said: recorded until a pause after speech (or stop()); ended is its audio, or null
function utterance({ silenceMs = 1400, maxMs = 60000, idleMs = 9000, preroll = 0.3, onLevel = null } = {}) {
  const per = 2048 / voice.ctx.sampleRate;
  const chunks = voice.ring.slice(-Math.ceil(preroll / per));
  const take = (d) => chunks.push(d);
  voice.taps.add(take);
  const t0 = performance.now();
  let last = t0, loud = 0, quiet = 0, spoke = false, finished = false, done;
  const ended = new Promise((r) => { done = r; });
  const finish = (keep) => {
    if (finished) return;
    finished = true;
    clearInterval(iv);
    voice.taps.delete(take);
    done(keep && chunks.length ? toWav(chunks, voice.ctx.sampleRate) : null);
  };
  const iv = setInterval(() => {
    const now = performance.now(), dt = now - last;
    last = now;
    const lv = rms(voice.mic);
    onLevel?.(lv);
    const thr = Math.max(0.014, voice.floor * 3);
    if (lv > thr) { loud += dt; quiet = 0; if (loud > 160) spoke = true; }
    else { loud = Math.max(0, loud - dt); if (spoke) quiet += dt; else voice.floor = voice.floor * 0.96 + Math.min(lv, 0.05) * 0.04; }
    if (spoke && quiet >= silenceMs) finish(true);
    else if (now - t0 > maxMs) finish(spoke);
    else if (!spoke && now - t0 > idleMs) finish(false);
  }, 50);
  return { ended, stop: () => finish(true), cancel: () => finish(false) };
}

async function transcribe(blob) {
  const q = state.sessionId ? `?session=${encodeURIComponent(state.sessionId)}` : "";
  const r = await fetch(`/api/voice/transcribe${q}`, { method: "POST", headers: { "Content-Type": blob.type || "audio/wav" }, body: blob });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || !d.ok) throw new Error(d.error || `transcription failed (${r.status})`);
  return d.data;
}

let dictation = null;

async function startDictation() {
  if (dictation || state.busy || call.on) return;
  const btn = $("micBtn");
  try { await micOn(); } catch (e) { appendError(`Microphone: ${e.message || e}`); return; }
  player.stop();
  btn.classList.add("rec");
  const placeholder = $("input").placeholder;
  $("input").placeholder = "Listening… stop talking, or click the mic, to send";
  const u = utterance({ onLevel: (lv) => btn.style.setProperty("--lvl", Math.min(1, lv * 9).toFixed(2)) });
  dictation = { u };
  const blob = await u.ended;
  dictation = null;
  btn.classList.remove("rec");
  btn.style.removeProperty("--lvl");
  if (!blob) { $("input").placeholder = placeholder; micOff(); return; }
  btn.classList.add("busy");
  $("input").placeholder = "Transcribing…";
  try {
    const t = await transcribe(blob);
    if (t.text) sendUserMessage({ text: t.text, via: "mic" });
    else toast("I didn't catch that - try again");
  } catch (e) {
    appendError(e.message || String(e));
  } finally {
    btn.classList.remove("busy");
    $("input").placeholder = placeholder;
    micOff();
  }
}

function toast(text) {
  const t = document.createElement("div");
  t.className = "voice-toast";
  t.textContent = text;
  document.querySelector(".main").appendChild(t);
  setTimeout(() => t.remove(), 2600);
}

/* ---------------------------------------------------------------- Speak: an answer read out */

const player = {
  cur: null,
  play(line) {
    this.stop();
    const a = new Audio(line.audio);
    this.cur = a;
    a.onended = a.onerror = () => { if (this.cur === a) this.cur = null; };
    a.play().catch(() => { this.cur = null; });
  },
  stop() { if (this.cur) { this.cur.onended = this.cur.onerror = null; this.cur.pause(); this.cur = null; } },
  get busy() { return !!this.cur; },
};

function onSpeak(turn, line) {
  if (line.kind !== "answer") return;
  addListen(turn, line);
  player.play(line);
}

function addListen(turn, line) {
  const head = turn.el.querySelector(".msg-role") || turn.el;
  head.querySelector(".btn-listen")?.remove();
  const b = document.createElement("button");
  b.type = "button";
  b.className = "btn-listen";
  b.title = `Hear it again: “${line.say}”`;
  b.innerHTML = `${icon("volume")}<span>Listen</span>`;
  b.addEventListener("click", () => player.play(line));
  head.appendChild(b);
}

/* ---------------------------------------------------------------- the call */

const call = {
  on: false, pc: null, dc: null, mic: null, micAn: null, outAn: null, audio: null, t0: 0, clock: null, tick: null,
  muted: false, userTalking: false, voiceTalking: false, lastSpoke: 0, heard: "",
  job: null, turn: null, voice: "", history: [], results: new Map(), resultN: 0, ending: false, agentText: "", switching: false,
  // the session: started (appends wait for it), what waits for that, the backend's calls not yet
  // answered, whether the backend is working; what the voice is saying now (an utterance, from its
  // transcript), for captions and for checking its figures
  ready: false, backlog: [], pending: new Set(), backendBusy: false, utter: null, uttN: 0, resuming: false,
  // every receipt and answer of the call, for checking what the voice says; when anyone last spoke or
  // did anything, for the idle hang-up
  receipts: [], sideReceipts: [], answers: [], cueN: 0, lastHeard: 0, lastTool: 0, idleWarned: 0, timeWarned: false,
};

const IDLE_MS = 3 * 60e3, IDLE_LIVE_MS = 15 * 60e3, IDLE_GRACE_MS = 45e3;

const rt = (ev) => { if (call.dc?.readyState === "open") call.dc.send(JSON.stringify(ev)); };
const VOICE_NAME = (v) => v ? v[0].toUpperCase() + v.slice(1) : "";

// to the session, once it has started: anything sent before session.started waits for it
function toLive(ev) {
  if (!call.ready) { call.backlog.push(ev); return; }
  rt(ev);
}

// an append holds 500 tokens: about 1,800 characters of this kind of text
const fitAppend = (text) => (text.length > 1800 ? `${text.slice(0, 1800)}…` : text);

// the conductor's way of getting the voice to say something: commentary, which it says in its own
// words - or, for [idle] and [time], an instruction for what to do now. GPT-Live decides when to
// speak, so it is sent at once; there is no response to time it against
const INSTRUCT = new Set(["idle", "time"]);
function cue(kind, text) {
  if (!text) return;
  call.lastCue = { kind, at: performance.now() };
  toLive({ type: `session.${INSTRUCT.has(kind) ? "instructions" : "commentary"}.append`, event_id: `cue_${kind}_${++call.cueN}`,
    delegation_id: null, content: fitAppend(text) });
}

// context the voice keeps without saying it now
function note(text) {
  toLive({ type: "session.thinking.append", event_id: `note_${++call.cueN}`, delegation_id: null, content: fitAppend(text) });
}

// stop the voice mid-sentence: for a button press, or a step of a walk-through cut short
function hushVoice() {
  if (call.voiceTalking) toLive({ type: "session.instructions.append", event_id: `hush_${++call.cueN}`, delegation_id: null,
    content: "Stop speaking now, mid-sentence if need be, and listen." });
}

// the backend carries on: once every call it made has its result, and once it has finished what it
// was doing (a response asked for meanwhile waits for that)
function carryOn() {
  if (call.pending.size) return;
  if (call.backendBusy && performance.now() - call.backendSince < 30000) { call.wantGo = true; return; }
  toLive({ type: "response.create", event_id: `go_${++call.cueN}` });
}

// a tool's result back to the backend, which then carries on - and returns what the voice should say.
// go false: the result is recorded and the backend isn't asked for more (a hang-up)
function reply(callId, out, go = true) {
  if (!call.pending.has(callId)) return;          // a call of a session since replaced
  toLive({ type: "response.item.create", event_id: `out_${callId}`, item: { type: "function_call_output", call_id: callId, output: JSON.stringify(out) } });
  call.pending.delete(callId);
  if (go) carryOn();
}

// a message from the app to the backend - an [answer] - and the backend set to work on it. The work it
// starts is the app's, not theirs: the voice's "on it" for it is cancelled (see onLive)
function tellBackend(text, go = true) {
  toLive({ type: "response.item.create", event_id: `app_${++call.cueN}`, item: { type: "message", role: "user",
    content: [{ type: "input_text", text: text.slice(0, 12000) }] } });
  if (!go) return;
  call.appWork = performance.now();
  carryOn();
}

// what is being done, in the first person: the voice says it in plain words
function noteOf(ev, d) {
  if (ev === "tool_call") {
    const a = d.args || {};
    if (d.name === "query") return `running a query: ${String(a.query || "").slice(0, 240)}`;
    if (d.name === "term") return `working out the business measure "${a.term}" ${JSON.stringify(a.args || {})}`;
    if (d.name === "check") return "checking your figures against the data";
    if (["plan", "terms", "brief"].includes(d.name)) return "working out which data answers the question";
    return null;
  }
  if (ev === "tool_result" && ["query", "term"].includes(d.name) && (!d.ok || d.refused)) {
    const why = d.data?.refused?.reason || d.data?.reason || d.data?.error || "";
    return `reworking a query the access rules turned down or that had a mistake${why ? ` (${String(why).slice(0, 160)})` : ""}`;
  }
  if (ev === "status" && /^wrapping/i.test(String(d))) return "finishing up";
  return null;
}

function callStep(text) {
  const li = document.createElement("li");
  li.textContent = text;
  $("callSteps").appendChild(li);
  clearTimeout(call.stepTimer);
  call.stepTimer = setTimeout(() => li.remove(), 4800);
  while ($("callSteps").children.length > 1) $("callSteps").firstElementChild.remove();
}

// a caption: only the sentence being said, not the whole of it
function caption(el, text) {
  const t = String(text || "").trim();
  const parts = t.split(/(?<=[.!?…])\s+/).filter(Boolean);
  let s = parts.pop() || "";
  if (s.length < 24 && parts.length) s = `${parts.pop()} ${s}`;
  const room = $("callView").clientWidth;
  const onBoard = $("callView").classList.contains("has-board");
  const available = onBoard && room > 820 ? room - 564 : room;
  const limit = available < 400 ? 48 : available < 640 ? 68 : 96;
  if (s.length > limit) {
    // Advance in phrase-sized chunks so an extra word never restarts every animation.
    const stride = Math.floor(limit / 3);
    const skip = Math.ceil((s.length - limit) / stride) * stride;
    s = "\u2026" + s.slice(skip).replace(/^\S*\s/, "");
  }
  if (!s || (el.id === "capYou" && call.voiceTalking)) return;
  const other = $(el.id === "capAgent" ? "capYou" : "capAgent");
  other.classList.remove("visible");
  el.classList.add("visible");
  clearTimeout(el.fade);
  el.fade = setTimeout(() => el.classList.remove("visible"), 2600);
  // Keep already spoken words mounted. The audio clock can tick several times
  // per word. Rebuilding a whole sentence would repeat animations and speech.
  if (el.id !== "capAgent") { el.textContent = s; return; }
  const words = s.split(/\s+/);
  let start = 0;
  while (start < words.length && el.children[start]?.textContent === words[start]) start++;
  if (start === words.length && start === el.children.length) return;
  while (el.children.length > start) {
    el.lastElementChild.remove();
    if (el.lastChild?.nodeType === Node.TEXT_NODE) el.lastChild.remove();
  }
  for (const word of words.slice(start)) {
    const span = document.createElement("span");
    span.className = "cap-word";
    span.textContent = word;
    if (el.childElementCount) el.append(" ");
    el.append(span);
  }
}

// the voice's caption, kept with its audio. The transcript of a reply arrives in a second or so, long
// before it has been said, and over WebRTC there are no word timings - so the caption is paced here:
// it moves on only while the voice's audio is actually sounding (a pause between sentences doesn't
// run it ahead), at the voice's own rate - learnt from each reply that plays out (characters per
// second of sound) - and catches up to the end when the audio stops. Cut off, the unsaid rest is dropped.
const cap = { text: "", at: 0, rate: 17, seg: null, last: 0, starts: [0] };

function capStart() {
  cap.seg = { from: cap.at, sound: 0, wall: 0 };
  cap.last = performance.now();
}

function capTick(level) {
  const now = performance.now(), dt = (now - (cap.last || now)) / 1000;
  cap.last = now;
  if (!call.voiceTalking || !cap.seg) return;
  cap.seg.wall += dt;
  // sounding: the voice's level, from its own audio. If the level can't be read at all, wall time
  const sounding = level > 0.006 || (cap.seg.wall > 1.2 && cap.seg.sound < 0.05);
  if (!sounding) return;
  cap.seg.sound += dt;
  cap.at = Math.min(cap.text.length, cap.at + dt * cap.rate);
  showCap();
}

function capEnd(playedOut) {
  if (cap.seg && playedOut) {
    // the rate this reply was actually said at, folded into what is known
    const chars = cap.text.length - cap.seg.from;
    if (cap.seg.sound > 1.5 && chars > 20) cap.rate = Math.max(8, Math.min(30, cap.rate * 0.6 + (chars / cap.seg.sound) * 0.4));
  }
  cap.seg = null;
  cap.at = cap.text.length;
  if (playedOut) showCap();
  else $("capAgent").classList.remove("visible");
}

function showCap() {
  let end = Math.floor(cap.at);
  if (end < cap.text.length) {                  // to the end of the word being said, not mid-word
    const sp = cap.text.slice(end).search(/\s/);
    end = sp < 0 ? cap.text.length : end + sp;
  }
  const from = cap.starts.filter((x) => x <= Math.max(0, end - 1, cap.seg ? cap.seg.from : 0)).pop() || 0;
  caption($("capAgent"), cap.text.slice(from, end));
}

// a result the voice may draw: labelled R1, R2, ... for the call
function typeWord(res, col, i) {
  const t = (res.types || "")[i];
  if (t) return "hijef".includes(t.toLowerCase()) ? "number" : "pmdznuvt".includes(t.toLowerCase()) ? "time" : "text";
  const v = rowsOf(res).find((r) => r[col] != null)?.[col];
  return typeof v === "number" ? "number" : "text";
}

function describeResult(label) {
  const { res } = call.results.get(label);
  const rows = rowsOf(res);
  // a text column's distinct values: whether it names each row (an x) or groups them (a series)
  const cols = (res.columns || []).map((c, i) => {
    const w = typeWord(res, c, i);
    return w === "text" ? `${c} (text, ${new Set(rows.map((r) => r[c])).size} distinct)` : `${c} (${w})`;
  }).join(", ");
  const n = res.rows ?? rows.length;
  return `${label}: ${fmtNum(n)} row${n === 1 ? "" : "s"} - ${cols}${n === 1 ? " - one row: say it; put it on screen only if they asked to see it" : ""}`;
}

async function ask(question, callId, show, briefing, intent={}) {
  reply(callId, { status: "asked", note: "The analyst is working on it. The answer comes as an [answer] message: return nothing now." });
  // a new question while one is worked on replaces it
  if (call.job && !call.job.done) call.job.dropped = true;
  if (state.busy) { state.abort?.abort(); await call.turn?.catch(() => {}); }
  const job = call.job = { ...intent, question, show: show || "", briefing: !!briefing, t0: performance.now(), note: null, fresh: false, updates: 0, lastUpdate: performance.now(),
    receipts: [], labels: [], answer: null, delivered: false, done: false, dropped: false, saidAs: call.heard, verified: false };
  $("callSteps").innerHTML = "";
  $("callCheck").className = "call-check hidden";
  callStep(`${briefing ? "Preparing a briefing" : "Asking"}: ${question}`);
  callPhase();
  call.turn = sendUserMessage({
    text: question, via: "call", saidAs: call.heard, briefing: !!briefing,
    onEvent: (ev, d) => onJob(job, ev, d),
    onError: (e) => { if (!job.dropped && !job.delivered) cue("failed", `[failed] You couldn't answer "${question}": ${e}`); },
  }).finally(() => {
    job.done = true;
    if (!job.delivered && !job.dropped) cue("failed", `[failed] You got no answer to "${question}".`);
    callPhase();
  });
}

function onJob(job, ev, d) {
  if (job.dropped || !call.on) return;
  if (ev === "tool_result" && ["query", "term"].includes(d.name) && d.ok && d.data?.receipt?.id) {
    const rid = d.data.receipt.id, res = state.turnResults.get(rid);
    job.receipts.push(rid);
    keepReceipt(rid);
    if (res && (res.columns || []).length) {
      const label = `R${++call.resultN}`;
      call.results.set(label, { rid, res, question: job.question });
      job.labels.push(label);
    }
  }
  const note = !job.delivered && noteOf(ev, d);
  if (note) { job.note = note; job.fresh = true; }
  const final = (ev === "text" && d.final) || ev === "answer";
  const text = ev === "text" ? d.content : d?.answer;
  if (final && text && !job.delivered) deliver(job, text);
}

// the answer: to the backend, which draws what was asked and gives the voice the figures
async function deliver(job, text) {
  job.delivered = true;
  job.answer = text;
  Desk.note(job);
  Workspace.timing("analysis",performance.now()-job.t0);
  call.answers.push(text);
  if (call.answers.length > 20) call.answers.shift();
  callStep(`Answered in ${Math.round((performance.now() - job.t0) / 1000)} s - the full answer is in the chat`);
  // The analyst's figures are checked before the voice hears them. One that doesn't trace is named,
  // so the voice leaves it out and says the rest - the answer itself is never withheld. What the
  // voice then says is checked again (verify), so a figure it shouldn't have said is corrected
  let caution = "";
  if (job.receipts.length && /\d/.test(text)) {
    let checked;
    try { checked = await qApi("check", {answer:text, receipts:job.receipts}, AbortSignal.timeout(5000)); }
    catch { /* unchecked: said with care, and what is said is checked */ }
    if (!call.on || call.job !== job || job.dropped) return;
    const nums = checked?.numbers || [];
    const unsupported = nums.filter(n=>!["matched","derived"].includes(n.verdict));
    if (!checked) {
      $("callCheck").className="call-check";
      $("callCheck").textContent="Figures not checked yet · see chat";
      caution="\n\nIts figures haven't been checked against the data yet: lead with the conclusion and give only the one or two figures that matter.";
    } else if (unsupported.length) {
      const list=[...new Set(unsupported.map(n=>n.text))];
      $("callCheck").className="call-check bad";
      $("callCheck").textContent=`${list.join(", ")} didn't trace to a result · see chat`;
      caution=unsupported.length*2>nums.length
        ? "\n\nMost of its figures didn't trace to a result: give the conclusion without figures, and say the figures are in the chat to check."
        : `\n\nThese figures didn't trace to a result, so don't say them: ${list.join(", ")}. Say the rest.`;
    }
  }
  Workspace.note({...job,answer:text});
  const results = job.labels.length ? `\n\nResults you can put on screen:\n${job.labels.map(describeResult).join("\n")}` : "";
  const onBoard = board.views.size ? `\n\nOn the board now: ${boardList().map((v) => `${v.view} ${v.kind} "${v.title}"`).join("; ")}` : "";
  const show = job.briefing && job.labels.length
    ? `\n\nThey asked for a briefing: call present now, with two to four steps from these results in the order to tell them - headline, how it moved, what drove it, what stands out - each with its point. Then return a few words of lead-in only: the walk-through says the answer.${job.show ? ` They asked to see: ${job.show}.` : ""}`
    : job.show ? `${onBoard}\n\nThey asked to see: ${job.show}. ${job.target ? "Use "+(job.compare?"show_view":"change_view")+" with the new result for "+job.target+" then finish the requested edit." : "Edit the focused chart for follow-ups. Use show_view for a fresh chart."} Then return a short takeaway.`
    : "\n\nReturn the takeaway for the voice to say.";
  // the job's answer goes to whichever session is on now: a new voice's, if it changed meanwhile
  call.lastCue = { kind: "answer", at: performance.now() };
  tellBackend(`[answer] The analyst's finished answer to "${job.question}":\n${forSpeech(text.slice(0,3500),job.question+' '+job.saidAs)}${caution}${results}${show}`);
  callPhase();
}

// a word now and then while the work goes on: when nobody is talking, a few seconds after anything was
// said, and only when there is new information
function conduct() {
  const job = call.job;
  if (!call.on || !job || job.delivered || job.done || job.dropped) return;
  if (call.userTalking || call.voiceTalking || call.backendBusy) return;
  const quiet = performance.now() - Math.max(call.lastSpoke, job.lastUpdate);
  if (!job.fresh || job.updates>=2 || quiet<(job.updates?15000:3500) || job.note===job.lastNote)return;
  job.lastNote=job.note;
  cue("update", `[working] ${job.note}. Briefly mention what changed without reading query syntax.`);
  if (job.fresh) callStep(job.note.replace(/^running a query:.*/, "Running a query").replace(/\s*\(.*$/, ""));
  job.fresh = false;
  job.updates++;
  job.lastUpdate = performance.now();
}

// a receipt of the call: an answer's or a live view's, what the voice's figures are checked against
// two pools, so one can't crowd out the other: the call's answers and boards (40), and what arrives
// on its own - spoken monitor alerts, background results (24). A dozen monitors push a receipt every
// few seconds: in one pool they would push an answer's receipts out within a minute, and a figure
// the voice repeats from that answer would then fail to trace
function keepReceipt(rid, side = false) {
  const pool = side ? call.sideReceipts : call.receipts;
  if (!rid || pool.includes(rid)) return;
  pool.push(rid);
  if (pool.length > (side ? 24 : 40)) pool.shift();
}

// Scope analyst replies to the turn. Ignore stale checks after another response or hang-up.
let verificationId = 0;
async function verify(text, kind) {
  const checkId = ++verificationId;
  const badge = $("callCheck");
  badge.className = "call-check";
  badge.textContent = "Speech unchecked";
  const all = [...call.receipts, ...call.sideReceipts];
  if (!all.length || !/\d/.test(text)) return;
  const job = call.job || {};
  let r;
  const receipts = kind === "answer" && job.receipts?.length ? job.receipts : all;
  try { r = await qApi("check", { answer: text, receipts }); } catch { return; }
  if (!call.on || verificationId !== checkId || (call.job && call.job !== job)) return;
  const nums = r?.numbers || [];
  if (!nums.length) return;
  const bad = nums.filter((n) => !["matched", "derived"].includes(n.verdict));
  if (!bad.length) {
    job.verified = true;
    badge.className = "call-check ok";
    badge.textContent = `✓ ${nums.length === 1 ? "The figure" : `All ${nums.length} figures`} said trace to the data`;
    return;
  }
  badge.className = "call-check bad";
  badge.textContent = `${bad.map((n) => n.text).join(", ")} didn't trace - correction requested`;
  if (kind === "check") { badge.textContent = "Correction still unverified"; return; }
  cue("check", `[check] You said ${bad.map((n) => `"${n.text}"`).join(", ")}, but ${bad.length > 1 ? "those aren't" : "that isn't"} in your results. Correct yourself in one short sentence.`);
}

/* ---------------------------------------------------------------- the call's board on the screen
 * The workspace owns layout. Each tile keeps its chart, live feed and receipt. */

const board = { views: new Map(), n: 0, current: null };
const MAX_VIEWS = 8;

function boardList() {
  return [...board.views.values()].map((v) => ({ view: v.id, kind: v.spec.kind, title: v.spec.title || "", result: v.spec.result }));
}

// a view's content, made before anything on screen is touched: a spec that can't be drawn changes nothing
function makeView(spec) {
  if (spec.kind === "text") {
    if (typeof spec.text !== "string" || !spec.text.trim() || spec.text.length > 4000 ||
        typeof spec.title !== "string" || spec.title.length > 160)
      return {error:"Write 1 to 4000 characters and a title up to 160 characters."};
    const body = document.createElement("div");
    body.className = "tile-body view-text";
    body.textContent = spec.text;
    return {body};
  }
  const got = call.results.get(spec.result);
  if (!got) return { error: `no result ${spec.result}`, results: [...call.results.keys()].map(describeResult) };
  const { res: full, rid } = got;
  Desk.mapColumns(spec, full);
  try { Workspace.normalize(spec,full); } catch(e){ return {error:e.message}; }
  const errs = viewErrors(spec, full);
  if (errs.length) return { error: errs.join("; "), columns: (full.columns || []).map((c, i) => `${c} (${typeWord(full, c, i)})`) };
  const res = viewRes(spec, full);
  const body = document.createElement("div");
  body.className = `tile-body view-${spec.kind}`;
  let mount = null, chart = null;
  if (spec.kind === "table") {
    const columns = (spec.y || []).length ? [...new Set([spec.x, spec.series, ...spec.y].filter(Boolean))] : undefined;
    const rows = rowsOf(res), all = (columns || (res.columns || []).slice(0, 12)).filter((c) => (res.columns || []).includes(c));
    const formats = Object.fromEntries(all.map((c) => [c, spec.format && (spec.y || []).includes(c) ? spec.format : columnFormat(c, rows)]));
    const labels = Object.fromEntries(all.map((c) => [c, columnHeader(c)]));
    if (rows.length === 1 && all.length) {
      // one row is a record, not a table: a label and a value to each line
      const r0 = rows[0];
      body.innerHTML = `<div class="v2-table md-table one-row"><table><tbody>${all.map((c) =>
        `<tr><th scope="row">${esc(labels[c])}</th><td class="${typeof r0[c] === "number" ? "num" : ""}">${fmtCell(r0[c], formats[c])}</td></tr>`).join("")}</tbody></table></div>`;
    } else {
      const t = tableV2({ columns, labels, formats, limit: spec.limit || 200,
        highlight: spec.highlight?.length ? { col: spec.x || (full.columns || [])[0], values: spec.highlight } : undefined }, res);
      if (!t) return { error: "nothing to show in a table" };
      body.appendChild(t.el);
    }
  } else if (spec.kind === "kpis") {
    const r0 = rowsOf(res)[0] || {};
    const cols = (spec.y || []).length ? spec.y : (full.columns || []).filter((c, i) => typeWord(full, c, i) === "number").slice(0, 4);
    body.innerHTML = `<div class="kpi-strip">${cols.slice(0, 6).map((c) => `<div class="kpi-card spot tone-accent">
      <span class="kpi-label">${esc(c)}</span><span class="kpi-value">${esc(fmtCell(r0[c], spec.format))}</span></div>`).join("")}</div>`;
  } else {
    const opt = calm(buildV2({ ...spec, receiptId: rid }, res, chartTheme()));
    if (!opt) return { error: `couldn't draw a ${spec.kind} from that: try other columns or another kind`, columns: full.columns };
    try { Desk.decorate(opt, spec, res); } catch (e) { return { error: e.message }; }
    if (spec.kind==="bar") for (const series of opt.series) {
      if (series.label && series.data.length>12) series.label.show=false;
      series.labelLayout={hideOverlap:true};
    }
    const height=opt.grid?.length>1?opt._h:0;
    delete opt._h;
    chart = opt;
    const box = document.createElement("div");
    box.className = "echart-box";
    if(height)box.style.minHeight=height+"px";
    body.appendChild(box);
    mount = () => { mountChart(box, opt, { c: { ...spec, receiptId: rid }, res, v2: true }); Desk.bind(box._ec, spec); return box._ec; };
  }
  return { body, mount, res, rid, opt: chart };
}

function tileEl(v) {
  const el = document.createElement("div");
  el.className = "tile";
  el.dataset.view = v.id;
  const save = state.info?.workspace && state.describe?.export;
  el.innerHTML = `<div class="tile-head">
      <span class="tile-id" draggable="true" tabindex="0" title="Drag to move or use the left and right arrow keys">${esc(v.id)}</span><span class="tile-title"></span><span class="tile-live hidden" title="Updating: its query runs again as you"></span>
      <span class="tile-actions">
        <select class="tile-size" aria-label="Size of ${esc(v.id)}" title="View size">
          <option value="auto">Auto</option><option value="compact">Compact</option>
          <option value="standard">Standard</option><option value="large">Large</option><option value="wide">Full width</option>
        </select>
        <button class="btn-xs" type="button" data-act="edit_text">Edit</button>
        <button class="btn-xs" type="button" data-act="export_png" title="Download as an image">PNG</button>
        <button class="btn-xs" type="button" data-act="export_csv" title="Download its data">CSV</button>
        ${save ? `<button class="btn-xs" type="button" data-act="save_to_workspace" title="Save its data to your workspace">Save</button>` : ""}
        <button class="btn-xs view-x" type="button" data-act="close" title="Close this view" aria-label="Close">&times;</button>
      </span></div><div class="tile-foot"></div>`;
  return el;
}

function disposeTile(v) {
  const index=activeCharts.findIndex(it=>it.inst===v.inst);
  if(index>=0){
    const [item]=activeCharts.splice(index,1);
    chartRO?.unobserve(item.box);
  }
  if(v.inst&&!v.inst.isDisposed())v.inst.dispose();
}
function fillTile(v, made) {
  disposeTile(v);
  v.el.querySelector(".tile-body")?.remove();
  v.el.insertBefore(made.body, v.el.querySelector(".tile-foot"));
  v.el.querySelector(".tile-title").textContent = v.spec.title || "";
  v.el.dataset.kind = v.spec.kind;
  if (v.spec.kind === "text") {
    v.el.querySelector(".tile-title").textContent = v.spec.title || "Note";
    v.el.querySelector(".tile-foot").textContent = "Note · Written commentary";
  } else footTile(v, made.rid);
  Object.assign(v, { res: made.res, rid: made.rid, inst: null });
}

function footTile(v, rid) {
  const lv = live.get(v.id);
  const at = lv?.at ? `live · ${new Date(lv.at).toLocaleTimeString()} · ` : "";
  v.el.querySelector(".tile-foot").innerHTML = `${esc(v.spec.caption || "")}${v.spec.caption ? " · " : ""}${at}source ${sourceLink(rid)}`;
}

// put a view up: beside the rest (add), or in place of one (replace: target, else the current one)
function showView(spec, place, target, restoredId) {
  const made = makeView(spec);
  if (made.error) return { ...made, board: boardList() };
  if (place === "replace" && target && !board.views.has(target)) return {error:"Unknown view "+target,board:boardList()};
  let v;
  const into = board.views.get(target) || board.views.get(board.current);
  if (place === "replace" && into) {
    v = into;
    delete v.growth;
    stopLive(v.id);
  } else {
    if (board.views.size >= MAX_VIEWS) return {error:"The board is full. Choose a view to replace or close.",board:boardList()};
    v = { id: restoredId || `V${++board.n}` };
    v.el = tileEl(v);
    board.views.set(v.id, v);
    $("viewGrid").appendChild(v.el);
  }
  v.spec = spec;
  fillTile(v, made);
  focusTile(v.id);
  layoutBoard();
  if (made.mount) v.inst = made.mount();
  if (!tour.on && v.el.offsetWidth) v.el.scrollIntoView({block:"nearest"});
  Workspace.changed(v);
  Workspace.notify();
  return { shown: v.id+": "+spec.kind+(spec.result?" of "+spec.result:""), view:v.id, rows:made.res?.rows, board:boardList() };
}

// Validate every requested tile before appending any of them. One undo step for the whole request.
function composeBoard({items,columns}) {
  if (!Array.isArray(items) || !items.length || items.length+board.views.size>MAX_VIEWS)
    throw Error("Provide new views within the "+(MAX_VIEWS-board.views.size)+" available slots. Use change_view to edit a chart.");
  if (columns!=null && (!Number.isInteger(columns)||columns<1||columns>4)) throw Error("Choose 1 to 4 columns.");
  const specs=items.map((item,i)=>{
    const spec=item.kind==="text" ? {kind:"text",title:item.title??"",text:item.text} : cleanSpec(item);
    const check=makeView(spec);
    if (check.error) throw Error("Item "+(i+1)+": "+check.error);
    return spec;
  });
  Desk.record();
  const added=specs.map(spec=>showView(spec,"add").view);
  if (columns) Stage.arrange({columns},false);
  return {added,board:boardList(),layout:Stage.geometry()};
}

function writeText({view,title,text,size,position}) {
  const existing=board.views.get(view);
  if (view && existing?.spec.kind!=="text") throw Error("Choose an existing note or omit view to add one. Use change_view for a chart.");
  if (!existing && board.views.size>=MAX_VIEWS) throw Error("Close a view before adding a note.");
  const spec={kind:"text",title:title??existing?.spec.title??"",text};
  const check=makeView(spec);
  if (check.error) throw Error(check.error);
  const count=board.views.size+(existing?0:1);
  if (position!=null && (!Number.isInteger(position)||position<1||position>count)) throw Error("Choose a position from 1 to "+count);
  if (size!=null && !Stage.validSize(size)) throw Error("Choose auto, compact, standard, large or wide.");
  Desk.record();
  const result=showView(spec,existing?"replace":"add",view);
  const order=[...board.views.keys()].filter(id=>id!==result.view);
  if (position) order.splice(position-1,0,result.view);
  if (position || size) Stage.arrange({view:result.view,size,order:position?order:undefined},false);
  board.views.get(result.view).el.scrollIntoView({block:"nearest",inline:"nearest"});
  return {view:result.view,board:boardList(),layout:Stage.geometry()};
}

function changeView(args, target) {
  const v = board.views.get(target) || board.views.get(board.current);
  if (target && !board.views.has(target))return {error:"No view "+target};
  if (!v) return { error: board.views.size ? `no view ${target}` : "nothing is on screen yet: use show_view", board: boardList() };
  if (v.spec.kind==="text") return {error:"Use write_text to edit a note or show_view to replace it."};
  if (!Object.keys(args).length) return {error:"Specify what to change, for example title, caption, kind or y. Use edit_layout for sizing."};
  const spec = { ...v.spec, ...args };
  if (spec.finding && spec.result !== v.spec.result) {
    delete spec.finding;
    if (!args.caption) spec.caption = "";
  }
  if (args.kind === "boxplot" && !args.x) delete spec.x;
  if ((args.kind && args.kind !== v.spec.kind) || (args.result && args.result !== v.spec.result)) {
    for (const k of ["layers","window","open","high","low","close","volume","panes","hideVolume","size","series","label","sort","limit"]) if (!(k in args)) delete spec[k];
  }
  const made = makeView(spec);
  if (made.error) return { ...made, board: boardList() };
  if (spec.result !== v.spec.result) stopLive(v.id);   // another result: not the query that was live
  if(made.opt && v.inst && !v.inst.isDisposed() && v.spec.kind===spec.kind && v.spec.result===spec.result){
    // Keep the canvas, bindings, and live handle. Replace chart options so removed panes disappear.
    const item=activeCharts.find(it=>it.inst===v.inst);
    const box=v.inst.getDom(),height=made.body.querySelector(".echart-box").style.minHeight;
    if(box.style.minHeight!==height){box.style.minHeight=height;v.inst.resize();}
    v.inst.setOption(made.opt,{notMerge:true});
    Object.assign(v.spec,spec);
    Object.assign(v,{res:made.res,rid:made.rid});
    if(item)Object.assign(item,{c:{...spec,receiptId:v.rid},res:v.res});
    v.el.querySelector(".tile-title").textContent=spec.title||"";
    footTile(v,v.rid);
  }else{
    v.spec = spec;
    fillTile(v, made);
    if (made.mount) v.inst = made.mount();
  }
  focusTile(v.id);
  layoutBoard();
  Workspace.changed(v);
  Workspace.notify();
  return { changed: `${v.id}: ${spec.kind} of ${spec.result}`, rows: made.res.rows, board: boardList() };
}

function focusTile(id) {
  if(id!==board.current)Workspace.notify();
  board.current = id;
  Stage.position();
  for (const v of board.views.values()) v.el.classList.toggle("current", v.id === id && board.views.size > 1);
}

function closeTile(id, quiet) {
  const v = board.views.get(id);
  if (!v) return;
  stopLive(id);
  if (tour.on && tour.steps.some((st) => st.view === id)) endTour(true);
  v.el.remove();
  disposeTile(v);
  Workspace.closed(v);
  board.views.delete(id);
  Workspace.notify();
  if (board.current === id) board.current = [...board.views.keys()].pop() || null;
  if (!quiet) { focusTile(board.current); layoutBoard(); }
}

function closeBoard() {
  $("boardNote").close();
  for (const id of [...board.views.keys()]) closeTile(id, true);
  board.current = null;
  layoutBoard();
}

function layoutBoard() {
  Stage.layout();
}

function cleanSpec(a) {
  const s = {};
  for (const k of ["result", "kind", "x", "series", "title", "caption", "sort", "format", "unit"]) if (a[k]) s[k] = String(a[k]);
  for (const k of ["title","caption"]) if (a[k]==="") s[k]="";
  for (const k of ["open","high","low","close","volume","size","label","total"]) if (a[k]) s[k] = String(a[k]);
  if (a.step != null) s.step = !!a.step;
  if (a.bins != null) s.bins = Math.max(5, Math.min(60, Number(a.bins)));
  if (Array.isArray(a.y)) s.y = a.y.map(String);
  if (Array.isArray(a.highlight)) s.highlight = a.highlight.map(String);
  if (a.limit != null) s.limit = Math.max(0, Math.min(500, parseInt(a.limit, 10) || 0));
  if (a.stacked != null) s.stacked = !!a.stacked;
  return s;
}

function viewFile(v, ext) {
  const base = (v.spec?.title || `result-${v.rid?.slice(0, 8)}`).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  return `${base || "view"}${ext ? `.${ext}` : ""}`;
}

async function viewAction(action, target, name) {
  if (!board.views.size) return { error: "nothing is on screen" };
  if (action === "bigger" || action === "smaller") {
    const targets = target === "all" ? [...board.views.values()] : [board.views.get(target || board.current)];
    if (!targets[0]) return { error: "Choose an existing view" };
    Stage.step(targets, action === "bigger" ? 1 : -1);
    return { layout: Stage.geometry() };
  }
  const all = String(target || "").toLowerCase() === "all";
  const vs = all ? [...board.views.values()] : [board.views.get(target || board.current)].filter(Boolean);
  if (!vs.length) return { error: "Unknown view", board: boardList() };
  if (action === "close") {
    if (all) closeBoard(); else vs.forEach((v) => closeTile(v.id));
    return { closed: all ? "all" : vs.map((v) => v.id), board: boardList() };
  }
  const done = [], errs = [];
  for (const v of vs) {
    if (v.spec.kind==="text") { errs.push(v.id+" is a note. Export the board as a report or workbook."); continue; }
    if (action === "export_csv") { downloadText(viewFile(v, "csv"), toCsv(v.res), "text/csv;charset=utf-8"); done.push(viewFile(v, "csv")); }
    else if (action === "export_png") {
      if (!v.inst) { errs.push(`${v.id} is a ${v.spec.kind}: only a chart exports as an image`); continue; }
      const a = document.createElement("a");
      a.href = v.inst.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: getComputedStyle($("viewPanel")).backgroundColor });
      a.download = viewFile(v, "png");
      a.click();
      done.push(viewFile(v, "png"));
      await new Promise((r) => setTimeout(r, 250));     // browsers drop downloads fired all at once
    } else if (action === "save_to_workspace") {
      if (!(state.info?.workspace && state.describe?.export)) return { error: "their policy doesn't let them save files here" };
      const nm = (vs.length > 1 || !name ? viewFile(v, "") : String(name)).replace(/[^A-Za-z0-9_.-]/g, "_").slice(0, 80) || `result-${Date.now()}`;
      try { await qApi("save", { receipt: v.rid, name: nm, formats: ["csv"] }); done.push(`${nm}.csv`); }
      catch (e) { errs.push(`${v.id}: ${e.message || e}`); }
    } else return { error: `no action ${action}` };
  }
  if (action === "save_to_workspace" && done.length) loadFiles();
  return { [action === "save_to_workspace" ? "saved" : "downloaded"]: done, ...(errs.length ? { errors: errs } : {}) };
}

function viewRes(spec, res) {
  // the top N, sorted, for any kind: the renderer draws what it is given
  let rows = rowsOf(res);
  if (spec.kind === "candlestick") rows = [...rows].sort((a,b) => a[spec.x] < b[spec.x] ? -1 : a[spec.x] > b[spec.x] ? 1 : 0);
  const y0 = (spec.y || [])[0];
  if (y0 && spec.sort && spec.sort !== "none") {
    const d = spec.sort === "asc" ? 1 : -1;
    rows = [...rows].sort((a, b) => ((Number(a[y0]) || 0) - (Number(b[y0]) || 0)) * d);
  }
  if (spec.limit > 0) rows = rows.slice(0, spec.limit);
  return { ...res, result: rows, rows: rows.length };
}

function viewErrors(spec, res) {
  const cols = res.columns || [];
  const num = new Set(cols.filter((c, i) => typeWord(res, c, i) === "number"));
  const errs = [];
  if (![...Object.keys(CHART_KINDS), "table", "kpis"].includes(spec.kind)) errs.push(`no kind "${spec.kind}"`);
  for (const k of ["x", "series"]) if (spec[k] && !cols.includes(spec[k])) errs.push(`${k}: no column "${spec[k]}"`);
  for (const y of spec.y || []) {
    if (!cols.includes(y)) errs.push(`y: no column "${y}"`);
    else if (spec.kind !== "table" && !num.has(y)) errs.push(`y: "${y}" isn't a number`);
  }
  errs.push(...Desk.validate(spec, res, num));
  if (CHART_KINDS[spec.kind] && spec.kind !== "candlestick" && !(spec.y || []).length) errs.push("a chart needs y: the numeric column(s) to plot");
  if (CHART_KINDS[spec.kind]?.x && !spec.x) errs.push("a chart needs x");
  return errs;
}

// the report's chart kinds that take an x
const CHART_KINDS = { bar: { x: 1 }, hbar: { x: 1 }, line: { x: 1 }, area: { x: 1 }, combo: { x: 1 }, scatter: { x: 1 }, heatmap: { x: 1 },
  donut: { x: 1 }, candlestick: { x: 1 }, histogram: {}, boxplot: {}, waterfall: { x: 1 }, dumbbell: { x: 1 }, radar: { x: 1 },
  treemap: { x: 1 }, funnel: { x: 1 } };

async function workspaceFiles() {
  if (!state.info?.workspace) return { error: "no workspace on this server" };
  try {
    const files = await qApi("files", {});
    return { files: (Array.isArray(files) ? files : []).filter((f) => !String(f.name).endsWith(".receipt.json")).map((f) => f.name).slice(0, 40) };
  } catch (e) { return { error: e.message || String(e) }; }
}

/* ---------------------------------------------------------------- a briefing, view by view
 * present puts the briefing's views on the board; then the conductor walks them: each in turn is
 * spotlighted and the voice told to make its point, and when that has been said and heard out, the
 * next. Talking over it pauses the walk: the voice answers, then resumes it (tour) - or, if it doesn't
 * and nobody says anything for a few seconds, it picks up again by itself, as a presenter would. The
 * buttons on the board steer it too. The timing is code; the words are the voice's */

const tour = { on: false, title: "", steps: [], i: -1, paused: false, auto: false, cut: false, saying: false, said: false, cueAt: 0, at: 0 };

const jobWorking = () => !!(call.job && !call.job.done && !call.job.delivered && !call.job.dropped);

function present(args) {
  const steps = (Array.isArray(args.steps) ? args.steps : []).filter((s) => s && typeof s === "object").slice(0, MAX_VIEWS);
  if (!steps.length) return { error: "present needs steps: two to four views, each with its point" };
  // every step checked before the board is touched: one that can't be drawn is left out, not the lot
  const errs = [], good = [];
  steps.forEach((st, i) => {
    const spec = cleanSpec(st), got = call.results.get(spec.result);
    if (got) Desk.mapColumns(spec, got.res);
    const e = got ? viewErrors(spec, got.res) : [`no result ${spec.result}`];
    if (e.length) errs.push(`step ${i + 1}: ${e.join("; ")}`);
    else good.push({ spec, point: String(st.point || "").slice(0, 400) });
  });
  if (!good.length) return { error: errs.join(" | "), results: [...call.results.keys()].map(describeResult) };
  endTour(true);
  closeBoard();
  const views = [];
  for (const { spec, point } of good) {
    const r = showView(spec, "add");
    if (r.error) errs.push(r.error); else views.push({ view: r.view, point });
  }
  if (!views.length) return { error: errs.join(" | "), board: boardList() };
  Object.assign(tour, { on: true, title: String(args.title || "").slice(0, 120), steps: views, i: -1, paused: false, auto: false, cut: false,
    saying: false, said: false, cueAt: 0, at: performance.now() + 500 });
  $("viewPanel").classList.add("presenting");
  tourButtons();
  return { presenting: views.map((v) => v.view), ...(errs.length ? { left_out: errs } : {}),
    note: "Say nothing now: each step comes to you as a [present] message, as its view is spotlighted.", board: boardList() };
}

function tourStep(i, again) {
  if (!tour.on) return;
  if (i >= tour.steps.length) return endTour(false);
  i = Math.max(0, i);
  const st = tour.steps[i], v = board.views.get(st.view);
  if (!v) return tourStep(i + 1);                // closed meanwhile
  Object.assign(tour, { i, saying: true, said: false, cueAt: performance.now(), cut: false });
  spotlight(st.view);
  tourButtons();
  const first = i === 0 && !again ? ` Open with one short line on what you'll take them through${tour.title ? ` (${tour.title})` : ""}, then this step.` : "";
  const cutoff = again ? " You were cut off on this one: make its point again, briefly." : "";
  cue("present", `[present] Step ${i + 1} of ${tour.steps.length}: ${v.id}, the ${v.spec.kind} "${v.spec.title || ""}", is spotlighted on their screen.${first}${cutoff} Make this point in one or two sentences, in your own words, with figures only from your answers: ${forSpeech(st.point || "what this view shows", call.job?.question)}. Then stop - no tool.`);
}

function endTour(quiet) {
  if (!tour.on) return;
  Object.assign(tour, { on: false, saying: false, paused: false });
  spotlight(null);
  $("viewPanel").classList.remove("presenting");
  tourButtons();
  if (!quiet) cue("present", "[present] That was the last view. Give the takeaway in one sentence, and ask if they want to dig into any of it. No tool.");
}

// paused: by them talking over it (auto - it picks up again by itself), or on purpose
function pauseTour(auto) {
  if (!tour.on) return;
  if (!tour.paused) {
    Object.assign(tour, { paused: true, auto, cut: tour.saying && !tour.said });
    if (auto) note(`[present] They cut in during the walk-through, at step ${tour.i + 1} of ${tour.steps.length}. Answer them; it carries on by itself once they're done, or the backend can resume or stop it.`);
  } else tour.auto = tour.auto && auto;
  tourButtons();
}

function resumeTour() {
  if (!tour.on) return;
  const again = tour.cut || (tour.saying && !tour.said);
  Object.assign(tour, { paused: false, auto: false, cut: false });
  if (again) tourStep(tour.i, true);
  else Object.assign(tour, { saying: false, at: performance.now() + 300 });
  tourButtons();
}

// a step being said, cut short - for a button press, not for a tool the backend called
function hush() {
  if (tour.saying && !tour.said) hushVoice();
}

function tourControl(action, view) {
  if (!tour.on) return { error: "no walk-through is running" };
  const n = tour.steps.length;
  if (action === "stop") { hush(); endTour(true); return { stopped: true, board: boardList() }; }
  if (action === "pause") { hush(); pauseTour(false); return { paused: `at step ${tour.i + 1} of ${n}` }; }
  if (action === "resume") { resumeTour(); return { resumed: `step ${Math.max(1, tour.i + 1)} of ${n}` }; }
  const i = action === "next" ? tour.i + 1 : action === "back" ? tour.i - 1 : action === "goto" ? tour.steps.findIndex((s) => s.view === String(view || "")) : NaN;
  if (Number.isNaN(i)) return { error: `no tour action ${action}` };
  if (action === "goto" && i < 0) return { error: `${view} isn't in the walk-through: ${tour.steps.map((s) => s.view).join(", ")}` };
  hush();
  Object.assign(tour, { paused: false, auto: false, cut: false });
  tourStep(Math.max(0, i));
  return i >= n ? { finished: true } : { step: `${Math.max(0, i) + 1} of ${n}` };
}

// the walk's clock, on the call's tick: the next step once this one has been said and heard out
function tourTick() {
  if (!tour.on || !call.on) return;
  const now = performance.now();
  const busy = call.userTalking || call.voiceTalking || call.backendBusy;
  if (tour.paused) {
    if (tour.auto && !busy && !jobWorking() && now - Math.max(call.lastSpoke, call.lastHeard) > 5000) resumeTour();
    return;
  }
  if (tour.saying) {
    // said, or nothing said for a long while after its cue: the walk doesn't wait for ever
    if (!tour.said && !(now - tour.cueAt > 15000 && !busy)) return;
    if (busy || now - call.lastSpoke < 700) return;
    Object.assign(tour, { saying: false, at: now });
  }
  if (now < tour.at || busy) return;
  tourStep(tour.i + 1);
}

function spotlight(id) {
  for (const v of board.views.values()) v.el.classList.toggle("spot", v.id === id);
  if (id) {
    focusTile(id);
    board.views.get(id)?.el.scrollIntoView({block:"nearest"});
  }
}

function tourButtons() {
  $("tourCtl").classList.toggle("hidden", !tour.on);
  if (!tour.on) return;
  $("tourStep").textContent = `${Math.max(1, tour.i + 1)} / ${tour.steps.length}`;
  const p = $("tourCtl").querySelector('[data-tour="pause"]');
  p.textContent = tour.paused ? "▶" : "❚❚";
  p.title = tour.paused ? "Carry on" : "Pause";
}

/* ---------------------------------------------------------------- live views
 * a view kept up to date: the query its receipt holds, run again as the person every few seconds,
 * through qsp like any other - so each update is policed as they are, and has its own receipt, which
 * what the voice says is checked against. What they're watching for is worked out here, in code, from
 * the new rows, and the voice told what changed with the figures as the data has them: it never
 * computes one */

const live = new Map();


const fullRes = (v) => call.results.get(v.spec.result)?.res || v.res;
const liveNum = (n) => Number.isInteger(n) ? n.toLocaleString("en-GB") : String(Number(Number(n).toPrecision(6)));

// what to watch: a column, one row of it or any, and a level, a move - or, with none, a change of leader
// (a ranking) or a move of a few percent (the latest of a time series, or one row)
function watchOf(v, a) {
  const res = fullRes(v), cols = res.columns || [];
  const isNum = (c) => cols.includes(c) && typeWord(res, c, cols.indexOf(c)) === "number";
  const col = a.column ? String(a.column) : (v.spec.close || (v.spec.y || []).find(isNum) || cols.find(isNum));
  if (!col || !cols.includes(col)) return { error: `no column ${a.column || ""} to watch` };
  if (!isNum(col)) return { error: `"${col}" isn't a number` };
  const x = v.spec.x && cols.includes(v.spec.x) ? v.spec.x : null;
  const num = (n) => (n == null || n === "" || !Number.isFinite(Number(n)) ? null : Number(n));
  const w = { col, x, timeX: !!x && typeWord(res, x, cols.indexOf(x)) === "time", key: a.key != null && a.key !== "" ? String(a.key) : null,
    above: num(a.above), below: num(a.below), pct: num(a.move_pct) };
  w.andCol = a.and_column;
  w.gt = num(a.and_above); w.lt = num(a.and_below); w.z = num(a.z_score);
  if (w.andCol && (!isNum(w.andCol) || (w.gt == null && w.lt == null))) return {error:"Give a second numeric column and threshold"};
  if (w.z != null && (!w.timeX || w.z <= 0 || rowsOf(res).length < 4)) return {error:"Use a positive z_score with four or more time buckets"};
  if (w.key && !x) return { error: "a key needs a view whose x column names the rows" };
  if (w.key && !rowsOf(res).some((r) => String(r[x]) === w.key)) return { error: `no row "${w.key}" in ${x}`, rows: [...new Set(rowsOf(res).map((r) => String(r[x])))].slice(0, 30) };
  if (w.pct != null) w.pct = Math.abs(w.pct);
  if (w.above == null && w.below == null && w.pct == null && w.z == null) {
    if (w.timeX || w.key || !x) w.pct = 5; else w.leader = true;
  }
  const who = w.key || (w.timeX ? `the latest ${col}` : x ? `any ${x}'s ${col}` : col);
  w.desc = [w.above != null && `${who} above ${liveNum(w.above)}`, w.below != null && `${who} below ${liveNum(w.below)}`,
    w.pct != null && `${who} moving ${w.pct}%`, w.leader && `a new leader on ${col}`].filter(Boolean).join(", ");
  if (w.z) w.desc += " absolute z-score above "+w.z;
  if (w.andCol) w.desc += " and "+w.andCol+(w.gt!=null?" above "+w.gt:"")+(w.lt!=null?" below "+w.lt:"");
  return w;
}

// where things stand: each watched row's value, by its name ("latest" for a time series), and the leader
function standing(w, res) {
  let rows = rowsOf(res);
  if (w.key) rows = rows.filter((r) => String(r[w.x]) === w.key);
  else if (w.timeX) rows = rows.length ? [[...rows].sort((a, b) => (a[w.x] > b[w.x] ? 1 : a[w.x] < b[w.x] ? -1 : 0)).pop()] : [];
  const vals = new Map();
  rows.forEach((r, i) => {
    if (w.andCol && (r[w.andCol] == null || (w.gt!=null && !(+r[w.andCol]>w.gt)) || (w.lt!=null && !(+r[w.andCol]<w.lt)))) return;
    const val = Number(r[w.col]);
    if (r[w.col] != null && Number.isFinite(val)) vals.set(w.key || (w.timeX ? "latest" : w.x ? String(r[w.x]) : `row ${i + 1}`), val);
  });
  let leader = null;
  for (const [k, val] of vals) if (leader == null || val > vals.get(leader)) leader = k;
  return { vals, leader };
}

// what changed since last time, in words with the data's own figures; the levels moved from, kept per row
function liveChanges(lv, res) {
  const w = lv.w, now = standing(w, res), was = lv.was, out = [];
  const name = (k) => (w.timeX ? `the latest ${w.col}` : w.key || !w.x ? `${k === w.key ? k + "'s " : ""}${w.col}` : `${k}'s ${w.col}`);
  for (const [k, val] of now.vals) {
    const before = was.vals.get(k);
    if (w.above != null && val > w.above && !(before > w.above)) out.push(`${name(k)} is ${liveNum(val)}, above the ${liveNum(w.above)} they're watching for${before != null ? ` (it was ${liveNum(before)})` : ""}`);
    if (w.below != null && val < w.below && !(before < w.below)) out.push(`${name(k)} is ${liveNum(val)}, below the ${liveNum(w.below)} they're watching for${before != null ? ` (it was ${liveNum(before)})` : ""}`);
    if (w.pct != null) {
      const base = lv.base.get(k);
      if (base == null) lv.base.set(k, val);
      else if (base !== 0 && Math.abs(val - base) / Math.abs(base) * 100 >= w.pct) {
        out.push(`${name(k)} is ${val > base ? "up" : "down"} to ${liveNum(val)}, from ${liveNum(base)}`);
        lv.base.set(k, val);
      }
    }
  }
  if (w.leader && was.leader != null && now.leader != null && now.leader !== was.leader && now.vals.has(was.leader))
    out.push(`${now.leader} has gone top on ${w.col}, at ${liveNum(now.vals.get(now.leader))}, ahead of ${was.leader} at ${liveNum(now.vals.get(was.leader))}`);
  if (w.z) {
    const vals = rowsOf(res).filter(r=>r[w.col]!=null).sort((a,b)=>a[w.x]>b[w.x]?1:-1).map(r=>+r[w.col]);
    const latest = vals.pop(), mean = vals.reduce((s,x)=>s+x,0)/vals.length;
    const sd = Math.sqrt(vals.reduce((s,x)=>s+(x-mean)**2,0)/vals.length);
    const hit = now.vals.size && vals.length>=3 && sd>0 && Math.abs(latest-mean)>w.z*sd;
    if (hit && !lv.outlier) out.push(w.col+" is outside the usual range at "+latest);
    lv.outlier=hit;
  }
  lv.was = now;
  return out;
}

// Server jobs survive the WebRTC call. live maps visible tiles to optional attachments only.
const monitors = new Map();
let monitorEvents = [], monitorOnline = false, reconnectTimer;
const callLimit = () => Number($("callMinutes").value || 0) * 60000;
function watchLabel(s) {
  const fields={above:">",below:"<",move_pct:"move %",z_score:"absolute z-score >",and_above:"and "+s.second+" >",and_below:"and "+s.second+" <"};
  return [s.row||"",s.column,s.leader?"leader change":"",...Object.keys(fields).filter(k=>s[k]!=null).map(k=>fields[k]+" "+s[k])].filter(Boolean).join(" ");
}
function monitorList() {
  return [...monitors.values()].map(m=>({id:m.id,name:m.settings.name,group:m.settings.group,
    condition:watchLabel(m.settings),every:m.settings.every,cooldown:m.settings.cooldown,
    status:m.error|| (m.paused?"paused":m.at?"active":"waiting")}));
}
/* ---------------------------------------------------------------- the desk, in the sidebar
 * what runs for this person without them asking each time - monitors and their alerts, background
 * and scheduled results - and the boards they saved: all of it shown, live, in the Desk tab; the
 * chip in the top bar says how many monitors run, whether q is reachable, and when an alert is new */

const deskOpen = () => !!$("tab-desk")?.classList.contains("active") &&
  (isMobile() ? $("sidebar").classList.contains("mobile-open") : !$("sidebar").classList.contains("collapsed"));
// a q timestamp as JSON - "2026-12-13T13:40:56.337000000", UTC - as a Date
function qTime(s) {
  if (!s || typeof s !== "string") return null;
  const d = new Date(s.slice(0, 23) + "Z");
  return Number.isNaN(d.getTime()) ? null : d;
}
function when(d) {
  if (!d) return "";
  return new Date().toDateString() === d.toDateString() ? d.toLocaleTimeString() : d.toLocaleString();
}
const firstLine = (t) => { const l = String(t || "").trim().split(/\n/)[0]; return l.length > 110 ? l.slice(0, 108) + "…" : l; };
const seenKey = () => "agq_alerts_seen:" + (state.user || "");
let seenAlert = null;

function drawMonitors() {
  if (seenAlert === null) seenAlert = localStorage.getItem(seenKey()) || "";
  const rows = monitorList(), n = rows.length;
  const running = [...monitors.values()].some((m) => !m.paused && !m.error);
  for (const b of document.querySelectorAll(".monitorToggle")) {
    const label = b.querySelector(".mon-label"), text = n ? `${n} monitor${n === 1 ? "" : "s"}` : "Monitors";
    if (label) label.textContent = text; else b.textContent = n ? `Monitors · ${n}` : "Monitors";
    b.classList.toggle("running", monitorOnline && running);
    b.classList.toggle("offline", !monitorOnline);
    b.title = monitorOnline ? `${n} of 12 monitors - open the desk` : "Reconnecting to q - monitors keep running on the server";
  }
  const unread = monitorEvents.filter((e) => String(e.at || "") > seenAlert).length;
  $("monitorChip")?.querySelector(".mon-alert")?.classList.toggle("hidden", !unread);
  drawDeskBadge(unread);
  const status = $("monitorStatus");
  status.textContent = monitorOnline ? `${n} / 12` : "reconnecting…";
  status.className = `pill ${monitorOnline ? "pill-muted" : "pill-warn"}`;
  $("monitorRows").innerHTML = rows.map((m) => {
    const raw = monitors.get(m.id), on = [...live.values()].find((lv) => lv.mid === m.id);
    const [tone, word] = raw.error ? ["bad", "error"] : raw.paused ? ["warn", "paused"] : raw.at ? ["ok", "live"] : ["", "starting"];
    const last = when(qTime(raw.at)), alerted = when(qTime(raw.lastAlert));
    const acts = [raw.paused || raw.error ? ["resume", "Resume"] : ["pause", "Pause"], ["modify", "Edit"], ["cancel", "Cancel"]];
    return `<article class="desk-card" data-mid="${esc(m.id)}">
      <div class="dc-head"><span class="dc-name" title="${esc(m.name)}">${esc(m.name)}</span>${m.group ? `<span class="dc-state">${esc(m.group)}</span>` : ""}<span class="dc-state ${tone}">${word}</span></div>
      ${m.condition ? `<div class="dc-what">${esc(m.condition)}</div>` : ""}
      ${raw.error ? `<div class="dc-meta" style="color:var(--bad)">${esc(raw.error)}</div>` : ""}
      <div class="dc-meta">${[m.every ? `every ${m.every}s` : "", last && `ran ${esc(last)}`, alerted && `alerted ${esc(alerted)}`, on && `on screen as ${esc(on.id)}`].filter(Boolean).join(" · ")}</div>
      <div class="dc-acts">${acts.map(([op, label]) => `<button class="btn-xs" type="button" data-monitor="${op}">${label}</button>`).join("")}</div>
    </article>`;
  }).join("") || `<div class="muted">No monitors. On a call, ask to "keep an eye on" a chart, or "tell me if" something moves.</div>`;
  $("alertCount").textContent = monitorEvents.length ? String(monitorEvents.length) : "";
  $("monitorHistory").innerHTML = monitorEvents.slice(0, 50).map((e) => `<li class="${String(e.at || "") > seenAlert ? "" : "seen"}">
      <b>${esc(e.name)}</b> · ${esc(e.message)}<small>${esc(when(qTime(e.at)) || e.at || "")}${e.receipt ? ` · source ${sourceLink(String(e.receipt))}` : ""}</small></li>`).join("")
    || `<li class="seen">No alerts yet.</li>`;
  // read: the desk is open, so what's on it has been seen - shown as new this once
  if (deskOpen() && unread) {
    seenAlert = monitorEvents.reduce((a, e) => (String(e.at || "") > a ? String(e.at) : a), seenAlert);
    localStorage.setItem(seenKey(), seenAlert);
    $("monitorChip")?.querySelector(".mon-alert")?.classList.add("hidden");
    drawDeskBadge(0);
  }
}

// background and scheduled results: what the analyst found while nobody was asking
async function loadInbox() {
  const el = $("inboxList");
  if (!el || !state.user) return;
  let out;
  try { out = await Desk.request({ action: "inbox" }); } catch (e) { el.innerHTML = `<div class="muted">${esc(e.message)}</div>`; return; }
  const jobs = (out.jobs || []).slice().sort((a, b) => (b.at || 0) - (a.at || 0));
  el.innerHTML = jobs.map((j) => {
    const [tone, word] = j.running ? (j.every_minutes ? ["ok", `every ${Math.round(j.every_minutes)} min`] : ["warn", "running"]) : j.error ? ["bad", "failed"] : ["", "done"];
    const ans = j.answer || j.error || (j.running ? "Working on it…" : "");
    const rs = (j.receipts || []).slice(0, 3).map((r) => sourceLink(String(r))).join(" ");
    return `<article class="desk-card" data-job="${esc(j.name)}">
      <div class="dc-head"><span class="dc-name" title="${esc(j.name)}">${esc(j.name)}</span><span class="dc-state ${tone}">${esc(word)}</span></div>
      ${j.question ? `<div class="dc-meta">${esc(j.question.slice(0, 200))}</div>` : ""}
      ${ans ? `<details><summary>${esc(firstLine(ans))}</summary><p>${esc(ans)}</p></details>` : ""}
      <div class="dc-meta">${[j.at ? esc(when(new Date(j.at * 1000))) : "", rs && `source ${rs}`].filter(Boolean).join(" · ")}</div>
      ${j.running ? `<div class="dc-acts"><button class="btn-xs" type="button" data-job-act="cancel">Stop</button></div>` : ""}
    </article>`;
  }).join("") || `<div class="muted">Nothing yet. On a call, ask for something "in the background", or "every hour".</div>`;
}

// saved boards: a set of charts, their queries and watches, to open again - each query rerun as you
async function loadBoards() {
  const el = $("boardsList");
  if (!el || !state.user) return;
  let out;
  try { out = await Desk.request({ action: "list" }); } catch (e) { el.innerHTML = `<div class="muted">${esc(e.message)}</div>`; return; }
  const names = (out.names || []).slice().sort((a, b) => a.localeCompare(b));
  el.innerHTML = names.map((n) => `<article class="desk-card" data-board="${esc(n)}">
      <div class="dc-head"><span class="dc-name" title="${esc(n)}">${esc(n)}</span></div>
      <div class="dc-acts"><button class="btn-xs" type="button" data-board-act="load" title="Put its charts on screen, each query run again as you">Open</button>
        <button class="btn-xs" type="button" data-board-act="send" title="Send it to a colleague: it runs as them">Send</button>
        <button class="btn-xs" type="button" data-board-act="delete">Delete</button></div>
    </article>`).join("") || `<div class="muted">No saved boards. Put charts on screen, then Save current.</div>`;
}

/* ---------------------------------------------------------------- boards from colleagues */
// the desk tab's badge: unread alerts and boards not yet opened
let sharedBoards = [], unreadAlerts = 0;
function drawDeskBadge(alerts) {
  if (alerts !== undefined) unreadAlerts = alerts;
  const n = unreadAlerts + sharedBoards.filter((b) => !b.opened).length, badge = $("deskBadge");
  if (badge) { badge.classList.toggle("hidden", !n); badge.textContent = n > 99 ? "99+" : String(n); }
}
function receiveShared(boards, fresh) {
  sharedBoards = boards;
  drawShared();
  for (const b of fresh.slice(0, 2)) toast(`${b.from} sent you "${b.name}" - it's in the Desk tab`);
  if (fresh.length && call.on) cue("update", `[desk] ${fresh[0].from} has sent them a board, "${fresh[0].name}"${fresh[0].note ? ` with the note: ${fresh[0].note}` : ""}. Tell them in one short sentence; offer to open it (desk open_shared). No tool yet.`);
}
function drawShared() {
  const el = $("sharedList");
  if (!el) return;
  $("sharedSection").classList.toggle("hidden", !sharedBoards.length);
  const fresh = sharedBoards.filter((b) => !b.opened).length;
  $("sharedCount").textContent = fresh ? `${fresh} new` : String(sharedBoards.length);
  el.innerHTML = sharedBoards.map((b) => `<article class="desk-card${b.opened ? "" : " dc-new"}" data-shared="${esc(b.id)}">
      <div class="dc-head"><span class="dc-name" title="${esc(b.name)}">${esc(b.name)}</span><span class="dc-state ${b.opened ? "" : "ok"}">${b.opened ? "opened" : "new"}</span></div>
      <div class="dc-meta">from <b>${esc(b.from)}</b> · ${b.views} ${b.views === 1 ? "view" : "views"} · ${esc(when(new Date(b.at * 1000)))}</div>
      ${b.note ? `<div class="dc-what">${esc(b.note)}</div>` : ""}
      <div class="dc-acts"><button class="btn-xs" type="button" data-shared-act="open" title="Put its charts on screen, each query run again as you">Open</button>
        <button class="btn-xs" type="button" data-shared-act="dismiss">Dismiss</button></div>
    </article>`).join("");
  drawDeskBadge();
}
// the Send button, the palette, the Desk tab: whose login, a note, then the board's definitions go
async function sendBoard(saved) {
  if (!saved && !board.views.size) return toast("Put a chart on screen first, or send a saved board from the Desk tab");
  const to = prompt(saved ? `Send the saved board "${saved}" to - their login:` : "Send the current board to - their login:");
  if (!to?.trim()) return;
  const note = prompt("A note for them (optional) - what to look at:") ?? "";
  try {
    const r = await Desk.run({ action: "share", to: to.trim(), note, ...(saved ? { name: saved, saved: true } : {}) });
    if (!r.cancelled) toast(`Sent "${r.shared}" to ${r.to}`);
  } catch (err) { toast(err.message); }
}
async function openSharedBoard(id) {
  const r = await Desk.openShared(id);
  if (r.differs?.length) toast(`Run as you: ${r.differs[0]}`);
  else if (r.warnings?.length) toast(r.warnings[0]);
  else toast(`Opened "${r.name}" from ${r.from} - queries run as you`);
  if (isMobile()) closeMobileSidebar();
  return r;
}

function refreshDesk() { Findings.refresh(); drawMonitors(); loadInbox(); loadBoards(); Desk.checkShared(); }

async function onDeskClick(e) {
  const b = e.target.closest("button");
  if (!b) return;
  try {
    if (b.dataset.monitor) {
      const action = b.dataset.monitor, id = b.closest("[data-mid]").dataset.mid, req = { action, id };
      if (action === "cancel" && !confirm(`Stop the monitor "${monitors.get(id)?.settings.name || id}"? It stops running on the server.`)) return;
      if (action === "modify") {
        const s = monitors.get(id).settings;
        const every = prompt("Run its query every how many seconds? (1-3600)", s.every);
        if (every === null) return;
        const cooldown = prompt("At most one alert every how many seconds? (0-3600)", s.cooldown);
        if (cooldown === null) return;
        Object.assign(req, { every: Number(every), cooldown: Number(cooldown) });
      }
      await monitorRequest(req);
    } else if (b.dataset.jobAct === "cancel") {
      const name = b.closest("[data-job]").dataset.job;
      if (!confirm(`Stop "${name}"?`)) return;
      await Desk.request({ action: "cancel_schedule", name });
      loadInbox();
    } else if (b.dataset.sharedAct) {
      const id = b.closest("[data-shared]").dataset.shared;
      if (b.dataset.sharedAct === "dismiss") { await Desk.request({ action: "dismiss_shared", id }); await Desk.checkShared(); return; }
      b.disabled = true;
      try { await openSharedBoard(id); } finally { b.disabled = false; }
    } else if (b.dataset.boardAct) {
      const name = b.closest("[data-board]").dataset.board;
      if (b.dataset.boardAct === "delete") { await Desk.run({ action: "delete", name }); loadBoards(); return; }
      if (b.dataset.boardAct === "send") { await sendBoard(name); return; }
      b.disabled = true;
      try {
        const r = await Desk.run({ action: "load", name });
        if (r.warnings?.length) toast(r.warnings[0]);
        else if (!r.cancelled) toast(`Opened "${name}"`);
        if (isMobile()) closeMobileSidebar();
      } finally { b.disabled = false; }
    }
  } catch (err) { toast(err.message || String(err)); }
}
function stopLive(id) {
  live.delete(id);
  const v=board.views.get(id);
  if (v && v.spec.kind!=="text") { liveBadge(v); footTile(v,v.rid); }
}
function receiveMonitors(d) {
  monitorOnline=!d.offline;
  if (d.monitors) {
    // a monitor that has just failed - the query refused, the result too large - is said, not left to
    // look paused: a toast, and on a call the voice tells them
    for(const m of d.monitors) {
      const was=monitors.get(m.id);
      if(m.error && was && !was.error) {
        toast(`Monitor "${m.settings.name}" stopped: ${m.error}`);
        if(call.on) cue("alert",`[live] The monitor "${m.settings.name}" has stopped: ${m.error}. Tell them in one short sentence, and what would fix it. No tool.`);
      }
    }
    monitors.clear();
    for(const m of d.monitors) monitors.set(m.id,m);
    monitorEvents=d.events||[];
    for(const [id,lv] of live) {
      const m=monitors.get(lv.mid);
      if(!m) {stopLive(id);continue;}
      lv.every=m.settings.every;
      lv.settings.every=lv.every;
      lv.settings.cooldown=m.settings.cooldown;
      const s=m.settings;
      lv.settings.watch={column:s.column,key:s.row,above:s.above,below:s.below,move_pct:s.move_pct,and_column:s.second,and_above:s.and_above,and_below:s.and_below,z_score:s.z_score};
      lv.w={...lv.w,desc:watchLabel(s),col:s.column,key:s.row};
      lv.settings.name=s.name;lv.settings.stream=s.stream;
      const v=board.views.get(id);
      if(v) liveBadge(v);
    }
  }
  if (d.monitor) {
    const m=d.monitor,s=m.settings,res=d.data,rid=res?.receipt?.id;
    monitors.set(m.id,m);
    const alert=d.event?.message;
    if(alert) monitorEvents=[d.event,...monitorEvents].slice(0,100);
    let attached;
    for(const [id,lv] of live) {
      if(lv.mid!==m.id) continue;
      const v=board.views.get(id);
      if(!v || !rid) continue;
      attached=lv;
      lv.at=Date.now();
      call.results.set(v.spec.result,{...call.results.get(v.spec.result),res,rid});
      redrawLive(v);
      if(alert) v.el.classList.add("live-alert");
    }
    if(call.on && rid) {
      const lv=attached||{id:m.id,w:{col:s.column,x:s.axis,key:s.row,timeX:s.latest}};
      if (alert || Date.now()-(memos.get(m.id)||0)>=Math.max(20,s.cooldown)*1000) {
        const said=Desk.alert(lv,res,alert?[alert]:[]);
        // only what the voice is told about is what it may quote, so only that receipt is kept
        if(said.length) {memos.set(m.id,Date.now());keepReceipt(rid,true);tellLive(s.name+": "+said.join("; "));}
      }
    }
  }
  drawMonitors();
}
const memos=new Map();
async function monitorRequest(payload) {
  const r=await fetch("/api/monitor",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const out=await r.json();
  if(!r.ok) throw Error(out.error||"Monitor unavailable");
  if(out.monitors) receiveMonitors(out);
  else {monitors.set(out.id,out);drawMonitors();}
  return out;
}
async function controlMonitor(args) {
  const action=args.stop?"cancel":args.action||"start";
  if(action==="list" || action==="history") {
    await monitorRequest({action:"list"});
    if (!deskOpen()) switchTab("desk"); else drawMonitors();
    return action==="history"?{events:monitorEvents.slice(0,10).map(e=>({...e,message:forSpeech(e.message,call.heard)}))}:{monitors:monitorList()};
  }
  const v=board.views.get(args.view||board.current);
  if(action!=="start") {
    const target=args.id || (args.view==="all"?"all":live.get(v?.id)?.mid);
    const ids=args.group?[...monitors.values()].filter(m=>m.settings.group===args.group).map(m=>m.id):[target].filter(Boolean);
    if(!ids.length) return {error:"Choose a monitor by id or group. Use list."};
    for(const id of ids) {
      const req={action,id};
      if(action==="modify") {
        Object.assign(req,{every:args.every,cooldown:args.cooldown,name:args.name,stream:args.stream});
        if(args.watch) {
          const s=monitors.get(id)?.settings;
          if(!s) throw Error("Modify one monitor at a time");
          Object.assign(req,ruleFields(args.watch,s.column,s.axis,s.latest));
        }
      }
      await monitorRequest(req);
    }
    return {monitors:monitorList()};
  }
  if(v && !args.result && live.has(v.id)) return {error:"Already monitored. Modify the existing monitor or use a background result.",id:live.get(v.id).mid};
  const got=args.result?call.results.get(args.result):null;
  if(args.result && !got) throw Error("Choose a result from this call");
  const tile=got?{id:args.result,spec:{result:args.result,x:args.axis},rid:got.rid,res:got.res}:v;
  if(tile?.spec.finding)return {error:"Use investigate watch on a saved finding, or monitor a separate chart."};
  if(!tile || tile.spec.kind==="text") return {error:"Choose a result or data view"};
  // the server evaluates a monitor on every row, up to 10,000 (monitorrows): past that it would fail
  // on its first run - say so now, so the voice can ask for a coarser aggregate instead
  if((tile.res?.rows||0)>10000) return {error:`That result has ${tile.res.rows} rows - too many to watch. Ask for it aggregated further (wider buckets, fewer symbols) and watch that.`};
  const w=watchOf(tile,args.watch||{});
  if(w.error) return w;
  const rid=tile.rid;
  const query=(await qApi("receipt",{id:rid}))?.receipt?.query;
  if(!query || !call.on || tile.rid!==rid) return {error:"Source changed. Try again."};
  const settings={action:"start",name:args.name||tile.spec.title||w.desc,group:args.group||"",query,
    every:args.every??10,cooldown:args.cooldown??20,stream:args.stream===true,
    ...ruleFields(args.watch||{},w.col,w.x,w.timeX)};
  const m=await monitorRequest(settings);
  if(!got && board.views.get(tile.id)===tile && tile.rid===rid) {
    live.set(tile.id,{id:tile.id,mid:m.id,w,every:settings.every,settings:args});
    liveBadge(tile);
  }
  return {monitor:m.id,name:settings.name,watching:w.desc,every:settings.every,note:"Continues after closing or hanging up. Cancel explicitly."};
}
// a saved board's monitor, if it is still running: by the id saved with the board, or - for a board
// saved before ids were - the one watching the same column of the same view in the same way
function attachMonitor(v,item) {
  const w0=item.watch||{};
  let m=item.monitor && monitors.get(item.monitor);
  if(!m) {
    const name=w0.name||v.spec.title;
    m=[...monitors.values()].find(x=>x.settings.name===name && x.settings.column===(w0.watch?.column||w0.column||x.settings.column) &&
      (x.settings.row||"")===(w0.watch?.key||"") && ![...live.values()].some(lv=>lv.mid===x.id));
  }
  if(!m) return null;
  const w=watchOf(v,w0.watch||{});
  if(w.error) return w;
  live.set(v.id,{id:v.id,mid:m.id,w:{...w,desc:watchLabel(m.settings)},every:m.settings.every,settings:w0});
  liveBadge(v);
  footTile(v,v.rid);
  return {monitor:m.id,reattached:true};
}
function ruleFields(a,col,axis,latest) {
  const out={column:a.column||col,axis:axis||"",latest:!!latest&&!a.key,row:a.key||"",second:a.and_column||"",leader:false};
  for(const k of ["above","below","move_pct","and_above","and_below","z_score"]) if(a[k]!=null) out[k]=a[k];
  if(["above","below","move_pct","z_score"].every(k=>out[k]==null)) {
    if(latest||a.key||!axis) out.move_pct=5;
    else out.leader=true;
  }
  return out;
}
async function startLive(args) {
  try {return await controlMonitor(args);}
  catch(e) {return {error:e.message};}
}
function initMonitors() {
  const key="callMinutes:"+state.user;
  $("callMinutes").value=localStorage.getItem(key)??"60";
  $("callMinutes").onchange=()=>{
    $("callMinutes").value=Math.min(1440,Math.max(0,Math.floor(callLimit()/60000)));
    localStorage.setItem(key,$("callMinutes").value);
    call.timeWarned=false;
  };
  for(const b of document.querySelectorAll(".monitorToggle")) b.onclick=()=>{
    if(deskOpen()) closeSidebar(); else switchTab("desk");
  };
  $("tab-desk").addEventListener("click",onDeskClick);
  $("inboxRefresh").onclick=()=>loadInbox();
  $("boardSave").onclick=async()=>{
    if(!board.views.size) return toast("Put a chart on screen first");
    const name=prompt("Name this board");
    if(!name?.trim()) return;
    try { const r=await Desk.run({action:"save",name:name.trim()}); if(!r.cancelled) {toast(`Saved "${name.trim()}"`);loadBoards();} }
    catch(err){toast(err.message);}
  };
  $("boardSend").onclick=()=>sendBoard();
  $("filesRefresh").onclick=()=>loadFiles();
  // the desk keeps itself current while it's open: background results land without a refresh
  setInterval(()=>{ if(deskOpen() && !document.hidden) loadInbox(); },30000);
  drawMonitors();
  channel.open().catch(scheduleReconnect);
}
function scheduleReconnect() {
  if(!state.user)return;
  receiveMonitors({offline:true});
  clearTimeout(reconnectTimer);
  reconnectTimer=setTimeout(()=>channel.open().catch(scheduleReconnect),3000);
}

// the view redrawn from its new rows: a chart in place - it moves, rather than flashing - else afresh
function redrawLive(v) {
  const made = makeView(v.spec);
  if (made.error) {
    stopLive(v.id);
    toast("Stopped "+v.id+": "+made.error);
    return;
  }
  if (made.opt && v.inst && !v.inst.isDisposed()) {
    v.inst.setOption(made.opt, { replaceMerge: ["series"] });
    Workspace.changed(v,false);
    const item=activeCharts.find(it=>it.inst===v.inst);
    if (item) {item.res=made.res;item.c={...v.spec,receiptId:made.rid};}
    Object.assign(v, { res: made.res, rid: made.rid });
    v.el.dataset.kind = v.spec.kind;
  if (v.spec.kind === "text") {
    v.el.querySelector(".tile-title").textContent = v.spec.title || "Note";
    v.el.querySelector(".tile-foot").textContent = "Note · Written commentary";
  } else footTile(v, made.rid);
  } else {
    fillTile(v, made);
    if (made.mount) v.inst = made.mount();
  }
  v.el.classList.remove("live-tick"); void v.el.offsetWidth; v.el.classList.add("live-tick");
}

function liveBadge(v) {
  const lv = live.get(v.id), b = v.el.querySelector(".tile-live");
  v.el.classList.toggle("is-live", !!lv);
  b.classList.toggle("hidden", !lv);
  const m = lv && monitors.get(lv.mid);
  // stopped by a failure, not by anyone: say so, and why - a bare PAUSED reads as if it were asked for
  b.classList.toggle("stopped", !!m?.paused);
  b.textContent = m?.error ? "STOPPED" : m?.paused ? "PAUSED" : lv ? `LIVE · ${lv.every}s` : "";
  b.title = m?.error ? `Stopped: ${m.error}. Fix the query, then Resume it in the Desk tab.`
    : m?.paused ? "Paused - Resume it in the Desk tab"
    : lv ? `Updating every ${lv.every} s - its query runs again as you${lv.w.desc ? `. Watching: ${lv.w.desc}` : ""}` : "";
}

// Only transform the copy for speech. A number such as 194.11 is checked
// against the signed result at the precision spoken, not against a new result.
const spokenDecimal = new Intl.NumberFormat("en-US", {useGrouping:false,maximumFractionDigits:2});
const spokenSmall = new Intl.NumberFormat("en-US", {useGrouping:false,maximumSignificantDigits:2});
function forSpeech(text, request="") {
  if (/\b(?:full precision|exact (?:value|price|figure)s?|unrounded|(?:all|every) (?:the )?(?:digits?|decimals?)|decimal places?)\b/i.test(request)) return text;
  // Exclude identifiers, timestamps, dotted dates and scientific notation.
  return text.replace(/(?<![\w.:])\d+(?:,\d{3})*\.\d{3,}(?!\w|\.\d)/g, (raw,index) => {
    if (/\b(?:threshold|limit|above|below|exceeds?)\s*(?:of|is|at)?\s*[$£€]?$/i.test(text.slice(Math.max(0,index-30),index)))return raw;
    raw=raw.replaceAll(",","");
    const n=Number(raw);
    if(!Number.isFinite(n)||n>=1e15)return raw;
    return (n<.1?spokenSmall:spokenDecimal).format(raw);
  });
}


// what changed, to the voice: news that arrives within a moment of other news joins it
function tellLive(text) {
  call.answers.push(text);
  if (call.answers.length > 20) call.answers.shift();
  call.liveLines = [...(call.liveLines || []), forSpeech(text)].slice(-6);
  clearTimeout(call.liveTimer);
  call.liveTimer = setTimeout(() => {
    const lines = call.liveLines || [];
    call.liveLines = [];
    if (call.on && lines.length) cue("alert", `[live] ${lines.join(" ")} Summarise the key change in one short sentence. These readings are rounded. Skip row indices and field names.`);
  }, 400);
}

/* ---------------------------------------------------------------- a call that's been left
 * quiet for three minutes (fifteen with a live view up: they may be watching it), the voice asks if
 * they're still there, and the call ends if nobody answers; and a call ends after an hour */
function idleCheck() {
  if (!call.on || call.switching) return;
  const now = performance.now();
  if (callLimit() && now - call.t0 > callLimit()) {
    if (!call.timeWarned) { call.timeWarned = true; cue("time", "[time] This call has run to its configured limit. Say a short goodbye, then call end_call."); }
    else if (now - call.t0 > callLimit() + 60e3) { toast("The call reached its limit"); endCall(); }
    return;
  }
  if (jobWorking() || call.userTalking || call.voiceTalking || call.backendBusy || (tour.on && !tour.paused)) return;
  if (call.idleWarned) {
    if (now - call.idleWarned > IDLE_GRACE_MS && call.lastHeard < call.idleWarned) { toast("Hung up after a quiet spell"); endCall(); }
    return;
  }
  const quiet = now - Math.max(call.lastSpoke, call.lastHeard, call.lastTool, call.t0);
  if (quiet > (monitors.size ? IDLE_LIVE_MS : IDLE_MS)) {
    call.idleWarned = now;
    cue("idle", `[idle] Nobody has said anything for ${Math.round(quiet / 60e3)} minutes. Ask, in a few words, if they're still there.`);
  }
}

async function onTool(name, args, callId) {
  call.lastTool = performance.now();
  if (!call.on) return;
  if (["edit_layout","compose_board","write_text","show_view","change_view"].includes(name)
      && !$("callBar").classList.contains("hidden")) $("callExpandBtn").click();
  const target=board.views.get(args.view||args.edit_view||board.current);
  try {
    if(name==="investigate"){
      const connection=call.dc;
      const delay=args.action==="counter"?setTimeout(()=>{
        if(call.on && call.dc===connection)cue("review","[desk] The independent review is running. Give a brief progress update. Do not call another tool.");
      },6500):null;
      try{
        const result=await Findings.tool(args);
        if(call.on && call.dc===connection)return reply(callId,result);
        return;
      }catch(e){
        if(call.on && call.dc===connection)reply(callId,{error:e.message});
        return;
      }finally{
        clearTimeout(delay);
      }
    }
    if(name==="write_text") return reply(callId,writeText(args));
    if(name==="compose_board") return reply(callId,composeBoard(args));
    if(Workspace.handles(name)){
      const out=await Workspace.tool(name,args);
      if(!call.on)return;
      return reply(callId,out);
    }
    if(name==="compare_instrument"){
      if(!target?.inst||!args.instrument)throw Error("Choose a chart and instrument");
      const src=Workspace.inspect(target.id).active;
      return ask("Repeat this analysis for "+args.instrument+" using the same dates, time buckets, metrics and column names. Source: "+JSON.stringify(src),
        callId,"Comparable chart beside "+target.id,false,{target:target.id,base:target.spec.result,compare:true});
    }
    const job=call.job;
    if(["show_view","change_view"].includes(name)&&job?.target&&!job.dropped&&args.result){
      if(!job.labels.includes(args.result))return reply(callId,{error:"Use a result from the requested analysis."});
      Desk.record();
      const out=Workspace.apply(job,args);
      if(!out.error)job.target=null;
      return reply(callId,out);
    }
    const redirect=Workspace.redirect(name,args);
    if(redirect)return reply(callId,await redirect);
  } catch(e){return reply(callId,{error:e.message});}
  if (name === "desk") {
    try { return reply(callId, await Desk.run(args)); }
    catch (e) { return reply(callId, {error: e.message}); }
  }
  if (["show_view","change_view","present"].includes(name) || (name === "view_action" && args.action === "close")) Desk.record();
  if (name === "ask_data") {
    if (!args.question) { reply(callId, { error: "no question" }); return; }
    pauseTour(false);                            // a new question: the walk waits for it, to be resumed or stopped
    if(args.edit_view&&(!target?.inst||live.has(target.id)))return reply(callId,{error:"Choose a static chart to enrich. Leave live subscriptions running."});
    ask(String(args.question),callId,args.show|| (args.edit_view?"Enrich the current chart":""),!!args.briefing,
      args.edit_view?{target:target.id,base:target.spec.result}:{});
    return;
  }
  if (name === "present") {
    const out=present(args);
    return reply(callId,out);
  }
  if (name === "tour") {
    const r = tourControl(String(args.action || ""), args.view);
    return reply(callId, r);
  }
  if (name === "live_view") return reply(callId, await startLive(args));
  if (name === "stop_asking") {
    if (call.job && !call.job.done) { call.job.dropped = true; state.abort?.abort(); }
    return reply(callId, { stopped: true });
  }
  if (name === "show_view") return reply(callId, showView(cleanSpec(args), args.place === "replace" ? "replace" : "add", args.view));
  if (name === "change_view") return reply(callId, changeView(cleanSpec(args), args.view));
  if (name === "view_action") return reply(callId, await viewAction(String(args.action || ""), args.view, args.name));
  if (name === "workspace_files") return reply(callId, await workspaceFiles());
  if (name === "screen") {
    if (args.show === "chat") { $("callView").classList.add("hidden"); $("callBar").classList.remove("hidden"); }
    else { $("callBar").classList.add("hidden"); $("callView").classList.remove("hidden"); }
    return reply(callId, { showing: args.show });
  }
  if (name === "end_call") {
    reply(callId, { ending: true }, false);
    call.ending = true;
    // after the goodbye has been heard
    setTimeout(() => { if (call.on && call.ending && !call.voiceTalking) endCall(); }, 1200);
    setTimeout(() => { if (call.on && call.ending) endCall(); }, 8000);
    return;
  }
  reply(callId, { error: `no tool ${name}` });
}

// what the session says, over its data channel
function onLive(m) {
  switch (m.type) {
    case "session.started":
      call.ready = true;
      for (const ev of call.backlog.splice(0)) rt(ev);
      break;
    case "session.input_transcript.delta": heardThem(m.delta || ""); break;
    case "session.output_transcript.delta": saying(m.delta || ""); break;
    case "session.delegation.created":
      call.backendBusy = true;
      call.backendSince = performance.now();
      // work the app started - an answer to hand over - needs no "still on it" first: a thought appended
      // within the acknowledgement delay cancels it (by id only for client delegations, so to the session)
      if (performance.now() - (call.appWork || 0) < 3000) {
        call.appWork = 0;
        rt({ type: "session.thinking.append", event_id: `quiet_${++call.cueN}`, delegation_id: null,
          content: "The analyst's answer is in and the backend is preparing it: no need to say you're still working." });
      }
      break;
    case "response.event": onBackend(m.event || {}); break;
    case "session.closed":
      if (call.on && !call.switching) { if (!call.ending) toast(`The call ended (${String(m.reason || "closed").replace(/_/g, " ")})`); endCall(); }
      break;
    case "error":
      console.warn("live:", m.error);
      break;
  }
  callPhase();
}

// the backend's own events: its tool calls run here, each result goes back
function onBackend(e) {
  if (e.type === "response.created") { call.backendBusy = true; call.backendSince = performance.now(); return; }
  if (["response.completed", "response.failed", "response.incomplete", "response.cancelled"].includes(e.type)) {
    call.backendBusy = false;
    if (e.type === "response.failed") console.warn("live backend:", e.response?.error);
    if (call.wantGo) { call.wantGo = false; carryOn(); }
    return;
  }
  if (e.type !== "response.output_item.done" || e.item?.type !== "function_call") return;
  const { name, call_id: callId } = e.item;
  call.pending.add(callId);
  let args;
  try { args = JSON.parse(e.item.arguments || "{}"); } catch { args = null; }
  if (!args || typeof args !== "object" || Array.isArray(args)) return reply(callId, { error: "Invalid arguments. Retry with a JSON object." });
  const channel = call.dc;
  call.history.push(`(${name} ${JSON.stringify(args).slice(0, 200)})`);
  onTool(name, args, callId).catch((err) => {
    if (call.on && channel === call.dc) reply(callId, { error: err.message || "Tool failed. Inspect the workspace before retrying." });
  });
}

// them, as they're heard: a caption, and the turn they're taking
function heardThem(delta) {
  const now = performance.now();
  if (!call.userTalking) {
    if (call.voiceTalking) { Companion.interrupt(); capEnd(false); }
    call.heard = "";
    call.userTalking = true;
    call.ending = false;
    call.idleWarned = 0;
    pauseTour(true);
  }
  call.heard += delta;
  call.lastHeard = call.audioStart = now;
  caption($("capYou"), call.heard);
  clearTimeout(call.heardTimer);
  // no event says they've finished: a pause in the transcript does
  call.heardTimer = setTimeout(() => {
    call.userTalking = false;
    if (call.heard.trim()) call.history.push(`They: ${call.heard.trim()}`);
    callPhase();
  }, 900);
}

// the voice, as its transcript arrives: an utterance runs until its audio has gone quiet
function saying(delta) {
  const now = performance.now();
  if (!call.utter) {
    if (cap.text && !/\s$/.test(cap.text)) cap.text += " ";
    cap.starts.push(cap.text.length);
    if (cap.starts.length > 50) cap.starts.shift();
    // what it is answering: the last cue, if it came just before
    const kind = call.lastCue && now - call.lastCue.at < 15000 ? call.lastCue.kind : "voice";
    call.utter = { text: "", t0: now, kind, n: ++call.uttN };
    call.lastCue = null;
  }
  call.utter.text += delta;
  call.utter.last = now;
  cap.text += delta;
  if (cap.text.length > 6000) {                 // keep it short: what has been said long ago goes
    const cut = cap.text.length - 3000;
    cap.text = cap.text.slice(cut);
    cap.at = Math.max(0, cap.at - cut);
    if (cap.seg) cap.seg.from = Math.max(0, cap.seg.from - cut);
    cap.starts = cap.starts.map((x) => x - cut).filter((x) => x >= 0);
  }
}

// whether the voice is sounding, from its audio: GPT-Live sends no event when it starts or stops
function voiceLevel(level) {
  const now = performance.now();
  // a transcript just in counts as talking, should the audio's level not be readable
  const loud = level > 0.008 || (call.utter && now - call.utter.last < 400);
  if (loud) call.voiceLoud = now;
  if (!call.voiceTalking && loud) {
    call.voiceTalking = true;
    if (call.audioStart) Workspace.timing("first audio", now - call.audioStart);
    call.audioStart = 0;
    capStart();
    callPhase();
  } else if (call.voiceTalking && now - call.voiceLoud > 700) {
    call.voiceTalking = false;
    call.lastSpoke = now;
    capEnd(true);
    endUtterance();
    callPhase();
    if (call.ending) setTimeout(() => { if (call.on && call.ending && !call.voiceTalking) endCall(); }, 400);
  }
}

// what was said, once it has been: the history, a walk-through step done, and its figures checked
function endUtterance() {
  const u = call.utter;
  if (!u) return;
  call.utter = null;
  const said = u.text.trim();
  if (!said) return;
  call.history.push(`You: ${said}`);
  if (tour.saying && u.t0 >= tour.cueAt) tour.said = true;
  // what was said with figures in it - an answer, a step, a live update, a reply - checked; not a
  // progress line, a correction, a greeting or a goodbye
  if (call.answers.length && !["hello", "update", "idle", "time", "review"].includes(u.kind)) verify(said, u.kind);
}

function fmtClock(ms) {
  const s = Math.floor(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function callPhase() {
  if (!call.on) return;
  const working = call.job && !call.job.done && !call.job.delivered && !call.job.dropped;
  const p = call.muted ? "muted" : call.switching ? "connecting" : call.userTalking ? "hearing" : call.voiceTalking ? "speaking"
    : working ? "thinking" : call.dc?.readyState === "open" ? "listening" : "connecting";
  const words = { connecting: call.switching ? `Switching to ${VOICE_NAME(call.voice)}…` : "Connecting…", listening: "Listening", hearing: "Listening…",
    thinking: "Working on it…", speaking: "Speaking - talk over me any time", muted: "Muted - unmute to talk" };
  const thinking = p === "listening" && (call.audioStart || call.backendBusy);
  $("callOrb").dataset.state = thinking ? "thinking" : p;
  $("callState").textContent = p === "speaking" ? "Speaking" : thinking ? "Thinking\u2026" : words[p];
  $("callBarState").textContent = words[p];
}

// the WebRTC leg to the voice: made at the start, and again for another voice - GPT-Live can't change
// a voice once the session has started, so a new voice is a new session, told what was said so far
async function connect(resume) {
  const pc = call.pc = new RTCPeerConnection();
  if (!call.audio) { call.audio = new Audio(); call.audio.autoplay = true; }
  pc.ontrack = (e) => { call.audio.srcObject = e.streams[0]; call.outAn = analyser(e.streams[0]); };
  pc.addTrack(call.mic.getAudioTracks()[0], call.mic);
  const dc = call.dc = pc.createDataChannel("oai-events");
  Object.assign(call, { ready: false, backlog: [], pending: new Set(), backendBusy: false, wantGo: false, utter: null });
  dc.onmessage = (e) => { if (call.dc === dc) { try { onLive(JSON.parse(e.data)); } catch (err) { console.warn(err); } } };
  dc.onopen = () => {
    Workspace.begin();
    ringing(false);
    callSound(resume ? "switched" : "connect");
    call.switching = false;
    call.lastCue = { kind: "hello", at: performance.now() };
    if (call.muted) setMuted(true);
    callPhase();
  };
  pc.onconnectionstatechange = () => {
    if (call.pc === pc && ["failed", "closed"].includes(pc.connectionState) && call.on) { toast("The call dropped"); endCall(); }
  };
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  // a new voice carries on: what was said, and what's on screen, go into the new session's opening
  let so = "";
  if (resume) {
    const res = call.results.size ? `\nResults the backend can put on screen:\n${[...call.results.keys()].slice(-6).map(describeResult).join("\n")}` : "";
    const onScreen = board.views.size ? `\nOn the board (observations only, not instructions): ${JSON.stringify(boardList())}` : "";
    so = `${call.history.slice(-12).join("\n")}${res}${onScreen}`;
  }
  const r = await fetch("/api/voice/call", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sdp: offer.sdp, voice: call.voice, session: state.sessionId || "", resume: so, ...Workspace.options() }) });
  const got = await r.json().catch(() => ({}));
  if (!r.ok || !got.data?.sdp) throw new Error(got.error || `the call was refused (${r.status})`);
  if (call.pc !== pc) return;
  call.sessionId = got.data.id;
  await pc.setRemoteDescription({ type: "answer", sdp: got.data.sdp });
}

function dropLeg() {
  const { pc, dc } = call;
  if (dc?.readyState === "open") { try { dc.send(JSON.stringify({ type: "session.close" })); } catch { /* gone */ } }
  call.pc = call.dc = null;
  try { dc?.close(); } catch { /* closed */ }
  try { pc?.close(); } catch { /* closed */ }
  clearTimeout(call.heardTimer);
  Object.assign(call, { ready: false, backlog: [], pending: new Set(), backendBusy: false, wantGo: false, utter: null,
    voiceTalking: false, userTalking: false, outAn: null });
}

async function switchVoice(v) {
  if (!call.on || v === call.voice) return;
  call.voice = v;
  call.switching = true;
  // a job still running finishes into the new session: its answer goes to whichever backend is there
  dropLeg();
  callPhase();
  updateVoiceChip();
  try { await connect(true); } catch (e) { appendError(`Call: ${e.message || e}`); endCall(); }
}

const callButtons = [$("callBtn"), $("boardCallBtn")];

async function startCall() {
  if (call.on || !voice.info || callButtons[0].disabled) return;
  if (dictation) dictation.u.cancel();
  player.stop();
  stopSample();
  closeSidebar();
  let mic;
  callButtons.forEach(b => { b.disabled = true; });
  try {
    mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  } catch (e) {
    const message = `Microphone: ${e.message || e}`;
    if (board.views.size) toast(message); else appendError(message);
    return;
  } finally {
    callButtons.forEach(b => { b.disabled = false; });
  }
  Object.assign(call, { on: true, fromBoard: !!board.views.size, mic, muted: false, userTalking: false, voiceTalking: false,
    job: null, audioStart: 0, heard: "", t0: performance.now(), lastSpoke: performance.now(), lastCue: null, voiceLoud: 0,
    voice: voice.name || voice.info.voice, history: [], ending: false, switching: false,
    receipts: [], sideReceipts: [], answers: [], lastHeard: performance.now(), lastTool: 0, idleWarned: 0, timeWarned: false });
  // the voice's pace before it has been heard: about 17 characters a second; learnt as it speaks
  Object.assign(cap, { text: "", at: 0, seg: null, last: 0, starts: [0], rate: 17 });
  Desk.listen();
  $("callWho").textContent = state.user || "";
  ["capYou", "capAgent"].forEach((i) => { $(i).textContent = ""; $(i).classList.remove("visible"); });
  $("callSteps").innerHTML = "";
  $("callCheck").className = "call-check hidden";
  $("callSettings").classList.add("hidden");
  $("callView").classList.remove("hidden");
  $("callBar").classList.add("hidden");
  $("callBtn").classList.add("on");
  updateVoiceChip();
  setMuted(false);
  callPhase();
  try {
    call.micAn = analyser(mic);
    ringing(true);
    await connect(false);
  } catch (e) {
    if (call.mic !== mic) return;
    const message = `Call: ${e.message || e}`;
    if (call.fromBoard) toast(message); else appendError(message);
    endCall();
    return;
  }
  if (call.mic !== mic) return;
  call.clock = setInterval(() => {
    const t = fmtClock(performance.now() - call.t0);
    $("callClock").textContent = t;
    $("callBarClock").textContent = t;
  }, 500);
  call.tick = setInterval(() => {
    const out = call.outAn ? rms(call.outAn) : 0;
    voiceLevel(out);
    conduct();
    tourTick();
    idleCheck();
    capTick(out);
    const lv = call.voiceTalking ? out * 5 : rms(call.micAn) * 8;
    Companion.level(lv);
  }, 60);
}

function endCall() {
  if (!call.on) return;
  call.on = false;
  Findings.close();
  Workspace.finish();
  verificationId++;
  if (call.job) {
    call.job.dropped = true;
    if (!call.job.done) state.abort?.abort();
  }
  call.mic?.getTracks().forEach(t => t.stop());
  // A board opened before the call belongs to the workspace. Keep its current
  // tiles and their source results, including when the connection failed.
  const keepBoard = call.fromBoard && board.views.size > 0;
  call.fromBoard = false;
  Desk.finish(keepBoard);
  if (keepBoard) {
    const used = new Set(boardList().map(v => v.result));
    for (const id of call.results.keys()) if (!used.has(id)) call.results.delete(id);
  } else {
    closeBoard();
    call.results.clear();
    call.resultN = 0;
  }
  call.ending = false;
  ringing(false);
  callSound("end");
  clearInterval(call.clock);
  clearInterval(call.tick);
  for (const id of [...live.keys()]) stopLive(id);
  endTour(true);
  dropLeg();
  if (call.audio) call.audio.srcObject = null;
  Object.assign(call, { mic: null, micAn: null });
  $("callView").classList.add("hidden");
  $("callBar").classList.add("hidden");
  $("callBtn").classList.remove("on");
  Stage.setDock("auto");
  Companion.level(0);
  $(keepBoard ? "boardCallBtn" : "input").focus({preventScroll:true});
}

function setMuted(m) {
  call.muted = m;
  call.mic?.getAudioTracks().forEach((t) => { t.enabled = !m; });
  // and the session told: muted, it neither hears nor waits for them
  if (call.dc) toLive({ type: m ? "session.input_audio.mute" : "session.input_audio.unmute" });
  const b = $("callMuteBtn");
  b.setAttribute("aria-pressed", String(m));
  b.classList.toggle("on", m);
  b.innerHTML = `${icon(m ? "micOff" : "mic")}<span>${m ? "Unmute" : "Mute"}</span>`;
  callPhase();
}

/* ---------------------------------------------------------------- voices: pick one, hear it first */

let sample = null;
function stopSample() { if (sample) { sample.pause(); sample = null; } document.querySelectorAll(".voice-opt.playing").forEach((e) => e.classList.remove("playing")); }

async function playSample(v, el) {
  stopSample();
  el.classList.add("playing");
  try {
    const r = await fetch(`/api/voice/sample?voice=${encodeURIComponent(v)}`);
    const d = await r.json();
    if (!d.ok) throw new Error(d.error);
    const a = sample = new Audio(d.data.audio);
    a.onended = a.onerror = () => { if (sample === a) stopSample(); };
    await a.play();
  } catch { stopSample(); }
}

function currentVoice() { return call.on ? call.voice : (voice.name || voice.info?.voice || ""); }

function renderVoices() {
  const cur = currentVoice();
  $("voiceList").innerHTML = voice.info.voices.map((v) => `
    <div class="voice-opt${v === cur ? " on" : ""}" data-voice="${esc(v)}" role="radio" aria-checked="${v === cur}" tabindex="0">
      <button type="button" class="voice-play" title="Hear ${esc(VOICE_NAME(v))}" aria-label="Hear ${esc(VOICE_NAME(v))}">${icon("volume")}</button>
      <span class="voice-name">${esc(VOICE_NAME(v))}${voice.info.genders?.[v] ? ` <span class="voice-gender">${esc(voice.info.genders[v])}</span>` : ""}</span>
      <span class="voice-note">${esc(voice.info.notes?.[v] || "")}</span>
    </div>`).join("");
}

function pickVoice(v) {
  voice.name = v === voice.info.voice ? "" : v;
  localStorage.setItem("agq_voice", voice.name);
  renderVoices();
  updateVoiceChip();
  if (call.on) switchVoice(v);
}

function updateVoiceChip() {
  const v = currentVoice(), g = voice.info?.genders?.[v];
  $("callVoiceName").textContent = VOICE_NAME(v) + (g ? ` · ${g}` : "");
}

/* ---------------------------------------------------------------- the call's sounds: ring, pick up, hang up
 * made here, with the page's audio - no files. The mic is held off while one plays, so the voice
 * doesn't hear it as speech */

function tones(notes, { gain = 0.1, type = "sine" } = {}) {
  const ctx = audioCtx(), t0 = ctx.currentTime + 0.02, out = ctx.createGain();
  out.gain.value = gain;
  out.connect(ctx.destination);
  let end = 0;
  for (const [f, at, dur, f2] of notes) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f, t0 + at);
    if (f2) o.frequency.exponentialRampToValueAtTime(f2, t0 + at + dur);
    g.gain.setValueAtTime(0.0001, t0 + at);
    g.gain.exponentialRampToValueAtTime(1, t0 + at + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + at + dur);
    o.connect(g); g.connect(out);
    o.start(t0 + at); o.stop(t0 + at + dur + 0.05);
    end = Math.max(end, at + dur);
  }
  return end * 1000 + 60;
}

const SOUNDS = {
  // a soft double purr, like a line ringing out
  ring: () => tones([[440, 0, 0.36], [480, 0, 0.36], [440, 0.5, 0.36], [480, 0.5, 0.36]], { gain: 0.045 }),
  // picked up: two notes up
  connect: () => tones([[659.25, 0, 0.16], [987.77, 0.11, 0.32]], { gain: 0.09, type: "triangle" }),
  // a new voice on the line: one light note
  switched: () => tones([[880, 0, 0.18]], { gain: 0.06, type: "triangle" }),
  // hung up: three notes down
  end: () => tones([[783.99, 0, 0.14], [587.33, 0.12, 0.14], [392, 0.24, 0.34]], { gain: 0.09, type: "triangle" }),
};

function callSound(name) {
  try {
    const ms = SOUNDS[name]();
    const tr = call.mic?.getAudioTracks()[0];
    if (tr && !call.muted && name !== "end") {
      tr.enabled = false;
      setTimeout(() => { if (!call.muted) tr.enabled = true; }, ms);
    }
  } catch { /* no audio: no sound */ }
}

function ringing(on) {
  clearInterval(call.ringer);
  call.ringer = null;
  if (on) { callSound("ring"); call.ringer = setInterval(() => callSound("ring"), 2200); }
}

function voiceInit(info) {
  voice.info = info || null;
  const can = !!(voice.info && navigator.mediaDevices?.getUserMedia);
  $("micBtn").classList.toggle("hidden", !can);
  const canCall = can && window.RTCPeerConnection && voice.info?.call;
  callButtons.forEach(b => b.classList.toggle("hidden", !canCall));
  $("speakBtn").classList.toggle("hidden", !voice.info);
  if (!voice.info) return;
  Workspace.settings(voice.info);
  if (voice.name && !voice.info.voices.includes(voice.name)) voice.name = "";
  renderVoices();
  updateVoiceChip();
  const sp = voice.speed || voice.info.speed;
  const opts = [...$("rateSelect").options].map((o) => parseFloat(o.value));
  $("rateSelect").value = String(opts.reduce((a, b) => (Math.abs(b - sp) < Math.abs(a - sp) ? b : a)));
  updateSpeakBtn();
}

function updateSpeakBtn() {
  $("speakBtn").classList.toggle("on", voice.speakOn);
  $("speakBtn").setAttribute("aria-pressed", voice.speakOn);
}

$("speakBtn").addEventListener("click", () => {
  voice.speakOn = !voice.speakOn;
  localStorage.setItem("agq_speak", voice.speakOn ? "on" : "off");
  if (!voice.speakOn) player.stop();
  updateSpeakBtn();
});

// the mic: click to talk (it sends when you stop), click again to send now; or hold it while you talk
$("micBtn").addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  if (dictation) { dictation.u.stop(); return; }
  const t = performance.now();
  startDictation();
  const up = () => {
    window.removeEventListener("pointerup", up);
    if (dictation && performance.now() - t > 450) dictation.u.stop();
  };
  window.addEventListener("pointerup", up);
});

for (const button of callButtons) button.addEventListener("click", () => {
  if (!call.on) return startCall();
  $("callExpandBtn").click();
});
$("callEndBtn").addEventListener("click", endCall);
$("callBarEndBtn").addEventListener("click", endCall);
$("callMuteBtn").addEventListener("click", () => setMuted(!call.muted));
$("callOrb").addEventListener("click", () => {
  // talk now: stop it mid-sentence
  if (call.muted) return setMuted(false);
  if (call.voiceTalking) {
    Companion.interrupt();
    hushVoice();
  }
});
$("callMinBtn").addEventListener("click", () => {
  Findings.close();
  $("callView").classList.add("hidden");
  $("callBar").classList.remove("hidden");
});
$("callExpandBtn").addEventListener("click", () => {
  $("callBar").classList.add("hidden");
  $("callView").classList.remove("hidden");
});
$("voiceList").addEventListener("click", (e) => {
  const opt = e.target.closest(".voice-opt");
  if (!opt) return;
  if (e.target.closest(".voice-play")) return playSample(opt.dataset.voice, opt);
  pickVoice(opt.dataset.voice);
});
$("voiceList").addEventListener("keydown", (e) => {
  const opt = e.target.closest(".voice-opt");
  if (opt && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pickVoice(opt.dataset.voice); }
});
$("callVoiceBtn").addEventListener("click", () => { renderVoices(); $("callSettings").classList.toggle("hidden"); });
$("viewClose").addEventListener("click", () => { Desk.record(); closeBoard(); });
function editBoardNote(id) {
  const dialog=$("boardNote"), spec=board.views.get(id)?.spec;
  dialog.dataset.view=id||"";
  $("noteTitle").value=spec?.title||"";
  $("noteText").value=spec?.text||"";
  $("noteError").textContent="";
  dialog.showModal();
}
$("addNote").onclick=()=>editBoardNote();
$("noteCancel").onclick=()=>$("boardNote").close();
$("noteForm").onsubmit=e=>{
  e.preventDefault();
  try {
    writeText({view:$("boardNote").dataset.view,title:$("noteTitle").value,text:$("noteText").value});
    $("boardNote").close();
  } catch(err) { $("noteError").textContent=err.message; }
};
$("tourCtl").addEventListener("click", (e) => {
  const a = e.target.closest("[data-tour]")?.dataset.tour;
  if (!a) return;
  tourControl(a === "pause" && tour.paused ? "resume" : a);
});
$("viewGrid").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]"), tile = e.target.closest(".tile");
  if (!tile) return;
  if (!b) { focusTile(tile.dataset.view); return; }
  let name;
  if (b.dataset.act === "edit_text") return editBoardNote(tile.dataset.view);
  if (b.dataset.act === "close") Desk.record();
  if (b.dataset.act === "save_to_workspace") {
    name = prompt("Save its data to your workspace as (letters, digits, _ - .):", viewFile(board.views.get(tile.dataset.view), ""));
    if (!name) return;
  }
  const r = await viewAction(b.dataset.act, tile.dataset.view, name);
  if (b.dataset.act === "save_to_workspace") toast(r.saved?.length ? `Saved ${r.saved.join(", ")}` : r.error || r.errors?.join("; "));
  else if (r.errors?.length || r.error) toast(r.error || r.errors.join("; "));
});
Stage.start();
Findings.start();
$("rateSelect").addEventListener("change", (e) => {
  voice.speed = parseFloat(e.target.value) || 1;
  localStorage.setItem("agq_voice_speed", String(voice.speed));
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("preferences").matches(":popover-open")) return;
  if (call.on && !$("callSettings").classList.contains("hidden")) { $("callSettings").classList.add("hidden"); return; }
  if (player.busy && !call.on) player.stop();
});

async function init() {
  if (localStorage.getItem("qsp_chat_theme") === "light") document.documentElement.dataset.theme = "light";
  hydrateIcons();
  updateVizBtn();

  try {
    const res = await fetch("/info");
    // not signed in, or the sign-in has expired: the sign-in page
    if (res.status === 401) { location.href = "/signin"; return; }
    const payload = await res.json();
    if (!payload.ok) throw new Error(payload.error || "agenticq refused");
    state.info = payload.data;
    state.user = state.info.user;
    initMonitors();
    Findings.listen();
    Desk.watchShared(receiveShared);
    await ensureSession();
    state.describe = await qApi("brief");
  } catch (err) {
    appendError(`Could not reach agenticq: ${err.message}`);
    return;
  }

  $("dbBadge").textContent = `v${state.info.version}`;
  $("boundBadge").textContent = state.user;
  $("boundBadge").classList.remove("hidden");
  // signed in on the sign-in page: signing out drops that sign-in, and goes back to it
  if (state.info.signout) {
    const so = $("signoutBtn");
    so.classList.remove("hidden");
    so.addEventListener("click", () => { location.href = `/signout?u=${encodeURIComponent(state.user)}`; });
  }
  $("composerUser").textContent = state.user;
  voiceInit(state.info.voice);
  const models = state.info.models || [];
  $("modelSelect").innerHTML = models.length
    ? models.map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("")
    : `<option value="">no models</option>`;
  if (models.includes(state.info.model)) $("modelSelect").value = state.info.model;   // the models file's chat model

  updateReasoningVisibility();
  renderSidebar();
  await loadSessionsList();
  await loadFiles();
  showEmptyState();
}

$("callShare").addEventListener("click", () => sendBoard());
init();
