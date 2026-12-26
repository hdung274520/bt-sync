#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(awk -F': *' '/^Version:/ {print $2; exit}' "$ROOT/debian/control")"
OUT="$ROOT/dist/bt-sync_${VERSION}_all.deb"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
chmod 0755 "$STAGE"

install -d -m 0755 "$ROOT/dist" \
    "$STAGE/DEBIAN" \
    "$STAGE/usr" \
    "$STAGE/usr/bin" \
    "$STAGE/etc" \
    "$STAGE/usr/lib" \
    "$STAGE/usr/lib/systemd" \
    "$STAGE/usr/lib/systemd/system"

install -m 0644 "$ROOT/debian/control" "$STAGE/DEBIAN/control"
install -m 0644 "$ROOT/debian/conffiles" "$STAGE/DEBIAN/conffiles"
install -m 0755 "$ROOT/debian/postinst" "$STAGE/DEBIAN/postinst"
install -m 0755 "$ROOT/debian/prerm" "$STAGE/DEBIAN/prerm"
install -m 0755 "$ROOT/debian/postrm" "$STAGE/DEBIAN/postrm"

install -m 0755 "$ROOT/bt-sync" "$STAGE/usr/bin/bt-sync"
install -m 0644 "$ROOT/bt-sync.conf" "$STAGE/etc/bt-sync.conf"
install -m 0644 "$ROOT/bt-sync.service" "$STAGE/usr/lib/systemd/system/bt-sync.service"

dpkg-deb --build --root-owner-group "$STAGE" "$OUT"
echo "Built $OUT"
