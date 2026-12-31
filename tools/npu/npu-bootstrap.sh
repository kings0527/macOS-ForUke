#!/bin/sh
# SPDX-License-Identifier: MIT
# SM7675 Hexagon NPU / ANE boot bootstrap for Xiaomi Pad 7 (uke)
set -e

if [ -f /private/var/db/x1e-npu-disabled ]; then
    echo "[uke-npu] disabled via /private/var/db/x1e-npu-disabled"
    exit 0
fi

SRC=/private/var/ngpu/npu
mkdir -p /usr/local/bin /usr/local/lib/dsp /usr/local/libexec

for f in uke-bind-mount uke-island-setup x1e-npud x1e-ane-stat x1e-npu-bench; do
    if [ -f "$SRC/bin/$f" ]; then
        ln -sf "$SRC/bin/$f" "/usr/local/bin/$f"
    fi
done
if [ -f "$SRC/bin/x1e-aned" ]; then
    ln -sf "$SRC/bin/x1e-aned" /usr/local/libexec/x1e-aned
    ln -sf "$SRC/bin/x1e-aned" /usr/local/bin/x1e-aned
fi
for f in libcdsprpc.dylib libX1EAneBridge.dylib; do
    if [ -f "$SRC/lib/$f" ]; then
        ln -sf "$SRC/lib/$f" "/usr/local/lib/$f"
    fi
done
if [ -f "$SRC/dsp/libx1e_npu_skel.so" ]; then
    cp -f "$SRC/dsp/libx1e_npu_skel.so" /usr/local/lib/dsp/libx1e_npu_skel.so
fi

# Bring up SM7675 CDSP PAS if not yet running (stage 11 = CDSP_UP)
cur=$(/usr/sbin/sysctl -n debug.x1e_cdsp_pas 2>/dev/null || echo 0)
if [ "$cur" != "11" ]; then
    /usr/sbin/sysctl -w debug.x1e_cdsp_pas=2 >/dev/null 2>&1 || true
    i=0
    while [ "$i" -lt 50 ]; do
        cur=$(/usr/sbin/sysctl -n debug.x1e_cdsp_pas 2>/dev/null || echo 0)
        [ "$cur" = "11" ] && break
        sleep 0.1
        i=$((i + 1))
    done
fi

if [ "$cur" != "11" ]; then
    echo "[uke-npu] CDSP did not reach stage=11 (got $cur), sleeping"
    sleep 30
    exit 1
fi

# Enable verified SM7675 CDSP cache coherency fast path
/usr/sbin/sysctl -w debug.x1e_cdsp_coherent=1 >/dev/null 2>&1 || true

if [ ! -f /usr/local/lib/dsp/fastrpc_shell_unsigned_3 ]; then
    echo "[uke-npu] missing /usr/local/lib/dsp/fastrpc_shell_unsigned_3; copy from device vendor/dsp/cdsp"
    sleep 60
    exit 0
fi

exec /usr/local/bin/x1e-npud
