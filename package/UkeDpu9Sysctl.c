// SPDX-License-Identifier: BSD-2-Clause-Patent
// Sysctl interface for SM7675 DPU 9.x UBWC 4.0 direct scanout (matches UniXNU-sheng BootDiagExport.c ABI):
//   - hw.unixnu_dpu_ubwc_scanout (RW int: 0=off, 1=apps, 2=all)
//   - kern.unixnu_dpu9_ubwc_diag (RD string: live MDSS UBWC 4.0 register & flip diagnostics)
#include <sys/types.h>
#include <sys/sysctl.h>
#include <sys/errno.h>
#include <sys/proc.h>
#include <sys/kauth.h>
#include <sys/vnode.h>
#include <sys/uio.h>
#include <sys/fcntl.h>
#include <libkern/libkern.h>
#include <libkern/crypto/sha2.h>
#include <stdint.h>
#include <stdbool.h>
#include "UkeOtaGpt.h"

extern int native_ufs_part_read(uint32_t lun, uint64_t lba, uint32_t blocks, void *dst) __attribute__((weak_import));
extern int native_ufs_ota_set_window(uint64_t first_lba, uint64_t blocks) __attribute__((weak_import));
extern int native_ufs_ota_write_lun4(uint64_t lba, uint32_t blocks, const void *src) __attribute__((weak_import));
extern int native_ufs_ota_sync_lun4(void) __attribute__((weak_import));
extern int native_ufs_ota_gpt_op(int op) __attribute__((weak_import));
extern int native_ufs_ota_get_boot_lun(uint32_t *out_lun) __attribute__((weak_import));

extern volatile int32_t native_dpu9_ubwc_mode;
extern volatile int32_t native_dpu9_stats[16];
extern volatile uint32_t native_dpu9_ubwc_diag[10];
extern volatile uint32_t native_dpu9_pcc_diag[8];
extern volatile uint32_t native_dpu9_color_diag[8];
extern int uke_dpu9_apply_cct(uint32_t kelvin);
extern int uke_dpu9_set_truetone(int32_t enable);
extern int uke_dpu9_set_pcc_gamma(int32_t enable);
extern volatile int32_t native_dpu9_cct_k;
extern volatile int32_t native_dpu9_pcc_mask;
extern volatile int32_t native_dpu9_truetone;
extern volatile int32_t native_dpu9_pcc_gamma;
extern volatile int32_t native_dpu9_dma_test;
extern volatile int32_t native_dpu9_cur_mode;
extern void uke_dpu9_format_dma_diag(char *buf, size_t cap);
extern void uke_dpu9_format_ctl_dump(char *buf, size_t cap);
extern void uke_dpu9_format_pipe_dump(char *buf, size_t cap);
extern volatile int32_t native_gpu_dcvs_ext[8];
extern volatile uint32_t native_gpu_llcc[16];
extern volatile uint32_t native_cpufreq_sched_ext[12];
extern volatile uint32_t native_legacy_swap_accepted_count;
extern volatile uint32_t native_legacy_swap_rejected_count;
extern volatile uint32_t native_legacy_rej_reason;
extern volatile uint32_t native_legacy_rej_state[3];
extern volatile uint32_t native_legacy_rej_options[3];
extern volatile uint64_t native_legacy_rej_surfaces[4];
extern bool native_dpu_ubwc_ready(void);

static int uke_dpu_ubwc_scanout_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    const bool ready = native_dpu_ubwc_ready();
    int value = ready ? (int)__atomic_load_n(&native_dpu9_ubwc_mode, __ATOMIC_ACQUIRE) : 0;
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value < 0 || value > 2) return EINVAL;
    if (value && !ready) return ENOTSUP;
    __atomic_store_n(&native_dpu9_ubwc_mode, (int32_t)value, __ATOMIC_RELEASE);
    return 0;
}

SYSCTL_PROC(_hw, OID_AUTO, unixnu_dpu_ubwc_scanout,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu_ubwc_scanout_sysctl, "I",
            "Enable DPU UBWC 4.0 direct scanout (0=off, 1=apps, 2=all)");

