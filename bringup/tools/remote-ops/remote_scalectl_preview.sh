#!/bin/bash
exec 2>&1
D=CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6
echo "--- modes ---"
/tmp/scalectl modes --display "$D" 2>&1 | head -45
echo "--- preview add 1344x898 ---"
/tmp/scalectl add --display "$D" --sizes 1344x898 2>&1 | head -40
