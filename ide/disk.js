// A disk inside the browser, for the website: the files of a Smalltalk, downloaded once
// and kept in IndexedDB. They never leave this computer.
let database, writing = Promise.resolve();

const done = request => new Promise((resolve, reject) => {
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});
const store = mode => database.transaction("files", mode).objectStore("files");

/** name -> { bytes, time }, empty the first time. */
export async function open(name) {
  const request = indexedDB.open(name, 1);
  request.onupgradeneeded = () => request.result.createObjectStore("files");
  database = await done(request);
  const all = store("readonly"), [names, files] = await Promise.all([done(all.getAllKeys()), done(all.getAll())]);
  return new Map(names.map((n, i) => [n, files[i]]));
}
export const clear = () => done(store("readwrite").clear());

const change = action => {
  writing = writing.then(() => done(action(store("readwrite")))).catch(e => alert(`The browser could not save this: ${e.message}`));
};
export const keep = (name, file) => change(files => files.put(file, name));
export const drop = name => change(files => files.delete(name));

/** Downloads the zip, or asks for it, and unpacks it onto the disk. */
export async function fill({ name, download }, say, choose) {
  let zip;
  try {
    const reply = await fetch(download);
    if (!reply.ok) throw new Error(reply.status);
    const total = Number(reply.headers.get("Content-Length")), parts = [];
    let size = 0;
    for (const reader = reply.body.getReader();;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      size += value.length;
      const mb = n => Math.round(n / 1048576);
      say(`Downloading ${name} from ${new URL(download).host}, only this time\n${mb(size)}${total ? ` of ${mb(total)}` : ""} MB`);
    }
    zip = new Blob(parts);
  } catch {
    zip = await choose(`${name} could not be downloaded. You can get the file yourself and choose it here:\n${download}`);
  }
  say(`Unpacking ${name}…`);
  const files = await unzip(new Uint8Array(await zip.arrayBuffer()));
  const image = [...files.keys()].find(n => /\.image$/i.test(n));
  if (!image) throw new Error("There is no image in this file.");
  // Only what is next to the image, without the folder around it.
  const folder = image.slice(0, image.lastIndexOf("/") + 1), wanted = new Map();
  const all = store("readwrite");
  for (const [n, bytes] of files) {
    if (!n.startsWith(folder)) continue;
    const parts = n.slice(folder.length).split("/"), file = { bytes, time: Date.now() };
    for (let i = 1; i < parts.length; i++) wanted.set(parts.slice(0, i).join("/"), { time: Date.now() });
    wanted.set(parts.join("/"), file);
  }
  for (const [n, file] of wanted) all.put(file, n);
  await new Promise((resolve, reject) => { all.transaction.oncomplete = resolve; all.transaction.onabort = () => reject(all.transaction.error); });
  return wanted;
}

/** name -> bytes. The list of what is in a zip is at its end. */
export async function unzip(zip) {
  const view = new DataView(zip.buffer, zip.byteOffset, zip.length), files = new Map();
  let end = zip.length - 22;
  while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("This is not a zip file.");
  let at = view.getUint32(end + 16, true);
  for (let n = view.getUint16(end + 10, true); n > 0; n--) {
    if (view.getUint32(at, true) !== 0x02014b50) throw new Error("The zip file is damaged.");
    const method = view.getUint16(at + 10, true), packed = view.getUint32(at + 20, true), size = view.getUint32(at + 24, true);
    const long = view.getUint16(at + 28, true), more = view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
    const start = view.getUint32(at + 42, true), name = new TextDecoder().decode(zip.subarray(at + 46, at + 46 + long));
    at += 46 + long + more;
    if (name.endsWith("/") || name.startsWith("__MACOSX/")) continue;
    const from = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true);
    const data = zip.subarray(from, from + packed);
    if (method !== 0 && method !== 8) throw new Error(`${name} is packed in a way this cannot read.`);
    const bytes = method === 0 ? data.slice()
      : new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
    if (bytes.length !== size) throw new Error(`${name} is damaged.`);
    files.set(name, bytes);
  }
  return files;
}
