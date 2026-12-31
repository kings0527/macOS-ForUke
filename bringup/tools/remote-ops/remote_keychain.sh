#!/bin/bash
exec 2>&1
echo "==== keychain before ===="
security show-keychain-info /Users/uke/Library/Keychains/login.keychain-db 2>&1
echo "==== unlock with user password ===="
security unlock-keychain -p uke1234 /Users/uke/Library/Keychains/login.keychain-db 2>&1
echo "unlock_rc=$?"
security show-keychain-info /Users/uke/Library/Keychains/login.keychain-db 2>&1
echo "==== query saved wifi password (existence only) ===="
security find-generic-password -D "AirPort network password" -a "iHangZhou" >/dev/null 2>&1
echo "wifi_password_query_rc=$?"
security find-generic-password -D "AirPort network password" -a "iHangZhou" 2>&1 | grep -E 'acct|svce|desc|labl' | head -8
echo "==== pw ===="
pmset -g batt
