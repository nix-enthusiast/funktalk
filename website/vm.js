// Runs the VM in a worker, one start per input. This is the small part of WASI
// that the VM uses: files in memory, the clock, the console.
//
// The page sends { module, image, files, args, answer, shared, id }. `shared` lets this
// thread sleep until the page has typed a line or taken the output:
//   control[0] = 1 when a line is ready, control[1] its length,
//   control[2] = output batches the page has taken.
// Browsers only share memory on https and localhost. Without it, this thread waits
// for a request to the server instead, which answers late on purpose. With neither,
// sleeping keeps the processor busy and input() cannot work.
//
// Files under funktalk/ are between the program and the page, see tools/host.py.
const OK = 0, BADF = 8, EXIST = 20, INVAL = 28, NOENT = 44;
const IMAGE = "funktalk/session.image", REQUEST = "funktalk/request";
const FLUSH_MS = 40, FLUSH_CHARS = 32768;
class Exit { constructor(code) { this.code = code; } }

onmessage = async ({ data: { module, image, files, args: given, answer, shared, id, ack, server } }) => {
  const control = shared && new Int32Array(shared, 0, 3), typed = shared && new Uint8Array(shared, 12);
  const file = bytes => ({ bytes, size: bytes.length });
  const disk = new Map([...files, [IMAGE, file(image)], ["funktalk/host", file(new Uint8Array(0))],
    ["funktalk/answer", file(new TextEncoder().encode(answer))]]);
  const open = new Map(), decoders = { 1: new TextDecoder(), 2: new TextDecoder() };
  let memory, line = new Uint8Array(0), sent = 0, pending = [], full = false, chars = 0, last = performance.now(), next = 4;
  const view = () => new DataView(memory.buffer), mem = () => new Uint8Array(memory.buffer);
  const encode = s => new TextEncoder().encode(s + "\0");
  const args = ["funktalk", "/" + IMAGE, ...given].map(encode);

  const ask = path => {                         // blocks, which only a worker may do
    const r = new XMLHttpRequest();
    r.open("GET", path, false);
    r.send();
    if (r.status !== 200 && r.status !== 204) throw new Error(`the server answered ${r.status}`);
    return r;
  };
  const wait = id => {
    if (!server) throw new Error("this browser does not let programs wait for input here");
    for (;;) {
      const r = ask("line/" + id);
      if (r.status === 200) return r.responseText;
    }
  };
  const sleep = ms => {
    if (shared) return void Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
    for (const end = performance.now() + ms; (ms = end - performance.now()) > 0;)
      if (ms > 5 && server) ask("sleep?" + Math.floor(ms));
  };

  // Never run ahead of the page, or an endless print would bury it.
  const flush = more => {
    last = performance.now();
    if (!pending.length) return;
    postMessage({ output: pending, more });
    pending = []; chars = 0; sent++;
    if (!shared) { if (more && server) wait(ack); return; }
    for (let seen; (seen = Atomics.load(control, 2)) < sent;) Atomics.wait(control, 2, seen);
  };
  const print = (fd, bytes) => {
    const text = decoders[fd].decode(bytes, { stream: true });
    if (!text) return;
    if (text.includes("VM error: out of memory")) full = true;
    const tail = pending.at(-1);
    if (tail && tail.fd === fd) tail.text += text; else pending.push({ fd, text });
    chars += text.length;
    if (chars > FLUSH_CHARS || performance.now() - last > FLUSH_MS) flush(true);
  };
  const readLine = () => {
    flush();
    postMessage({ wantsLine: true });
    if (!shared) {
      line = new TextEncoder().encode(wait(id));
      return;
    }
    Atomics.wait(control, 0, 0);
    line = typed.slice(0, Atomics.load(control, 1));
    Atomics.store(control, 0, 0);
  };
  const buffers = function* (list, count) {
    for (let i = 0; i < count; i++) {
      const at = view().getUint32(list + 8 * i, true), size = view().getUint32(list + 8 * i + 4, true);
      if (size) yield mem().subarray(at, at + size);
    }
  };
  const strings = (table, buffer) => {
    for (const s of args) { view().setUint32(table, buffer, true); mem().set(s, buffer); table += 4; buffer += s.length; }
    return OK;
  };
  const grow = (file, size) => {
    if (size > file.bytes.length) {
      const bigger = new Uint8Array(Math.max(size, file.bytes.length * 2));
      bigger.set(file.bytes.subarray(0, file.size));
      file.bytes = bigger;
    }
  };

  const wasi = {
    args_sizes_get(count, size) {
      view().setUint32(count, args.length, true);
      view().setUint32(size, args.reduce((n, s) => n + s.length, 0), true);
      return OK;
    },
    args_get: strings,
    environ_sizes_get(count, size) { view().setUint32(count, 0, true); view().setUint32(size, 0, true); return OK; },
    environ_get: () => OK,
    clock_time_get(clock, _, out) {
      const ms = clock === 0 ? performance.timeOrigin + performance.now() : performance.now();
      view().setBigUint64(out, BigInt(Math.round(ms * 1000)) * 1000n, true);
      return OK;
    },
    poll_oneoff(subs, events, count, out) {     // the VM only ever sleeps
      flush();
      const at = subs + 8, clock = view().getUint32(at + 8, true), absolute = view().getUint16(at + 32, true) & 1;
      let ms = Number(view().getBigUint64(at + 16, true)) / 1e6;
      if (absolute) ms -= clock === 0 ? performance.timeOrigin + performance.now() : performance.now();
      if (ms > 0) sleep(ms);
      mem().fill(0, events, events + 32);
      mem().copyWithin(events, subs, subs + 8);
      view().setUint32(out, 1, true);
      return OK;
    },
    proc_exit(code) { throw new Exit(code); },

    fd_prestat_get(fd, out) {
      if (fd !== 3) return BADF;
      view().setUint32(out, 0, true); view().setUint32(out + 4, 1, true);
      return OK;
    },
    fd_prestat_dir_name(fd, at) { mem()[at] = 47; return OK; },
    fd_fdstat_get(fd, out) {
      if (fd > 3 && !open.has(fd)) return BADF;
      mem().fill(0, out, out + 24);
      mem()[out] = fd < 3 ? 2 : fd === 3 ? 3 : 4;
      if (open.get(fd)?.append) view().setUint16(out + 2, 1, true);
      view().setBigUint64(out + 8, fd < 3 ? 0x4an : ~0n & 0x1fffffffn, true);   // a console cannot seek
      view().setBigUint64(out + 16, 0x1fffffffn, true);
      return OK;
    },
    fd_fdstat_set_flags(fd, flags) { if (open.has(fd)) open.get(fd).append = flags & 1; return OK; },
    path_open(dir, _, path, length, create, rights, _inherit, flags, out) {
      const name = new TextDecoder().decode(mem().slice(path, path + length)).replace(/^(\.?\/)+/, "");
      if (!name || name === ".") return INVAL;
      let file = disk.get(name);
      if (file && create & 4) return EXIST;
      if (!file) {
        if (!(create & 1)) return NOENT;
        disk.set(name, file = { bytes: new Uint8Array(256), size: 0 });
      }
      if (create & 8) {                       // truncate
        file.size = 0;
        if (name === IMAGE) file.saved = true;
      }
      open.set(next, { file, at: 0, append: flags & 1 });
      view().setUint32(out, next++, true);
      return OK;
    },
    fd_close(fd) { open.delete(fd); return OK; },
    fd_seek(fd, offset, whence, out) {
      const f = open.get(fd);
      if (!f) return fd < 3 ? 70 : BADF;
      const at = Number(offset) + [0, f.at, f.file.size][whence];
      if (at < 0) return INVAL;
      f.at = at;
      view().setBigUint64(out, BigInt(at), true);
      return OK;
    },
    fd_read(fd, list, count, out) {
      const f = open.get(fd);
      if (fd !== 0 && !f) return BADF;
      if (fd === 0 && !line.length) readLine();
      let total = 0;
      for (const into of buffers(list, count)) {
        const from = fd === 0 ? line : f.file.bytes.subarray(f.at, f.file.size);
        const n = Math.min(into.length, from.length);
        into.set(from.subarray(0, n));
        if (fd === 0) line = line.slice(n); else f.at += n;
        total += n;
        if (n < into.length) break;
      }
      view().setUint32(out, total, true);
      return OK;
    },
    fd_write(fd, list, count, out) {
      const f = open.get(fd);
      if (fd !== 1 && fd !== 2 && !f) return BADF;
      let total = 0;
      for (const from of buffers(list, count)) {
        if (f) {
          if (f.append) f.at = f.file.size;
          grow(f.file, f.at + from.length);
          f.file.bytes.set(from, f.at);
          f.at += from.length;
          f.file.size = Math.max(f.file.size, f.at);
        } else print(fd, from.slice());
        total += from.length;
      }
      view().setUint32(out, total, true);
      return OK;
    },
  };

  let code = 0, crash = "";
  try {
    const instance = await WebAssembly.instantiate(module, { wasi_snapshot_preview1: wasi });
    memory = instance.exports.memory;
    instance.exports._start();
  } catch (e) {
    if (e instanceof Exit) code = e.code;
    else { code = -1; crash = full ? "out of memory" : String(e.message ?? e); }
  }
  flush();
  const saved = disk.get(IMAGE), request = disk.get(REQUEST);
  postMessage({ done: true, code, crash, files: [...disk].filter(([name]) => !name.startsWith("funktalk/")),
    request: request && new TextDecoder().decode(request.bytes.subarray(0, request.size)),
    image: code === 0 && saved.saved ? saved.bytes.slice(0, saved.size) : null });
};