static int uke_dpu9_ubwc_diag_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = snprintf(buf, sizeof(buf),
        "reg=%d ready=%u mode=%d dec=0x%08x mdss144=0x%08x ctrl2=0x%08x pred=0x%08x hbb=%u flips=%u errs=%u errmask=0x%x entries=%u",
        (int)native_dpu9_stats[0],
        native_dpu_ubwc_ready() ? 1u : 0u,
        (int)__atomic_load_n(&native_dpu9_ubwc_mode, __ATOMIC_ACQUIRE),
        native_dpu9_ubwc_diag[1],
        native_dpu9_ubwc_diag[2],
        native_dpu9_ubwc_diag[3],
        native_dpu9_ubwc_diag[4],
        native_dpu9_ubwc_diag[9],
        native_dpu9_ubwc_diag[5],
        native_dpu9_ubwc_diag[6],
        native_dpu9_ubwc_diag[7],
        native_dpu9_ubwc_diag[8]);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_ubwc_diag,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_ubwc_diag_sysctl, "A",
            "SM7675 DPU 9.x UBWC 4.0 live diagnostics");

static int uke_gpu_dcvs_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int32_t mc = native_gpu_dcvs_ext[5];
    const int n = (mc == (-2147483647 - 1))
        ? snprintf(buf, sizeof(buf),
            "lvl=%d mhz=%d busy=%d%% active_floor=%d eff_top=%d temp=na early_wakes=%d therm_caps=%d",
            native_gpu_dcvs_ext[0], native_gpu_dcvs_ext[1], native_gpu_dcvs_ext[2],
            native_gpu_dcvs_ext[3], native_gpu_dcvs_ext[4], native_gpu_dcvs_ext[6], native_gpu_dcvs_ext[7])
        : snprintf(buf, sizeof(buf),
            "lvl=%d mhz=%d busy=%d%% active_floor=%d eff_top=%d temp=%d.%dC early_wakes=%d therm_caps=%d",
            native_gpu_dcvs_ext[0], native_gpu_dcvs_ext[1], native_gpu_dcvs_ext[2],
            native_gpu_dcvs_ext[3], native_gpu_dcvs_ext[4], mc / 1000, (mc < 0 ? -mc : mc) % 1000 / 100,
            native_gpu_dcvs_ext[6], native_gpu_dcvs_ext[7]);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_gpu_dcvs,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_gpu_dcvs_sysctl, "A",
            "SM7675 Adreno 732 GPU DCVS & scheduler live diagnostics");

static int uke_gpu_llcc_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = snprintf(buf, sizeof(buf),
        "en=%u gpu_st=%u htw_st=%u reprog=%u ver=0x%x banks=%u gpu=0x%x->0x%x htw=0x%x->0x%x route=0x%x/0x%x fail=%u/0x%x/0x%x",
        native_gpu_llcc[0], native_gpu_llcc[1], native_gpu_llcc[2],
        native_gpu_llcc[3], native_gpu_llcc[4], native_gpu_llcc[5],
        native_gpu_llcc[6], native_gpu_llcc[7], native_gpu_llcc[8],
        native_gpu_llcc[9], native_gpu_llcc[10], native_gpu_llcc[11],
        native_gpu_llcc[12], native_gpu_llcc[13], native_gpu_llcc[14]);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_gpu_llcc,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_gpu_llcc_sysctl, "A",
            "SM7675 Adreno 732 GPU LLCC (SCID 9 Graphics + SCID 11 HTW) live diagnostics");

static int uke_disp_rej_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = snprintf(buf, sizeof(buf),
        "acc=%u rej=%u reason=%u upd=0x%x dis=0x%x bg=0x%x opt=0x%x,0x%x,0x%x s0=%u s1=%u s2=%u s3=%u",
        native_legacy_swap_accepted_count, native_legacy_swap_rejected_count,
        native_legacy_rej_reason,
        native_legacy_rej_state[0], native_legacy_rej_state[1], native_legacy_rej_state[2],
        native_legacy_rej_options[0], native_legacy_rej_options[1], native_legacy_rej_options[2],
        native_legacy_rej_surfaces[0] ? 1u : 0u, native_legacy_rej_surfaces[1] ? 1u : 0u,
        native_legacy_rej_surfaces[2] ? 1u : 0u, native_legacy_rej_surfaces[3] ? 1u : 0u);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_disp_rej,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_disp_rej_sysctl, "A",
            "SM7675 NativeLegacyDisplay swap acceptance & last rejection diagnostics");

