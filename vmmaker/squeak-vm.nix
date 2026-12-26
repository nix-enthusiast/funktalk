# Production Spur Cog VM, built with upstream's own `mvm` script.
{
  lib,
  stdenv,
  src,
  runtimeLibs,
  file,
  gnum4,
  makeWrapper,
  perl,
  pkg-config,
}:
let
  buildDir =
    {
      x86_64-linux = "linux64x64";
      aarch64-linux = "linux64ARMv8";
    }
    .${stdenv.hostPlatform.system};

  # Same YYYYMMDDhhmm stamp that upstream's git smudge filter would write.
  stamp = builtins.substring 0 12 (src.lastModifiedDate or "197001010000");
in
stdenv.mkDerivation {
  pname = "opensmalltalk-vm";
  version = "0-${stamp}";
  inherit src;

  patches = [ ./no-absolute-tool-paths.patch ];

  # There is no .git here, so the filter cannot run. Fill in what it would.
  # mvm refuses to build while $Rev$ is unexpanded.
  postPatch = ''
    substituteInPlace \
      platforms/Cross/vm/sqSCCSVersion.h \
      platforms/Cross/plugins/sqPluginsSCCSVersion.h \
      --replace-quiet '$Rev$' '$Rev: ${stamp} $' \
      --replace-quiet '$Date$' '$Date: ${stamp} $' \
      --replace-quiet '$URL$' '$URL: https://github.com/OpenSmalltalk/opensmalltalk-vm $' \
      --replace-quiet '$CommitHash$' '$CommitHash: ${src.shortRev or "unknown"} $'
    patchShebangs scripts building platforms/unix/config
  '';

  nativeBuildInputs = [
    file
    gnum4
    makeWrapper
    perl
    pkg-config
  ];
  buildInputs = runtimeLibs;

  hardeningDisable = [ "all" ];
  enableParallelBuilding = true;
  dontConfigure = true; # mvm runs configure itself
  dontStrip = true; # keep symbols, this VM exists to be debugged

  buildPhase = ''
    runHook preBuild
    export MAKEFLAGS="-j$NIX_BUILD_CORES"
    pushd building/${buildDir}/squeak.cog.spur/build
    echo y | ./mvm nix
    popd
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p $out/lib
    cp -r products/nix/lib/squeak $out/lib/squeak
    vmdir=$(echo $out/lib/squeak/*-64bit)
    makeWrapper "$vmdir/squeak" $out/bin/squeak \
      --set-default SQUEAK_PLUGINS "$vmdir" \
      --prefix LD_LIBRARY_PATH : "$vmdir:${lib.makeLibraryPath runtimeLibs}"
    runHook postInstall
  '';

  doInstallCheck = true;
  installCheckPhase = ''
    runHook preInstallCheck
    $out/bin/squeak -version
    runHook postInstallCheck
  '';

  meta = {
    description = "OpenSmalltalk virtual machine (64-bit Spur, Cog JIT)";
    homepage = "https://github.com/OpenSmalltalk/opensmalltalk-vm";
    license = lib.licenses.mit;
    mainProgram = "squeak";
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  };
}
