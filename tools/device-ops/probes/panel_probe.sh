#!/system/bin/sh
echo "== id =="; /data/local/tmp/su -c 'id; getenforce' 2>&1
echo "== cmdline =="; /data/local/tmp/su -c 'cat /proc/cmdline' 2>&1
echo "== dmesg panel =="; /data/local/tmp/su -c 'dmesg | grep -iE "o82|tianma|csot|nt36532|dsi_display|panel_name|primary" | head -25' 2>&1
echo "== sys panel =="; /data/local/tmp/su -c 'ls /sys/class/panel 2>/dev/null; cat /sys/class/panel/*/name 2>/dev/null; cat /sys/class/drm/*/status 2>/dev/null' 2>&1