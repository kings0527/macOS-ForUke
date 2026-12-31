/* SPDX-License-Identifier: MIT */
/*
 * uke_island_setup.c: Zero-dependency on-demand Dynamic Island self-patcher
 * and bindfs mounter for Xiaomi Pad 7 (uke) macOS 27.3 (26C5035r).
 *
 * Copies the local /System/Library/CoreServices/MenuBarAgent.app to
 * /private/var/db/uke-dynamic-island/MenuBarAgent.app, verifies all 5 original
 * 26C5035r arm64e instructions, applies the on-demand Dynamic Island patch,
 * ad-hoc signs it (reproducing the deterministic CDHash in TrustCache),
 * bind-mounts it over /System/Library/CoreServices/MenuBarAgent.app, and
 * restarts MenuBarAgent.
 *
 * Ships ZERO proprietary Apple binaries. Opt-out:
 *   touch /private/var/db/uke-dynamic-island-disabled
 */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#define ORIG_APP     "/System/Library/CoreServices/MenuBarAgent.app"
#define STAGE_DIR    "/private/var/db/uke-dynamic-island"
#define STAGE_APP    "/private/var/db/uke-dynamic-island/MenuBarAgent.app"
#define STAGE_BIN    "/private/var/db/uke-dynamic-island/MenuBarAgent.app/Contents/MacOS/MenuBarAgent"
#define DISABLE_FLAG "/private/var/db/uke-dynamic-island-disabled"
#define BIND_MOUNT   "/private/var/ngpu/npu/bin/uke-bind-mount"
#define EXPECTED_SZ  15876048LL
#define ARM64E_BASE  0x4000u

typedef struct {
    uint32_t off;
    uint32_t orig;
    uint32_t repl;
} patch_t;

static const patch_t kPatches[] = {
    { 0x1AE3ECu, 0xD0002B28u, 0x14000067u },
    { 0x134020u, 0x91134274u, 0x4F00E400u },
    { 0x13402Cu, 0x91028288u, 0x9115C268u },
    { 0x134038u, 0x91050288u, 0x91184268u },
    { 0x134044u, 0xFD48CA60u, 0x4F00E400u },
};

static int run_cmd(char *const argv[]) {
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid == 0) {
        execv(argv[0], argv);
        _exit(127);
    }
    int st = 0;
    while (waitpid(pid, &st, 0) < 0) {
        if (errno != EINTR) return -1;
    }
    return (WIFEXITED(st) && WEXITSTATUS(st) == 0) ? 0 : -1;
}

static int already_mounted(void) {
    struct statfs sf;
    if (statfs(ORIG_APP, &sf) != 0) return 0;
    return (strcmp(sf.f_fstypename, "bindfs") == 0);
}

static int verify_or_patch_staged(void) {
    int fd = open(STAGE_BIN, O_RDWR);
    if (fd < 0) return -1;
    struct stat st;
    if (fstat(fd, &st) != 0 || st.st_size != EXPECTED_SZ) {
        close(fd);
        return -1;
    }
    int already_patched = 1;
    for (size_t i = 0; i < sizeof(kPatches) / sizeof(kPatches[0]); ++i) {
        uint32_t w = 0;
        if (pread(fd, &w, 4, (off_t)(ARM64E_BASE + kPatches[i].off)) != 4) {
            close(fd);
            return -1;
        }
        if (w != kPatches[i].repl) {
            already_patched = 0;
            if (w != kPatches[i].orig) {
                fprintf(stderr, "[uke-island] mismatch at +0x%x: got 0x%08x\n", kPatches[i].off, w);
                close(fd);
                return -1;
            }
        }
    }
    if (already_patched) {
        close(fd);
        return 1; /* already patched & signed */
    }
    for (size_t i = 0; i < sizeof(kPatches) / sizeof(kPatches[0]); ++i) {
        uint32_t w = kPatches[i].repl;
        if (pwrite(fd, &w, 4, (off_t)(ARM64E_BASE + kPatches[i].off)) != 4) {
            close(fd);
            return -1;
        }
    }
    fsync(fd);
    close(fd);
    return 0; /* freshly patched, needs codesign */
}

int main(void) {
    if (access(DISABLE_FLAG, F_OK) == 0) {
        printf("[uke-island] disabled via %s\n", DISABLE_FLAG);
        return 0;
    }
    if (already_mounted()) {
        printf("[uke-island] already bind-mounted\n");
        return 0;
    }

    mkdir(STAGE_DIR, 0755);
    int state = verify_or_patch_staged();
    if (state < 0) {
        /* Freshly stage from System MenuBarAgent.app */
        char *rm_argv[] = { "/bin/rm", "-rf", STAGE_APP, NULL };
        (void)run_cmd(rm_argv);
        char *cp_argv[] = { "/bin/cp", "-R", ORIG_APP, STAGE_APP, NULL };
        if (run_cmd(cp_argv) != 0) {
            fprintf(stderr, "[uke-island] cp -R failed\n");
            return 1;
        }
        state = verify_or_patch_staged();
        if (state < 0) {
            fprintf(stderr, "[uke-island] unsupported MenuBarAgent build (not 26C5035r)\n");
            (void)run_cmd(rm_argv);
            return 1;
        }
    }
    if (state == 0) {
        char *cs_argv[] = {
            "/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none",
            "--preserve-metadata=identifier,entitlements", "--generate-entitlement-der",
            "--digest-algorithm=sha256", STAGE_APP, NULL
        };
        if (run_cmd(cs_argv) != 0) {
            fprintf(stderr, "[uke-island] codesign failed\n");
            return 1;
        }
        printf("[uke-island] patched and signed %s\n", STAGE_APP);
    }

    const char *mounter = (access(BIND_MOUNT, X_OK) == 0) ? BIND_MOUNT : "/usr/local/bin/uke-bind-mount";
    char *bm_argv[] = { (char *)mounter, STAGE_APP, ORIG_APP, NULL };
    if (run_cmd(bm_argv) != 0) {
        fprintf(stderr, "[uke-island] uke-bind-mount failed\n");
        return 1;
    }
    char *ka_argv[] = { "/usr/bin/killall", "-9", "MenuBarAgent", NULL };
    (void)run_cmd(ka_argv);
    printf("[uke-island] Dynamic Island active\n");
    return 0;
}
