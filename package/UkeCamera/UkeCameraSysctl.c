// SPDX-License-Identifier: MIT
/*
 * UkeCameraSysctl.c - opt-in diagnostics for the Stage-1 uke OV13B10 camera probe.
 *
 *   kern.unixnu_cam_run   RW int (root): 1 = probe chip ID, 2 = single RAW10 frame
 *   kern.unixnu_cam_stats RD string: probe/capture counters, errors, SMMU/IRQ state
 *   kern.unixnu_cam_raw   RD opaque (root): 2640*1184 bytes of captured RAW10
 *
 * The heavy lifting lives in UkeCameraProbe.cpp.  Nothing here runs until a root
 * write to unixnu_cam_run, so the camera is untouched during normal boot.
 */
#include <sys/types.h>
#include <sys/sysctl.h>
#include <sys/errno.h>
#include <sys/proc.h>
#include <sys/kauth.h>
#include <libkern/libkern.h>
#include <stdint.h>
#include <stddef.h>

extern int uke_camera_run(int mode);
extern int uke_camera_format_stats(char *buf, size_t cap);
extern const void *uke_camera_raw_pointer(void);
extern uint32_t uke_camera_raw_bytes(void);

static int uke_cam_is_root(void)
{
    return kauth_cred_getuid(kauth_cred_get()) == 0;
}

static int uke_cam_run_sysctl SYSCTL_HANDLER_ARGS
{
#pragma unused(oidp, arg1, arg2)
    int value = 0;
    int error = sysctl_handle_int(oidp, &value, 0, req);

    if (error || !req->newptr) {
        return error;
    }
    if (!uke_cam_is_root()) {
        return EPERM;
    }
    if (value < 0 || value > 2) {
        return EINVAL;
    }
    if (value == 0) {
        return 0;
    }
    return uke_camera_run(value);
}

static int uke_cam_stats_sysctl SYSCTL_HANDLER_ARGS
{
#pragma unused(oidp, arg1, arg2)
    char buf[2048];

    buf[0] = '\0';
    (void)uke_camera_format_stats(buf, sizeof(buf));
    buf[sizeof(buf) - 1U] = '\0';
    return sysctl_handle_string(oidp, buf, sizeof(buf), req);
}

static int uke_cam_raw_sysctl SYSCTL_HANDLER_ARGS
{
#pragma unused(oidp, arg1, arg2)
    const void *raw;
    uint32_t bytes;

    if (!uke_cam_is_root()) {
        return EPERM;
    }
    raw = uke_camera_raw_pointer();
    bytes = uke_camera_raw_bytes();
    if (raw == NULL || bytes == 0U) {
        return ENOENT;
    }
    return SYSCTL_OUT(req, raw, bytes);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_cam_run,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_cam_run_sysctl, "I",
            "SM7675 camera Stage 1 (root): 1=probe OV13B10 ID, 2=capture one RAW10 frame");

SYSCTL_PROC(_kern, OID_AUTO, unixnu_cam_stats,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_cam_stats_sysctl, "A",
            "SM7675 camera Stage 1 OV13B10 probe/RAW10 capture diagnostics");

SYSCTL_PROC(_kern, OID_AUTO, unixnu_cam_raw,
            CTLTYPE_OPAQUE | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_cam_raw_sysctl, "",
            "SM7675 OV13B10 Mode-2 RAW10 frame (2104x1184, IFE stride 2640 bytes, root only)");

/* Keep a defined symbol in this translation unit even when the archive is linked
 * with a linker that does not pull in constructor-less C files otherwise. */
void uke_camera_sysctl_anchor(void)
{
}
