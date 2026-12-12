const $ = (id) => document.getElementById(id);
const usd = (v) => (v == null ? "-" : "$" + v.toLocaleString("en-US", { maximumFractionDigits: 2 }));
const pct = (v) => (v == null ? "-" : (v * 100).toFixed(1) + "%");
const signed = (v) => (v < 0 ? "-$" : "+$") + Math.abs(v).toFixed(2);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
const tone = (v) => (v < 0 ? "down" : "up");
const form = $("form");
let running = false, filled = false, page = "overview";

function fill(s) {
  form.stake.value = s.stake;
  form.max_daily.value = s.max_daily;
  form.min_edge.value = +(s.min_edge * 100).toFixed(2);
  form.late_scale.checked = s.late_scale;
}

function side(name, p, ask, edge) {
  return `<div class="card ${name === "Up" ? "up" : "down"}"><b>${name}</b>, edge ${pct(edge)}
    <div class="track"><i style="width:${(p ?? 0) * 100}%"></i>${ask == null ? "" : `<u style="left:${ask * 100}%"></u>`}</div>
    <small>Model ${pct(p)}, market ask ${ask == null ? "-" : ask.toFixed(2)}</small></div>`;
}

function chart(points, k) {
  const all = points.map((p) => p[1]).concat(k ?? []);
  const lo = Math.min(...all) - 5, hi = Math.max(...all) + 5;
  const y = (v) => 115 - ((v - lo) / (hi - lo)) * 110;
  $("line").setAttribute("points", points.map(([t, v]) => `${(t / 900) * 400},${y(v)}`).join(" "));
  $("target").style.display = k == null ? "none" : "";
  if (k != null) for (const a of ["y1", "y2"]) $("target").setAttribute(a, y(k));
}

async function refresh() {
  try {
    const s = await (await fetch("/api/status")).json();
    running = s.running;
    if (!filled) { fill(s.settings); filled = true; }
    $("mode").textContent = s.live ? "Live money" : "Paper mode";
    $("mode").className = s.live ? "down" : "";
    $("state").textContent = running ? "Bot running" : "Bot stopped";
    $("toggle").textContent = running ? "Stop trading" : "Start trading";
    $("note").textContent = s.note || "";
    const left = s.left ?? 0;
    $("left").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
    $("arc").setAttribute("stroke-dasharray", `${900 - left} 900`);
    $("spot").textContent = usd(s.spot);
    $("strike").textContent = usd(s.strike);
    const d = s.spot != null && s.strike != null ? s.spot - s.strike : null;
    $("diff").textContent = d == null ? "" : `${signed(d)} vs target`;
    $("diff").className = tone(d);
    const day = (t) => new Date(t * 1000).toISOString().slice(0, 10);
    const today = s.trades.filter((t) => t.pnl != null && day(t.time) === day(Date.now() / 1000));
    const total = today.reduce((a, t) => a + t.pnl, 0);
    $("pnl").textContent = s.live ? "See Polymarket" : signed(total);
    $("pnl").className = tone(total);
    $("wl").textContent = s.live ? "" : `${today.filter((t) => t.pnl > 0).length} wins, ${today.filter((t) => t.pnl <= 0).length} losses`;
    $("spent").textContent = `${usd(s.spent)} / ${usd(s.settings.max_daily)}`;
    $("budget").max = s.settings.max_daily;
    $("budget").value = s.spent ?? 0;
    chart(s.history ?? [], s.strike);
    $("sides").innerHTML = side("Up", s.p_up, s.ask_up, s.edge_up) +
      side("Down", s.p_up == null ? null : 1 - s.p_up, s.ask_down, s.edge_down);
    $("checks").innerHTML = (s.checks ?? []).map(([label, ok]) =>
      `<li class="${ok ? "up" : "down"}">${ok ? "Pass" : "Fail"}: ${esc(label)}</li>`).join("");
    $("vol").textContent = s.vol ? `Volatility ${pct(s.vol)} from ${s.vol_source}` : "";
    $("rows").innerHTML = s.trades.map((t) =>
      `<tr><td>${new Date(t.time * 1000).toLocaleString()}</td><td>${esc(t.side)}</td><td>${t.ask.toFixed(2)}</td>
       <td>${pct(t.edge)}</td><td>${usd(t.stake)}</td><td>${esc(t.result)}</td></tr>`).join("")
      || '<tr><td colspan="6">No trades yet. Signals appear here once the bot is started.</td></tr>';
    if (page === "logs") {
      const { lines } = await (await fetch("/api/logs")).json();
      $("log").textContent = lines.join("") || "No log lines yet.";
    }
  } catch {
    $("note").textContent = "Cannot reach the backend. Check that the server is running.";
  }
}

const post = (path, body) => fetch(path, {
  method: "POST", headers: { "X-Bot": "1", "Content-Type": "application/json" },
  body: body && JSON.stringify(body) });

for (const b of document.querySelectorAll("[data-go]")) b.onclick = () => {
  page = b.dataset.go;
  for (const x of document.querySelectorAll("[data-go]")) x.classList.toggle("on", x === b);
  for (const x of document.querySelectorAll("section")) x.hidden = x.id !== page;
  refresh();
};
$("toggle").onclick = async () => { await post(`/api/${running ? "stop" : "start"}`); refresh(); };
form.onsubmit = async (e) => {
  e.preventDefault();
  const res = await post("/api/settings", { stake: +form.stake.value, max_daily: +form.max_daily.value,
    min_edge: form.min_edge.value / 100, late_scale: form.late_scale.checked });
  const out = await res.json();
  if (res.ok) fill(out);
  $("msg").textContent = res.ok ? "Settings saved." : typeof out.detail === "string" ? out.detail : "Check the values and try again.";
};
setInterval(refresh, 1000);
refresh();
