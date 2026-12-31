/* SPDX-License-Identifier: MIT */
/* UkeDpu9Overlay: exclusive-lease IOService + IOUserClient for SM7675 DPU 9.x
 * hardware MPO direct scanout (DMA2+DMA3 @ Stage 4, cursor @ Stage 5).
 * Crash-safe: clientClose()/stop() unconditionally disable DMA2+DMA3, wait >2 VSyncs
 * for DPU latch-off, unmap all 4 overlay SMMU slots, and release pinned user pages. */

#include "UkeDpu9Overlay.h"
#include "NativeDpuBackend.h"

#include <IOKit/IOLib.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IOService.h>
#include <IOKit/IOUserClient.h>
#include <libkern/OSAtomic.h>
#include <string.h>

extern "C" uint32_t uke_ufs_dpu_map_overlay(unsigned slot, const uint64_t *pages, unsigned count);
extern "C" bool uke_dpu9_mpo_present(const native_dpu::LayerDesc *ovLayer, uint64_t *outFlips);
extern "C" void uke_dpu9_mpo_disable(void);
extern "C" void uke_dpu9_mpo_query_panel(uint32_t *outW, uint32_t *outH,
                                         uint32_t *outUbwcReady, uint64_t *outFlips);

namespace {

IOLock *gOverlayLock = nullptr;
IOUserClient *gActiveOverlayClient = nullptr;

static uint32_t mapMpoFormat(uint32_t fmt) {
    switch (fmt) {
        case kUkeMpoFmtBgra8: return native_dpu::kFmtBgra8;
        case kUkeMpoFmtBgrx8: return native_dpu::kFmtBgra8;
        default:              return 0u;
    }
}

} // namespace

class UkeDpu9Overlay : public IOService {
    OSDeclareDefaultStructors(UkeDpu9Overlay)
public:
    bool start(IOService *provider) override {
        if (!IOService::start(provider)) return false;
        setProperty("IOUserClientClass", "UkeDpu9OverlayUserClient");
        registerService();
        return true;
    }
};

OSDefineMetaClassAndStructors(UkeDpu9Overlay, IOService)

class UkeDpu9OverlayUserClient : public IOUserClient {
    OSDeclareDefaultStructors(UkeDpu9OverlayUserClient)
private:
    struct MappedSlot {
        IOMemoryDescriptor *desc = nullptr;
        uint32_t iova = 0u;
        uint64_t byte_size = 0u;
    };

    task_t owningTask_ = nullptr;
    bool ownsLease_ = false;
    bool activeOverlay_ = false;
    MappedSlot slots_[UKE_MPO_MAX_SLOTS]{};

    void releaseSlot(uint32_t s) {
        if (s >= UKE_MPO_MAX_SLOTS) return;
        if (slots_[s].iova != 0u) {
            (void)uke_ufs_dpu_map_overlay(s, nullptr, 0u);
            slots_[s].iova = 0u;
        }
        if (slots_[s].desc) {
            slots_[s].desc->complete();
            slots_[s].desc->release();
            slots_[s].desc = nullptr;
        }
        slots_[s].byte_size = 0u;
    }

    void teardownAll() {
        bool hadActive = false;
        if (gOverlayLock) IOLockLock(gOverlayLock);
        if (ownsLease_) {
            hadActive = activeOverlay_;
            activeOverlay_ = false;
        }
        if (gOverlayLock) IOLockUnlock(gOverlayLock);

        if (hadActive) {
            uke_dpu9_mpo_disable();
            // Wait >2 VSync intervals at 144 Hz (~14 ms) so DPU hardware finishes latching off DMA2+DMA3
            // before we tear down the SMMU L3 PTEs and unpin the user IOSurface pages.
            IOSleep(20);
        }

        for (uint32_t s = 0u; s < UKE_MPO_MAX_SLOTS; ++s) {
            releaseSlot(s);
        }

        if (gOverlayLock) IOLockLock(gOverlayLock);
        if (ownsLease_ && gActiveOverlayClient == this) {
            gActiveOverlayClient = nullptr;
        }
        ownsLease_ = false;
        if (gOverlayLock) IOLockUnlock(gOverlayLock);
    }