static int uke_cpu_sched_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = snprintf(buf, sizeof(buf),
        "d0=%u/%uMHz d1=%u/%uMHz d2=%u/%uMHz l3=%u/%uMHz mem_tier=%u rec_mask=0x%02x rec_chg=%u d2_busy=%u",
        native_cpufreq_sched_ext[8], native_cpufreq_sched_ext[0],
        native_cpufreq_sched_ext[9], native_cpufreq_sched_ext[1],
        native_cpufreq_sched_ext[10], native_cpufreq_sched_ext[2],
        native_cpufreq_sched_ext[3], native_cpufreq_sched_ext[4],
        native_cpufreq_sched_ext[5], native_cpufreq_sched_ext[6],
        native_cpufreq_sched_ext[7], native_cpufreq_sched_ext[11]);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_cpu_sched,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_cpu_sched_sysctl, "A",
            "SM7675 big.LITTLE AMP scheduler, dynamic L3 and memory BCM live diagnostics");

static int uke_dpu9_cct_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = (int)__atomic_load_n(&native_dpu9_cct_k, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value != 0 && (value < 3000 || value > 8000)) return EINVAL;
    const int rc = uke_dpu9_apply_cct((uint32_t)value);
    if (rc != 0) return rc;
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_cct,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_cct_sysctl, "I",
            "SM7675 DPU 9.x DSPP PCC 4.0 color temperature (0=bypass, 3000..8000 K)");

SYSCTL_INT(_kern, OID_AUTO, unixnu_dpu9_pcc_mask, CTLFLAG_RW | CTLFLAG_LOCKED,
           (int *)&native_dpu9_pcc_mask, 0,
           "DPU9 PCC DSPP mask (bit0=DSPP0@0x54000, bit1=DSPP1@0x56000)");

static int uke_dpu9_truetone_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = (int)__atomic_load_n(&native_dpu9_truetone, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value != 0 && value != 1) return EINVAL;
    return uke_dpu9_set_truetone((int32_t)value);
}

extern uint32_t uke_battery_get_charge_limit(void) __attribute__((weak_import));
extern int uke_battery_set_charge_limit(uint32_t limit_pct) __attribute__((weak_import));

static int uke_charge_limit_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = uke_battery_get_charge_limit ? (int)uke_battery_get_charge_limit() : 0;
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value != 0 && (value < 60 || value > 100)) return EINVAL;
    if (!uke_battery_set_charge_limit) return ENODEV;
    return uke_battery_set_charge_limit((uint32_t)value);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_charge_limit,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_charge_limit_sysctl, "I",
            "Hardware bypass charge limit percent via XM_PROP_NIGHT_CHARGING 0x37 (0=off, 60..100)");

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_truetone,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_truetone_sysctl, "I",
            "Fallback kernel auto True Tone (0=native macOS CoreBrightness, 1=kernel STK3BCX CCT)");

static int uke_dpu9_pcc_gamma_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = (int)__atomic_load_n(&native_dpu9_pcc_gamma, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value != 0 && value != 1) return EINVAL;
    return uke_dpu9_set_pcc_gamma((int32_t)value);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_pcc_gamma,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_pcc_gamma_sysctl, "I",
            "Linear->sRGB g^(1/2.2) PCC gamma correction for Apple color matrices (0=raw linear, 1=sRGB)");

