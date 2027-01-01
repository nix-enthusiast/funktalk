// The console. Each input is compiled into the current image by the server
// (tools/session.py), run by the VM in vm.js, and leaves a new image behind.

const PREVIOUS = "ArrowUp", NEXT = "ArrowDown";     // through the history

const MAX_LINES = 2000, SHARED_BYTES = 65536, DEEPEST = 8;
const $ = id => document.getElementById(id);
const [screen, input, prompt, stop] = ["screen", "input", "prompt", "stop"].map($);

let module, fresh, image, files = [], info;     // the session
let worker = null, shared, control, line, stopRun;    // the running program, if any
let busy = true, asking = false, count = 1;
const history = [];
let epoch = 0;                                  // grows with every reset
let place = 0, draft = "", shown = null;        // position in the history

// ---- screen ----

function write(text, kind = "") {
  const follow = screen.scrollHeight - screen.scrollTop - screen.clientHeight < 40;
  let tail = screen.lastElementChild;
  if (!tail || tail.dataset.kind !== kind || tail.textContent.length > 4000) {
    tail = document.createElement("span");
    tail.dataset.kind = tail.className = kind;
    screen.append(tail);
  }
  tail.append(text);
  while (screen.children.length > MAX_LINES) screen.firstElementChild.remove();
  if (follow || kind === "echo") screen.scrollTop = screen.scrollHeight;
}
function freshLine() {
  if (screen.lastElementChild && !/\n$|^$/.test(screen.lastElementChild.textContent)) write("\n");
}
function note(text, kind = "quiet") {
  freshLine();
  write(text + "\n", kind);
}
function banner() {
  const box = document.createElement("div"), art = document.createElement("pre"), facts = document.createElement("div");
  box.id = "banner";
  art.setAttribute("aria-hidden", "true");
  art.textContent = String.raw`
    ______            __  ______      ____
   / ____/_  ______  / /_/_  __/___ _/ / /__
  / /_  / / / / __ \/ //_// / / __ ${"`"}/ / //_/
 / __/ / /_/ / / / / ,<  / / / /_/ / / ,<
/_/    \__,_/_/ /_/_/|_|/_/  \__,_/_/_/|_|`.slice(1);
  facts.textContent = `FunkTalk Programming Language\nVM:     Spur stack VM, ${info.vm} KB of WASM\n` +
    `Image:  ${Math.round(fresh.length / 1024)} KB\nMemory: ${info.memory} KB, fixed\nHelp:   help()`;
  box.append(art, facts);
  screen.append(box);
}

// ---- prompt ----

function fit() {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}
function put(text) {
  input.value = text;
  fit();
  input.focus();
  input.setSelectionRange(text.length, text.length);
}
function ready() {
  busy = asking = false;
  stop.hidden = true;
  prompt.textContent = `funktalk:${count}>`;
  input.setAttribute("aria-label", "Program");
}
function walk(step) {
  const to = place + step;
  if (to < 0 || to > history.length) return;
  if (place === history.length) draft = input.value;
  place = to;
  put(place === history.length ? draft : history[place]);
  shown = input.value;
}

if (matchMedia("(pointer: coarse)").matches || innerWidth < 600) input.placeholder = "Type a program";     // no room for more
input.addEventListener("input", fit);
input.addEventListener("keydown", e => {
  if (e.isComposing) return;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (asking) answer(input.value);
    else if (!busy && input.value.trim()) submit(input.value);
  } else if (e.key === "c" && e.ctrlKey && worker && input.selectionStart === input.selectionEnd) {
    e.preventDefault();
    stopRun();
  } else if ((e.key === PREVIOUS || e.key === NEXT) && !asking && !e.shiftKey && !e.altKey && !e.metaKey && !e.ctrlKey) {
    // Inside a program with several lines the arrows move the cursor first.
    const inside = e.key === "ArrowUp" ? input.value.slice(0, input.selectionStart) : input.value.slice(input.selectionEnd);
    if (input.value !== shown && inside.includes("\n")) return;
    e.preventDefault();
    walk(e.key === PREVIOUS ? -1 : 1);
  }
});

function answer(text) {
  const bytes = new TextEncoder().encode(text + "\n").slice(0, SHARED_BYTES - 12);
  write(text + "\n", "echo");
  asking = false;
  put("");
  prompt.textContent = "running…";
  if (!shared) return void fetch("line/" + line, { method: "POST", body: bytes }).catch(complain);
  new Uint8Array(shared, 12).set(bytes);
  Atomics.store(control, 1, bytes.length);
  Atomics.store(control, 0, 1);
  Atomics.notify(control, 0);
}

// ---- running ----

function run(program, args, answer) {
  return new Promise(resolve => {
    shared = globalThis.crossOriginIsolated ? new SharedArrayBuffer(SHARED_BYTES) : null;
    control = shared && new Int32Array(shared, 0, 3);
    const random = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");
    const ack = random();
    line = random();
    const finish = result => { worker.terminate(); worker = null; resolve(result); };
    worker = new Worker("vm.js");
    stopRun = () => finish({ stopped: true });
    worker.onerror = e => finish({ code: -1, crash: e.message });
    worker.onmessage = ({ data }) => {
      if (data.output) {
        for (const { fd, text } of data.output) write(text, fd === 2 ? "error" : "");
        if (shared || data.more && !info.python) requestAnimationFrame(() => {
          if (!shared) return void fetch("line/" + ack, { method: "POST", body: "ok" }).catch(complain);
          Atomics.add(control, 2, 1);
          Atomics.notify(control, 2);
        });
      } else if (data.wantsLine) {
        asking = true;
        prompt.textContent = "input>";
        input.setAttribute("aria-label", "Input for the running program");
        input.focus();
      } else finish(data);
    };
    worker.postMessage({ module, image: program, files, args, answer, shared, id: line, ack, server: !info.python });
    stop.hidden = false;
  });
}

/** Images ask for spare memory. Give this one what the VM's fixed memory leaves. */
function fitted(bytes, name = "This image") {
  if (bytes.length < 80 || ![6521, 7033].includes(new DataView(bytes.buffer, bytes.byteOffset).getUint32(0, true)))
    throw new Error(`${name} is not a FunkTalk image`);
  const room = info.room - bytes.length;
  if (room < info.leastRoom) throw new Error(`${name} is too big for this VM's ${info.memory} KB`);
  bytes = bytes.slice();
  new DataView(bytes.buffer).setUint32(32, room, true);
  return bytes;
}

