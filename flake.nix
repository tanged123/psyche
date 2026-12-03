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
        # CLIs agents drive: GitHub/CI, MCP server runtimes, diagrams, formatting.
        agent = with pkgs; [
          gh
          nodejs
          uv
          shellcheck
          mermaid-cli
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
                shellcheck
              ];
            }
            ''
              cp -r ${self} src && chmod -R u+w src && cd src
              export HOME=$TMPDIR/home && mkdir -p $HOME
              shellcheck scripts/*.sh bash/.bashrc bash/extras.bashrc
              python3 scripts/test.py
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
