# Runs a Smalltalk image with its windows on our VM. Brings Cuis, a small relative of
# Squeak whose 32-bit image is on GitHub. Others go on the command line.
{
  lib,
  fetchurl,
  linkFarm,
  python3,
  writeShellScriptBin,
  src,
}:
let
  file =
    path: hash:
    fetchurl {
      name = baseNameOf path;
      url = "https://raw.githubusercontent.com/Cuis-Smalltalk/Cuis7-0/7c5091fba8df3d4fb5d61f98e3d3aa1138fac17f/CuisImage/${path}";
      inherit hash;
    };
  cuis = linkFarm "cuis" {
    "Cuis7.0-32.image" =
      file "32BitsImage/Cuis7.0-32.image" "sha256-lCwcCxUpmDkxgVvxJWFH6JQEau1Wv6tpu/d3PJHhZKs=";
    "Cuis7.0-32.changes" =
      file "32BitsImage/Cuis7.0-32.changes" "sha256-bN2sxbC8ielw9nagBjpfSvSpcumBprpRN2+LcXRYeoM=";
    "Cuis7.0.sources" =
      file "Cuis7.0.sources" "sha256-/1lcTPtLQocOjRQwFmjr6upON0DiG4m/vFum9x4AL1w=";
  };
in
writeShellScriptBin "funktalk-ide" ''
  export FUNK_IDE_IMAGE=${cuis} PYTHONDONTWRITEBYTECODE=1
  exec ${lib.getExe python3} ${src}/ide/ide.py "$@"
''