static int uke_dpu9_pcc_diag_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = snprintf(buf, sizeof(buf),
        "cct=%d d0=0x%x d1=0x%x r0=0x%05x g0=0x%05x b0=0x%05x sm=%u sw=%u pf=%u loc=%u fn=%u rb=%u,%u rc=%u",
        (int)__atomic_load_n(&native_dpu9_cct_k, __ATOMIC_ACQUIRE),
        native_dpu9_pcc_diag[0], native_dpu9_pcc_diag[1],
        native_dpu9_pcc_diag[2], native_dpu9_pcc_diag[3], native_dpu9_pcc_diag[4],
        native_dpu9_color_diag[0], native_dpu9_color_diag[1], native_dpu9_color_diag[5],
        native_dpu9_color_diag[2], native_dpu9_color_diag[3],
        native_dpu9_color_diag[6], native_dpu9_color_diag[7],
        native_dpu9_pcc_diag[7]);
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_pcc_diag,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_pcc_diag_sysctl, "A",
            "SM7675 DPU 9.x DSPP PCC 4.0 live diagnostics");

static int uke_dpu9_dma_test_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = (int)__atomic_load_n(&native_dpu9_dma_test, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value < 0 || value > 7) return EINVAL;
    __atomic_store_n(&native_dpu9_dma_test, (int32_t)value, __ATOMIC_RELEASE);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_dma_test,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_dma_test_sysctl, "I",
            "DPU9 DMA lab r70 (0=off, 1..5=legacy, 6=DMA2+DMA3 midline, 7=3-layer VIG0/1+DMA2/3+DMA0)");

static int uke_dpu9_dma_diag_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    buf[0] = '\0';
    uke_dpu9_format_dma_diag(buf, sizeof(buf));
    const size_t len = strlen(buf);
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_dma_diag,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_dma_diag_sysctl, "A",
            "SM7675 DPU 9.x DMA0/DMA1 & VBIF live register diagnostics");

static int uke_dpu9_ctl_dump_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[1536];
    buf[0] = '\0';
    uke_dpu9_format_ctl_dump(buf, sizeof(buf));
    const size_t len = strlen(buf);
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_ctl_dump,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_ctl_dump_sysctl, "A",
            "SM7675 DPU 9.x CTL0 & CTL1 non-zero register dump");

static int uke_dpu9_cur_mode_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    int value = (int)__atomic_load_n(&native_dpu9_cur_mode, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oidp, &value, 0, req);
    if (error || !req->newptr) return error;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (value < 0 || value > 4) return EINVAL;
    __atomic_store_n(&native_dpu9_cur_mode, (int32_t)value, __ATOMIC_RELEASE);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_cur_mode,
            CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_cur_mode_sysctl, "I",
            "DPU9 hw-cursor mode (0=DMA0+1, 1=DMA0+2, 2=DMA0+2 min4px, 3=DMA0 unsplit, 4=off)");

static int uke_dpu9_pipe_dump_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[1536];
    buf[0] = '\0';
    uke_dpu9_format_pipe_dump(buf, sizeof(buf));
    const size_t len = strlen(buf);
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_dpu9_pipe_dump,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_dpu9_pipe_dump_sysctl, "A",
            "SM7675 DPU 9.x VIG0/1 DMA0/1/2 LM0/1 & SMMU FSR live dump");

static uint8_t g_ota_sector_buf[UKE_OTA_GPT_SECTOR_BYTES];
static volatile uint32_t g_ota_probe_busy = 0;

static int uke_ota_ufs_read_cb(uint32_t lun, uint64_t lba, uint32_t blocks, void *dst, void *ctx) {
#pragma unused(ctx)
    if (!native_ufs_part_read) return 0;
    return native_ufs_part_read(lun, lba, blocks, dst);
}

static int uke_ota_slots_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    if (!native_ufs_part_read) return ENXIO;
    if (__atomic_exchange_n(&g_ota_probe_busy, 1u, __ATOMIC_ACQUIRE) != 0u) return EBUSY;
    uke_ota_slots_t slots;
    (void)uke_ota_probe_lun(UKE_OTA_LUN_BOOT, uke_ota_ufs_read_cb, NULL, g_ota_sector_buf, &slots);
    __atomic_store_n(&g_ota_probe_busy, 0u, __ATOMIC_RELEASE);

    char buf[512];
    int n = uke_ota_format_slots(&slots, buf, sizeof(buf));
    if (n <= 0) return ENOTSUP;
    uint32_t boot_lun = 0;
    if (native_ufs_ota_get_boot_lun && native_ufs_ota_get_boot_lun(&boot_lun) == 0 && (size_t)n + 32 < sizeof(buf)) {
        n += snprintf(buf + n, sizeof(buf) - (size_t)n, " bootlun=%u ver=r82r", boot_lun);
    }
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_ota_slots,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_ota_slots_sysctl, "A",
            "SM7675 UFS LUN 4 A/B boot & vendor_boot GPT slot status (read-only)");

