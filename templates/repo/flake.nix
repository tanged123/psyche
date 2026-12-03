{
  description = "CHANGE ME";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
    git-hooks.url = "github:cachix/git-hooks.nix";
    git-hooks.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
      git-hooks,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs { inherit system; };
        # One list of hooks: pre-commit locally, `nix flake check` in CI.
        hooks = git-hooks.lib.${system}.run {
          src = ./.;
          hooks = {
            nixfmt.enable = true;
            shellcheck.enable = true;
            check-merge-conflicts.enable = true;
            detect-private-keys.enable = true;
            end-of-file-fixer.enable = true;
            trim-trailing-whitespace.enable = true;
            # Add language checks here: clang-format, clang-tidy, rustfmt, clippy ...
            # Every agent correction should end up as a hook or test (ratchet).
          };
        };
      in
      {
        devShells.default = pkgs.mkShell {
          inherit (hooks) shellHook;
          packages =
            hooks.enabledPackages
            ++ (with pkgs; [
              git
              gh
              just
            ]);
        };
        checks.hooks = hooks;
        formatter = pkgs.nixfmt;
      }
    );
}