/** Runs an image, and answers its requests to load and save others, see tools/host.py. */
async function play(program, args = [], depth = 0) {
  const started = epoch, key = name => name.replace(/^(\.?\/)+/, "");
  const load = name => {
    const file = files.find(([n]) => n === key(name))?.[1];
    if (!file?.bytes) throw new Error(`${name}: No such file or directory`);
    return fitted(file.bytes.slice(0, file.size), name);
  };
  for (let answer = "0"; ;) {
    const result = await run(fitted(program), args, answer);
    if (epoch !== started) return { stopped: true };
    if (result.files) files = result.files;
    if (!result.request || !result.image) return result;
    const [what, name, ...rest] = result.request.split("\n");
    program = result.image;
    try {
      if (what === "save") {
        files = [...files.filter(([n]) => n !== key(name)), [key(name), { bytes: program, size: program.length }]];
        answer = "+";
      } else if (what === "load") answer = "+" + load(name).length;
      else if (what === "run") {
        if (depth >= DEEPEST) throw new Error("too many images inside each other");
        const child = await play(load(name), rest, depth + 1);
        if (child.stopped) return child;
        answer = "+" + child.code;
      } else if (what === "open") { program = load(name); args = rest; answer = "0"; }
      else throw new Error(`cannot do ${what}`);
    } catch (e) {
      answer = "-" + e.message;
    }
  }
}

async function start(program) {
  const started = epoch, result = await play(program);
  if (epoch !== started) return true;             // reset meanwhile
  if (result.image) image = result.image;
  else if (result.stopped) note("Stopped. The image is as it was before this program.");
  else if (result.crash) note(`The VM stopped: ${result.crash}. The image is as it was before.`, "error");
  else if (result.code) note("The program ended early. The image is as it was before.");
  else note("This image ran and ended without saving itself, so your own session goes on.");
  return true;
}

// Without a server, the compiler is a worker with Python in it. It is several
// megabytes, so it starts loading as soon as the page is there.
let python = null;
function startPython() {
  const worker = new Worker("compiler.js", { type: "module" });
  const next = () => new Promise((resolve, reject) => {
    worker.onmessage = ({ data }) => data.failed ? reject(new Error(`The compiler did not load: ${data.failed}`)) : resolve(data);
    worker.onerror = e => reject(new Error(`The compiler stopped: ${e.message}`));
  });
  python = { worker, next, ready: next() };
  python.ready.catch(() => { python = null; });
  worker.postMessage({ python: info.python, heap: info.heap });
  python.ready.then(() => { if (python) python.done = true; }, () => {});
}
async function askPython(body) {
  if (!python) startPython();
  if (!python.done) prompt.textContent = "loading the compiler…";
  const current = python;
  await current.ready;
  prompt.textContent = "running…";
  const reply = current.next();
  current.worker.postMessage({ body }, [body.buffer]);
  try { return await reply; } catch (e) { current.worker.terminate(); python = null; throw e; }
}

/** Hosts like GitHub Pages cannot send the headers for shared memory. sw.js adds them,
 *  which takes one reload. */
async function isolate() {
  if (crossOriginIsolated || !navigator.serviceWorker) return;
  try {
    if (sessionStorage.getItem("reloaded")) return;
    await Promise.race([
      navigator.serviceWorker.register("sw.js").then(() => navigator.serviceWorker.ready),
      new Promise((_, reject) => setTimeout(reject, 3000)),      // some browsers just never answer
    ]);
    sessionStorage.setItem("reloaded", "1");
    location.reload();
    await new Promise(() => {});
  } catch { /* goes on without */ }
}

