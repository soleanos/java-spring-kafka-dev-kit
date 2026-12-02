#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
command -v mise >/dev/null 2>&1 || { echo 'Installer Mise : https://mise.jdx.dev/getting-started' >&2; exit 1; }
mise install
mise run setup
