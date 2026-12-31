#!/bin/bash
echo uke1234 | sudo -S -p '' /sbin/shutdown -r now >/tmp/reboot.log 2>&1
echo "reboot requested rc=$?" >> /tmp/reboot.log
