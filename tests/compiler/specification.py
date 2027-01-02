"""Types every example of spec/funktalk.adoc into the prompt. Each block in funk is a session of its own."""
import concurrent.futures, os, pathlib, re, subprocess, tempfile
from support import ROOT, check, done
import host, session

fresh = session.fresh(host.TINY)
library = session.library(fresh)

def answers(inputs):
    image, out = fresh, []
    for text in inputs:
        try:
            program, _ = session.extend(image, text, library, host.HEAP)
        except session.CompileError as e:
            out.append(session.message(e, "one line"))      # the line within an example says nothing
            continue
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "s.image")
            path.write_bytes(program)
            r = subprocess.run(["wasmtime", "run", "--dir", f"{d}::/", host.VM, "/s.image"], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=60)
            if r.returncode == 0:
                image = path.read_bytes()
        out.append("\n".join(l.rstrip() for l in r.stdout.splitlines()))
    return out

text, sessions = (ROOT / "spec/funktalk.adoc").read_text(encoding="utf-8"), []
for m in re.finditer(r"^\[source[^\n]*,funk\]\n----\n(.*?)^----$", text, re.S | re.M):
    inputs, wanted = [], []
    for line in m[1].splitlines():
        if line.startswith("> "):
            inputs.append(line[2:])
            wanted.append([])
        elif line.startswith(". ") and not wanted[-1]:
            inputs[-1] += "\n" + line[2:]
        else:
            wanted[-1].append(line)
    sessions.append((text[:m.start()].count("\n") + 3, inputs, ["\n".join(w) for w in wanted]))
check("there are examples", len(sessions) > 30, True)
with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as pool:
    for (line, inputs, wanted), got in zip(sessions, pool.map(lambda s: answers(s[1]), sessions)):
        for i, w, g in zip(inputs, wanted, got):
            check(f"spec/funktalk.adoc:{line}: {i.splitlines()[0]}", g, w)
done()
