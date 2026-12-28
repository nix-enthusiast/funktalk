# The VM from source, to compare with vm/prebuilt or to change it.
{
  runCommand,
  perl,
  python3,
  wasmCC,
  src,
  vmSource,
}:
runCommand "funktalk-vm"
  {
    nativeBuildInputs = [
      perl
      python3
      wasmCC
    ];
    hardeningDisable = [ "all" ];
    WASM_CC = "${wasmCC.targetPrefix}clang";
    VMM_TREE = vmSource;
  }
  ''
    mkdir $out
    bash ${src}/build.sh $out/funktalk.wasm
    DESKTOP=1 bash ${src}/build.sh $out/desktop.wasm
  ''
