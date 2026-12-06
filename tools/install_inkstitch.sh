#!/bin/sh
# Install the Ink/Stitch v3.3.0 Linux release (headless use from the command line) into ~/.local/inkstitch.
# The toolkit finds it there, or wherever $INKSTITCH points.
set -eu
VERSION=3.3.0
SHA256=162bc16bfb80f18e2343050ab03ddb1c3b39c654fbc868a4a742a28d42ff1c79  # tarball checked 6 Dec 2026
DEST="$HOME/.local"
TMP=$(mktemp -d)
curl -sSL -o "$TMP/inkstitch.tar.xz" \
  "https://github.com/inkstitch/inkstitch/releases/download/v$VERSION/inkstitch-$VERSION-linux-x86_64.tar.xz"
echo "$SHA256  $TMP/inkstitch.tar.xz" | sha256sum -c -
mkdir -p "$DEST"
rm -rf "$DEST/inkstitch"
tar -xJf "$TMP/inkstitch.tar.xz" -C "$DEST"
rm -rf "$TMP"
"$DEST/inkstitch/bin/inkstitch" --help >/dev/null 2>&1 || true
echo "Ink/Stitch $VERSION installed: $DEST/inkstitch/bin/inkstitch"
