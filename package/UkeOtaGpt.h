// SPDX-License-Identifier: BSD-2-Clause-Patent
// Pure C, strictly read-only Qualcomm SM7675 (uke) UFS LUN 4 A/B GPT slot parser.
// Shared between XNU kernel (UkeDpu9Sysctl.c -> kern.unixnu_ota_slots) and host ASan/UBSan tests.
#ifndef UKE_OTA_GPT_H
#define UKE_OTA_GPT_H

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

#define UKE_OTA_GPT_SECTOR_BYTES 4096u
#define UKE_OTA_LUN_BOOT         4u

// Qualcomm GPT A/B attribute bits in bits [55:48] of the 64-bit GPT partition attribute word.
// Verified directly against uke's sde-primary.bin:
//   boot_a        = 0x0077 (prio=3, active=1, tries=6, succ=1, unboot=0)
//   boot_b        = 0x00f3 (prio=3, active=0, tries=6, succ=1, unboot=1)
//   vendor_boot_a = 0x007f (prio=3, active=1, tries=7, succ=1, unboot=0)
//   vendor_boot_b = 0x00fb (prio=3, active=0, tries=7, succ=1, unboot=1)
#define UKE_GPT_AB_PRIO_MASK     0x03u
#define UKE_GPT_AB_ACTIVE_BIT    0x04u
#define UKE_GPT_AB_TRIES_SHIFT   3u
#define UKE_GPT_AB_TRIES_MASK    0x07u
#define UKE_GPT_AB_SUCC_BIT      0x40u
#define UKE_GPT_AB_UNBOOT_BIT    0x80u

typedef int (*uke_ota_read_fn)(uint32_t lun, uint64_t lba, uint32_t blocks, void *dst, void *ctx);

typedef struct {
    uint8_t  found;
    uint8_t  priority;
    uint8_t  active;
    uint8_t  tries;
    uint8_t  successful;
    uint8_t  unbootable;
    uint16_t flags_hi16;
    uint32_t entry_index;
    uint64_t first_lba;
    uint64_t last_lba;
    uint64_t blocks;
    uint64_t raw_attr;
} uke_ota_part_t;

typedef struct {
    int      status;         // 0 = OK, negative = error
    uint32_t lun;
    uint64_t current_lba;
    uint64_t backup_lba;
    uint64_t entries_lba;
    uint32_t num_entries;
    uint32_t entry_size;
    uint8_t  header_crc_ok;
    uint8_t  entries_crc_ok;
    char     active_slot;    // 'a', 'b', or '?'
    char     target_slot;    // 'b', 'a', or '?'
    uke_ota_part_t boot_a;
    uke_ota_part_t boot_b;
    uke_ota_part_t vendor_boot_a;
    uke_ota_part_t vendor_boot_b;
} uke_ota_slots_t;

static inline uint32_t uke_ota_le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static inline uint64_t uke_ota_le64(const uint8_t *p) {
    return (uint64_t)uke_ota_le32(p) | ((uint64_t)uke_ota_le32(p + 4) << 32);
}

static inline uint32_t uke_ota_crc32_update(uint32_t crc, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint32_t)data[i];
        for (int b = 0; b < 8; ++b) {
            crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t)(-(int32_t)(crc & 1u)));
        }
    }
    return crc;
}

static inline bool uke_ota_name_eq_utf16le(const uint8_t *entry_name, const char *ascii) {
    size_t i = 0;
    while (ascii[i] != '\0') {
        if (i >= 36u) return false;
        if (entry_name[2u * i] != (uint8_t)ascii[i] || entry_name[2u * i + 1u] != 0u) return false;
        ++i;
    }
    if (i < 36u) {
        if (entry_name[2u * i] != 0u || entry_name[2u * i + 1u] != 0u) return false;
    }
    return true;
}

