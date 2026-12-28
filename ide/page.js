// The screen, mouse, keyboard and clipboard of a Smalltalk image. The image itself
// runs in worker.js, which never stops to listen, so events go through shared memory:
// control[0] = events written, control[1] = times the clipboard changed, control[2] its
// length, then room for 256 events of eight numbers, then the clipboard.
const EVENTS = 256, CLIP = 65536, HEAD = 4;
const canvas = document.getElementById("screen"), note = document.getElementById("note");
const pen = canvas.getContext("2d", { alpha: false });
const mac = /Mac/.test(navigator.platform);
const RED = 4, YELLOW = 2, BLUE = 1, SHIFT = 1, CTRL = 2, OPTION = 4, COMMAND = 8;
const KEYS = { Backspace: 8, Tab: 9, Enter: 13, Escape: 27, Delete: 127, Insert: 5, Home: 1, End: 4,
  PageUp: 11, PageDown: 12, ArrowLeft: 28, ArrowRight: 29, ArrowUp: 30, ArrowDown: 31 };

/** Shows a text instead of the screen, and buttons: { label: what to do }. */
const say = (text, buttons = {}) => {
  note.textContent = text;
  note.hidden = !text;
  for (const [label, action] of Object.entries(buttons)) {
    const button = document.createElement("button");
    button.textContent = label;
    button.onclick = action;
    note.append(button);
  }
  note.querySelector("button")?.focus();
};
const again = { "Start again": () => location.reload() };
let disk;                                     // only on the website, see disk.js

main().catch(e => say(`This did not work.\n${e.message}`, again));

async function main() {
  // ide.py says { image }, the website { name, download }.
  const info = await (await fetch("info.json")).json();
  document.title = info.name ?? info.image.replace(/\.image$/, "");
  if (!self.crossOriginIsolated && info.download) await isolate();
  if (!self.crossOriginIsolated) return say("This page needs shared memory, which browsers only allow on http://localhost and https.");
  if (!info.download) return start({ image: info.image });
  // Two of them would save over each other.
  await navigator.locks.request(info.name, { ifAvailable: true }, async lock => {
    if (!lock) return say(`${info.name} is already open in another window.`);
    disk = await import("./disk.js");
    let files = await disk.open(info.name);
    navigator.storage?.persist?.();           // asks the browser not to clean this up
    if (!files.size) files = await disk.fill(info, text => say(text), choose);
    again[`Delete my ${info.name} and download it again`] = async () => {
      if (!confirm(`Everything you saved in this ${info.name} will be gone.`)) return;
      await disk.clear();
      location.reload();
    };
    say("Starting…");
    const image = [...files.keys()].filter(n => /\.image$/i.test(n)).sort((a, b) => files.get(b).time - files.get(a).time)[0];
    start({ image, files });
    await new Promise(() => {});              // keeps the lock while this window is open
  });
}

/** Asks for a file on this computer. */
const choose = text => new Promise(resolve => {
  const input = Object.assign(document.createElement("input"), { type: "file", accept: ".zip" });
  input.onchange = () => input.files[0] && resolve(input.files[0]);
  say(text, { "Choose the file": () => input.click(), ...again });
});

/** GitHub Pages cannot send the headers for shared memory. A service worker adds them,
 *  which takes one reload. */
async function isolate() {
  if (!navigator.serviceWorker || sessionStorage.getItem("squeak-reloaded")) return;
  await Promise.race([
    navigator.serviceWorker.register("../sw.js").then(() => navigator.serviceWorker.ready),
    new Promise(resolve => setTimeout(resolve, 3000)),
  ]);
  sessionStorage.setItem("squeak-reloaded", "1");
  location.reload();
  await new Promise(() => {});
}

