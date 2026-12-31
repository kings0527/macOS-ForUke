// SPDX-License-Identifier: MIT
/*
 * UkeCameraProbe.cpp - XNU/IOKit host layer for the uke (SM7675) OV13B10 camera bring-up.
 *
 * The OV13B10 power, CCI, CSIPHY1, CSID-Lite0/IFE-Lite0 and software-ISP tables are the
 * MIT-licensed uke hardware layer from MuxYang/uke-woa-repository drivers/uke-camera
 * (commit 30ce0502f44b1696e6def405505431a1a4a1e750).  That layer was written for
 * Windows and was live-proven on the same Pad 7 silicon; this file supplies the
 * Darwin-only pieces it deliberately leaves abstract:
 *
 *   - permanent device mappings for CmdDb, APPS RSC, GCC/CAMCC, TLMM, CCI, CSIPHY,
 *     IFE-Lite0, CPAS_TOP, CESTA and apps_smmu;
 *   - IODelay/IOSleep and mach_absolute_time timing;
 *   - 40-bit physically-contiguous DMA from IOBufferMemoryDescriptor (this port has
 *     no RAM below 4 GiB, so IOMallocContiguous can never work here);
 *   - direct TLMM / APPS RSC fallbacks where the WOA Ops callbacks are left NULL.
 *
 * Stage 1 is deliberately opt-in through kern.unixnu_cam_run:
 *   1 = power OV13B10, read its chip ID, unwind cleanly;
 *   2 = single atomic OV13B10 Mode-2 (2104x1184 RAW10) capture into the DMA buffer,
 *       then unwind cleanly.
 * Nothing here starts at boot, so a camera fault cannot take down the desktop.
 * Frames are exported read-only through kern.unixnu_cam_stats and kern.unixnu_cam_raw;
 * turning RAW10 into AVFoundation/VideoToolbox frames is a later stage.
 */
#include <IOKit/IOLib.h>
#include <IOKit/IOBufferMemoryDescriptor.h>
#include <kern/clock.h>
#include <kern/task.h>
#include <kern/thread.h>
#include <libkern/libkern.h>
#include <sys/errno.h>
#include <stdint.h>
#include <stddef.h>

#include "uke_camera_hw.h"

/* XNU's mmap entry point used by the other board drivers (BootReset.c, GpuPowerProbe.cpp).
 * Its arm64 ABI is three pointer-sized words; declaring it with uintptr_t keeps this file
 * independent of which vm_types header the build record happens to pull in first. */
extern "C" uintptr_t ml_io_map_unmappable(uintptr_t phys_addr, uintptr_t size, uint32_t flags);

/* OV13B10 Mode 2 RAW10: IFE-Lite0 writes 2640-byte rows (2104 useful pixels) for 1184 lines. */
static const uke_u32 kUkeCamRearFrameBytes = 2640U * 1184U;
static const uke_u32 kUkeCamDmaAlign = 4096U;
/* IFE's WM0 image-address registers carry bits 8..39 of the physical address. */
static const uke_u64 kUkeCamDmaLimit = 0x10000000000ULL;

struct UkeCameraDmaSlot {
    IOBufferMemoryDescriptor *buf;
    volatile uke_u8 *va;
    uke_u64 pa;
    uke_u32 bytes;
};

static struct {
    UKE_CAM_HW_MMIO mmio;
    UKE_CAM_HW_OPS ops;
    UKE_CAM_HW_CTX ctx;
    UKE_CAM_REAR_PROBE_RESULT probe;
    UKE_CAM_STAGE1_RESULT capture;
    IOBufferMemoryDescriptor *dmaBuf;
    volatile uke_u8 *dmaVa;
    uke_u64 dmaPa;
    uke_u32 dmaBytes;
    int probeRc;
    int captureRc;
    uke_u64 probeUs;
    uke_u64 captureUs;
    uke_u32 runs;
    uke_u32 mapped;
    uke_u32 inited;
    uke_u32 initErr;
    uke_u32 rawReady;
    volatile int busy;
} gUkeCameraProbe;

static UkeCameraDmaSlot gUkeCameraDmaSlots[4];

static void UkeCameraZero(void *ptr, size_t bytes)
{
    volatile uke_u8 *p = (volatile uke_u8 *)ptr;
    size_t i;
    for (i = 0; i < bytes; ++i) {
        p[i] = 0;
    }
}

