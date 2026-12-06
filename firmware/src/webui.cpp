#include "webui.h"

#include <Arduino.h>
#include <WebServer.h>

#include "app.h"
#include "config.h"
#include "effects.h"

namespace {

WebServer server(80);

const char kPage[] PROGMEM = R"HTML(<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Xmas Tree</title>
<style>
:root{--bg:#0f1512;--card:#18221d;--fg:#eef3ef;--muted:#9fb3a7;--accent:#e0b44c;--on:#2f8f5b}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.4 system-ui,sans-serif}
main{max-width:560px;margin:0 auto;padding:16px}
h1{font-size:1.4rem;margin:.2rem 0 1rem}
.card{background:var(--card);border-radius:12px;padding:14px;margin-bottom:14px}
.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
button{background:#24332b;color:var(--fg);border:1px solid #2f4338;border-radius:10px;padding:12px;font:inherit;cursor:pointer;text-align:left}
button.sel{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}
button.power{min-width:110px;text-align:center}
button.power.on{background:var(--on)}
input[type=range]{flex:1;min-width:160px}
input[type=number]{width:70px;background:#24332b;color:var(--fg);border:1px solid #2f4338;border-radius:8px;padding:6px}
small{color:var(--muted)}
</style></head><body><main>
<h1>&#127876; Xmas Tree</h1>
<div class="card row">
  <button id="power" class="power">&hellip;</button>
  <label class="row" style="flex:1">Brightness <input id="bright" type="range" min="1" max="255"></label>
</div>
<div class="card">
  <div class="grid" id="effects"></div>
</div>
<div class="card row">
  <label><input id="cycle" type="checkbox"> Change effect every</label>
  <input id="secs" type="number" min="5" max="3600"> s
  <button id="next">Next &rsaquo;</button>
</div>
<small id="stats"></small>
</main>
<script>
let st={};
const $=id=>document.getElementById(id);
async function call(q){const r=await fetch('/api/'+q);st=await r.json();draw();}
function draw(){
  $('power').textContent=st.power?'On':'Off';
  $('power').className='power'+(st.power?' on':'');
  if(document.activeElement!==$('bright'))$('bright').value=st.brightness;
  $('cycle').checked=st.cycle;
  if(document.activeElement!==$('secs'))$('secs').value=st.cycleSeconds;
  const box=$('effects');
  if(box.children.length!==st.effects.length){
    box.innerHTML='';
    st.effects.forEach((n,i)=>{const b=document.createElement('button');b.textContent=n;
      b.onclick=()=>call('set?effect='+i);box.appendChild(b);});
  }
  [...box.children].forEach((b,i)=>b.className=i===st.effect?'sel':'');
  $('stats').textContent=(st.streaming?'Showing streamed frames · ':'')+
    st.fps.toFixed(0)+' fps · about '+(st.milliamps/1000).toFixed(1)+' A';
}
$('power').onclick=()=>call('set?power='+(st.power?0:1));
let t;$('bright').oninput=e=>{clearTimeout(t);t=setTimeout(()=>call('set?brightness='+e.target.value),120);};
$('cycle').onchange=e=>call('set?cycle='+(e.target.checked?1:0));
$('secs').onchange=e=>call('set?cycleSeconds='+e.target.value);
$('next').onclick=()=>call('next');
call('state');setInterval(()=>call('state'),3000);
</script></body></html>)HTML";

void sendState() {
  String j;
  j.reserve(700);
  j += F("{\"power\":");
  j += settings.power ? "true" : "false";
  j += F(",\"effect\":");
  j += settings.effect;
  j += F(",\"brightness\":");
  j += settings.brightness;
  j += F(",\"cycle\":");
  j += settings.cycle ? "true" : "false";
  j += F(",\"cycleSeconds\":");
  j += settings.cycleSeconds;
  j += F(",\"streaming\":");
  j += stats.streaming ? "true" : "false";
  j += F(",\"fps\":");
  j += String(stats.fps, 1);
  j += F(",\"milliamps\":");
  j += stats.milliamps;
  j += F(",\"leds\":");
  j += NUM_LEDS;
  j += F(",\"effects\":[");
  for (int i = 0; i < effectCount(); i++) {
    if (i) j += ',';
    j += '"';
    j += effectAt(i)->name();
    j += '"';
  }
  j += F("]}");
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", j);
}

void handleSet() {
  if (server.hasArg("effect")) {
    int e = server.arg("effect").toInt();
    if (e >= 0 && e < effectCount()) appSelectEffect(e);
  }
  if (server.hasArg("brightness")) {
    settings.brightness = (uint8_t)constrain(server.arg("brightness").toInt(), 1, 255);
  }
  if (server.hasArg("power")) appSetPower(server.arg("power").toInt() != 0);
  if (server.hasArg("cycle")) settings.cycle = server.arg("cycle").toInt() != 0;
  if (server.hasArg("cycleSeconds")) {
    settings.cycleSeconds = (uint16_t)constrain(server.arg("cycleSeconds").toInt(), 5, 3600);
  }
  appSettingsChanged();
  sendState();
}

void handleNext() {
  int n = effectCount();
  int e = settings.effect;
  for (int k = 0; k < n; k++) {
    e = (e + 1) % n;
    if (effectAt(e)->inCycle()) break;
  }
  appSelectEffect(e);
  sendState();
}

}  // namespace

void webBegin() {
  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html", kPage); });
  server.on("/api/state", HTTP_GET, sendState);
  server.on("/api/set", HTTP_ANY, handleSet);
  server.on("/api/next", HTTP_ANY, handleNext);
  server.onNotFound([] { server.send(404, "text/plain", "not found"); });
  server.begin();
}

void webPoll() { server.handleClient(); }