static inline void uke_ota_fill_part(uke_ota_part_t *out, uint32_t idx, uint64_t first_lba, uint64_t last_lba, uint64_t attr) {
    const uint8_t ab = (uint8_t)((attr >> 48) & 0xffu);
    out->found       = 1u;
    out->priority    = (uint8_t)(ab & UKE_GPT_AB_PRIO_MASK);
    out->active      = (ab & UKE_GPT_AB_ACTIVE_BIT) ? 1u : 0u;
    out->tries       = (uint8_t)((ab >> UKE_GPT_AB_TRIES_SHIFT) & UKE_GPT_AB_TRIES_MASK);
    out->successful  = (ab & UKE_GPT_AB_SUCC_BIT) ? 1u : 0u;
    out->unbootable  = (ab & UKE_GPT_AB_UNBOOT_BIT) ? 1u : 0u;
    out->flags_hi16  = (uint16_t)((attr >> 48) & 0xffffu);
    out->entry_index = idx;
    out->first_lba   = first_lba;
    out->last_lba    = last_lba;
    out->blocks      = last_lba - first_lba + 1u;
    out->raw_attr    = attr;
}

// Strictly read-only probe of UFS LUN `lun` (LUN 4 on SM7675 uke).
// `sector_buf` must be a caller-supplied 4096-byte scratch buffer (zero heap allocation).
static inline int uke_ota_probe_lun(uint32_t lun, uke_ota_read_fn read_fn, void *ctx,
                                    uint8_t *sector_buf, uke_ota_slots_t *out) {
    if (!read_fn || !sector_buf || !out) return -1;
    memset(out, 0, sizeof(*out));
    out->lun = lun;
    out->active_slot = '?';
    out->target_slot = '?';

    if (!read_fn(lun, 1u, 1u, sector_buf, ctx)) {
        out->status = -2;
        return out->status;
    }
    if (memcmp(sector_buf, "EFI PART", 8u) != 0) {
        out->status = -3;
        return out->status;
    }

    const uint32_t header_size = uke_ota_le32(sector_buf + 12u);
    const uint32_t header_crc  = uke_ota_le32(sector_buf + 16u);
    if (header_size < 92u || header_size > UKE_OTA_GPT_SECTOR_BYTES) {
        out->status = -4;
        return out->status;
    }

    // Compute header CRC32 with bytes [16..19] zeroed (without mutating anything on disk).
    uint8_t zero4[4] = {0, 0, 0, 0};
    uint32_t hcrc = 0xFFFFFFFFu;
    hcrc = uke_ota_crc32_update(hcrc, sector_buf, 16u);
    hcrc = uke_ota_crc32_update(hcrc, zero4, 4u);
    hcrc = uke_ota_crc32_update(hcrc, sector_buf + 20u, header_size - 20u);
    hcrc ^= 0xFFFFFFFFu;
    out->header_crc_ok = (hcrc == header_crc) ? 1u : 0u;

    out->current_lba = uke_ota_le64(sector_buf + 24u);
    out->backup_lba  = uke_ota_le64(sector_buf + 32u);
    out->entries_lba = uke_ota_le64(sector_buf + 72u);
    out->num_entries = uke_ota_le32(sector_buf + 80u);
    out->entry_size  = uke_ota_le32(sector_buf + 84u);
    const uint32_t entries_crc = uke_ota_le32(sector_buf + 88u);

    if (out->entry_size < 128u || out->entry_size > 1024u || (out->entry_size % 8u) != 0u ||
        out->num_entries < 4u || out->num_entries > 256u) {
        out->status = -5;
        return out->status;
    }

    const uint64_t total_entry_bytes = (uint64_t)out->num_entries * (uint64_t)out->entry_size;
    const uint32_t entry_sectors = (uint32_t)((total_entry_bytes + UKE_OTA_GPT_SECTOR_BYTES - 1u) / UKE_OTA_GPT_SECTOR_BYTES);

    uint32_t ecrc = 0xFFFFFFFFu;
    uint64_t remaining_crc = total_entry_bytes;
    uint32_t entry_idx = 0;

    for (uint32_t s = 0; s < entry_sectors; ++s) {
        if (!read_fn(lun, out->entries_lba + s, 1u, sector_buf, ctx)) {
            out->status = -6;
            return out->status;
        }
        const size_t crc_chunk = remaining_crc > UKE_OTA_GPT_SECTOR_BYTES ? UKE_OTA_GPT_SECTOR_BYTES : (size_t)remaining_crc;
        ecrc = uke_ota_crc32_update(ecrc, sector_buf, crc_chunk);
        remaining_crc -= crc_chunk;

        // Note: on UFS 4K sectors with 128-byte entries (32 entries/sector), entries never straddle a sector boundary.
        // Guard anyway in case entry_size does not divide 4096.
        for (size_t off = 0; off + out->entry_size <= UKE_OTA_GPT_SECTOR_BYTES && entry_idx < out->num_entries;
             off += out->entry_size, ++entry_idx) {
            const uint8_t *e = sector_buf + off;
            const uint64_t first_lba = uke_ota_le64(e + 32u);
            const uint64_t last_lba  = uke_ota_le64(e + 40u);
            if (!first_lba || last_lba < first_lba) continue;
            const uint64_t attr = uke_ota_le64(e + 48u);
            const uint8_t *name = e + 56u;

            if (uke_ota_name_eq_utf16le(name, "boot_a")) {
                uke_ota_fill_part(&out->boot_a, entry_idx, first_lba, last_lba, attr);
            } else if (uke_ota_name_eq_utf16le(name, "boot_b")) {
                uke_ota_fill_part(&out->boot_b, entry_idx, first_lba, last_lba, attr);
            } else if (uke_ota_name_eq_utf16le(name, "vendor_boot_a")) {
                uke_ota_fill_part(&out->vendor_boot_a, entry_idx, first_lba, last_lba, attr);
            } else if (uke_ota_name_eq_utf16le(name, "vendor_boot_b")) {
                uke_ota_fill_part(&out->vendor_boot_b, entry_idx, first_lba, last_lba, attr);
            }
        }
    }
    ecrc ^= 0xFFFFFFFFu;
    out->entries_crc_ok = (ecrc == entries_crc) ? 1u : 0u;

    if (out->boot_a.found && out->boot_b.found &&
        out->vendor_boot_a.found && out->vendor_boot_b.found) {
        const bool a_active = (out->boot_a.active && out->vendor_boot_a.active);
        const bool b_active = (out->boot_b.active && out->vendor_boot_b.active);
        if (a_active && !b_active) {
            out->active_slot = 'a';
            out->target_slot = 'b';
        } else if (b_active && !a_active) {
            out->active_slot = 'b';
            out->target_slot = 'a';
        }
    }

    out->status = (out->header_crc_ok && out->entries_crc_ok &&
                   out->boot_a.found && out->boot_b.found &&
                   out->vendor_boot_a.found && out->vendor_boot_b.found) ? 0 : -7;
    return out->status;
}

