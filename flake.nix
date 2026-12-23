{
  description = "Psyche portable settings, installer tools and repo template";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    (flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs { inherit system; };
        unfree = import nixpkgs {
          inherit system;
          config.allowUnfree = true;
        };
        core = with pkgs; [
          git
          ripgrep
          starship
        ];
        extras = with pkgs; [
          fzf
          jq
          zoxide
          direnv
          nix-direnv
          tmux
        ];
        # Nixpkgs ships no Chrome for Puppeteer on macOS; use the installed browser.
        mermaid =
          if pkgs.stdenv.isDarwin then
            pkgs.writeShellScriptBin "mmdc" ''
              : "''${PUPPETEER_EXECUTABLE_PATH:=/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
              [ -x "$PUPPETEER_EXECUTABLE_PATH" ] || { echo "mmdc: install Google Chrome or set PUPPETEER_EXECUTABLE_PATH" >&2; exit 1; }
              export PUPPETEER_EXECUTABLE_PATH
              exec ${pkgs.mermaid-cli}/bin/mmdc "$@"
            ''
          else
            pkgs.mermaid-cli;
        # GitHub's MCP server with the gh keychain token, read at launch. Works in
        # GUI agents (Claude Desktop) that never see the shell's environment.
        github-mcp = pkgs.writeShellApplication {
          name = "psyche-github-mcp";
          runtimeInputs = [
            pkgs.gh
            pkgs.github-mcp-server
          ];
          text = ''
            GITHUB_PERSONAL_ACCESS_TOKEN="$(gh auth token)" || { echo "psyche-github-mcp: run gh auth login" >&2; exit 1; }
            export GITHUB_PERSONAL_ACCESS_TOKEN
            exec github-mcp-server stdio --toolsets=default,actions "$@"
          '';
        };
        # CLIs agents drive: GitHub/CI, MCP server runtimes, diagrams, formatting.
        agent = with pkgs; [
          gh
          github-mcp
          nodejs
          uv
          shellcheck
          mermaid
          nixfmt
        ];
      in
      {
        packages = {
          default = pkgs.buildEnv {
            name = "psyche-core";
            paths = core;
          };
          extras = pkgs.buildEnv {
            name = "psyche-extras";
            paths = extras;
          };
          agent = pkgs.buildEnv {
            name = "psyche-agent";
            paths = agent;
          };
          font = pkgs.nerd-fonts.jetbrains-mono;
          vscode = unfree.vscode;
          inherit (pkgs)
            python3
            git
            ripgrep
            starship
            fzf
            jq
            zoxide
            direnv
            tmux
            kitty
            gh
            nodejs
            uv
            ;
        }
        // pkgs.lib.optionalAttrs pkgs.stdenv.isLinux { inherit (pkgs) ghostty; }
        // pkgs.lib.optionalAttrs pkgs.stdenv.isDarwin { inherit (pkgs) duti; };
        devShells.default = pkgs.mkShell {
          packages =
            core
            ++ (with pkgs; [
              python3
              shellcheck
              zsh
              bashInteractive
            ]);
        };
        checks.default =
          pkgs.runCommand "psyche-tests"
            {
              nativeBuildInputs = with pkgs; [
                python3
                git
                bashInteractive
                zsh
                rclone
                shellcheck
                openssl
              ];
            }
            ''
              cp -r ${self} src && chmod -R u+w src && cd src
              export HOME=$TMPDIR/home && mkdir -p $HOME
              shellcheck scripts/*.sh omarchy/*.sh omarchy/bin/* bash/.bashrc bash/extras.bashrc
              python3 scripts/test.py
              python3 review/test_review.py
              touch $out
            '';
        formatter = pkgs.nixfmt;
      }
    ))
    // {
      templates.repo = {
        path = ./templates/repo;
        description = "Greenfield repo: pinned Nix toolchain, hooks, CI, agent rules";
      };
      templates.default = self.templates.repo;
    };
}