    IOReturn handleQueryInfo(IOExternalMethodArguments *args) {
        if (!args || args->structureOutputSize < sizeof(UkeMpoInfoOut) || !args->structureOutput) {
            return kIOReturnBadArgument;
        }
        uint32_t w = 0u, h = 0u, ubwc = 0u;
        uint64_t flips = 0u;
        uke_dpu9_mpo_query_panel(&w, &h, &ubwc, &flips);
        UkeMpoInfoOut out{};
        out.version = UKE_MPO_ABI_VERSION;
        out.max_slots = UKE_MPO_MAX_SLOTS;
        out.panel_w = w;
        out.panel_h = h;
        out.caps = UKE_MPO_CAP_LINEAR | (ubwc ? UKE_MPO_CAP_UBWC4 : 0u);
        out.flips = flips;
        memcpy(args->structureOutput, &out, sizeof(out));
        args->structureOutputSize = sizeof(out);
        return kIOReturnSuccess;
    }

    IOReturn handleRegisterSlot(IOExternalMethodArguments *args) {
        if (!ownsLease_ || !owningTask_) return kIOReturnNotOpen;
        if (!args || !args->structureInput || args->structureInputSize != sizeof(UkeMpoRegisterSlotIn) ||
            !args->structureOutput || args->structureOutputSize < sizeof(UkeMpoRegisterSlotOut)) {
            return kIOReturnBadArgument;
        }
        UkeMpoRegisterSlotIn in{};
        memcpy(&in, args->structureInput, sizeof(in));
        if (in.slot >= UKE_MPO_MAX_SLOTS) return kIOReturnBadArgument;

        // Allow unmapping a slot by passing byte_size == 0.
        if (in.byte_size == 0u) {
            if (activeOverlay_) {
                uke_dpu9_mpo_disable();
                activeOverlay_ = false;
                IOSleep(20);
            }
            releaseSlot(in.slot);
            UkeMpoRegisterSlotOut out{0u, 0u};
            memcpy(args->structureOutput, &out, sizeof(out));
            args->structureOutputSize = sizeof(out);
            return kIOReturnSuccess;
        }

        if (in.user_va == 0u || (in.user_va & 4095ULL) != 0u ||
            in.byte_size > UKE_MPO_MAX_SLOT_BYTES) {
            return kIOReturnBadArgument;
        }

        const uint64_t alignedBytes = (in.byte_size + 4095ULL) & ~4095ULL;
        const uint32_t pageCount = static_cast<uint32_t>(alignedBytes >> 12);
        if (pageCount == 0u || pageCount > (UKE_MPO_MAX_SLOT_BYTES >> 12)) {
            return kIOReturnBadArgument;
        }

        IOMemoryDescriptor *desc = IOMemoryDescriptor::withAddressRange(
            static_cast<mach_vm_address_t>(in.user_va),
            static_cast<mach_vm_size_t>(alignedBytes),
            static_cast<IOOptionBits>(kIODirectionOut) | static_cast<IOOptionBits>(kIOMemoryMapperNone),
            owningTask_);
        if (!desc) return kIOReturnNoMemory;
        if (desc->prepare(kIODirectionOut) != kIOReturnSuccess) {
            desc->release();
            return kIOReturnVMError;
        }

        const size_t pagesBytes = static_cast<size_t>(pageCount) * sizeof(uint64_t);
        uint64_t *pages = static_cast<uint64_t *>(IOMallocData(pagesBytes));
        if (!pages) {
            desc->complete();
            desc->release();
            return kIOReturnNoMemory;
        }

        uint32_t filled = 0u;
        IOByteCount offset = 0u;
        bool ok = true;
        while (offset < alignedBytes && filled < pageCount) {
            IOByteCount segLen = 0u;
            const addr64_t pa = desc->getPhysicalSegment(offset, &segLen, kIOMemoryMapperNone);
            if (!pa || (pa & 4095ULL) != 0u || segLen < 4096u) {
                ok = false;
                break;
            }
            const IOByteCount run = (segLen > (alignedBytes - offset)) ? (alignedBytes - offset) : segLen;
            const uint32_t subPages = static_cast<uint32_t>(run >> 12);
            for (uint32_t k = 0u; k < subPages && filled < pageCount; ++k) {
                pages[filled++] = pa + (static_cast<uint64_t>(k) << 12);
            }
            offset += static_cast<IOByteCount>(subPages) << 12;
        }
        if (!ok || filled != pageCount) {
            IOFreeData(pages, pagesBytes);
            desc->complete();
            desc->release();
            return kIOReturnVMError;
        }

        // If replacing an already-mapped slot while overlay is active, safely disable first.
        if (slots_[in.slot].iova != 0u && activeOverlay_) {
            uke_dpu9_mpo_disable();
            activeOverlay_ = false;
            IOSleep(20);
        }
        releaseSlot(in.slot);

        const uint32_t iova = uke_ufs_dpu_map_overlay(in.slot, pages, pageCount);
        IOFreeData(pages, pagesBytes);
        if (!iova) {
            desc->complete();
            desc->release();
            return kIOReturnNoResources;
        }

        slots_[in.slot].desc = desc;
        slots_[in.slot].iova = iova;
        slots_[in.slot].byte_size = alignedBytes;

        UkeMpoRegisterSlotOut out{iova, pageCount};
        memcpy(args->structureOutput, &out, sizeof(out));
        args->structureOutputSize = sizeof(out);
        return kIOReturnSuccess;
    }

