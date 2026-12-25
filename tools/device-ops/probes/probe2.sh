echo "== read test odm zap =="; head -c 16 /odm/firmware/gen71100_zap.mbn | xxd; echo "rc=$?"
echo "== read test odm touch fw =="; head -c 16 /odm/firmware/novatek_nt36532_o82_fw_tm.bin | xxd; echo "rc=$?"
echo "== selinux =="; getenforce
echo "== try vendor fw via find =="; ls -la /vendor/ 2>&1 | head -20
echo "== kernel modules gpu =="; ls /vendor/lib/modules 2>&1 | head -5
echo "== getprop cpuid =="; getprop ro.boot.cpuid 2>&1; getprop ro.gfx 2>&1