static uke_u64 UkeCameraNowUs(void *userCtx)
{
    uint64_t nanoseconds = 0;
    (void)userCtx;
    absolutetime_to_nanoseconds(mach_absolute_time(), &nanoseconds);
    return (uke_u64)(nanoseconds / 1000ULL);
}

static void UkeCameraDelayUs(void *userCtx, uke_u32 microseconds)
{
    (void)userCtx;
    if (microseconds >= 2000U) {
        IOSleep((microseconds + 999U) / 1000U);
    } else if (microseconds != 0U) {
        IODelay(microseconds);
    }
}

static volatile uke_u8 *UkeCameraMapRegion(uke_u64 phys, uke_u32 size)
{
    return (volatile uke_u8 *)ml_io_map_unmappable((uintptr_t)phys, (uintptr_t)size, 7U);
}

static IOBufferMemoryDescriptor *UkeCameraAllocBuffer(uke_u32 bytes, volatile uke_u8 **outVa, uke_u64 *outPa)
{
    IOBufferMemoryDescriptor *buf;
    void *va;
    IOByteCount contiguous = 0;
    IOPhysicalAddress pa;

    if (outVa == nullptr || outPa == nullptr || bytes == 0U) {
        return nullptr;
    }
    buf = IOBufferMemoryDescriptor::inTaskWithOptions(
        kernel_task,
        (IOOptionBits)kIODirectionInOut |
        (IOOptionBits)kIOMemoryPhysicallyContiguous |
        (IOOptionBits)kIOMemoryMapperNone,
        bytes, kUkeCamDmaAlign);
    if (buf == nullptr) {
        return nullptr;
    }
    va = buf->getBytesNoCopy();
    pa = buf->getPhysicalSegment(0, &contiguous, kIOMemoryMapperNone);
    if (va == nullptr || pa == 0 || ((uke_u64)pa & (kUkeCamDmaAlign - 1U)) != 0U ||
        contiguous < (IOByteCount)bytes || (uke_u64)pa >= kUkeCamDmaLimit ||
        (uke_u64)pa + (uke_u64)bytes > kUkeCamDmaLimit) {
        buf->release();
        return nullptr;
    }
    *outVa = (volatile uke_u8 *)va;
    *outPa = (uke_u64)pa;
    return buf;
}

static int UkeCameraAllocDmaPage(void *userCtx, uke_u32 bytes, volatile uke_u8 **outVa, uke_u64 *outPa)
{
    unsigned i;
    (void)userCtx;
    if (outVa == nullptr || outPa == nullptr || bytes == 0U) {
        return 0;
    }
    for (i = 0; i < sizeof(gUkeCameraDmaSlots) / sizeof(gUkeCameraDmaSlots[0]); ++i) {
        IOBufferMemoryDescriptor *buf;
        volatile uke_u8 *va = nullptr;
        uke_u64 pa = 0;
        if (gUkeCameraDmaSlots[i].buf != nullptr) {
            continue;
        }
        buf = UkeCameraAllocBuffer(bytes, &va, &pa);
        if (buf == nullptr) {
            return 0;
        }
        gUkeCameraDmaSlots[i].buf = buf;
        gUkeCameraDmaSlots[i].va = va;
        gUkeCameraDmaSlots[i].pa = pa;
        gUkeCameraDmaSlots[i].bytes = bytes;
        *outVa = va;
        *outPa = pa;
        return 1;
    }
    return 0;
}

static void UkeCameraFreeDmaPage(void *userCtx, volatile uke_u8 *va, uke_u32 bytes)
{
    unsigned i;
    (void)userCtx;
    (void)bytes;
    for (i = 0; i < sizeof(gUkeCameraDmaSlots) / sizeof(gUkeCameraDmaSlots[0]); ++i) {
        if (gUkeCameraDmaSlots[i].buf != nullptr && gUkeCameraDmaSlots[i].va == va) {
            gUkeCameraDmaSlots[i].buf->release();
            gUkeCameraDmaSlots[i].buf = nullptr;
            gUkeCameraDmaSlots[i].va = nullptr;
            gUkeCameraDmaSlots[i].pa = 0;
            gUkeCameraDmaSlots[i].bytes = 0;
            return;
        }
    }
}