    IOReturn handlePresent(IOExternalMethodArguments *args) {
        if (!ownsLease_) return kIOReturnNotOpen;
        if (!args || !args->structureInput || args->structureInputSize != sizeof(UkeMpoPresentIn) ||
            !args->structureOutput || args->structureOutputSize < sizeof(UkeMpoPresentOut)) {
            return kIOReturnBadArgument;
        }
        UkeMpoPresentIn in{};
        memcpy(&in, args->structureInput, sizeof(in));
        if (in.slot >= UKE_MPO_MAX_SLOTS || slots_[in.slot].iova == 0u) {
            return kIOReturnBadArgument;
        }
        const uint32_t fmt = mapMpoFormat(in.format);
        if (fmt == 0u) return kIOReturnBadArgument;

        uint32_t panelW = 0u, panelH = 0u, ubwcReady = 0u;
        uke_dpu9_mpo_query_panel(&panelW, &panelH, &ubwcReady, nullptr);
        if (in.src_w == 0u || in.src_h == 0u || in.src_w != in.dst_w || in.src_h != in.dst_h) {
            return kIOReturnUnsupported; // DMA2/DMA3 are 1:1 unscaled pipes
        }
        if (in.dst_x >= panelW || in.dst_y >= panelH ||
            in.dst_w > panelW - in.dst_x || in.dst_h > panelH - in.dst_y) {
            return kIOReturnBadArgument;
        }
        if (in.stride < in.src_w * 4u || (in.stride & 63u) != 0u) {
            return kIOReturnBadArgument;
        }
        const uint64_t needBytes = static_cast<uint64_t>(in.stride) * static_cast<uint64_t>(in.src_y + in.src_h);
        const bool wantUbwc = (in.flags & UKE_MPO_PRESENT_UBWC4) != 0u;
        if (wantUbwc) {
            if (!ubwcReady || in.ubwc_flag_stride == 0u) return kIOReturnUnsupported;
            if (static_cast<uint64_t>(in.ubwc_pixel_offset) + needBytes > slots_[in.slot].byte_size) {
                return kIOReturnBadArgument;
            }
        } else if (needBytes > slots_[in.slot].byte_size) {
            return kIOReturnBadArgument;
        }

        native_dpu::LayerDesc layer{};
        layer.active = true;
        layer.mrEligible = false;
        layer.format = fmt;
        layer.stride = in.stride;
        layer.iova = slots_[in.slot].iova;
        layer.geom = {in.src_x, in.src_y, in.src_w, in.src_h, in.dst_x, in.dst_y, in.dst_w, in.dst_h};
        layer.surface = {static_cast<uint64_t>(slots_[in.slot].iova), slots_[in.slot].byte_size};
        if (wantUbwc) {
            layer.ubwc.active = true;
            layer.ubwc.pixelOffset = in.ubwc_pixel_offset;
            layer.ubwc.pixelPitch = in.stride;
            layer.ubwc.flagPitch = in.ubwc_flag_stride;
            layer.ubwc.totalBytes = static_cast<uint32_t>(slots_[in.slot].byte_size);
        }

        uint64_t flips = 0u;
        if (!uke_dpu9_mpo_present(&layer, &flips)) {
            return kIOReturnNotReady;
        }
        activeOverlay_ = true;
        UkeMpoPresentOut out{flips};
        memcpy(args->structureOutput, &out, sizeof(out));
        args->structureOutputSize = sizeof(out);
        return kIOReturnSuccess;
    }

