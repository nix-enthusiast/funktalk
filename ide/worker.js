// Runs the VM with a screen, see vm/desktop.c. This is the part of WASI that it uses:
// a clock, sleeping, and files. Those under funktalk/ are the screen, the events and
// the clipboard. The others are on a disk, of which there are two kinds: the folder that
// ide.py serves, or for the website, one that the page keeps in the browser.
const EVENTS = 256, HEAD = 4;
const OK = 0, BADF = 8, EXIST = 20, INVAL = 28, IO = 29, ISDIR = 31, NOENT = 44, NOTEMPTY = 55;
const FLUSH_MS = 500;
class Exit { constructor(code) { this.code = code; } }

/** By way of ide.py. This thread may block, so it simply waits. */
function served() {
  const ask = (method, path, body, type = "") => {
    const r = new XMLHttpRequest();
    r.open(method, path, false);
    r.responseType = type;
    r.setRequestHeader("X-FunkTalk", "1");
    r.send(body);
    return r;
  };
  const url = name => name.split("/").map(encodeURIComponent).join("/");
  const json = path => { const r = ask("GET", path); return r.status === 200 ? JSON.parse(r.responseText) : null; };
  const done = r => r.status === 204;
  return {
    stat: name => json("stat/" + url(name)),
    list: name => json("list/" + url(name)),
    read(name) { const r = ask("GET", "files/" + url(name), null, "arraybuffer"); return r.status === 200 ? new Uint8Array(r.response) : null; },
    write: (name, bytes) => done(ask("PUT", "files/" + url(name), bytes)),
    folder: name => done(ask("POST", "folder/" + url(name))),
    remove: name => done(ask("DELETE", "files/" + url(name))),
    rename: (from, to) => done(ask("POST", "rename/" + url(from), new TextEncoder().encode(to))),
  };
}

/** All in memory here, and the page writes every change to the browser's database.
 *  files: name -> { bytes, time }, without bytes for a folder. */
function kept(files) {
  const about = (name, f) => ({ name: name.split("/").pop(), dir: !f.bytes, size: f.bytes?.length ?? 0, time: f.time });
  const inside = name => [...files.keys()].filter(n => n.startsWith(name && name + "/"));
  const put = (name, file) => { files.set(name, file); postMessage({ keep: name, file }); return true; };
  const drop = name => { files.delete(name); postMessage({ drop: name }); return true; };
  return {
    stat: name => files.has(name) ? about(name, files.get(name)) : null,
    list: name => inside(name).filter(n => !n.slice(name && name.length + 1).includes("/")).map(n => about(n, files.get(n))),
    read: name => files.get(name)?.bytes?.slice() ?? null,
    write: (name, bytes) => put(name, { bytes, time: Date.now() }),
    folder: name => !files.has(name) && put(name, { time: Date.now() }),
    remove: name => files.has(name) && !inside(name).length && drop(name),
    rename(from, to) {
      if (!files.has(from)) return false;
      if (from === to) return true;
      for (const n of [from, ...inside(from)]) { put(to + n.slice(from.length), files.get(n)); drop(n); }
      return true;
    },
  };
}

