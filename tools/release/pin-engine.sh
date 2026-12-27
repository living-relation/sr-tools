#!/usr/bin/env bash
# Point the platform at a new SR Drawing engine release (go-live checklist step 4).
# Run inside a platform (IAP) checkout, on a branch made from dev. Changes two files, touches no server.
#   bash pin-engine.sh vX.Y.Z
# Then: scripts/deploy_scad_drawing_worker.sh --check   (this machine only), the app tests, and a PR into dev.
set -euo pipefail
TAG="${1:?usage: pin-engine.sh vX.Y.Z}"
case "$TAG" in v[0-9]*.[0-9]*.[0-9]*) ;; *) echo "tag must look like vX.Y.Z" >&2; exit 2 ;; esac
case "$TAG" in *-dev*) echo "a -dev build is not a release" >&2; exit 2 ;; esac
PIN=infra/server-setup/scad-drawing-engine.txt
HW=apps/spark_cad/src/features/viewer3d/data/hardware-names.json
[ -f "$PIN" ] && [ -f "$HW" ] || { echo "run this from the top of the platform checkout" >&2; exit 2; }
REPO="$(awk '$1 == "repo" { print $2 }' "$PIN")"
BASE="https://github.com/$REPO/releases/download/$TAG"
TARBALL="sr-drawing-engine-$TAG.tar.gz"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
for f in SHA256SUMS "$TARBALL" server-wheels.txt; do curl -sSfL -o "$tmp/$f" "$BASE/$f"; done
# the release's own list must agree with what was downloaded
( cd "$tmp" && grep -E " \*?($TARBALL|server-wheels.txt)\$" SHA256SUMS | sha256sum -c --quiet - )
tsha="$(sha256sum "$tmp/$TARBALL" | cut -d' ' -f1)"
lsha="$(sha256sum "$tmp/server-wheels.txt" | cut -d' ' -f1)"
mkdir "$tmp/x" && tar xzf "$tmp/$TARBALL" -C "$tmp/x" --strip-components=1
[ "$(cat "$tmp/x/SRDrawing/VERSION")" = "${TAG#v}" ] || { echo "the release holds version $(cat "$tmp/x/SRDrawing/VERSION"), not $TAG" >&2; exit 1; }
sed -i -E "s|^tag[[:space:]].*|tag      $TAG|; s|^tarball[[:space:]].*|tarball  $TARBALL $tsha|; s|^lock[[:space:]].*|lock     server-wheels.txt $lsha|" "$PIN"
cp "$tmp/x/SRDrawing/sheet2d/hardware_names.json" "$HW"
echo "pinned $REPO $TAG"; grep -E '^(repo|tag|tarball|lock)[[:space:]]' "$PIN"
echo "next: scripts/deploy_scad_drawing_worker.sh --check"
