#!/bin/sh
# Fetch the pinned x1e NPU userland sources from sqlsec/Snapdragon-Hackintosh.
# Usage: fetch-x1e-sources.sh [destination]   (default /private/var/ngpu/npu-src)
set -eu

UPSTREAM="https://github.com/sqlsec/Snapdragon-Hackintosh.git"
COMMIT="c0d3d9870e02ab16f64d8cd9a497426002b2ec89"
DEST="${1:-/private/var/ngpu/npu-src}"

if [ -d "$DEST/.git" ]; then
    echo "[npu] using existing checkout $DEST"
    git -C "$DEST" fetch --depth 1 origin "$COMMIT"
    git -C "$DEST" checkout --detach FETCH_HEAD
    exit 0
fi

mkdir -p "$DEST"
git -C "$DEST" init -q
git -C "$DEST" remote add origin "$UPSTREAM"
git -C "$DEST" config core.sparseCheckout true
cat > "$DEST/.git/info/sparse-checkout" <<'EOF'
/tools/cdsp-npu/
/tools/stage1-kc/native-cdsp/
/tools/stage1-kc/native-display/
EOF
git -C "$DEST" fetch --depth 1 origin "$COMMIT"
git -C "$DEST" checkout -q --detach FETCH_HEAD
echo "[npu] sources ready at $DEST (tools/cdsp-npu)"