// ---- Stage 2a: Strictly whitelisted inactive-slot LUN 4 writer + full readback SHA-256 verifier ----
#define UKE_OTA_IO_CHUNK_BYTES (64u * 1024u)
static uint8_t g_ota_io_buf[UKE_OTA_IO_CHUNK_BYTES];
static volatile uint32_t g_ota_flash_busy = 0;

static struct {
    volatile uint32_t state;  // 0=idle, 1=writing, 2=verifying, 3=verified, 4=error
    volatile uint32_t part;   // uke_ota_part_kind_t
    volatile char     slot;   // 'a', 'b', or '?'
    volatile int32_t  err;
    volatile uint64_t done;
    volatile uint64_t total;
    char              sha_hex[65];
} g_ota_status = { 0, 0, '?', 0, 0, 0, "none" };

static const char *uke_ota_state_str(uint32_t st) {
    switch (st) {
        case 0: return "idle";
        case 1: return "writing";
        case 2: return "verifying";
        case 3: return "verified";
        default: return "error";
    }
}

static const char *uke_ota_part_str(uint32_t p) {
    if (p == UKE_OTA_PART_BOOT) return "boot";
    if (p == UKE_OTA_PART_VENDOR_BOOT) return "vendor_boot";
    return "none";
}

static int uke_ota_format_status(char *buf, size_t cap) {
    return snprintf(buf, cap,
        "state=%s part=%s slot=%c done=%llu total=%llu err=%d sha=%s",
        uke_ota_state_str(g_ota_status.state),
        uke_ota_part_str(g_ota_status.part),
        g_ota_status.slot ? g_ota_status.slot : '?',
        (unsigned long long)g_ota_status.done,
        (unsigned long long)g_ota_status.total,
        (int)g_ota_status.err,
        g_ota_status.sha_hex);
}

static int uke_ota_status_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char buf[256];
    const int n = uke_ota_format_status(buf, sizeof(buf));
    if (n <= 0) return ENOTSUP;
    const size_t len = (size_t)n < sizeof(buf) ? (size_t)n : sizeof(buf) - 1;
    return SYSCTL_OUT(req, buf, len + 1);
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_ota_status,
            CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED,
            NULL, 0, uke_ota_status_sysctl, "A",
            "SM7675 OTA inactive-slot flash & SHA-256 readback verification status");

