#!/usr/bin/env bash
# Thin wrapper around the Ink Studio CLI.
# Usage: ink.sh render watcher --t 2.6 --colored --out out/w.png
set -euo pipefail

if [ -n "${INK_STUDIO_HOME:-}" ]; then
  ROOT="$INK_STUDIO_HOME"
elif [ -f "./cli/ink-studio.js" ]; then
  ROOT="$PWD"
else
  echo "ink.sh: no checkout found. Set INK_STUDIO_HOME, or run from an ink-studio checkout." >&2
  echo "Clone: git clone https://github.com/siliconjungle/shapeshift-labs-ink-studio" >&2
  exit 2
fi
CLI="$ROOT/cli/ink-studio.js"

if ! command -v node >/dev/null 2>&1; then
  echo "ink.sh: node not found; Ink Studio needs Node 18+" >&2
  exit 127
fi

if [ ! -f "$CLI" ]; then
  echo "ink.sh: CLI not found at $CLI" >&2
  echo "Set INK_STUDIO_HOME to the checkout, or install with npm and use npx ink-studio." >&2
  exit 2
fi

case "${1:-}" in
  render)
    if [[ " $* " != *" --t "* ]]; then
      echo "ink.sh: warning: render without --t can be an empty pre-roll (t=0)." >&2
    fi
    ;;
esac

exec node "$CLI" "$@"