onmessage = async ({ data: { shared, image, files: own } }) => {
  const disk = own ? kept(own) : served();
  const control = new Int32Array(shared, 0, HEAD + EVENTS * 8), clip = new Uint8Array(shared, control.byteLength);
  let seen = 0, clipSeen = 0, memory, next = 4;
  const view = () => new DataView(memory.buffer), mem = () => new Uint8Array(memory.buffer);
  const text = (at, n) => new TextDecoder().decode(mem().slice(at, at + n));
  const encode = s => new TextEncoder().encode(s);

  // ---- files that are open, in memory until they are stored
  const statOf = name => {
    if (!name) return { dir: true, size: 0, time: 0 };
    const f = files.get(name);
    return f ? { dir: false, size: f.size, time: f.time } : disk.stat(name);
  };
  const files = new Map();                    // name -> { bytes, size, dirty }, while open
  const open = new Map();                     // fd -> { file, name, at } or { dir }
  let problem = "";
  const store = (name, f) => {
    if (!f.dirty) return true;
    let ok = false;
    try { ok = disk.write(name, f.bytes.slice(0, f.size)); } catch {}
    if (ok) f.dirty = false;
    const now = ok ? "" : `${name} could not be saved. Is ide.py still running?`;
    if (now !== problem) postMessage({ problem: problem = now });
    f.tried = performance.now();
    return ok;
  };
  const storeOld = () => { for (const [name, f] of files) if (f.dirty && performance.now() - Math.max(f.dirty, f.tried ?? 0) > FLUSH_MS) store(name, f); };
  const changed = f => { f.dirty ||= performance.now(); f.time = Date.now(); };
  const grow = (f, size) => {
    if (size <= f.bytes.length) return;
    const bigger = new Uint8Array(Math.max(size, f.bytes.length * 2, 4096));
    bigger.set(f.bytes.subarray(0, f.size));
    f.bytes = bigger;
  };

  // ---- the three special files
  let head = [], rect, pixels, filled;
  const draw = bytes => {                     // see vm/desktop.c for what is in them
    const words = new Uint32Array(bytes.buffer, bytes.byteOffset, bytes.length >> 2);
    for (let i = 0; i < words.length;) {
      if (!rect) {
        head.push(words[i++]);
        if (head.length < 6) continue;
        const [width, height, left, top, right, bottom] = head;
        head = [];
        rect = { width, height, left, top, right, bottom };
        pixels = new Uint32Array((right - left) * (bottom - top));
        filled = 0;
      }
      for (const end = Math.min(words.length, i + pixels.length - filled); i < end; i++) {
        const p = words[i];                   // 0xAARRGGBB, a canvas wants red first
        pixels[filled++] = 0xff000000 | (p & 0xff) << 16 | p & 0xff00 | p >> 16 & 0xff;
      }
      if (filled === pixels.length) { postMessage({ ...rect, pixels: pixels.buffer }, [pixels.buffer]); rect = null; }
    }
  };
  const special = {
    "funktalk/screen": { write: draw },
    "funktalk/events": {
      read(into) {
        const written = Atomics.load(control, 0);
        if (written - seen > EVENTS) seen = written - EVENTS;
        if (seen === written || into.length < 32) return 0;
        const at = HEAD + (seen++ % EVENTS) * 8;
        into.set(new Uint8Array(control.slice(at, at + 8).buffer));
        return 32;
      },
    },
  };
  let clipboard = new Uint8Array(0);
  const openClipboard = create => {
    const changes = Atomics.load(control, 1);
    if (changes !== clipSeen) { clipSeen = changes; clipboard = clip.slice(0, Atomics.load(control, 2)); }
    const parts = [];
    let at = 0;
    return create ? { write: b => parts.push(b.slice()), close: async () => {
        clipboard = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
        parts.reduce((n, p) => (clipboard.set(p, n), n + p.length), 0);
        postMessage({ clip: new TextDecoder().decode(clipboard).replace(/\r/g, "\n") });
      } }
      : { read: into => { const n = Math.min(into.length, clipboard.length - at); into.set(clipboard.subarray(at, at += n)); return n; } };
  };

  const buffers = function* (list, count) {
    for (let i = 0; i < count; i++) {
      const at = view().getUint32(list + 8 * i, true), size = view().getUint32(list + 8 * i + 4, true);
      if (size) yield mem().subarray(at, at + size);
    }
  };
  const nameAt = (dir, at, n) => {
    const parts = [];
    const base = dir === 3 ? "" : open.get(dir)?.dir ?? "";
    for (const p of (base + "/" + text(at, n)).split("/")) {
      if (p === "..") parts.pop();
      else if (p && p !== ".") parts.push(p);
    }
    // The image sees the served folder as /image, for some want a folder around theirs.
    // Whatever they put next to it lands inside as well.
    if (parts[0] === "image") parts.shift();
    return parts.join("/");
  };
  const putStat = (out, s) => {
    mem().fill(0, out, out + 64);
    mem()[out + 16] = s.dir ? 3 : 4;
    view().setBigUint64(out + 24, 1n, true);
    view().setBigUint64(out + 32, BigInt(s.size), true);
    for (const at of [40, 48, 56]) view().setBigUint64(out + at, BigInt(Math.round(s.time)) * 1000000n, true);
    return OK;
  };
  const strings = values => ({
    sizes(count, size) {
      view().setUint32(count, values.length, true);
      view().setUint32(size, values.reduce((n, s) => n + s.length, 0), true);
      return OK;
    },
    get(table, buffer) {
      for (const s of values) { view().setUint32(table, buffer, true); mem().set(s, buffer); table += 4; buffer += s.length; }
      return OK;
    },
  });
  const now = clock => clock === 0 ? performance.timeOrigin + performance.now() : performance.now();
  let printed = "";
  const root = { dir: "" };

  const args = strings(["smalltalk", "/image/" + image].map(s => encode(s + "\0"))), env = strings([encode(`UTC_OFFSET=${-new Date().getTimezoneOffset() * 60}\0`)]);
  const wasi = {
    args_sizes_get: args.sizes, args_get: args.get, environ_sizes_get: env.sizes, environ_get: env.get,
    clock_time_get(clock, _, out) { view().setBigUint64(out, BigInt(Math.round(now(clock) * 1000)) * 1000n, true); return OK; },
    poll_oneoff(subs, events, count, out) {   // the VM only ever sleeps
      storeOld();
      const clock = view().getUint32(subs + 16, true), absolute = view().getUint16(subs + 40, true) & 1;
      let ms = Number(view().getBigUint64(subs + 24, true)) / 1e6;
      if (absolute) ms -= now(clock);
      if (ms > 0) Atomics.wait(control, 0, seen, ms);     // or until something is pressed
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
      const f = open.get(fd);
      if (fd > 3 && !f) return BADF;
      mem().fill(0, out, out + 24);
      mem()[out] = fd < 3 ? 2 : fd === 3 || f.dir !== undefined ? 3 : 4;
      if (f?.append) view().setUint16(out + 2, 1, true);
      view().setBigUint64(out + 8, fd < 3 ? 0x4an : 0x1fffffffn, true);
      view().setBigUint64(out + 16, 0x1fffffffn, true);
      return OK;
    },
    fd_fdstat_set_flags(fd, flags) { if (open.has(fd)) open.get(fd).append = flags & 1; return OK; },
    fd_filestat_get(fd, out) {
      const f = open.get(fd);
      if (!f && fd > 3) return BADF;
      return putStat(out, f?.file ? { size: f.file.size, time: f.file.time } : { dir: fd === 3 || f?.dir !== undefined, size: 0, time: 0 });
    },
    fd_filestat_set_size(fd, size) {
      const f = open.get(fd)?.file;
      if (!f) return BADF;
      size = Number(size);
      grow(f, size);
      if (size > f.size) f.bytes.fill(0, f.size, size);
      f.size = size;
      changed(f);
      return OK;
    },
    path_filestat_get(dir, _, at, n, out) {
      const s = statOf(nameAt(dir, at, n));
      return s ? putStat(out, s) : NOENT;
    },
    path_open(dir, _, at, n, create, rights, _inherit, flags, out) {
      const name = nameAt(dir, at, n);
      let entry;
      if (special[name]) entry = { ...special[name] };
      else if (name === "funktalk/clipboard") entry = openClipboard(create & 1);
      else {
        const s = statOf(name);
        if (create & 2 || s?.dir) {
          if (!s) return NOENT;
          if (!s.dir) return 54;
          entry = { dir: name };
        } else {
          if (s && create & 1 && create & 4) return EXIST;
          if (!s && !(create & 1)) return NOENT;
          let file = files.get(name);
          if (!file) {
            if (s && !(create & 8)) {
              const bytes = disk.read(name);
              if (!bytes) return IO;
              file = { bytes, size: bytes.length, time: s.time, users: 0 };
            } else file = { bytes: new Uint8Array(0), size: 0, time: Date.now(), users: 0 };
            files.set(name, file);
            if (!s) { changed(file); if (!store(name, file)) { files.delete(name); return IO; } }
          }
          if (create & 8) { file.size = 0; changed(file); }
          file.users++;
          entry = { file, name, at: 0, append: flags & 1 };
        }
      }
      open.set(next, entry);
      view().setUint32(out, next++, true);
      return OK;
    },
    fd_close(fd) {
      const f = open.get(fd);
      if (!f) return BADF;
      open.delete(fd);
      f.close?.();
      if (f.file && !--f.file.users && store(f.name, f.file)) files.delete(f.name);
      return OK;
    },
    fd_sync(fd) { const f = open.get(fd); return f?.file && !store(f.name, f.file) ? IO : OK; },
    fd_seek(fd, offset, whence, out) {
      const f = open.get(fd);
      if (!f?.file) return fd < 3 || f ? 70 : BADF;
      const at = Number(offset) + [0, f.at, f.file.size][whence];
      if (at < 0) return INVAL;
      f.at = at;
      view().setBigUint64(out, BigInt(at), true);
      return OK;
    },
    fd_read(fd, list, count, out) {
      const f = open.get(fd);
      if (fd > 2 && !f) return BADF;
      if (f?.dir !== undefined) return ISDIR;
      let total = 0;
      for (const into of buffers(list, count)) {
        let n = 0;
        if (f?.read) n = f.read(into);
        else if (f?.file) {
          const from = f.file.bytes.subarray(f.at, f.file.size);
          n = Math.min(into.length, from.length);
          into.set(from.subarray(0, n));
          f.at += n;
        }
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
        total += from.length;
        if (!f) { printed = (printed + new TextDecoder().decode(from.slice())).slice(-2000); continue; }
        if (f.write) { f.write(from); continue; }
        if (!f.file) return BADF;
        if (f.append) f.at = f.file.size;
        grow(f.file, f.at + from.length);
        if (f.at > f.file.size) f.file.bytes.fill(0, f.file.size, f.at);
        f.file.bytes.set(from, f.at);
        f.at += from.length;
        f.file.size = Math.max(f.file.size, f.at);
        changed(f.file);
      }
      view().setUint32(out, total, true);
      return OK;
    },
    fd_readdir(fd, buffer, size, cookie, out) {
      const f = fd === 3 ? root : open.get(fd);
      if (f?.dir === undefined) return BADF;
      if (!cookie || !f.names) f.names = [{ name: ".", dir: true }, { name: "..", dir: true }, ...disk.list(f.dir) ?? [], ...f.dir || fd !== 3 ? [] : [{ name: "image", dir: true }]];
      let used = 0;
      for (let i = Number(cookie); i < f.names.length && used < size; i++) {
        const name = encode(f.names[i].name), entry = new Uint8Array(24 + name.length), v = new DataView(entry.buffer);
        v.setBigUint64(0, BigInt(i + 1), true);
        v.setUint32(16, name.length, true);
        entry[20] = f.names[i].dir ? 3 : 4;
        entry.set(name, 24);
        const part = entry.subarray(0, size - used);
        mem().set(part, buffer + used);
        used += part.length;
      }
      view().setUint32(out, used, true);
      return OK;
    },
    random_get(at, size) {
      const bytes = new Uint8Array(size);
      for (let i = 0; i < size; i += 65536) crypto.getRandomValues(bytes.subarray(i, i + 65536));
      mem().set(bytes, at);
      return OK;
    },
    path_create_directory(dir, at, n) { return disk.folder(nameAt(dir, at, n)) ? OK : EXIST; },
    path_remove_directory(dir, at, n) { return disk.remove(nameAt(dir, at, n)) ? OK : NOTEMPTY; },
    path_unlink_file(dir, at, n) {
      const name = nameAt(dir, at, n);
      files.delete(name);
      return disk.remove(name) ? OK : NOENT;
    },
    path_rename(dir, at, n, dir2, at2, n2) {
      const from = nameAt(dir, at, n), to = nameAt(dir2, at2, n2), f = files.get(from);
      if (f && !store(from, f)) return IO;
      if (!disk.rename(from, to)) return NOENT;
      files.delete(to);
      if (f) { files.delete(from); files.set(to, f); for (const o of open.values()) if (o.file === f) o.name = to; }
      return OK;
    },
  };

  let crash = "";
  try {
    const module = await WebAssembly.compileStreaming(fetch("desktop.wasm"));
    const instance = await WebAssembly.instantiate(module, { wasi_snapshot_preview1: wasi });
    memory = instance.exports.memory;
    instance.exports._start();
  } catch (e) {
    if (!(e instanceof Exit)) crash = printed.trim().split("\n").slice(0, 12).join("\n") || String(e.message ?? e);
    else if (e.code) crash = printed.trim();
  }
  for (const [name, f] of files) store(name, f);
  postMessage({ done: true, crash });
};