    IOReturn handleDisable(IOExternalMethodArguments *args) {
        if (!ownsLease_) return kIOReturnNotOpen;
        const bool unmapAll = (args && args->scalarInputCount >= 1u && (args->scalarInput[0] & 1u) != 0u);
        if (activeOverlay_) {
            uke_dpu9_mpo_disable();
            activeOverlay_ = false;
            if (unmapAll) IOSleep(20);
        }
        if (unmapAll) {
            for (uint32_t s = 0u; s < UKE_MPO_MAX_SLOTS; ++s) {
                releaseSlot(s);
            }
        }
        return kIOReturnSuccess;
    }

    static IOReturn sQueryInfo(OSObject *target, void *, IOExternalMethodArguments *args) {
        auto *self = OSDynamicCast(UkeDpu9OverlayUserClient, target);
        return self ? self->handleQueryInfo(args) : kIOReturnBadArgument;
    }
    static IOReturn sRegisterSlot(OSObject *target, void *, IOExternalMethodArguments *args) {
        auto *self = OSDynamicCast(UkeDpu9OverlayUserClient, target);
        return self ? self->handleRegisterSlot(args) : kIOReturnBadArgument;
    }
    static IOReturn sPresent(OSObject *target, void *, IOExternalMethodArguments *args) {
        auto *self = OSDynamicCast(UkeDpu9OverlayUserClient, target);
        return self ? self->handlePresent(args) : kIOReturnBadArgument;
    }
    static IOReturn sDisable(OSObject *target, void *, IOExternalMethodArguments *args) {
        auto *self = OSDynamicCast(UkeDpu9OverlayUserClient, target);
        return self ? self->handleDisable(args) : kIOReturnBadArgument;
    }

public:
    bool initWithTask(task_t owningTask, void *securityID, UInt32 type, OSDictionary *properties) override {
        if (!IOUserClient::initWithTask(owningTask, securityID, type, properties)) return false;
        owningTask_ = owningTask;
        return owningTask_ != nullptr;
    }

    bool start(IOService *provider) override {
        if (!OSDynamicCast(UkeDpu9Overlay, provider)) return false;
        if (!IOUserClient::start(provider)) return false;
        if (!gOverlayLock) return false;
        IOLockLock(gOverlayLock);
        const bool acquired = (gActiveOverlayClient == nullptr);
        if (acquired) {
            gActiveOverlayClient = this;
            ownsLease_ = true;
        }
        IOLockUnlock(gOverlayLock);
        if (!acquired) {
            IOUserClient::stop(provider);
            return false;
        }
        setProperty("IOUserClientDefaultLocking", kOSBooleanTrue);
        return true;
    }

    IOReturn clientClose() override {
        teardownAll();
        terminate();
        return kIOReturnSuccess;
    }

    void stop(IOService *provider) override {
        teardownAll();
        IOUserClient::stop(provider);
    }

    IOReturn externalMethod(uint32_t selector, IOExternalMethodArguments *args,
                            IOExternalMethodDispatch *, OSObject *, void *) override {
        static const IOExternalMethodDispatch kMethods[kUkeMpoMethodCount] = {
            { sQueryInfo,    0, 0,                           0, sizeof(UkeMpoInfoOut)        },
            { sRegisterSlot, 0, sizeof(UkeMpoRegisterSlotIn), 0, sizeof(UkeMpoRegisterSlotOut) },
            { sPresent,      0, sizeof(UkeMpoPresentIn),     0, sizeof(UkeMpoPresentOut)     },
            { sDisable,      1, 0,                           0, 0                            },
        };
        if (selector >= kUkeMpoMethodCount) return kIOReturnUnsupported;
        return IOUserClient::externalMethod(selector, args,
            const_cast<IOExternalMethodDispatch *>(&kMethods[selector]), this, nullptr);
    }
};

OSDefineMetaClassAndStructors(UkeDpu9OverlayUserClient, IOUserClient)

extern "C" void uke_dpu9_overlay_publish(void) {
    static bool published = false;
    if (published) return;
    published = true;
    if (!gOverlayLock) gOverlayLock = IOLockAlloc();
    UkeDpu9Overlay *svc = OSTypeAlloc(UkeDpu9Overlay);
    if (!svc) return;
    if (!svc->init() || !svc->attach(IOService::getPlatform()) || !svc->start(IOService::getPlatform())) {
        svc->release();
        return;
    }
    IOLog("UkeDpu9Overlay: published SM7675 DMA2+DMA3 hardware MPO service (4x32 MiB slots)\n");
}
