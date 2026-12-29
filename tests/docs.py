"""Do the programs in the tutorial and in the website's guide still work?

In docs/tutorial.md and website/llms.txt every ```funk is followed by a ```text with what it prints. The guide
does not say what comes out, so there only errors count. In examples/leetcode the comment after each print is what it prints."""
import html, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).parent.parent
passed = failed = 0

def run(program, input=""):
    r = subprocess.run([ROOT / "bin/funk"], input=program, capture_output=True, text=True, timeout=60)
    out = re.sub(r" +$", "", r.stdout + r.stderr, flags=re.M)
    return re.sub(r"^defined .*\n", "", out, flags=re.M)      # only a prompt says that

def check(name, got, want):
    global passed, failed
    if got == want:
        passed += 1
    else:
        failed += 1
        print(f"FAILED {name}\n--- got\n{got}--- wanted\n{want}")

for name in ("docs/tutorial.md", "website/llms.txt"):
    text = (ROOT / name).read_text()
    blocks = re.findall(r"^```funk\n(.*?)^```\n```text\n(.*?)^```$", text, re.S | re.M)
    check(f"every program in {name} has its output", len(blocks), text.count("```funk"))
    for program, output in blocks:
        line = text[:text.index(program)].count("\n") + 1
        check(f"{name}:{line}", run(program), output)

guide = (ROOT / "website/index.html").read_text()
for program in re.findall(r"<pre>(.*?)</pre>", guide, re.S):
    out = run(html.unescape(program))
    check("website/index.html: " + program.splitlines()[0], re.findall(r"^(?:line .*|.*[Ee]xpected .*|.*unknown .*|\w*(?:Error|Bug): .*)$", out, re.M), [])

for file in sorted((ROOT / "examples/leetcode").glob("*.funk")):
    r = subprocess.run([ROOT / "bin/funk", file], capture_output=True, text=True, timeout=60)
    check(f"examples/leetcode/{file.name}", r.stdout + r.stderr, "".join(w + "\n" for w in re.findall(r"^  print\(.*\) +# (.*)$", file.read_text(), re.M)))
print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
