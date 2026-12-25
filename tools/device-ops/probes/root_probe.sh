#!/system/bin/sh
echo "== id =="; id; getenforce
echo "== userdata bytes =="; blockdev --getsize64 /dev/block/by-name/userdata
echo "== userdata sectors =="; blockdev --getsz /dev/block/by-name/userdata
echo "== sda partitions =="; cat /proc/partitions | grep -E " sda" | head -40
echo "== firmware sizes =="; du -sh /vendor/firmware /odm/firmware 2>&1
echo "== vendor fw list =="; ls -la /vendor/firmware 2>&1
echo "== cpuid =="; cat /proc/cpuid 2>&1; echo
echo "== props =="; getprop | grep -iE "cpuid|serial|unique|ecid|chip|sku" | head -20
echo "== dmesg touch =="; dmesg 2>/dev/null | grep -iE "tianma|csot|novatek|nt36532|touch|panel" | head -25
echo "== dt model =="; cat /proc/device-tree/model 2>&1; echo