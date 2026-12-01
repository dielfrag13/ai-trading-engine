{
  description = "ai-trading-engine: a C++ trading and backtesting engine, a React frontend and Python helper scripts";

  # The current stable release (specs/0003). Moving to the next one is its own PR.
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      # Only systems that are built and tested. Supporting another is one line here.
      systems = [ "x86_64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

      # Only `clang` and `clang++`. The full Clang package would also take over
      # `cc` and `c++`, and GCC is the default compiler (specs/0004).
      clangCommands =
        pkgs:
        pkgs.runCommand "clang-commands" { } ''
          mkdir -p $out/bin
          ln -s ${pkgs.clang}/bin/clang ${pkgs.clang}/bin/clang++ $out/bin/
        '';

      # The engine's C++ libraries (engine/specs/0001), found by CMake's find_package.
      engineLibraries =
        pkgs: with pkgs; [
          boost
          simdjson
          openssl
          spdlog
          gtest
          protobuf
          zlib
        ];

      # The build records its git commit (engine/plugins/specs/0001). A Nix build has no
      # .git folder, so the commit is passed in. `dirtyRev` is set when the tree had
      # uncommitted changes.
      gitCommit = self.rev or (nixpkgs.lib.removeSuffix "-dirty" (self.dirtyRev or "unknown"));
      gitModified = !(self ? rev) && self ? dirtyRev;

      # The engine, built with its release preset, with its tests run (specs/0004).
      engine =
        pkgs:
        pkgs.stdenv.mkDerivation {
          pname = "ai-trading-engine";
          version = "0.1.0";
          src = ./engine;

          nativeBuildInputs = [
            pkgs.cmake
            pkgs.ninja
          ];
          buildInputs = engineLibraries pkgs;
          # As in the dev shell, the flags come only from the CMake presets.
          hardeningDisable = [ "all" ];

          # The same commands as `just test-engine release`, in place of the default phases.
          configurePhase = ''
            runHook preConfigure
            cmake --preset release \
              -DENGINE_GIT_COMMIT=${gitCommit} \
              -DENGINE_GIT_MODIFIED=${if gitModified then "ON" else "OFF"}
            runHook postConfigure
          '';
          buildPhase = ''
            runHook preBuild
            cmake --build --preset release
            runHook postBuild
          '';
          doCheck = true;
          checkPhase = ''
            runHook preCheck
            ctest --preset release -j "$NIX_BUILD_CORES"
            runHook postCheck
          '';
          installPhase = ''
            runHook preInstall
            cmake --install build/release --prefix "$out"
            runHook postInstall
          '';

          meta.mainProgram = "ai-trading-engine";
        };
    in
    {
      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          # Nix's compiler wrapper adds hardening flags of its own. Turned off, so the
          # flags come only from the CMake presets and match in every build.
          hardeningDisable = [ "all" ];

          packages = with pkgs; [
            # C++ tools. GCC is the shell's default compiler. Clang is the second one.
            (clangCommands pkgs)
            clang-tools # clangd, clang-format, clang-tidy
            cmake
            ninja
            ccache
            gdb
            protobuf # protoc

            # Frontend
            nodejs
            pnpm

            # Scripts
            python3
            uv
            ruff

            # Task runner and launcher (specs/0004)
            just
            process-compose
          ];

          buildInputs = engineLibraries pkgs;

          env = {
            # uv uses the shell's Python and never downloads its own (specs/0003).
            UV_PYTHON = "${pkgs.python3}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
            # ccache's default check compares the compiler's timestamp, and every file in
            # the Nix store has the same one, so a new compiler could reuse old objects.
            CCACHE_COMPILERCHECK = "content";
          };
        };
      });

      packages = forAllSystems (pkgs: {
        engine = engine pkgs;
      });

      checks = forAllSystems (pkgs: {
        # Every Nix file in the repo is formatted (`nix fmt`).
        nix-format = pkgs.runCommand "nix-format" { nativeBuildInputs = [ pkgs.nixfmt ]; } ''
          find ${self} -name '*.nix' -exec nixfmt --check {} +
          touch $out
        '';

        # The engine builds and its tests pass (specs/0004).
        engine = engine pkgs;

        # The engine's C++ is formatted (`just fmt-engine`).
        engine-format = pkgs.runCommand "engine-format" { nativeBuildInputs = [ pkgs.clang-tools ]; } ''
          cd ${./engine}
          find . \( -name '*.cpp' -o -name '*.hpp' \) -print0 | xargs -0 clang-format --dry-run --Werror
          touch $out
        '';
      });

      formatter = forAllSystems (pkgs: pkgs.nixfmt-tree);
    };
}
