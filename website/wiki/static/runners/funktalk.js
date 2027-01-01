// Runs FunkTalk in the page, with the VM and the compiler of the console in try/.
// A runner has run(source, api, context). A console keeps its context, which is an image
// here, and a program in the text gets a new one each time.
export const label = "FunkTalk";
export const persistent = true;

const at = new URL("../try/", import.meta.url), file = name => new URL(name, at);
const get = async name => {
  const reply = await fetch(file(name));
  if (!reply.ok) throw new Error(`${name}: ${reply.status}`);
  return reply;
};
let info, module, fresh, compiler, last = Promise.resolve();

export async function setup() {
  info = await (await get("info.json")).json();
  [module, fresh] = await Promise.all([
    get("funktalk.wasm").then(r => r.arrayBuffer()).then(b => WebAssembly.compile(b)),
    get("fresh.image").then(r => r.arrayBuffer()).then(b => new Uint8Array(b)),
  ]);
}

export const createContext = () => ({ image: fresh });

/** One program after the other, for the compiler answers in order. */
const ask = message => last = last.catch(() => {}).then(() => new Promise((resolve, reject) => {
  compiler ??= new Worker(file("compiler.js"), { type: "module" });
  const fail = text => { compiler = null; reject(new Error(text)); };
  compiler.onmessage = ({ data }) => data.failed ? fail(`The compiler did not load: ${data.failed}`) : resolve(data);
  compiler.onerror = e => fail(`The compiler stopped: ${e.message}`);
  compiler.postMessage(message);
}));
let ready;
/** Loads the compiler before it is needed. */
export function warm() {
  if (!compiler) ready = ask({ python: info.python, heap: info.heap });
  return ready;
}
async function compile(text, image) {
  await warm();
  const code = new TextEncoder().encode(text), body = new Uint8Array(4 + code.length + image.length);
  new DataView(body.buffer).setUint32(0, code.length, true);
  body.set(code, 4);
  body.set(image, 4 + code.length);
  const reply = await ask({ body });
  if (!reply.ok) throw new Error(reply.what);
  const room = info.room - reply.image.length;      // what the fixed memory leaves for new objects
  if (room < info.leastRoom) throw new Error(`this is too big for the VM's ${info.memory} KB`);
  const program = reply.image.slice();
  new DataView(program.buffer).setUint32(32, room, true);
  return program;
}

const SECONDS = 20;
export async function run(text, api, context) {
  const image = await compile(text, context.image), texts = [];
  const result = await new Promise(resolve => {
    const worker = new Worker(file("vm.js"));
    const finish = result => { clearTimeout(late); worker.terminate(); resolve(result); };
    const late = setTimeout(() => finish({ crash: `it ran for more than ${SECONDS} seconds` }), SECONDS * 1000);
    worker.onerror = e => finish({ crash: e.message });
    worker.onmessage = ({ data }) => data.output ? texts.push(...data.output) : finish(data);
    worker.postMessage({ module, image, files: [], args: [], answer: "0", shared: null, id: "", ack: "", server: false });
  });
  for (const { fd, text } of texts.reduce((all, x) => {     // whole texts, not the pieces they came in
    if (all.at(-1)?.fd === x.fd) all.at(-1).text += x.text; else all.push({ ...x });
    return all;
  }, [])) api[fd === 2 ? "err" : "log"](text.replace(/\n$/, ""));
  if (result.crash) api.err(`The VM stopped: ${result.crash}`);
  if (result.image) context.image = result.image;
}