static int uke_ota_flash_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char cur[256];
    const int cn = uke_ota_format_status(cur, sizeof(cur));
    char req_buf[512];
    if (cn > 0) {
        const size_t clen = (size_t)cn < sizeof(cur) ? (size_t)cn : sizeof(cur) - 1;
        memcpy(req_buf, cur, clen + 1);
    } else {
        req_buf[0] = '\0';
    }
    const int err = sysctl_handle_string(oidp, req_buf, sizeof(req_buf), req);
    if (err || !req->newptr) return err;

    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (!native_ufs_part_read || !native_ufs_ota_set_window ||
        !native_ufs_ota_write_lun4 || !native_ufs_ota_sync_lun4) {
        return ENXIO;
    }

    uke_ota_part_kind_t kind = UKE_OTA_PART_NONE;
    uint8_t expected_sha[32];
    char img_path[384];
    if (!uke_ota_parse_flash_cmd(req_buf, &kind, expected_sha, img_path, sizeof(img_path))) {
        return EINVAL;
    }
    if (__atomic_exchange_n(&g_ota_flash_busy, 1u, __ATOMIC_ACQUIRE) != 0u) return EBUSY;

    int rc = 0;
    vnode_t vp = NULL;
    bool window_open = false;
    vfs_context_t vctx = vfs_context_kernel();

    // 1. Probe LUN 4 GPT and resolve strictly inactive target slot.
    uke_ota_slots_t slots;
    if (uke_ota_probe_lun(UKE_OTA_LUN_BOOT, uke_ota_ufs_read_cb, NULL, g_ota_io_buf, &slots) != 0 ||
        (slots.target_slot != 'a' && slots.target_slot != 'b') || slots.active_slot == slots.target_slot) {
        rc = ENXIO;
        goto fail;
    }
    const uke_ota_part_t *target = (kind == UKE_OTA_PART_VENDOR_BOOT)
        ? ((slots.target_slot == 'b') ? &slots.vendor_boot_b : &slots.vendor_boot_a)
        : ((slots.target_slot == 'b') ? &slots.boot_b : &slots.boot_a);
    if (!target->found || target->active || target->first_lba < 64ULL || target->blocks == 0 || target->blocks > 24576ULL) {
        rc = EACCES;
        goto fail;
    }

    // 2. Open image file and validate size and header magic BEFORE opening any write window.
    rc = vnode_open(img_path, FREAD, 0, 0, &vp, vctx);
    if (rc != 0) goto fail;

    struct vnode_attr va;
    VATTR_INIT(&va);
    VATTR_WANTED(&va, va_data_size);
    rc = vnode_getattr(vp, &va, vctx);
    if (rc != 0 || vnode_vtype(vp) != VREG) {
        if (!rc) rc = EINVAL;
        goto fail;
    }
    const uint64_t file_size = va.va_data_size;
    const uint64_t max_bytes = target->blocks * (uint64_t)UKE_OTA_GPT_SECTOR_BYTES;
    if (file_size <= UKE_OTA_GPT_SECTOR_BYTES || file_size > max_bytes) {
        rc = EFBIG;
        goto fail;
    }

    int resid = 0;
    rc = vn_rdwr(UIO_READ, vp, (caddr_t)g_ota_io_buf, (int)UKE_OTA_GPT_SECTOR_BYTES, 0,
                 UIO_SYSSPACE, IO_NOAUTH, vfs_context_ucred(vctx), &resid, vfs_context_proc(vctx));
    if (rc != 0 || resid != 0) {
        if (!rc) rc = EIO;
        goto fail;
    }
    if (!uke_ota_check_image_magic(kind, g_ota_io_buf, UKE_OTA_GPT_SECTOR_BYTES)) {
        rc = EFTYPE;
        goto fail;
    }

    // 3. Open ShengUfs-verified inactive-slot write window.
    if (!native_ufs_ota_set_window(target->first_lba, target->blocks)) {
        rc = EACCES;
        goto fail;
    }
    window_open = true;

    g_ota_status.state = 1u;
    g_ota_status.part  = (uint32_t)kind;
    g_ota_status.slot  = slots.target_slot;
    g_ota_status.err   = 0;
    g_ota_status.done  = 0;
    g_ota_status.total = file_size;
    strlcpy(g_ota_status.sha_hex, "pending", sizeof(g_ota_status.sha_hex));

    // 4. Stream file -> UFS LUN 4 inactive slot (64 KiB chunks, FUA enabled).
    uint64_t off = 0;
    uint64_t cur_lba = target->first_lba;
    while (off < file_size) {
        const uint64_t rem = file_size - off;
        const size_t want = rem > UKE_OTA_IO_CHUNK_BYTES ? UKE_OTA_IO_CHUNK_BYTES : (size_t)rem;
        resid = 0;
        rc = vn_rdwr(UIO_READ, vp, (caddr_t)g_ota_io_buf, (int)want, (off_t)off,
                     UIO_SYSSPACE, IO_NOAUTH, vfs_context_ucred(vctx), &resid, vfs_context_proc(vctx));
        if (rc != 0 || resid != 0) {
            if (!rc) rc = EIO;
            goto fail;
        }
        const uint32_t blks = (uint32_t)((want + UKE_OTA_GPT_SECTOR_BYTES - 1u) / UKE_OTA_GPT_SECTOR_BYTES);
        const size_t padded = (size_t)blks * UKE_OTA_GPT_SECTOR_BYTES;
        if (padded > want) memset(g_ota_io_buf + want, 0, padded - want);

        if (!native_ufs_ota_write_lun4(cur_lba, blks, g_ota_io_buf)) {
            rc = EIO;
            goto fail;
        }
        cur_lba += blks;
        off += want;
        g_ota_status.done = off;
    }

    if (!native_ufs_ota_sync_lun4()) {
        rc = EIO;
        goto fail;
    }
    native_ufs_ota_set_window(0, 0);
    window_open = false;

    vnode_close(vp, FREAD, vctx);
    vp = NULL;

    // 5. Full readback from UFS LUN 4 inactive slot + SHA-256 verification.
    g_ota_status.state = 2u;
    g_ota_status.done  = 0;
    SHA256_CTX sha;
    SHA256_Init(&sha);
    off = 0;
    cur_lba = target->first_lba;
    while (off < file_size) {
        const uint64_t rem = file_size - off;
        const size_t want = rem > UKE_OTA_IO_CHUNK_BYTES ? UKE_OTA_IO_CHUNK_BYTES : (size_t)rem;
        const uint32_t blks = (uint32_t)((want + UKE_OTA_GPT_SECTOR_BYTES - 1u) / UKE_OTA_GPT_SECTOR_BYTES);
        if (!native_ufs_part_read(UKE_OTA_LUN_BOOT, cur_lba, blks, g_ota_io_buf)) {
            rc = EIO;
            goto fail;
        }
        SHA256_Update(&sha, g_ota_io_buf, want);
        cur_lba += blks;
        off += want;
        g_ota_status.done = off;
    }
    uint8_t actual_sha[32];
    SHA256_Final(actual_sha, &sha);
    uke_ota_format_sha256_hex(actual_sha, g_ota_status.sha_hex);

    if (memcmp(actual_sha, expected_sha, 32u) != 0) {
        rc = EIO;
        goto fail;
    }

    g_ota_status.state = 3u;
    g_ota_status.err   = 0;
    __atomic_store_n(&g_ota_flash_busy, 0u, __ATOMIC_RELEASE);
    return 0;

