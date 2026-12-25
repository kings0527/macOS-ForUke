echo "== partitions =="; cat /proc/partitions 2>&1 | head -40
echo "== by-name =="; ls -l /dev/block/by-name/ 2>&1 | grep -iE "userdata|super|boot_a|vendor_boot_a" | head -10
echo "== blockdev userdata =="; blockdev --getsize64 /dev/block/by-name/userdata 2>&1
echo "== blockdev sda =="; cat /sys/block/sda/size 2>&1
echo "== dt /proc/device-tree model =="; cat /proc/device-tree/model 2>&1; echo