static int UkeCameraMapMmio(void)
{
    UKE_CAM_HW_MMIO *m = &gUkeCameraProbe.mmio;

    if (gUkeCameraProbe.mapped != 0U) {
        return 0;
    }
    UkeCameraZero(m, sizeof(*m));

    m->CmdDbBase            = (const volatile uke_u8 *)UkeCameraMapRegion(0x81C60000ULL, 0x00020000U);
    m->CmdDbSize            = 0x00020000U;
    m->RscBase              = UkeCameraMapRegion(0x17A20000ULL, 0x00010000U);
    m->RscSize              = 0x00010000U;
    m->GccCamPageBase       = UkeCameraMapRegion(0x00126000ULL, 0x00001000U);
    m->GccCamPageSize       = 0x00001000U;
    m->CamCcBase            = UkeCameraMapRegion(0x0ADE0000ULL, 0x00020000U);
    m->CamCcSize            = 0x00020000U;
    m->TlmmBase             = UkeCameraMapRegion(0x0F100000ULL, 0x000B3000U);
    m->TlmmSize             = 0x000B3000U;
    m->CciBase              = UkeCameraMapRegion(0x0AC15000ULL, 0x00001000U);
    m->CciSize              = 0x00001000U;

    /* Front OV08D10 / QUPv3_1 resources.  They are mapped now so the same probe can be
     * extended to the front sensor without a second MMIO pass; the rear path needs only
     * a subset, but all regions live on the same SoC fabric and are independent. */
    m->GccQup1S0PageBase    = UkeCameraMapRegion(0x0011E000ULL, 0x00001000U);
    m->GccQup1S0PageSize    = 0x00001000U;
    m->GccQup1WrapPageBase  = UkeCameraMapRegion(0x00123000ULL, 0x00001000U);
    m->GccQup1WrapPageSize  = 0x00001000U;
    m->GccVotePageBase      = UkeCameraMapRegion(0x00152000ULL, 0x00001000U);
    m->GccVotePageSize      = 0x00001000U;
    m->Qup1Se0Base          = UkeCameraMapRegion(0x00880000ULL, 0x00001000U);
    m->Qup1Se0Size          = 0x00001000U;
    m->SmmuBase             = UkeCameraMapRegion(0x15000000ULL, 0x00100000U);
    m->SmmuSize             = 0x00100000U;

    m->Csiphy1Base          = UkeCameraMapRegion(0x0ACE6000ULL, 0x00002000U);
    m->Csiphy1Size          = 0x00002000U;
    m->Csiphy4Base          = UkeCameraMapRegion(0x0ACEC000ULL, 0x00002000U);
    m->Csiphy4Size          = 0x00002000U;
    m->IfeLite0Base         = UkeCameraMapRegion(0x0ACCB000ULL, 0x00002800U);
    m->IfeLite0Size         = 0x00002800U;
    m->CpasTopBase          = UkeCameraMapRegion(0x0AC13000ULL, 0x00001000U);
    m->CpasTopSize          = 0x00001000U;
    m->CamCestaBase         = UkeCameraMapRegion(0x0ADD7000ULL, 0x00005000U);
    m->CamCestaSize         = 0x00005000U;

    if (m->CmdDbBase == nullptr || m->RscBase == nullptr || m->GccCamPageBase == nullptr ||
        m->CamCcBase == nullptr || m->TlmmBase == nullptr || m->CciBase == nullptr ||
        m->GccQup1S0PageBase == nullptr || m->GccQup1WrapPageBase == nullptr ||
        m->GccVotePageBase == nullptr || m->Qup1Se0Base == nullptr || m->SmmuBase == nullptr ||
        m->Csiphy1Base == nullptr || m->Csiphy4Base == nullptr || m->IfeLite0Base == nullptr ||
        m->CpasTopBase == nullptr || m->CamCestaBase == nullptr) {
        gUkeCameraProbe.initErr = 1U;
        return -1;
    }
    gUkeCameraProbe.mapped = 1U;
    return 0;
}

