# funk, disco and the website. Nothing is compiled: the VM is a Wasm module, the
# same for every system, see vm/update.sh. `nix build .#vm` builds it from source.
{
  lib,
  stdenvNoCC,
  makeWrapper,
  cacert,
  git,
  python3,
  wasmtime,
  src,
}:
stdenvNoCC.mkDerivation {
  name = "funktalk";
  inherit src;
  nativeBuildInputs = [ makeWrapper ];
  dontConfigure = true;
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    share=$out/share/funktalk
    mkdir -p "$share"
    cp -r LICENSE THIRD-PARTY.md docs ide lib tools vm website "$share"
    wrap() {
      makeWrapper ${lib.getExe python3} "$out/bin/$1" --add-flags "$share/$2" \
        --set PYTHONDONTWRITEBYTECODE 1 \
        --set-default SSL_CERT_FILE ${cacert}/etc/ssl/certs/ca-bundle.crt \
        --prefix PATH : ${
          lib.makeBinPath [
            git
            wasmtime
          ]
        }
    }
    wrap funk tools/funk.py
    wrap disco tools/disco.py
    wrap funktalk-website website/server.py
    runHook postInstall
  '';
  doInstallCheck = true;
  installCheckPhase = ''
    runHook preInstallCheck
    export HOME=$TMPDIR
    [ "$(echo '[1, 2, 3].map({ n | n * n })' | $out/bin/funk)" = "=> [1, 4, 9]" ]
    runHook postInstallCheck
  '';
  meta = {
    description = "A small language on a Smalltalk VM in WebAssembly";
    license = with lib.licenses; [
      bsd3
      mit
    ];
    mainProgram = "funk";
  };
}
