// The compiler without a server: Python itself, as WebAssembly, running tools/session.py.
// Gets { python, heap } once, then programs. Answers { ready } and { ok, what, image }.
let ask;
onmessage = async ({ data }) => {
  if (!data.python) {
    const reply = ask(data.body), [verdict, image] = reply.toJs();
    reply.destroy();
    const [ok, what] = JSON.parse(verdict);
    return postMessage({ ok, what, image });
  }
  try {
    const { loadPyodide } = await import(data.python + "pyodide.mjs");
    const python = await loadPyodide({ indexURL: data.python });
    const files = await fetch("compiler.zip");
    if (!files.ok) throw new Error(`compiler.zip: ${files.status}`);
    python.unpackArchive(await files.arrayBuffer(), "zip", { extractDir: "/funktalk" });
    ask = python.runPython(`
import json, sys
sys.path.insert(0, "/funktalk/tools")
import session
library = session.library(open("/funktalk/fresh.image", "rb").read())
def ask(body):
    ok, what, image = session.answer(body.to_bytes(), library, ${data.heap})
    return json.dumps([ok, what]), image
ask`);
    postMessage({ ready: true });
  } catch (e) {
    postMessage({ failed: String(e.message ?? e) });
  }
};