fail:
    if (window_open) native_ufs_ota_set_window(0, 0);
    if (vp) vnode_close(vp, FREAD, vctx);
    g_ota_status.state = 4u;
    g_ota_status.err   = rc;
    __atomic_store_n(&g_ota_flash_busy, 0u, __ATOMIC_RELEASE);
    return rc;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_ota_flash,
            CTLTYPE_STRING | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_ota_flash_sysctl, "A",
            "Root-only whitelisted LUN 4 inactive-slot flash + SHA-256 readback verify (Stage 2a, no GPT switch)");

static int uke_ota_slot_ctrl_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char req_buf[64] = "ready";
    const int err = sysctl_handle_string(oidp, req_buf, sizeof(req_buf), req);
    if (err || !req->newptr) return err;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (!native_ufs_ota_gpt_op) return ENXIO;

    size_t len = strlen(req_buf);
    while (len > 0 && (req_buf[len - 1] == '\n' || req_buf[len - 1] == '\r' || req_buf[len - 1] == ' ')) {
        req_buf[--len] = '\0';
    }
    int op = 0;
    if (strcmp(req_buf, "mark_successful") == 0) {
        op = UKE_OTA_GPT_OP_MARK_SUCCESSFUL;
    } else if (strcmp(req_buf, "switch_slot") == 0) {
        op = UKE_OTA_GPT_OP_SWITCH_SLOT;
    } else {
        return EINVAL;
    }
    if (__atomic_exchange_n(&g_ota_flash_busy, 1u, __ATOMIC_ACQUIRE) != 0u) return EBUSY;
    const int rc = native_ufs_ota_gpt_op(op);
    g_ota_status.err = rc;
    __atomic_store_n(&g_ota_flash_busy, 0u, __ATOMIC_RELEASE);
    if (rc == -12 || rc == -13) return EFTYPE;
    return rc == 0 ? 0 : EIO;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_ota_slot_ctrl,
            CTLTYPE_STRING | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_ota_slot_ctrl_sysctl, "A",
            "Root-only atomic LUN 4 dual-GPT A/B control (mark_successful | switch_slot)");