static inline int uke_ota_format_slots(const uke_ota_slots_t *s, char *buf, size_t cap) {
    if (!s || !buf || cap == 0) return 0;
    return snprintf(buf, cap,
        "ok=%d err=%d lun=%u active=%c target=%c hcrc=%u ecrc=%u bak=%llu npart=%u "
        "boot_a=%llu:%llu:0x%02x(p%u,a%u,t%u,s%u,u%u) "
        "boot_b=%llu:%llu:0x%02x(p%u,a%u,t%u,s%u,u%u) "
        "vb_a=%llu:%llu:0x%02x(p%u,a%u,t%u,s%u,u%u) "
        "vb_b=%llu:%llu:0x%02x(p%u,a%u,t%u,s%u,u%u)",
        s->status == 0 ? 1 : 0, s->status, s->lun,
        s->active_slot, s->target_slot,
        (unsigned)s->header_crc_ok, (unsigned)s->entries_crc_ok,
        (unsigned long long)s->backup_lba, s->num_entries,
        (unsigned long long)s->boot_a.first_lba, (unsigned long long)s->boot_a.blocks,
        (unsigned)s->boot_a.flags_hi16, s->boot_a.priority, s->boot_a.active, s->boot_a.tries, s->boot_a.successful, s->boot_a.unbootable,
        (unsigned long long)s->boot_b.first_lba, (unsigned long long)s->boot_b.blocks,
        (unsigned)s->boot_b.flags_hi16, s->boot_b.priority, s->boot_b.active, s->boot_b.tries, s->boot_b.successful, s->boot_b.unbootable,
        (unsigned long long)s->vendor_boot_a.first_lba, (unsigned long long)s->vendor_boot_a.blocks,
        (unsigned)s->vendor_boot_a.flags_hi16, s->vendor_boot_a.priority, s->vendor_boot_a.active, s->vendor_boot_a.tries, s->vendor_boot_a.successful, s->vendor_boot_a.unbootable,
        (unsigned long long)s->vendor_boot_b.first_lba, (unsigned long long)s->vendor_boot_b.blocks,
        (unsigned)s->vendor_boot_b.flags_hi16, s->vendor_boot_b.priority, s->vendor_boot_b.active, s->vendor_boot_b.tries, s->vendor_boot_b.successful, s->vendor_boot_b.unbootable);
}

