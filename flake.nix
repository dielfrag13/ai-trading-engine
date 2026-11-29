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

          # The engine's C++ libraries (engine/specs/0001), found by CMake's find_package.
          buildInputs = with pkgs; [
            boost
            simdjson
            openssl
            spdlog
            gtest
            protobuf
            zlib
          ];

          env = {
            # uv uses the shell's Python and never downloads its own (specs/0003).
            UV_PYTHON = "${pkgs.python3}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
          };
        };
      });

      checks = forAllSystems (pkgs: {
        # Every Nix file in the repo is formatted (`nix fmt`).
        nix-format = pkgs.runCommand "nix-format" { nativeBuildInputs = [ pkgs.nixfmt ]; } ''
          find ${self} -name '*.nix' -exec nixfmt --check {} +
          touch $out
        '';
      });

      formatter = forAllSystems (pkgs: pkgs.nixfmt-tree);
    };
}
