# vmm: short commands around the opensmalltalk-vm checkout.
# Installed into the dev shell by flake.nix.
set -euo pipefail

usage() {
  cat <<'EOF'
usage: vmm <command>

  clone                     clone opensmalltalk-vm (Cog branch) and patch it
  image                     build image/Spur64VMMaker.image (downloads a lot)
  open                      open the VMMaker image on the bootstrap VM
  build [flavour] [variant] compile the checkout's src/ into products/
                              flavour: cog (default), stack, sista
                              variant: release (default), assert, debug
  run [flavour] [variant] [args...]
                            run the VM made by `vmm build`

The checkout is ./opensmalltalk-vm unless VMM_TREE is set.
VMM_DEBUGGER="lldb --" vmm run ... starts the VM under a debugger
("gdb --args" on Linux).
EOF
}

die() { echo "vmm: $*" >&2; exit 1; }

tree=${VMM_TREE:-opensmalltalk-vm}
case $tree in /*) ;; *) tree=$PWD/$tree ;; esac
os=$(uname -s)

need_tree() { [ -d "$tree/image" ] || die "no checkout at $tree, run: vmm clone"; }

# On macOS, run something with Apple's tools only. Upstream's makefiles use BSD
# `sed -i ''`, which GNU sed from the Nix shell misreads, and Nix may point
# DEVELOPER_DIR and SDKROOT at its own SDK. Elsewhere this changes nothing.
host() {
  if [ "$os" != Darwin ]; then
    "$@"
    return
  fi
  local keep=() name
  for name in HOME USER LOGNAME TMPDIR TERM LANG SIGNING_IDENTITY; do
    [ -z "${!name:-}" ] || keep+=("$name=${!name}")
  done
  /usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin "${keep[@]}" "$@"
}

# The Command Line Tools lack ibtool, which compiles the app's menu.
need_xcode() {
  local dev
  dev=$(host xcode-select -p 2>/dev/null) || dev=
  [ -x "$dev/usr/bin/ibtool" ] || die "building needs the full Xcode, not only the Command Line Tools.
Install it, then run: sudo xcode-select -s /Applications/Xcode.app"
}

# Squeak wants a display even for scripted work.
with_display() {
  if [ "$os" = Linux ] && [ -z "${DISPLAY:-}" ]; then
    xvfb-run -a "$@"
  else
    "$@"
  fi
}

# Sets $flavour, $variant, $builddir and $shifted from the arguments, plus
# $product on Linux or $mvmflag and $app on macOS.
pick_vm() {
  flavour=cog variant=release shifted=0
  case "${1:-}" in cog | stack | sista) flavour=$1; shifted=1; shift ;; esac
  case "${1:-}" in release | assert | debug) variant=$1; shifted=$((shifted + 1)) ;; esac

  local arch
  case "$(uname -m)" in
    x86_64) arch=x64 ;;
    aarch64 | arm64) arch=ARMv8 ;;
    *) die "unsupported CPU $(uname -m)" ;;
  esac

  if [ "$os" = Darwin ]; then
    # One directory holds all three variants, each its own .app.
    builddir=$tree/building/macos64$arch/squeak.$flavour.spur
    [ -x "$builddir/mvm" ] || die "upstream has no $flavour build for macos64$arch"
    case $variant in
      release) mvmflag=-f app=Squeak.app ;;
      assert) mvmflag=-a app=SqueakAssert.app ;;
      debug) mvmflag=-d app=SqueakDebug.app ;;
    esac
    return
  fi

  arch=linux64$arch
  local leaf=build
  [ "$variant" = release ] || leaf=build.$variant
  builddir=$tree/building/$arch/squeak.$flavour.spur/$leaf
  [ -x "$builddir/mvm" ] || die "upstream has no $flavour/$variant build for $arch"
  product=vmm-$flavour-$variant
}

cmd=${1:-help}
[ $# -eq 0 ] || shift

case $cmd in
  clone)
    [ ! -e "$tree" ] || die "$tree already exists"
    # Blobless: full history for git log/blame, old file contents on demand.
    git clone --filter=blob:none -b Cog https://github.com/OpenSmalltalk/opensmalltalk-vm "$tree"
    cd "$tree"
    # Only the Linux build needs patching.
    if [ -n "${VMM_PATCH:-}" ]; then
      git apply --3way "$VMM_PATCH" ||
        die "the patch no longer applies, fix the paths listed in $VMM_PATCH by hand"
      git reset -q
    fi
    # Installs upstream's git hooks and fills in the version headers.
    ./scripts/updateSCCSVersions
    ;;

  image)
    need_tree
    cd "$tree/image"
    if [ -n "${VMM_BOOTSTRAP_VM:-}" ]; then
      with_display ./buildspurtrunkvmmaker64image.sh -vm "$VMM_BOOTSTRAP_VM"
    else
      host ./buildspurtrunkvmmaker64image.sh
    fi
    ;;

  open)
    need_tree
    cd "$tree/image"
    [ -f Spur64VMMaker.image ] || die "no VMMaker image yet, run: vmm image"
    if [ -n "${VMM_BOOTSTRAP_VM:-}" ]; then
      exec "$VMM_BOOTSTRAP_VM" Spur64VMMaker.image "$@"
    else
      exec ./Squeak.app/Contents/MacOS/Squeak Spur64VMMaker.image "$@"
    fi
    ;;

  build)
    need_tree
    pick_vm "$@"
    cd "$builddir"
    if [ "$os" = Darwin ]; then
      need_xcode
      # macOS kills an app whose signed binary was overwritten in place, so
      # assemble a new bundle. Object files live elsewhere and are kept.
      # No -j: the makefiles do not order the final bundle steps.
      rm -rf "$app"
      host ./mvm "$mvmflag"
      echo "built $builddir/$app"
      exit
    fi
    # "n" keeps the configured tree, so only changed files are recompiled.
    if [ -f config.h ]; then answer=n; else answer=y; fi
    export MAKEFLAGS=${MAKEFLAGS:--j$(nproc)}
    echo "$answer" | ./mvm "$product"
    echo "built $tree/products/$product/squeak"
    ;;

  run)
    need_tree
    pick_vm "$@"
    shift "$shifted"
    if [ "$os" = Darwin ]; then
      vm=$builddir/$app/Contents/MacOS/Squeak
      [ -x "$vm" ] || die "not built yet, run: vmm build $flavour $variant"
      # shellcheck disable=SC2086 # split on purpose: it is a command prefix
      host ${VMM_DEBUGGER:-} "$vm" "$@"
      exit
    fi
    # Skip upstream's launcher script: it puts the host's /usr/lib in front of
    # our libraries, which breaks Nix binaries on other distributions.
    # The directory name carries the version, so take the newest one.
    # shellcheck disable=SC2012 # the build chooses these names, they are plain
    vmdir=$(ls -td "$tree/products/$product"/lib/squeak/*-64bit 2>/dev/null | head -n 1) || true
    [ -n "$vmdir" ] || die "not built yet, run: vmm build $flavour $variant"
    export SQUEAK_PLUGINS=$vmdir
    export LD_LIBRARY_PATH=$vmdir:${VMM_LIBRARY_PATH:-}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
    # shellcheck disable=SC2086 # split on purpose: it is a command prefix
    exec ${VMM_DEBUGGER:-} "$vmdir/squeak" "$@"
    ;;

  help | -h | --help) usage ;;
  *) usage >&2; exit 1 ;;
esac