static int UkeCameraInitOnce(void)
{
    if (gUkeCameraProbe.inited != 0U) {
        return 0;
    }
    if (UkeCameraMapMmio() != 0) {
        return -1;
    }
    UkeCameraZero(&gUkeCameraProbe.ops, sizeof(gUkeCameraProbe.ops));
    gUkeCameraProbe.ops.DelayUs    = UkeCameraDelayUs;
    gUkeCameraProbe.ops.GetTimeUs  = UkeCameraNowUs;
    gUkeCameraProbe.ops.AllocDmaPage = UkeCameraAllocDmaPage;
    gUkeCameraProbe.ops.FreeDmaPage  = UkeCameraFreeDmaPage;
    gUkeCameraProbe.ops.UserCtx    = &gUkeCameraProbe;
    /* OsMappedCapture = 0: WOA configures apps_smmu for the IFE/QUP SIDs and the IFE
     * writes 40-bit physical addresses directly.  WriteGpio/FrontWrite8/Vote* are left
     * NULL so the host-mode WOA code uses its TLMM / QUP / APPS-RSC direct paths. */
    gUkeCameraProbe.ops.OsMappedCapture = 0U;

    UkeCameraZero(&gUkeCameraProbe.ctx, sizeof(gUkeCameraProbe.ctx));
    UkeCamHwInit(&gUkeCameraProbe.ctx, &gUkeCameraProbe.mmio, &gUkeCameraProbe.ops);
    gUkeCameraProbe.inited = 1U;
    return 0;
}

static int UkeCameraEnsureCaptureDma(void)
{
    IOBufferMemoryDescriptor *buf;
    volatile uke_u8 *va = nullptr;
    uke_u64 pa = 0;

    if (gUkeCameraProbe.dmaBuf != nullptr) {
        return 1;
    }
    buf = UkeCameraAllocBuffer(kUkeCamRearFrameBytes, &va, &pa);
    if (buf == nullptr) {
        gUkeCameraProbe.initErr = 2U;
        return 0;
    }
    gUkeCameraProbe.dmaBuf = buf;
    gUkeCameraProbe.dmaVa = va;
    gUkeCameraProbe.dmaPa = pa;
    gUkeCameraProbe.dmaBytes = kUkeCamRearFrameBytes;
    return 1;
}

extern "C" int uke_camera_run(int mode)
{
    uke_u64 t0;

    if (mode != 1 && mode != 2) {
        return EINVAL;
    }
    if (__atomic_exchange_n(&gUkeCameraProbe.busy, 1, __ATOMIC_ACQUIRE) != 0) {
        return EBUSY;
    }
    if (UkeCameraInitOnce() != 0) {
        __atomic_store_n(&gUkeCameraProbe.busy, 0, __ATOMIC_RELEASE);
        return 0;
    }
    gUkeCameraProbe.runs++;

    if (mode == 1) {
        UkeCameraZero(&gUkeCameraProbe.probe, sizeof(gUkeCameraProbe.probe));
        t0 = UkeCameraNowUs(nullptr);
        gUkeCameraProbe.probeRc = (int)UkeCamHwProbeRearOv13b10(&gUkeCameraProbe.ctx, &gUkeCameraProbe.probe);
        gUkeCameraProbe.probeUs = UkeCameraNowUs(nullptr) - t0;
    } else {
        gUkeCameraProbe.rawReady = 0U;
        UkeCameraZero(&gUkeCameraProbe.capture, sizeof(gUkeCameraProbe.capture));
        if (UkeCameraEnsureCaptureDma() == 0) {
            gUkeCameraProbe.captureRc = UKE_CAM_HW_ERR_DMA_ALLOC;
            gUkeCameraProbe.capture.HwError = UKE_CAM_HW_ERR_DMA_ALLOC;
            gUkeCameraProbe.captureUs = 0;
        } else {
            t0 = UkeCameraNowUs(nullptr);
            gUkeCameraProbe.captureRc = (int)UkeCamHwCaptureRearRaw10(
                &gUkeCameraProbe.ctx, 0U, 0U, 500U,
                gUkeCameraProbe.dmaVa, gUkeCameraProbe.dmaPa, gUkeCameraProbe.dmaBytes,
                &gUkeCameraProbe.capture);
            gUkeCameraProbe.captureUs = UkeCameraNowUs(nullptr) - t0;
            gUkeCameraProbe.rawReady = 1U;
        }
    }

    __atomic_store_n(&gUkeCameraProbe.busy, 0, __ATOMIC_RELEASE);
    return 0;
}

