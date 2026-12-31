#!/bin/bash
exec 2>&1
/tmp/displayplacer "id:CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6 res:1344x898 hz:144 color_depth:4 scaling:on origin:(0,0) degree:0 enabled:true"
echo "set_rc=$?"
sleep 5
echo "--- CG current ---"
osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); var m=$.CGDisplayCopyDisplayMode($.CGMainDisplayID()); JSON.stringify([$.CGDisplayModeGetWidth(m),$.CGDisplayModeGetHeight(m),$.CGDisplayModeGetPixelWidth(m),$.CGDisplayModeGetPixelHeight(m)]);' 2>&1
echo
echo "--- displayplacer summary ---"
/tmp/displayplacer list 2>&1 | head -10
echo "--- ByHost ---"
plutil -p ~/Library/Preferences/ByHost/com.apple.windowserver.displays.*.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -6
echo "--- system plist ---"
plutil -p /Library/Preferences/com.apple.windowserver.displays.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -6