function start(given) {
  const shared = new SharedArrayBuffer((HEAD + EVENTS * 8) * 4 + CLIP);
  const control = new Int32Array(shared, 0, HEAD + EVENTS * 8), clip = new Uint8Array(shared, control.byteLength);
  const send = (type, ...rest) => {
    const n = Atomics.load(control, 0);
    control.set([type, 0, ...rest, 0, 0, 0, 0, 0, 0].slice(0, 8), HEAD + (n % EVENTS) * 8);
    Atomics.store(control, 0, n + 1);
    Atomics.notify(control, 0);
  };
  const resize = () => send(100, Math.max(innerWidth, 320), Math.max(innerHeight, 240));

  const worker = new Worker("worker.js");
  worker.onmessage = ({ data }) => {
    if (data.pixels) {
      const { width, height, left, top, right, bottom } = data;
      if (canvas.width !== width || canvas.height !== height) {
        const old = pen.getImageData(0, 0, canvas.width || 1, canvas.height || 1);
        canvas.width = width; canvas.height = height;
        pen.putImageData(old, 0, 0);
      }
      pen.putImageData(new ImageData(new Uint8ClampedArray(data.pixels), right - left, bottom - top), left, top);
      if (!note.hidden) { say(""); canvas.focus(); }
    } else if (data.keep) disk.keep(data.keep, data.file);
    else if (data.drop) disk.drop(data.drop);
    else if (data.clip !== undefined) navigator.clipboard?.writeText(data.clip).catch(() => {});
    else if (data.problem) say(data.problem);
    else if (data.done) say(data.crash ? `The image has stopped.\n${data.crash}` : "The image has quit.", again);
  };
  worker.onerror = e => say(`The image could not start.\n${e.message}`, again);
  worker.postMessage({ shared, ...given }, [...given.files?.values() ?? []].filter(f => f.bytes).map(f => f.bytes.buffer));
  resize();
  addEventListener("resize", resize);

  // ---- mouse
  const modifiers = e => (e.shiftKey ? SHIFT : 0) | (e.ctrlKey ? CTRL : 0) |
    (e.altKey ? mac ? OPTION : COMMAND : 0) | (e.metaKey ? COMMAND : 0);
  const mouse = e => {
    // For VMs the right button is the blue one. Images swap it with the yellow one.
    const buttons = (e.buttons & 1 ? RED : 0) | (e.buttons & 2 ? BLUE : 0) | (e.buttons & 4 ? YELLOW : 0);
    send(1, Math.round(e.clientX), Math.round(e.clientY), buttons, modifiers(e), e.detail || 0, 1);
  };
  canvas.addEventListener("pointerdown", e => { canvas.setPointerCapture(e.pointerId); canvas.focus(); mouse(e); e.preventDefault(); });
  canvas.addEventListener("pointermove", mouse);
  canvas.addEventListener("pointerup", mouse);
  canvas.addEventListener("contextmenu", e => e.preventDefault());
  let rolled = 0;
  canvas.addEventListener("wheel", e => {     // as the arrow keys with Ctrl, which every image knows
    e.preventDefault();
    rolled += e.deltaMode ? e.deltaY * 30 : e.deltaY;
    for (; Math.abs(rolled) >= 30; rolled -= 30 * Math.sign(rolled)) press(rolled < 0 ? 30 : 31, CTRL);
  }, { passive: false });

  // ---- keyboard
  const press = (code, mods) => { send(2, code, 1, mods, code); send(2, code, 0, mods, code); send(2, code, 2, mods, code); };
  canvas.addEventListener("keydown", e => {
    if (e.isComposing) return;
    let mods = modifiers(e), code = KEYS[e.key];
    if (code === undefined) {
      if ([...e.key].length !== 1) return;    // Shift and so on
      code = e.key.codePointAt(0);
      // Option and AltGr make characters such as @ or #, then they are no shortcut.
      if (!e.metaKey && (e.getModifierState("AltGraph") || mac && e.altKey && !e.ctrlKey)) mods &= SHIFT;
    }
    if (mods & (COMMAND | CTRL) && e.key.toLowerCase() === "v" && !(mods & SHIFT)) {
      pending = [code, mods];                 // the browser gives the text right after this
      return;
    }
    e.preventDefault();
    press(code, mods);
  });
  let pending;
  addEventListener("paste", e => {
    const text = new TextEncoder().encode(e.clipboardData.getData("text/plain").replace(/\r\n?/g, "\n")).slice(0, CLIP);
    clip.set(text);
    Atomics.store(control, 2, text.length);
    Atomics.add(control, 1, 1);
    e.preventDefault();
    if (pending) press(...pending);
    pending = undefined;
  });
  addEventListener("beforeunload", e => { if (note.hidden) e.preventDefault(); });
}
