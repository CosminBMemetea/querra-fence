"""The page robot_chat.py serves: the drone's annotated camera, live state, and a chat with spoken answers.

The answers come from /ask, which calls the same code as the ROS 2 service /robot/ask. The voice is the browser's
own (speechSynthesis), so nothing is installed on the Jetson. The microphone (Chrome's speech recognition) needs a
secure page: open it as http://localhost:8091 through an SSH tunnel, not by the Jetson's address.
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fence drone</title>
<style>
  :root { --bg:#f6f7f5; --panel:#ffffff; --ink:#1d2321; --muted:#5f6b66; --line:#dfe3e0; --accent:#2f7a5b;
          --you:#e8f1ec; --bot:#f1f3f2; --chip:#eef1ef; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#121615; --panel:#1a1f1e; --ink:#e6ebe8; --muted:#9aa6a1; --line:#2b3331; --accent:#5cc196;
            --you:#1f3329; --bot:#222927; --chip:#232b29; }
  }
  * { box-sizing: border-box; }
  html, body { height:100%; }
  body { margin:0; background:var(--bg); color:var(--ink); font: 16px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
         display:flex; flex-direction:column; height:100vh; height:100dvh; overflow:hidden; }
  header { flex:none; display:flex; flex-wrap:wrap; align-items:center; gap:10px; padding:14px 18px; border-bottom:1px solid var(--line); }
  h1 { font-size:18px; margin:0 12px 0 0; font-weight:650; }
  .chip { background:var(--chip); border:1px solid var(--line); border-radius:999px; padding:3px 11px; font-size:13px; color:var(--muted); }
  .chip b { color:var(--ink); font-weight:600; }
  main { flex:1; min-height:0; display:grid; grid-template-columns: minmax(0, 1.35fr) minmax(320px, 1fr); gap:16px; padding:16px 18px; }
  .cam { background:#000; border-radius:12px; overflow:hidden; display:flex; align-items:center; justify-content:center; min-height:0; }
  .cam img { width:100%; height:100%; object-fit:contain; }
  .chat { background:var(--panel); border:1px solid var(--line); border-radius:12px; display:flex; flex-direction:column; min-height:0; }
  #log { flex:1; overflow-y:auto; padding:14px; display:flex; flex-direction:column; gap:10px; }
  .msg { max-width:92%; padding:9px 12px; border-radius:12px; white-space:pre-wrap; }
  .you { align-self:flex-end; background:var(--you); }
  .bot { align-self:flex-start; background:var(--bot); }
  .who { display:block; font-size:12px; color:var(--muted); margin-bottom:2px; }
  .sugg { display:flex; flex-wrap:wrap; gap:6px; padding:0 14px 10px; }
  .sugg button { border:1px solid var(--line); background:var(--chip); color:var(--ink); border-radius:999px; padding:5px 11px; font-size:13px; cursor:pointer; }
  form { display:flex; gap:8px; padding:12px 14px; border-top:1px solid var(--line); }
  input[type=text] { flex:1; min-width:0; font:inherit; padding:9px 12px; border-radius:10px; border:1px solid var(--line); background:var(--bg); color:var(--ink); }
  .btn { font:inherit; border:0; border-radius:10px; padding:9px 14px; background:var(--accent); color:#fff; cursor:pointer; }
  .icon { font:inherit; border:1px solid var(--line); border-radius:10px; padding:9px 11px; background:var(--chip); color:var(--ink); cursor:pointer; }
  .icon.on { outline:2px solid var(--accent); }
  /* Half a screen or less: camera on top, chat below, both always visible; only the chat log scrolls. */
  @media (max-width: 980px) {
    header { flex-wrap:nowrap; overflow-x:auto; gap:8px; padding:9px 12px; }
    h1 { font-size:16px; margin-right:4px; white-space:nowrap; }
    .chip { white-space:nowrap; font-size:12px; padding:2px 9px; }
    main { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(140px, 45%) minmax(0, 1fr); gap:10px; padding:10px 12px; }
    .cam, .chat, .sugg { min-width:0; }
    .sugg { flex-wrap:nowrap; overflow-x:auto; padding:0 12px 8px; }
    .sugg button { white-space:nowrap; }
    #log { padding:10px 12px; }
    form { padding:9px 12px; }
  }
  @media (max-width: 980px) and (max-height: 640px) { main { grid-template-rows: minmax(120px, 38%) minmax(0, 1fr); } }
  /* ?compact: the conversation only, for a small window next to Foxglove (which shows the camera). */
  body.compact .cam { display:none; }
  body.compact main { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, 1fr); }
  body.compact .msg { font-size:17px; }
</style>
</head>
<body>
<header>
  <h1>Fence drone</h1>
  <span class="chip">phase <b id="phase">–</b></span>
  <span class="chip">faults <b id="alerts">–</b></span>
  <span class="chip">detector <b id="fps">–</b></span>
  <span class="chip">position <b id="src">–</b></span>
  <span class="chip">ROS 2 · <b>/robot/ask</b></span>
</header>
<main>
  <div class="cam"><img id="cam" alt="The drone's camera with the detector's boxes"></div>
  <section class="chat">
    <div id="log"></div>
    <div class="sugg" id="sugg"></div>
    <form id="f">
      <input id="q" type="text" placeholder="Ask the drone…" autocomplete="off">
      <button class="icon" type="button" id="mic" title="Speak (Chrome, on localhost)">🎤</button>
      <button class="icon on" type="button" id="voice" title="Spoken answers">🔊</button>
      <button class="btn" type="submit">Ask</button>
    </form>
  </section>
</main>
<script>
const $ = s => document.querySelector(s);
const SUGG = ["What do you see?", "What have you found?", "Where is the broken wire?", "What are you doing?",
              "Did you verify them?", "How fast is the detector?", "What can you do?"];
let voice = true;

function add(who, text) {
  const d = document.createElement("div");
  d.className = "msg " + (who === "you" ? "you" : "bot");
  const w = document.createElement("span"); w.className = "who"; w.textContent = who === "you" ? "You" : "Drone";
  d.appendChild(w); d.appendChild(document.createTextNode(text));
  $("#log").appendChild(d); $("#log").scrollTop = $("#log").scrollHeight;
}

function speak(text) {
  if (!voice || !("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = "en-US"; u.rate = 1.0;
  const vs = speechSynthesis.getVoices();
  const v = vs.find(v => /Samantha|Google US English|Daniel|Karen/.test(v.name)) || vs.find(v => v.lang && v.lang.startsWith("en"));
  if (v) u.voice = v;
  speechSynthesis.speak(u);
}

async function ask(q) {
  q = (q || "").trim(); if (!q) return;
  add("you", q); $("#q").value = "";
  try {
    const r = await fetch("/ask", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({question: q})});
    const j = await r.json(); add("bot", j.answer); speak(j.answer);
  } catch (e) { add("bot", "I can't reach the Jetson right now."); }
}

$("#f").addEventListener("submit", e => { e.preventDefault(); ask($("#q").value); });
for (const s of SUGG) { const b = document.createElement("button"); b.type = "button"; b.textContent = s; b.onclick = () => ask(s); $("#sugg").appendChild(b); }
$("#voice").onclick = () => { voice = !voice; $("#voice").classList.toggle("on", voice); if (!voice) speechSynthesis.cancel(); };

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SR && window.isSecureContext) {
  const rec = new SR(); rec.lang = "en-US"; rec.interimResults = false;
  rec.onresult = e => ask(e.results[0][0].transcript);
  rec.onend = () => $("#mic").classList.remove("on");
  $("#mic").onclick = () => { $("#mic").classList.add("on"); rec.start(); };
} else { $("#mic").style.display = "none"; }

const compact = new URLSearchParams(location.search).has("compact");
if (compact) document.body.classList.add("compact");
const cam = $("#cam");
function nextFrame() { cam.src = "/frame.jpg?t=" + Date.now(); }
cam.onload = () => setTimeout(nextFrame, 100);
cam.onerror = () => setTimeout(nextFrame, 1000);
if (!compact) nextFrame();                 // compact: no camera, so no frames to fetch

async function poll() {
  try {
    const s = await (await fetch("/state")).json();
    $("#phase").textContent = s.phase || "–";
    $("#alerts").textContent = s.alerts;
    $("#fps").textContent = s.fps ? s.fps.toFixed(0) + " fps" : "off";
    $("#src").textContent = s.source || "–";
  } catch (e) {}
  setTimeout(poll, 1000);
}
poll();
add("bot", "Hi. I'm the fence drone. Ask me what I see, what I've found, or what I'm doing.");
</script>
</body>
</html>
"""