extern "C" int uke_camera_format_stats(char *buf, size_t cap)
{
    const UKE_CAM_REAR_PROBE_RESULT *p = &gUkeCameraProbe.probe;
    const UKE_CAM_STAGE1_RESULT *c = &gUkeCameraProbe.capture;
    int n;

    if (buf == nullptr || cap == 0) {
        return 0;
    }
    n = snprintf(buf, cap,
        "version=1 init_ok=%u init_err=%u runs=%u busy=%d mapped=%u cmd_resolved=%u front_cmd_resolved=%u mmcx=0x%x mxc=0x%x\r\n"
        "probe rc=%d us=%llu err=%u step=%u cci_ver=0x%08x raw0=0x%08x sens=0x%06x sid=0x%02x echo=0x%02x match=%u irq=0x%08x lvl=%u rail=0x%x clk=0x%x pin=0x%x gdsc=0x%x unw=%u\r\n"
        "capture rc=%d us=%llu err=%u step=%u flags=0x%x sens=0x%06x sid=0x%02x regs=%u stream_on=0x%x poll_ms=%u clk_mask=0x%x unw=%u\r\n"
        "capture raw non_sentinel=%u first=%08x,%08x,%08x,%08x dma_pa=0x%llx dma_bytes=%u raw_ready=%u\r\n"
        "capture smmu slot=%u bank=%u rx=0x%08x rdi0=0x%08x bd=0x%08x bus=0x%08x pkts=%u ecc=%u crc=%u fmt=0x%08x byteping=%u wm0=0x%08x viol=%u ovf=%u imgsize=%u\r\n"
        "capture hw csid=0x%08x vfe_top=0x%08x vfe_bus=0x%08x qch=0x%08x camnoc_rt=0x%08x camnoc_nrt=0x%08x hf=0x%08x sf=0x%08x cesta=0x%08x",
        gUkeCameraProbe.inited, gUkeCameraProbe.initErr, gUkeCameraProbe.runs,
        (int)__atomic_load_n(&gUkeCameraProbe.busy, __ATOMIC_ACQUIRE),
        gUkeCameraProbe.mapped, gUkeCameraProbe.ctx.CmdDbResolved,
        gUkeCameraProbe.ctx.FrontCmdDbResolved, gUkeCameraProbe.ctx.MmCxAddr, gUkeCameraProbe.ctx.MxcAddr,
        gUkeCameraProbe.probeRc, (unsigned long long)gUkeCameraProbe.probeUs,
        p->HwError, p->LastStep, p->CciVersion, p->RawWord0, p->SensId, p->SidUsed,
        p->SidEcho, p->IdMatch, p->CciIrqStatus, p->CciReadLevel, p->RailEnMask,
        p->ClkEnMask, p->PinMask, p->GdscStatus, p->UnwindOk,
        gUkeCameraProbe.captureRc, (unsigned long long)gUkeCameraProbe.captureUs,
        c->HwError, c->LastStep, c->FlagsUsed, c->SensId, c->SidUsed, c->RegsWritten,
        c->StreamOnReadback, c->PollElapsedMs, c->Stage1ClkMask, c->UnwindOk,
        c->NonSentinelBytes, c->FirstWords[0], c->FirstWords[1], c->FirstWords[2], c->FirstWords[3],
        (unsigned long long)gUkeCameraProbe.dmaPa, gUkeCameraProbe.dmaBytes, gUkeCameraProbe.rawReady,
        c->SmmuSlot, c->SmmuBank, c->RxIrqStat, c->Rdi0IrqStat, c->BufDoneIrqStat,
        c->BusIrqStat, c->TotalPkts, c->StatsEcc, c->TotalCrcErr, c->FormatMeasure0,
        c->ByteCntrPing, c->WmAddrStat0, c->BusViolation, c->BusOverflow, c->BusImgSizeViol,
        c->CsidHwVer, c->VfeTopHwVer, c->VfeBusHwVer, c->QchStatus,
        c->CamnocRtCbcr, c->CamnocNrtCbcr, c->GccHfAxiCbcr, c->GccSfAxiCbcr, c->CestaNd0Sts);
    if (n < 0) {
        buf[0] = '\0';
        return 0;
    }
    if ((size_t)n >= cap) {
        buf[cap - 1U] = '\0';
        return (int)(cap - 1U);
    }
    return n;
}

extern "C" const void *uke_camera_raw_pointer(void)
{
    return (gUkeCameraProbe.rawReady != 0U) ? (const void *)gUkeCameraProbe.dmaVa : nullptr;
}

extern "C" uint32_t uke_camera_raw_bytes(void)
{
    return (gUkeCameraProbe.rawReady != 0U) ? kUkeCamRearFrameBytes : 0U;
}