static int uke_ota_dump_active_sysctl SYSCTL_HANDLER_ARGS {
#pragma unused(oidp, arg1, arg2)
    char req_buf[416] = "ready";
    const int err = sysctl_handle_string(oidp, req_buf, sizeof(req_buf), req);
    if (err || !req->newptr) return err;
    if (kauth_cred_getuid(kauth_cred_get()) != 0) return EPERM;
    if (!native_ufs_part_read) return ENXIO;

    size_t len = strlen(req_buf);
    while (len > 0 && (req_buf[len - 1] == '\n' || req_buf[len - 1] == '\r' || req_buf[len - 1] == ' ')) {
        req_buf[--len] = '\0';
    }
    static const char kPrefix[] = "vendor_boot:";
    const size_t plen = sizeof(kPrefix) - 1u;
    if (len <= plen + 1u || strncmp(req_buf, kPrefix, plen) != 0) return EINVAL;
    const char *out_path = req_buf + plen;
    if (out_path[0] != '/' || strnstr(out_path, "..", len - plen) != NULL) return EINVAL;

    if (__atomic_exchange_n(&g_ota_flash_busy, 1u, __ATOMIC_ACQUIRE) != 0u) return EBUSY;

    int rc = 0;
    vnode_t vp = NULL;
    vfs_context_t vctx = vfs_context_kernel();

    uke_ota_slots_t slots;
    if (uke_ota_probe_lun(UKE_OTA_LUN_BOOT, uke_ota_ufs_read_cb, NULL, g_ota_io_buf, &slots) != 0 ||
        (slots.active_slot != 'a' && slots.active_slot != 'b')) {
        rc = ENXIO;
        goto out;
    }
    const uke_ota_part_t *active = (slots.active_slot == 'b') ? &slots.vendor_boot_b : &slots.vendor_boot_a;
    if (!active->found || !active->active || active->first_lba < 64ULL ||
        active->blocks == 0 || active->blocks > 24576ULL) {
        rc = EACCES;
        goto out;
    }

    rc = vnode_open(out_path, O_CREAT | O_TRUNC | FWRITE | O_NOFOLLOW, 0600, 0, &vp, vctx);
    if (rc != 0) goto out;

    const uint64_t total_bytes = active->blocks * (uint64_t)UKE_OTA_GPT_SECTOR_BYTES;
    uint64_t off = 0;
    uint64_t cur_lba = active->first_lba;
    while (off < total_bytes) {
        const uint64_t rem = total_bytes - off;
        const size_t want = rem > UKE_OTA_IO_CHUNK_BYTES ? UKE_OTA_IO_CHUNK_BYTES : (size_t)rem;
        const uint32_t blks = (uint32_t)(want / UKE_OTA_GPT_SECTOR_BYTES);
        if (!native_ufs_part_read(UKE_OTA_LUN_BOOT, cur_lba, blks, g_ota_io_buf)) {
            rc = EIO;
            goto out;
        }
        int resid = 0;
        rc = vn_rdwr(UIO_WRITE, vp, (caddr_t)g_ota_io_buf, (int)want, (off_t)off,
                     UIO_SYSSPACE, IO_NOAUTH, vfs_context_ucred(vctx), &resid, vfs_context_proc(vctx));
        if (rc != 0 || resid != 0) {
            if (!rc) rc = EIO;
            goto out;
        }
        cur_lba += blks;
        off += want;
    }

out:
    if (vp) vnode_close(vp, FWRITE, vctx);
    __atomic_store_n(&g_ota_flash_busy, 0u, __ATOMIC_RELEASE);
    return rc;
}

SYSCTL_PROC(_kern, OID_AUTO, unixnu_ota_dump_active,
            CTLTYPE_STRING | CTLFLAG_RW | CTLFLAG_LOCKED,
            NULL, 0, uke_ota_dump_active_sysctl, "A",
            "Root-only read-only dump of active LUN 4 vendor_boot slot for in-place kernel OTA repack");

void uke_dpu9_sysctl_anchor(void) {}
