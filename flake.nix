{
  description = "FunkTalk, a small language on a Smalltalk VM in WebAssembly";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

    # The VM's source, only needed to build the VM. To change it, `vmm clone`
    # makes a checkout, see vmmaker/README.md.
    opensmalltalk-vm = {
      url = "github:OpenSmalltalk/opensmalltalk-vm/f51c20e0a9198ab1725dff0a846b5a14622eef2e";
      flake = false;
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      opensmalltalk-vm,
    }:
    let
      inherit (nixpkgs) lib;

      linuxSystems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      darwinSystems = [
        "aarch64-darwin"
      ];
      forSystems = systems: f: lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
      forAll = forSystems (linuxSystems ++ darwinSystems);

      # funk, disco and the website. Needs no C compiler.
      makeFunktalk =
        pkgs:
        pkgs.callPackage ./nix/package.nix {
          src = lib.fileset.toSource {
            root = ./.;
            fileset = lib.fileset.unions [
              ./LICENSE
              ./THIRD-PARTY.md
              ./docs
              ./ide
              ./lib
              ./tools
              ./vm
              ./website
            ];
          };
        };

      # A Smalltalk with windows on our VM, in the browser.
      makeIde =
        pkgs:
        pkgs.callPackage ./nix/ide.nix {
          src = lib.fileset.toSource {
            root = ./.;
            fileset = lib.fileset.unions [
              ./ide
              ./vm/prebuilt/desktop.wasm
            ];
          };
        };

      # vm/prebuilt from source, with clang and wasi-libc.
      wasmCC = pkgs: pkgs.pkgsCross.wasi32.stdenv.cc;
      makeVM =
        pkgs:
        pkgs.callPackage ./nix/vm.nix {
          wasmCC = wasmCC pkgs;
          src = ./vm;
          vmSource = opensmalltalk-vm;
        };

      # The specification as a PDF
      makeSpec =
        pkgs:
        pkgs.runCommand "funktalk-specification" { nativeBuildInputs = [ pkgs.asciidoctor ]; } ''
          mkdir $out
          bash ${./spec}/build.sh $out/funktalk.pdf
        '';

      app = pkgs: name: description: {
        type = "app";
        program = "${makeFunktalk pkgs}/bin/${name}";
        meta = { inherit description; };
      };

      # Runs all tests in a sandbox, for `nix flake check`.
      makeTests =
        pkgs:
        pkgs.stdenvNoCC.mkDerivation {
          name = "funktalk-tests";
          src = lib.fileset.toSource {
            root = ./.;
            fileset = lib.fileset.unions [
              ./LICENSE
              ./README.md
              ./THIRD-PARTY.md
              ./docs
              ./examples
              ./funkc
              ./ide
              ./lib
              ./spec
              ./tests
              ./tools
              ./vm
              ./website
            ];
          };
          nativeBuildInputs = basics pkgs;
          __darwinAllowLocalNetworking = true; # two tests start a server on localhost
          dontConfigure = true;
          # Zola wants certificates when it starts, though it loads nothing, and a sandbox has none
          buildPhase = ''
            export SSL_CERT_FILE=${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt
            python3 tests/run.py
          '';
          installPhase = "touch $out";
        };

      # What every shell for FunkTalk has: the tools, and bin/ on the PATH.
      basics = pkgs: [
        pkgs.git
        pkgs.python3
        pkgs.wasmtime
        pkgs.zola # the pages of the website
      ];
      shellHook = ''
        PATH=$(git rev-parse --show-toplevel 2>/dev/null || pwd)/bin:$PATH
        export FUNK_PYTHON=$(command -v python3)
      '';

      # ---- only for vmmaker/

      vmm = pkgs: pkgs.writeShellScriptBin "vmm" (builtins.readFile ./vmmaker/vmm.sh);

      # The native VM dlopen()s these, so linking against them is not enough: they
      # must also be on LD_LIBRARY_PATH at run time.
      runtimeLibs =
        pkgs: with pkgs; [
          alsa-lib
          cairo
          freetype
          glib
          libGL
          libevdev
          libpulseaudio
          libuuid
          libx11
          libxext
          libxrandr
          libxrender
          openssl
          pango
          zlib
        ];
      squeakVM =
        pkgs:
        pkgs.callPackage ./vmmaker/squeak-vm.nix {
          stdenv = pkgs.clangStdenv;
          src = opensmalltalk-vm;
          runtimeLibs = runtimeLibs pkgs;
        };

      vmmakerShellLinux =
        pkgs:
        pkgs.mkShell.override { stdenv = pkgs.clangStdenv; } {
          packages =
            (with pkgs; [
              # building the VM
              autoconf
              automake
              file
              gnum4
              perl # the repository's git filters are Perl scripts
              pkg-config
              # bootstrapping the image
              curl
              git
              gzip
              unzip
              wget
              which
              xvfb-run
              # poking at the result
              gdb
              strace
            ])
            ++ runtimeLibs pkgs
            ++ [
              (squeakVM pkgs)
              (vmm pkgs)
            ];

          # Nix adds -Werror=format-security by default, which this code
          # base does not pass, and fortify is noise in the -O0 debug VM.
          hardeningDisable = [ "all" ];

          VMM_BOOTSTRAP_VM = lib.getExe (squeakVM pkgs);
          VMM_PATCH = ./vmmaker/no-absolute-tool-paths.patch;
          VMM_LIBRARY_PATH = lib.makeLibraryPath (runtimeLibs pkgs);
        };

      # vmm runs upstream's scripts with Apple's own tools and Xcode, so the shell
      # stays small and brings no compiler of its own.
      vmmakerShellDarwin =
        pkgs:
        pkgs.mkShellNoCC {
          packages = [
            pkgs.git
            pkgs.perl # the repository's git filters are Perl scripts
            (vmm pkgs)
          ];
        };
    in
    {
      packages = forAll (pkgs: rec {
        default = funktalk;
        funktalk = makeFunktalk pkgs;
        ide = makeIde pkgs;
        vm = makeVM pkgs;
        spec = makeSpec pkgs;
      });

      apps = forAll (pkgs: rec {
        default = funk;
        funk = app pkgs "funk" "The FunkTalk interpreter";
        disco = app pkgs "disco" "The package manager and build tool of FunkTalk";
        website = app pkgs "funktalk-website" "A FunkTalk console in the browser";
        ide = {
          type = "app";
          program = lib.getExe (makeIde pkgs);
          meta.description = "A Smalltalk with windows on FunkTalk's VM, in the browser";
        };
      });

      checks = forAll (pkgs: {
        funktalk = makeFunktalk pkgs;
        tests = makeTests pkgs;
      });

      devShells = forAll (pkgs: {
        # For everything in FunkTalk itself
        default = pkgs.mkShellNoCC {
          packages = basics pkgs;
          inherit shellHook;
        };

        # For spec/build.sh, which makes the specification
        spec = pkgs.mkShellNoCC { packages = [ pkgs.asciidoctor ]; };

        # For vm/: adds what vm/update.sh needs
        vm = pkgs.mkShellNoCC {
          packages = basics pkgs ++ [
            (wasmCC pkgs)
            pkgs.patch
            pkgs.perl
          ];
          inherit shellHook;
          hardeningDisable = [ "all" ];
          WASM_CC = "${(wasmCC pkgs).targetPrefix}clang";
          VMM_TREE = opensmalltalk-vm;
        };

        # For changing the VM's own source in Slang
        vmmaker = if pkgs.stdenv.hostPlatform.isLinux then vmmakerShellLinux pkgs else vmmakerShellDarwin pkgs;
      });

      formatter = forAll (pkgs: pkgs.nixfmt);
    };
}
