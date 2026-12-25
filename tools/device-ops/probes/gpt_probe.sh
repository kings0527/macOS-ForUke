#!/system/bin/sh
dd if=/dev/block/sda bs=4096 count=8 2>/dev/null | strings | grep -iE 'userdata|super|boot_a|vendor_boot_a' | head
echo '--- part name lookup ---'
for p in $(ls /dev/block/by-name); do :; done
ls -l /dev/block/by-name/userdata
echo '--- gpt header ---'
dd if=/dev/block/sda bs=512 skip=1 count=1 2>/dev/null | xxd | head -6