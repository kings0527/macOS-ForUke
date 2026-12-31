#!/bin/bash
exec 2>&1
D=CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo uke1234 | sudo -S -p '' /tmp/scalectl add --display "$D" --sizes 1344x898 --apply
echo "apply_rc=$?"
echo "--- override file ---"
ls -la "/Library/Displays/Contents/Resources/Overrides/DisplayVendorID-610/DisplayProductID-756b" 2>&1
plutil -p "/Library/Displays/Contents/Resources/Overrides/DisplayVendorID-610/DisplayProductID-756b" 2>&1 | head -40
echo "--- backup ---"
ls -la "/Library/Application Support/ScaleCLI/" 2>&1
echo "--- display state before reboot ---"
/tmp/displayplacer list 2>&1 | head -9
