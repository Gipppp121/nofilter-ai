#!/usr/bin/env sh
# nofilter-ai installer (macOS / Linux)
#   curl -fsSL https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main/install.sh | bash
# Puts nofilter in ~/.nofilter/app and links ~/.local/bin/nofilter. No sudo, nothing else touched.
set -eu

RAW="${NOFILTER_RAW:-https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main}"
APP="${NOFILTER_APP:-$HOME/.nofilter/app}"
BIN="${NOFILTER_BIN:-$HOME/.local/bin}"
FILES="nofilter.py catalog/models.json catalog/refusal-test.json web/chat.html"

say() { printf '\033[1m%s\033[0m\n' "$*"; }
die() { printf '\033[31mx %s\033[0m\n' "$*" >&2; exit 1; }

PY="$(command -v python3 || true)"
[ -n "$PY" ] || die "python3 not found. Install Python 3.9+ first (https://www.python.org/downloads/)."
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "Python 3.9+ required."

mkdir -p "$APP/catalog" "$APP/web" "$BIN"

SRC=""
case "$0" in
  */install.sh|install.sh) SRC="$(cd "$(dirname "$0")" && pwd)" ;;
esac
for f in $FILES; do
  if [ -n "$SRC" ] && [ -f "$SRC/$f" ]; then
    cp "$SRC/$f" "$APP/$f"
  elif command -v curl >/dev/null 2>&1; then
    curl -fsSL "$RAW/$f" -o "$APP/$f" || die "download failed: $f"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$APP/$f" "$RAW/$f" || die "download failed: $f"
  else
    die "need curl or wget"
  fi
done

chmod +x "$APP/nofilter.py"
ln -sf "$APP/nofilter.py" "$BIN/nofilter"
printf '\033[32m+ installed nofilter -> %s\033[0m\n' "$BIN/nofilter"

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "  add to PATH:  export PATH=\"$BIN:\$PATH\"   (put it in ~/.bashrc or ~/.zshrc)" ;;
esac
echo
"$PY" "$APP/nofilter.py" || true
echo
say "start chatting now (free cloud, no key):  nofilter chat"