// ---- Stage 2a: Flash request parser & image header magic validator ----
typedef enum {
    UKE_OTA_PART_NONE = 0,
    UKE_OTA_PART_BOOT = 1,
    UKE_OTA_PART_VENDOR_BOOT = 2,
} uke_ota_part_kind_t;

static inline int uke_ota_hex_nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static inline bool uke_ota_parse_sha256_hex(const char *hex, uint8_t out[32]) {
    if (!hex || !out) return false;
    for (int i = 0; i < 32; ++i) {
        int hi = uke_ota_hex_nibble(hex[2 * i]);
        int lo = uke_ota_hex_nibble(hex[2 * i + 1]);
        if (hi < 0 || lo < 0) return false;
        out[i] = (uint8_t)((hi << 4) | lo);
    }
    return true;
}

static inline void uke_ota_format_sha256_hex(const uint8_t digest[32], char out[65]) {
    static const char kHex[] = "0123456789abcdef";
    for (int i = 0; i < 32; ++i) {
        out[2 * i]     = kHex[(digest[i] >> 4) & 0xfu];
        out[2 * i + 1] = kHex[digest[i] & 0xfu];
    }
    out[64] = '\0';
}

// Parses "<part>:<64-hex-sha256>:<abs-path>" (rejects relative paths and ".." segments).
static inline bool uke_ota_parse_flash_cmd(const char *cmd, uke_ota_part_kind_t *kind,
                                           uint8_t expected_sha[32], char *path_out, size_t path_cap) {
    if (!cmd || !kind || !expected_sha || !path_out || path_cap < 8u) return false;
    const char *c1 = strchr(cmd, ':');
    if (!c1) return false;
    const size_t part_len = (size_t)(c1 - cmd);
    if (part_len == 4u && memcmp(cmd, "boot", 4u) == 0) {
        *kind = UKE_OTA_PART_BOOT;
    } else if (part_len == 11u && memcmp(cmd, "vendor_boot", 11u) == 0) {
        *kind = UKE_OTA_PART_VENDOR_BOOT;
    } else {
        return false;
    }
    const char *sha_s = c1 + 1;
    const char *c2 = strchr(sha_s, ':');
    if (!c2 || (size_t)(c2 - sha_s) != 64u) return false;
    if (!uke_ota_parse_sha256_hex(sha_s, expected_sha)) return false;

    const char *path = c2 + 1;
    size_t plen = strlen(path);
    while (plen > 0 && (path[plen - 1] == '\n' || path[plen - 1] == '\r' || path[plen - 1] == ' ')) --plen;
    if (plen < 2u || plen >= path_cap || path[0] != '/') return false;
    for (size_t i = 0; i + 1 < plen; ++i) {
        if (path[i] == '.' && path[i + 1] == '.') return false;
    }
    memcpy(path_out, path, plen);
    path_out[plen] = '\0';
    return true;
}

static inline bool uke_ota_check_image_magic(uke_ota_part_kind_t kind, const uint8_t *hdr, size_t len) {
    if (!hdr || len < 8u) return false;
    if (kind == UKE_OTA_PART_VENDOR_BOOT) return memcmp(hdr, "VNDRBOOT", 8u) == 0;
    if (kind == UKE_OTA_PART_BOOT)        return memcmp(hdr, "ANDROID!", 8u) == 0;
    return false;
}

