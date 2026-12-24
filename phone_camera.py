"""The phone camera on the page: back camera, a flash button and a big photo button.

Streamlit's own camera has no flash, so this small page talks to the phone's
camera itself. Phones that do not let a web page use the flash get a button that
opens the phone's normal camera app, where the flash always works.
"""
import base64
import binascii
import tempfile
from pathlib import Path

import streamlit.components.v1 as components

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: "Source Sans Pro", "Source Sans", system-ui, sans-serif; color: #1d2b1e; }
.view { position: relative; background: #12241a; border-radius: 18px; overflow: hidden; height: 400px; }
video, .view canvas { width: 100%; height: 100%; object-fit: contain; display: block; }
.view canvas { position: absolute; inset: 0; background: #12241a; }
.note { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
        text-align: center; padding: 24px; color: #fff; font-size: 17px; line-height: 1.4; }
button, .app { font: inherit; font-weight: 800; border-radius: 40px; cursor: pointer; width: 100%;
        display: flex; align-items: center; justify-content: center; text-align: center; }
button:focus-visible, .app:focus-within { outline: 3px solid #f9a825; outline-offset: 2px; }
#shoot { margin-top: 12px; min-height: 68px; border: 0; color: #fff; font-size: 22px;
         background: #2e7d32; box-shadow: 0 5px 14px rgba(27,94,32,.3); }
#shoot:active { background: #1b5e20; }
#shoot:disabled { background: #6f8a72; box-shadow: none; }
.row { display: flex; gap: 10px; margin-top: 10px; }
.row button, .app { min-height: 54px; font-size: 17px; background: #fff; color: #1b5e20; border: 2px solid #66bb6a; padding: 6px 10px; }
#flash[aria-pressed="true"] { background: #fdd835; border-color: #f9a825; color: #1d2b1e; }
.app { margin-top: 10px; }
.app input { position: absolute; width: 1px; height: 1px; opacity: 0; }
#say { min-height: 24px; margin: 10px 4px 2px; font-size: 16px; text-align: center; }
[hidden] { display: none !important; }
</style></head><body>
<div class="view"><video id="video" autoplay playsinline muted></video><canvas id="still" hidden></canvas>
<div class="note" id="note">Allow the camera to start.</div></div>
<button id="shoot" disabled>📸 Take photo</button>
<div class="row" id="row" hidden><button id="flash" aria-pressed="false">⚡ Flash: OFF</button>
<button id="turn">🔄 Switch camera</button></div>
<label class="app" id="app" hidden>⚡ Open the phone camera app (with flash)
<input type="file" id="file" accept="image/*" capture="environment"></label>
<div id="say" role="status"></div>
<script>
const $ = id => document.getElementById(id), video = $("video");
let stream = null, track = null, side = "environment", lit = false, timer = 0;
const send = (type, data) => parent.postMessage({isStreamlitMessage: true, type, ...data}, "*");
const fit = () => send("streamlit:setFrameHeight", {height: document.body.scrollHeight + 4});
const say = text => { $("say").textContent = text; fit(); };

function showFlash() {
  $("flash").textContent = lit ? "⚡ Flash: ON" : "⚡ Flash: OFF";
  $("flash").setAttribute("aria-pressed", lit);
}
function stop() {
  if (stream) stream.getTracks().forEach(t => t.stop());
  stream = track = null; lit = false; showFlash(); $("shoot").disabled = true;
}
async function start() {
  stop();
  const wanted = side;
  try {
    const got = await navigator.mediaDevices.getUserMedia({audio: false,
      video: {facingMode: {ideal: side}, width: {ideal: 1920}, height: {ideal: 1080}}});
    if (wanted !== side || stream) { got.getTracks().forEach(t => t.stop()); return; }
    stream = got; track = got.getVideoTracks()[0];
    video.srcObject = got; await video.play().catch(() => {});
    $("note").hidden = true; $("row").hidden = false; $("shoot").disabled = false;
    await new Promise(r => setTimeout(r, 400));       // some phones report the flash a little late
    const can = track && track.getCapabilities ? track.getCapabilities() : {};
    $("flash").hidden = !can.torch;
    $("app").hidden = !!can.torch || side !== "environment";
    say("");
  } catch (e) {
    $("note").hidden = false; $("row").hidden = true; $("app").hidden = false;
    $("note").textContent = e.name === "NotAllowedError"
      ? "The camera is blocked. Allow it in the browser settings, or use the button below."
      : "The camera did not start. Use the button below.";
    fit();
  }
}
function use(source, w, h) {
  const k = Math.min(1, 1600 / Math.max(w, h)), c = $("still");
  c.width = Math.round(w * k); c.height = Math.round(h * k);
  c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
  c.hidden = false; $("note").hidden = true;
  send("streamlit:setComponentValue", {dataType: "json",
    value: {id: Date.now(), photo: c.toDataURL("image/jpeg", 0.92).split(",")[1]}});
  say("Photo taken. The result is below 👇");
  clearTimeout(timer); timer = setTimeout(() => { if (stream) c.hidden = true; }, 2500);
}
$("shoot").onclick = () => { if (video.videoWidth) use(video, video.videoWidth, video.videoHeight); };
$("flash").onclick = async () => {
  try { await track.applyConstraints({advanced: [{torch: !lit}]}); lit = !lit; showFlash(); }
  catch (e) { $("flash").hidden = true; $("app").hidden = false; say("The flash did not turn on. Use the camera app button."); }
};
$("turn").onclick = () => { side = side === "environment" ? "user" : "environment"; start(); };
$("file").onchange = async e => {
  const file = e.target.files[0]; e.target.value = "";
  if (!file) return;
  const image = new Image(); image.src = URL.createObjectURL(file);
  try { await image.decode(); use(image, image.naturalWidth, image.naturalHeight); }
  catch (x) { say("This photo could not be opened. Try again."); }
  URL.revokeObjectURL(image.src);
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop(); else if ($("note").hidden || !$("row").hidden) start();
});
addEventListener("resize", fit);
send("streamlit:componentReady", {apiVersion: 1}); fit(); start();
</script></body></html>"""

_folder = Path(tempfile.mkdtemp(prefix="eternity_camera_"))
(_folder / "index.html").write_text(_PAGE, encoding="utf-8")
_component = components.declare_component("eternity_phone_camera", path=str(_folder))


def phone_camera() -> bytes | None:
    """Shows the camera and returns the last photo taken, or None before the first one."""
    value = _component(key="phone_camera", default=None)
    if not isinstance(value, dict) or not isinstance(value.get("photo"), str):
        return None
    try:
        return base64.b64decode(value["photo"], validate=True)
    except (binascii.Error, ValueError):
        return None
