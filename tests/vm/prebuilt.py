"""Is vm/prebuilt made from the sources in vm/? As in vm/update.sh."""
import hashlib
from support import *

vm = ROOT / "vm"
files = [*(vm / n for n in ("build.sh", "fix_interp.py", "plugins.py", "upstream.patch")),
         *sorted(vm.glob("*.c")), *sorted(vm.glob("*.h")), *sorted(vm.glob("shim/*.h"))]
now = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
check("vm/prebuilt is older than its sources, run: nix develop .#vm -c vm/update.sh",
      now, (vm / "prebuilt/sources.sha256").read_text().strip())
done()