// ---- Stage 2b: Dual-GPT (primary + backup) A/B attribute & TypeGUID updater ----
// Pure in-memory helpers shared between XNU kernel and host ASan/UBSan tests.
#define UKE_OTA_GPT_MAX_ENTRY_SECTORS 4u
#define UKE_OTA_GPT_ENTRIES_BUF_BYTES (UKE_OTA_GPT_MAX_ENTRY_SECTORS * UKE_OTA_GPT_SECTOR_BYTES)

static inline void uke_ota_put_le32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
    p[2] = (uint8_t)((v >> 16) & 0xffu);
    p[3] = (uint8_t)((v >> 24) & 0xffu);
}

static inline void uke_ota_put_le64(uint8_t *p, uint64_t v) {
    uke_ota_put_le32(p, (uint32_t)(v & 0xffffffffu));
    uke_ota_put_le32(p + 4, (uint32_t)(v >> 32));
}

static inline uint32_t uke_ota_compute_crc32(const uint8_t *data, size_t len) {
    return uke_ota_crc32_update(0xFFFFFFFFu, data, len) ^ 0xFFFFFFFFu;
}

static inline uint8_t uke_ota_encode_ab(uint8_t prio, uint8_t active, uint8_t tries, uint8_t succ, uint8_t unboot) {
    return (uint8_t)((prio & UKE_GPT_AB_PRIO_MASK) |
                     (active ? UKE_GPT_AB_ACTIVE_BIT : 0u) |
                     (((tries & UKE_GPT_AB_TRIES_MASK) << UKE_GPT_AB_TRIES_SHIFT)) |
                     (succ ? UKE_GPT_AB_SUCC_BIT : 0u) |
                     (unboot ? UKE_GPT_AB_UNBOOT_BIT : 0u));
}

static inline void uke_ota_set_entry_ab(uint8_t *entry, uint8_t ab_byte) {
    uint64_t attr = uke_ota_le64(entry + 48u);
    attr = (attr & ~0x00ff000000000000ULL) | ((uint64_t)ab_byte << 48);
    uke_ota_put_le64(entry + 48u, attr);
}

static inline void uke_ota_swap_type_guid(uint8_t *e1, uint8_t *e2) {
    uint8_t tmp[16];
    memcpy(tmp, e1, 16u);
    memcpy(e1, e2, 16u);
    memcpy(e2, tmp, 16u);
}

static inline bool uke_ota_validate_gpt_header(const uint8_t *hdr, uint64_t expected_cur_lba,
                                               uint32_t *out_npart, uint32_t *out_esz,
                                               uint64_t *out_elba, uint64_t *out_bak_lba,
                                               uint32_t *out_ecrc) {
    if (!hdr || memcmp(hdr, "EFI PART", 8u) != 0) return false;
    const uint32_t hsz = uke_ota_le32(hdr + 12u);
    const uint32_t hcrc = uke_ota_le32(hdr + 16u);
    if (hsz < 92u || hsz > UKE_OTA_GPT_SECTOR_BYTES) return false;
    uint8_t zero4[4] = {0, 0, 0, 0};
    uint32_t calc = 0xFFFFFFFFu;
    calc = uke_ota_crc32_update(calc, hdr, 16u);
    calc = uke_ota_crc32_update(calc, zero4, 4u);
    calc = uke_ota_crc32_update(calc, hdr + 20u, hsz - 20u);
    calc ^= 0xFFFFFFFFu;
    if (calc != hcrc) return false;

    const uint64_t cur_lba = uke_ota_le64(hdr + 24u);
    const uint64_t bak_lba = uke_ota_le64(hdr + 32u);
    const uint64_t elba    = uke_ota_le64(hdr + 72u);
    const uint32_t npart   = uke_ota_le32(hdr + 80u);
    const uint32_t esz     = uke_ota_le32(hdr + 84u);
    const uint32_t ecrc    = uke_ota_le32(hdr + 88u);
    if (cur_lba != expected_cur_lba) return false;
    if (esz != 128u || npart < 4u || npart > 128u) return false;
    if (out_npart)   *out_npart   = npart;
    if (out_esz)     *out_esz     = esz;
    if (out_elba)    *out_elba    = elba;
    if (out_bak_lba) *out_bak_lba = bak_lba;
    if (out_ecrc)    *out_ecrc    = ecrc;
    return true;
}

