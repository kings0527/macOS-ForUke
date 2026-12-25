echo "== id =="; id
echo "== /vendor/firmware =="; ls -ld /vendor/firmware; ls /vendor/firmware 2>&1 | head -5
echo "== /odm/firmware =="; ls -ld /odm/firmware; ls -la /odm/firmware 2>&1 | head -5
echo "== head test =="; head -c 8 /odm/firmware/CAMERA_ICP.b00 2>&1 | xxd | head -2
echo "== vendor fw count =="; ls /vendor/firmware 2>/dev/null | wc -l
echo "== odm fw names =="; ls /odm/firmware 2>/dev/null | head -100