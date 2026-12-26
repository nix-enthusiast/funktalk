# Working on the VM with VMMaker

FunkTalk runs on the C that VMMaker generates. Nothing here is needed to use
FunkTalk or to change the language.

    nix develop .#vmmaker      # on Linux, the first run compiles a VM
    vmm clone                  # ./opensmalltalk-vm, Cog branch
    vmm image                  # builds image/Spur64VMMaker.image
    vmm open

FunkTalk uses the 32-bit stack VM: `generateSqueakSpurStackVM` in the image, and
`src/spur32.stack` in the checkout. To run it on
a changed one, build from the checkout instead of the pinned source:

    nix develop .#vm
    VMM_TREE=$PWD/opensmalltalk-vm vm/update.sh
    funk examples/first.funk

## The edit loop

1. In the image, regenerate the untouched sources once and commit the result
   inside `opensmalltalk-vm`. The image loads the newest VMMaker, which can be
   ahead of the checked-in `src/`, and you want that difference out of the way.

       [VMMaker generateSqueakSpurStack64VM] valueSupplyingAnswer: false.

2. Change some Slang, for example in `StackInterpreter`, and run it again.
3. Read what it did to the C: `git diff src/spur64.stack`
4. Compile and run it:

       vmm build stack debug
       vmm run stack debug some.image
       VMM_DEBUGGER="lldb --" vmm run stack debug some.image

   Use `gdb --args` as the debugger on Linux.

The stack VM is a plain interpreter, so it is the easier place to start. For
the JIT use `generateSqueakSpurCog64VM`, `src/spur64.cog` and `vmm build cog`.

## macOS (Apple silicon)

`vmm image` and `vmm open` use the official Squeak VM, which upstream's script
downloads. `vmm build` needs the full Xcode, because the Command Line Tools have
no `ibtool`:

    sudo xcode-select -s /Applications/Xcode.app
    sudo xcodebuild -license accept

Nix does not supply the compiler here. `vmm` runs upstream's makefiles with a
clean environment and Apple's tools, because they rely on BSD `sed` and the
Xcode SDK.

## Files

- `vmm.sh`: the `vmm` command
- `squeak-vm.nix`: the Linux bootstrap VM, built from a pinned revision
- `no-absolute-tool-paths.patch` (Linux only): upstream calls `/bin/rm`,
  `/usr/bin/pkg-config` and `/usr/bin/ldd` directly. NixOS has none of them.
  The build still "succeeds" there, but drops UnicodePlugin and produces a
  launcher that cannot start.
