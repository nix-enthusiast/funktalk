#!/usr/bin/env bash
# Every test but the browser's. Needs python3, git and wasmtime, `nix develop` has them.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
bad=0
t() { # name, command...
  printf '%-10s ' "$1"; shift
  if "$@" > "$tmp/out" 2>&1; then tail -n 1 "$tmp/out"; else echo FAILED; tail -n 20 "$tmp/out"; bad=1; fi
}
cd "$tmp" || exit                       # some of them write files
t vm "$root/vm/update.sh" --check
t language "$root/bin/funk" "$root/tests/lang.funk"
t steps "$root/bin/funk" "$root/tests/steps.funk"
t objects "$root/bin/funk" "$root/tests/objects.funk"
t statics "$root/bin/funk" "$root/tests/statics.funk"
t ranges "$root/bin/funk" "$root/tests/ranges.funk"
t effects "$root/bin/funk" "$root/tests/effects.funk"
t maps "$root/bin/funk" "$root/tests/maps.funk"
t texts "$root/bin/funk" "$root/tests/texts.funk"
t std "$root/bin/funk" "$root/tests/std.funk"
t json "$root/bin/funk" "$root/tests/json.funk"
t "json too" python3 "$root/tests/json_random.py"
t libraries "$root/bin/funk" "$root/tests/tests.st"
t limits python3 "$root/tests/limits.py"
t errors "$root/tests/errors.sh"
t modules "$root/tests/modules.sh"
t sessions python3 "$root/tests/session.py"
t docs python3 "$root/tests/docs.py"
t funk "$root/tests/funk.sh"
t funkc python3 "$root/tests/funkc.py"
t disco "$root/tests/disco.sh"
t ide python3 "$root/tests/ide.py"
exit $bad