static inline void uke_ota_recompute_gpt_crcs(uint8_t *hdr, const uint8_t *entries,
                                              uint32_t npart, uint32_t esz) {
    const uint32_t hsz = uke_ota_le32(hdr + 12u);
    const uint32_t ecrc = uke_ota_compute_crc32(entries, (size_t)npart * (size_t)esz);
    uke_ota_put_le32(hdr + 88u, ecrc);
    uke_ota_put_le32(hdr + 16u, 0u);
    const uint32_t hcrc = uke_ota_compute_crc32(hdr, hsz);
    uke_ota_put_le32(hdr + 16u, hcrc);
}

typedef enum {
    UKE_OTA_GPT_OP_MARK_SUCCESSFUL = 1,
    UKE_OTA_GPT_OP_SWITCH_SLOT     = 2,
} uke_ota_gpt_op_t;

static inline uint8_t *uke_ota_find_entry_by_name(uint8_t *entries, uint32_t npart, uint32_t esz, const char *name) {
    for (uint32_t i = 0; i < npart; ++i) {
        uint8_t *e = entries + (size_t)i * esz;
        const uint64_t fl = uke_ota_le64(e + 32u);
        const uint64_t ll = uke_ota_le64(e + 40u);
        if (!fl || ll < fl) continue;
        if (uke_ota_name_eq_utf16le(e + 56u, name)) return e;
    }
    return NULL;
}

static inline bool uke_ota_read_ascii_name(const uint8_t *entry_name, char out[40]) {
    size_t i = 0;
    for (; i < 36u; ++i) {
        const uint8_t lo = entry_name[2u * i];
        const uint8_t hi = entry_name[2u * i + 1u];
        if (lo == 0u && hi == 0u) break;
        if (hi != 0u || lo < 0x20u || lo > 0x7eu) return false;
        out[i] = (char)lo;
    }
    out[i] = '\0';
    return i > 0u;
}

