"""Static dashboard served at / by the OpenAI-compatible gateway.

Self-contained: no external fonts, scripts, or assets, so it works offline.
All dynamic text is inserted with textContent, never innerHTML.
"""

DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hybrid AI Automation</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%234f46e5'/%3E%3Cpath d='M38 8 20 36h11l-5 20 18-28H33z' fill='%23fbbf24'/%3E%3C/svg%3E">
<style>
  :root {
    --bg: #0b1020; --card: #131a2e; --card2: #18213a; --line: #263252;
    --text: #e8edf9; --muted: #8b98b8; --accent: #7c8cff; --good: #34d399;
    --warn: #fbbf24; --bad: #f87171; --radius: 16px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    min-height: 100vh; color: var(--text);
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background:
      radial-gradient(900px 500px at 12% -10%, rgba(99,102,241,.28), transparent 60%),
      radial-gradient(800px 500px at 100% 0%, rgba(124,58,237,.20), transparent 55%),
      var(--bg);
  }
  .wrap { max-width: 980px; margin: 0 auto; padding: 28px 20px 40px; }
  header { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  .brand { display: flex; align-items: center; gap: 14px; }
  .logo {
    width: 52px; height: 52px; border-radius: 14px; display: grid; place-items: center;
    background: linear-gradient(145deg, #4f46e5, #7c3aed);
    box-shadow: 0 10px 30px rgba(79,70,229,.45); font-size: 26px;
  }
  h1 { font-size: 22px; margin: 0; letter-spacing: .2px; }
  .sub { color: var(--muted); font-size: 13px; margin-top: 3px; }
  .pill {
    padding: 8px 14px; border-radius: 999px; font-size: 13px; font-weight: 600;
    border: 1px solid var(--line); background: var(--card); color: var(--muted);
    display: inline-flex; align-items: center; gap: 8px;
  }
  .pill::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--muted); }
  .pill.good { color: var(--good); border-color: rgba(52,211,153,.35); }
  .pill.good::before { background: var(--good); box-shadow: 0 0 10px rgba(52,211,153,.8); }
  .pill.warn { color: var(--warn); border-color: rgba(251,191,36,.35); }
  .pill.warn::before { background: var(--warn); }
  .pill.bad { color: var(--bad); border-color: rgba(248,113,113,.35); }
  .pill.bad::before { background: var(--bad); }
  .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 22px 0 12px; }
  @media (max-width: 760px) { .grid { grid-template-columns: repeat(2, 1fr); } }
  .card {
    background: linear-gradient(180deg, rgba(255,255,255,.02), transparent), var(--card);
    border: 1px solid var(--line); border-radius: var(--radius); padding: 16px;
  }
  .card .label { display: block; color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .7px; }
  .card strong { display: block; margin-top: 7px; font-size: 16px; word-break: break-word; }
  .wide { margin-top: 12px; padding: 18px; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  h2 { font-size: 15px; margin: 0 0 12px; letter-spacing: .3px; }
  .row h2 { margin: 0; }
  .muted { color: var(--muted); font-size: 12px; }
  .chain { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; }
  .target {
    display: grid; grid-template-columns: 1fr auto; gap: 10px; align-items: center;
    padding: 11px 12px; border-radius: 12px; background: var(--card2); border: 1px solid var(--line);
  }
  .target .name { font-weight: 600; font-size: 14px; }
  .target .meta { color: var(--muted); font-size: 12px; margin-top: 3px; word-break: break-all; }
  .badge { font-size: 11px; font-weight: 700; padding: 5px 9px; border-radius: 999px; white-space: nowrap; }
  .badge.ready { background: rgba(52,211,153,.14); color: var(--good); }
  .badge.down { background: rgba(248,113,113,.14); color: var(--bad); }
  .badge.wrong { background: rgba(251,191,36,.14); color: var(--warn); }
  textarea {
    width: 100%; margin-top: 14px; resize: vertical; min-height: 76px; padding: 12px 13px;
    border-radius: 12px; border: 1px solid var(--line); background: #0d1426; color: var(--text);
    font: inherit; font-size: 14px; outline: none;
  }
  textarea:focus { border-color: var(--accent); }
  button {
    margin-top: 10px; padding: 10px 18px; border: 0; border-radius: 11px; cursor: pointer;
    font-weight: 700; font-size: 14px; color: #0b1020;
    background: linear-gradient(145deg, #a5b4fc, #7c8cff);
  }
  button:disabled { opacity: .5; cursor: default; }
  .reply {
    margin: 14px 0 0; padding: 14px; min-height: 64px; white-space: pre-wrap; word-break: break-word;
    background: #0d1426; border: 1px solid var(--line); border-radius: 12px;
    font-family: "Cascadia Code", Consolas, monospace; font-size: 13px; color: #c9d4ee;
  }
  .reply.error { color: var(--bad); }
  footer { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 18px; color: var(--muted); font-size: 12px; }
  code { color: #b9c5e8; }
  a { color: var(--accent); text-decoration: none; }
  a:hover { text-decoration: underline; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">&#9889;</div>
      <div>
        <h1>Hybrid AI Automation</h1>
        <div class="sub">Inkling 2 Mini &middot; Cloud Router &middot; automatic failover</div>
      </div>
    </div>
    <div id="pill" class="pill">starting&hellip;</div>
  </header>

  <section class="grid">
    <div class="card"><span class="label">Fixed model</span><strong id="model">&mdash;</strong></div>
    <div class="card"><span class="label">Active engine</span><strong id="active">&mdash;</strong></div>
    <div class="card"><span class="label">Ready endpoints</span><strong id="ready">&mdash;</strong></div>
    <div class="card"><span class="label">Last check</span><strong id="checked">&mdash;</strong></div>
  </section>

  <section class="card wide">
    <div class="row">
      <h2>Failover chain</h2>
      <span id="chainnote" class="muted"></span>
    </div>
    <div id="chain" class="chain"><div class="muted">First health check is running&hellip;</div></div>
  </section>

  <section class="card wide">
    <div class="row">
      <h2>Test the automation</h2>
      <span class="muted">OpenAI-compatible &middot; fixed model only</span>
    </div>
    <textarea id="prompt" rows="3">Reply in exactly 3 words.</textarea>
    <div class="row">
      <button id="send">Send</button>
      <span id="sendmeta" class="muted"></span>
    </div>
    <pre id="reply" class="reply">The reply will appear here.</pre>
  </section>

  <footer>
    <span>OpenAI base URL: <code id="baseurl"></code></span>
    <span><a href="https://github.com/codespaces" target="_blank" rel="noopener">Open Codespaces &#8599;</a></span>
  </footer>
</div>

<script>
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var base = location.origin;

  $("baseurl").textContent = base + "/v1";

  function setPill(text, cls) {
    var el = $("pill");
    el.textContent = text;
    el.className = "pill" + (cls ? " " + cls : "");
  }

  function fmtTime(ts) {
    if (!ts) return "\u2014";
    try { return new Date(ts * 1000).toLocaleTimeString(); }
    catch (e) { return "\u2014"; }
  }

  function addTarget(check) {
    var row = document.createElement("div");
    row.className = "target";
    var left = document.createElement("div");
    var name = document.createElement("div");
    name.className = "name";
    name.textContent = check.name || "endpoint";
    var meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = (check.kind ? check.kind + " \u00b7 " : "") + (check.base_url || "");
    left.appendChild(name);
    left.appendChild(meta);
    var badge = document.createElement("span");
    badge.className = "badge ";
    var detail = "";
    if (check.ok && check.model_present) {
      badge.className += "ready"; badge.textContent = "ready";
    } else if (check.ok && check.model_present === false) {
      badge.className += "wrong"; badge.textContent = "wrong model";
      detail = "reports: " + ((check.models || []).join(", ") || "none");
    } else {
      badge.className += "down"; badge.textContent = "down";
      detail = check.reason || check.error || "unreachable";
    }
    if (detail) {
      var d = document.createElement("div");
      d.className = "meta";
      d.textContent = detail;
      left.appendChild(d);
    }
    row.appendChild(left);
    row.appendChild(badge);
    $("chain").appendChild(row);
  }

  function renderHealth(h) {
    $("model").textContent = h.model || "\u2014";
    var last = h.last_check;
    if (!last) {
      setPill("starting\u2026", "");
      $("chainnote").textContent = "waiting for first probe";
      return;
    }
    var checks = last.checks || [];
    var ready = (last.ready || []).length;
    $("active").textContent = last.active || "none awake";
    $("ready").textContent = ready + " / " + checks.length;
    $("checked").textContent = fmtTime(last.checked_at);
    $("chainnote").textContent = ready ? "first ready target wins" : "no engine is reachable";
    if (last.ok) {
      setPill("engine ready", "good");
    } else if (checks.length) {
      setPill("no engine awake", "warn");
    } else {
      setPill("no endpoints configured", "bad");
    }
    $("chain").textContent = "";
    checks.forEach(addTarget);
  }

  function refresh() {
    fetch(base + "/health", { cache: "no-store" })
      .then(function (r) {
        if (r.status === 401) throw new Error("auth required: gateway API key is set");
        if (!r.ok) throw new Error("health HTTP " + r.status);
        return r.json();
      })
      .then(renderHealth)
      .catch(function (e) {
        setPill("gateway offline", "bad");
        $("chainnote").textContent = e.message;
      });
  }

  $("send").addEventListener("click", function () {
    var btn = $("send");
    var text = $("prompt").value.trim();
    if (!text) return;
    btn.disabled = true;
    $("sendmeta").textContent = "routing\u2026";
    $("reply").className = "reply";
    $("reply").textContent = "";
    fetch(base + "/v1/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: $("model").textContent,
        messages: [{ role: "user", content: text }]
      })
    })
      .then(function (r) { return r.json().then(function (j) { return { status: r.status, j: j, h: r.headers }; }); })
      .then(function (res) {
        if (res.status !== 200) {
          var msg = (res.j.error && res.j.error.message) || "request failed";
          throw new Error(msg);
        }
        var choice = (res.j.choices && res.j.choices[0]) || {};
        var content = (choice.message && choice.message.content) || "(empty reply)";
        $("reply").textContent = content;
        $("sendmeta").textContent =
          "target: " + (res.h.get("X-HGC-Target") || "?") +
          " \u00b7 attempt " + (res.h.get("X-HGC-Attempts") || "?") +
          " \u00b7 failover " + (res.h.get("X-HGC-Failover") || "?");
      })
      .catch(function (e) {
        $("reply").className = "reply error";
        $("reply").textContent = e.message;
        $("sendmeta").textContent = "";
      })
      .then(function () { btn.disabled = false; refresh(); });
  });

  refresh();
  setInterval(refresh, 5000);
})();
</script>
</body>
</html>
"""
