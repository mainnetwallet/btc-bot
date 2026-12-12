const $ = (id) => document.getElementById(id);
const usd = (v) => (v == null ? "-" : "$" + v.toLocaleString("en-US", { maximumFractionDigits: 2 }));
const pct = (v) => (v == null ? "-" : (v * 100).toFixed(1) + "%");
let running = false;

// Blue bar: model probability. Orange mark: market ask.
function bar(name, p, ask) {
  const mark = ask == null ? "" : `<div class="mark" style="left:${ask * 100}%"></div>`;
  return `<div class="side">${name}: model ${pct(p)}, market ${pct(ask)}
    <div class="track"><div class="fill" style="width:${(p ?? 0) * 100}%"></div>${mark}</div></div>`;
}

async function refresh() {
  try {
    const s = await (await fetch("/api/status")).json();
    running = s.running;
    $("mode").textContent = s.live ? "live money" : "paper";
    $("toggle").textContent = running ? "Stop trading" : "Start trading";
    $("note").textContent = s.note || "";
    const left = s.left ?? 0;
    $("left").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
    $("spot").textContent = usd(s.spot);
    $("strike").textContent = usd(s.strike);
    $("spent").textContent = `${usd(s.spent)} of ${usd(s.max_daily)}`;
    $("bars").innerHTML = bar("Up", s.p_up, s.ask_up) +
      bar("Down", s.p_up == null ? null : 1 - s.p_up, s.ask_down);
    $("trades").innerHTML = s.trades.map((t) =>
      `<tr><td>${new Date(t.time * 1000).toLocaleTimeString()}</td><td>${t.side}</td>
       <td>${t.ask.toFixed(2)}</td><td>${pct(t.edge)}</td><td>${t.result}</td></tr>`).join("")
      || '<tr><td colspan="5">No trades yet.</td></tr>';
  } catch {
    $("note").textContent = "Cannot reach the backend. Check that the server is running.";
  }
}

$("toggle").onclick = async () => {
  await fetch(`/api/${running ? "stop" : "start"}`, { method: "POST", headers: { "X-Bot": "1" } });
  refresh();
};
setInterval(refresh, 1000);
refresh();