// Mutates an already-verified GPT partition entries array (npart * 128 B) in-place,
// then updates both primary & backup GPT headers' CRC32s.
// Matches Qualcomm qbootctl / fastboot set_active: syncs all *_a / *_b pairs on LUN 4 (never touches LUN 1/2 xbl).
static inline int uke_ota_mutate_dual_gpt(uke_ota_gpt_op_t op,
                                          const uke_ota_slots_t *slots,
                                          uint8_t *pri_hdr, uint8_t *bak_hdr,
                                          uint8_t *entries, uint32_t npart, uint32_t esz) {
    if (!slots || !pri_hdr || !bak_hdr || !entries || esz != 128u || npart < 4u || npart > 128u) return -1;
    if ((slots->active_slot != 'a' && slots->active_slot != 'b') || slots->active_slot == slots->target_slot) return -2;
    if (!slots->boot_a.found || !slots->boot_b.found || !slots->vendor_boot_a.found || !slots->vendor_boot_b.found) return -3;
    if (slots->boot_a.entry_index >= npart || slots->boot_b.entry_index >= npart ||
        slots->vendor_boot_a.entry_index >= npart || slots->vendor_boot_b.entry_index >= npart) return -4;

    uint8_t *eb_a = entries + (size_t)slots->boot_a.entry_index * esz;
    uint8_t *eb_b = entries + (size_t)slots->boot_b.entry_index * esz;
    uint8_t *ev_a = entries + (size_t)slots->vendor_boot_a.entry_index * esz;
    uint8_t *ev_b = entries + (size_t)slots->vendor_boot_b.entry_index * esz;

    if (!uke_ota_name_eq_utf16le(eb_a + 56u, "boot_a") ||
        !uke_ota_name_eq_utf16le(eb_b + 56u, "boot_b") ||
        !uke_ota_name_eq_utf16le(ev_a + 56u, "vendor_boot_a") ||
        !uke_ota_name_eq_utf16le(ev_b + 56u, "vendor_boot_b")) {
        return -5;
    }

    const bool a_is_act = (slots->active_slot == 'a');
    uint8_t *act_boot = a_is_act ? eb_a : eb_b;
    uint8_t *act_vb   = a_is_act ? ev_a : ev_b;
    uint8_t *tgt_boot = a_is_act ? eb_b : eb_a;
    uint8_t *tgt_vb   = a_is_act ? ev_b : ev_a;

    if (op == UKE_OTA_GPT_OP_MARK_SUCCESSFUL) {
        // Lock current active slot as priority=3, active=1, tries=7, successful=1, unbootable=0 (0x7f).
        const uint8_t healthy = uke_ota_encode_ab(3u, 1u, 7u, 1u, 0u);
        uke_ota_set_entry_ab(act_boot, healthy);
        uke_ota_set_entry_ab(act_vb,   healthy);
    } else if (op == UKE_OTA_GPT_OP_SWITCH_SLOT) {
        // Swap Qualcomm PartitionTypeGUID between active & inactive pairs for boot & vendor_boot.
        uke_ota_swap_type_guid(act_boot, tgt_boot);
        uke_ota_swap_type_guid(act_vb,   tgt_vb);
        // New active slot: priority=3, active=1, tries=3, successful=0, unbootable=0 (0x1f) for boot;
        //                  priority=3, active=1, tries=7, successful=1, unbootable=0 (0x7f) for vendor_boot.
        uke_ota_set_entry_ab(tgt_boot, uke_ota_encode_ab(3u, 1u, 3u, 0u, 0u));
        uke_ota_set_entry_ab(tgt_vb,   uke_ota_encode_ab(3u, 1u, 7u, 1u, 0u));
        // Previous active slot preserved as bootable fallback: priority=2, active=0, tries=6, successful=1, unbootable=0 (0x72 / 0x7a).
        uke_ota_set_entry_ab(act_boot, uke_ota_encode_ab(2u, 0u, 6u, 1u, 0u));
        uke_ota_set_entry_ab(act_vb,   uke_ota_encode_ab(2u, 0u, 7u, 1u, 0u));

        // Sync all remaining *_a / *_b A/B pairs on LUN 4 (matches Qualcomm fastboot set_active / qbootctl).
        for (uint32_t i = 0; i < npart; ++i) {
            if (i == slots->boot_a.entry_index || i == slots->vendor_boot_a.entry_index) continue;
            uint8_t *ea = entries + (size_t)i * esz;
            const uint64_t fl = uke_ota_le64(ea + 32u);
            const uint64_t ll = uke_ota_le64(ea + 40u);
            if (!fl || ll < fl) continue;
            char name[40];
            if (!uke_ota_read_ascii_name(ea + 56u, name)) continue;
            const size_t nlen = strlen(name);
            if (nlen < 3u || name[nlen - 2u] != '_' || name[nlen - 1u] != 'a') continue;
            name[nlen - 1u] = 'b';
            uint8_t *eb = uke_ota_find_entry_by_name(entries, npart, esz, name);
            if (!eb) continue;
            uint8_t *act_c = a_is_act ? ea : eb;
            uint8_t *tgt_c = a_is_act ? eb : ea;
            uke_ota_swap_type_guid(act_c, tgt_c);
            uke_ota_set_entry_ab(tgt_c, uke_ota_encode_ab(3u, 1u, 7u, 1u, 0u));
            uke_ota_set_entry_ab(act_c, uke_ota_encode_ab(2u, 0u, 7u, 1u, 0u));
        }
    } else {
        return -6;
    }

    uke_ota_recompute_gpt_crcs(pri_hdr, entries, npart, esz);
    uke_ota_recompute_gpt_crcs(bak_hdr, entries, npart, esz);
    return 0;
}

#endif // UKE_OTA_GPT_H
