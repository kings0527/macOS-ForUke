/* SPDX-License-Identifier: MIT */
/*
 * uke_bind_mount.c: minimal bindfs mounter used by the 26C5035r Dynamic Island
 * self-patcher (uke_island_setup) on Xiaomi Pad 7 (uke) macOS 27.3.
 *
 * The kernel bindfs implementation only checks for the private
 * `com.apple.private.bindfs-allow` entitlement on the mounting process; the
 * filesystem itself is read-only and takes the lower directory path as the
 * mount data string.
 *
 * Usage:  uke-bind-mount <lower-directory> <mount-point>
 * Build:  clang -O2 -Wall -Wextra -arch arm64 uke_bind_mount.c -o uke-bind-mount
 *         codesign --force --sign - --timestamp=none \
 *           --entitlements uke-bind-mount.entitlements uke-bind-mount
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <lower-directory> <mount-point>\n", argv[0]);
        return 2;
    }
    if (mount("bindfs", argv[2], MNT_RDONLY, (void *)argv[1]) != 0) {
        fprintf(stderr, "mount bindfs failed: rc=-1 errno=%d (%s)\n", errno, strerror(errno));
        return 1;
    }
    printf("mount bindfs OK: %s -> %s\n", argv[1], argv[2]);
    return 0;
}