async function compile(text) {
  const code = new TextEncoder().encode(text), body = new Uint8Array(4 + code.length + image.length);
  new DataView(body.buffer).setUint32(0, code.length, true);
  body.set(code, 4);
  body.set(image, 4 + code.length);
  if (info.python) {
    const { ok, what, image: program } = await askPython(body);
    if (!ok) throw new Error(what);
    return { program, names: what };
  }
  const reply = await fetch("compile", { method: "POST", body });
  if (!reply.ok) throw new Error(await reply.text());
  const names = JSON.parse(reply.headers.get("X-Defined"));
  return { program: new Uint8Array(await reply.arrayBuffer()), names };
}

function complain(e) {
  note(e instanceof TypeError ? info.python ? "The compiler did not load. Are you online?" : "The compiler does not answer. Is the server still running?" : e.message, "error");
}

async function submit(text) {
  text = text.trimEnd();
  if (history.at(-1) !== text) history.push(text);
  place = history.length; draft = ""; shown = null;
  freshLine();
  write(`funktalk:${count}> `, "mark");
  write(text.replaceAll("\n", "\n    ") + "\n", "echo");
  put("");
  busy = true;
  prompt.textContent = "running…";
  const started = epoch;
  try {
    const { program, names } = await compile(text);
    if (epoch === started && await start(program) && names.length && epoch === started) note("defined " + names.join(", "));
  } catch (e) {
    complain(e);
  }
  if (epoch === started) count++;
  ready();
}

// ---- buttons ----

stop.onclick = () => { stopRun?.(); input.focus(); };
$("clear").onclick = () => { screen.replaceChildren(); input.focus(); };
$("reset").onclick = () => {
  epoch++;
  if (worker) stopRun();
  image = fresh; files = []; count = 1;
  screen.replaceChildren();
  banner();
  note("The image is new again.");
  if (!busy) ready();                           // else the interrupted input does it
  input.focus();
};
$("import").onclick = () => $("file").click();
$("file").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (busy) return note("Stop the running program first.");
  let bytes;
  try { bytes = fitted(new Uint8Array(await file.arrayBuffer()), file.name); } catch (e) { return complain(e); }
  busy = true;
  prompt.textContent = "running…";
  note(`imported ${file.name}, ${Math.round(bytes.length / 1024)} KB`);
  const started = epoch;
  await start(bytes);
  if (epoch === started) count++;
  ready();
  input.focus();
};
$("export").onclick = async () => {
  if (busy) return note("Stop the running program first.");
  busy = true;
  try {
    // An image runs its latest input when it starts. Give this one an empty input,
    // or importing it would repeat whatever was typed last.
    const { program } = await compile("");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([program], { type: "application/octet-stream" }));
    link.download = "funktalk.image";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    note(`exported funktalk.image, ${Math.round(program.length / 1024)} KB`);
  } catch (e) {
    complain(e);
  }
  ready();
  input.focus();
};
let squeak;
$("squeak").onclick = () => {
  if (squeak && !squeak.closed) return squeak.focus();
  const width = Math.min(1280, window.screen.availWidth), height = Math.min(860, window.screen.availHeight);
  squeak = open("squeak/", "", `popup,width=${width},height=${height}`);
};
if ($("guide-button")) $("guide-button").onclick = e => {       // the website has the tour instead
  const guide = $("guide");
  guide.hidden = !guide.hidden;
  e.currentTarget.setAttribute("aria-expanded", String(!guide.hidden));
};
for (const pre of document.querySelectorAll("#guide pre")) {
  pre.tabIndex = 0;
  pre.setAttribute("role", "button");
  const use = () => { if (!asking) { put(pre.textContent); $("terminal").scrollIntoView({ block: "center" }); } };
  pre.onclick = () => { if (!String(getSelection())) use(); };
  pre.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); use(); } };
}

/** The link to the source code. */
function corner() {
  if (info.logo) {
    const logo = new Image();
    logo.src = "github-mark.svg";
    logo.alt = "";
    logo.onload = () => { $("source").querySelector(".branch").remove(); $("source").append(logo); };
  }
  $("source").href = info.repository;
  $("source").hidden = false;
}

// ---- start ----

const get = async path => { const r = await fetch(path); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r; };
try {
  info = await (await get("info.json")).json();
  if (info.python) { await isolate(); startPython(); }
  const wasm = await (await get("funktalk.wasm")).arrayBuffer();
  [module, fresh] = await Promise.all([
    WebAssembly.compile(wasm),
    get("fresh.image").then(r => r.arrayBuffer()).then(b => new Uint8Array(b)),
  ]);
  info.vm = Math.round(wasm.byteLength / 1024);
  image = fresh;
  for (const { name, text } of info.examples) {
    const button = document.createElement("button");
    button.textContent = name;
    button.onclick = () => { if (!asking) put(text); };
    $("buttons").append(button);
  }
  if ($("source") && info.repository) corner();
  banner();
  ready();
  input.focus();
} catch (e) {
  write(`Could not start: ${e.message}\n`, "error");
}
