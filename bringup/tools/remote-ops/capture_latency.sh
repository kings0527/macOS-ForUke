#!/bin/bash
L=/tmp/latency_stream.log
: > "$L"
/usr/bin/log stream --style compact --predicate 'process == "WindowServer" OR process == "System Settings" OR process == "SecurityPrivacyExtension" OR process == "GeneralSettings" OR process == "LocalAuthenticationRemoteService" OR process == "ExtensionKit" OR process == "coreauthd" OR process == "tccd" OR process == "opendirectoryd" OR process == "launchservicesd"' >> "$L" 2>&1 &
pid=$!
sleep 45
kill $pid 2>/dev/null
wait $pid 2>/dev/null
echo "==== capture done ====" >> "$L"
