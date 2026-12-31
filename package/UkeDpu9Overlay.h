/* SPDX-License-Identifier: MIT */
/* Shared kernel + userspace ABI for UkeDpu9Overlay (SM7675 DPU 9.x DMA2+DMA3 MPO direct scanout). */
#ifndef UKE_DPU9_OVERLAY_H
#define UKE_DPU9_OVERLAY_H

#include <stdint.h>

#define UKE_MPO_SERVICE_NAME     "UkeDpu9Overlay"
#define UKE_MPO_ABI_VERSION      1u
#define UKE_MPO_MAX_SLOTS        4u
#define UKE_MPO_MAX_SLOT_BYTES   (32u * 1024u * 1024u)

enum UkeMpoSelector {
    kUkeMpoMethodQueryInfo    = 0,
    kUkeMpoMethodRegisterSlot = 1,
    kUkeMpoMethodPresent      = 2,
    kUkeMpoMethodDisable      = 3,
    kUkeMpoMethodCount        = 4,
};

enum UkeMpoFormat {
    kUkeMpoFmtBgra8 = 0,
    kUkeMpoFmtRgba8 = 1,
    kUkeMpoFmtBgrx8 = 2,
};

#define UKE_MPO_CAP_LINEAR       (1u << 0)
#define UKE_MPO_CAP_UBWC4        (1u << 1)

#define UKE_MPO_PRESENT_UBWC4    (1u << 0)

struct UkeMpoInfoOut {
    uint32_t version;
    uint32_t max_slots;
    uint32_t panel_w;
    uint32_t panel_h;
    uint32_t caps;
    uint32_t reserved;
    uint64_t flips;
};

struct UkeMpoRegisterSlotIn {
    uint32_t slot;
    uint32_t flags;
    uint64_t user_va;
    uint64_t byte_size;
};

struct UkeMpoRegisterSlotOut {
    uint32_t iova;
    uint32_t pages_mapped;
};

struct UkeMpoPresentIn {
    uint32_t slot;
    uint32_t format;
    uint32_t stride;
    uint32_t flags;
    uint32_t src_x;
    uint32_t src_y;
    uint32_t src_w;
    uint32_t src_h;
    uint32_t dst_x;
    uint32_t dst_y;
    uint32_t dst_w;
    uint32_t dst_h;
    uint32_t ubwc_pixel_offset;
    uint32_t ubwc_flag_offset;
    uint32_t ubwc_flag_stride;
    uint32_t reserved;
};

struct UkeMpoPresentOut {
    uint64_t flips;
};

#endif /* UKE_DPU9_OVERLAY_H */
