// SPDX-License-Identifier: BSD-2-Clause-Patent
// Host ASan/UBSan unit test for UkeOtaGpt.h against real uke sde-primary.bin backup.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "UkeOtaGpt.h"

typedef struct {
    const uint8_t *buf;
    size_t len;
} mem_disk_t;

static int mem_read(uint32_t lun, uint64_t lba, uint32_t blocks, void *dst, void *ctx) {
    const mem_disk_t *d = (const mem_disk_t *)ctx;
    if (lun != UKE_OTA_LUN_BOOT || blocks != 1u) return 0;
    const size_t off = (size_t)lba * UKE_OTA_GPT_SECTOR_BYTES;
    if (off + UKE_OTA_GPT_SECTOR_BYTES > d->len) return 0;
    memcpy(dst, d->buf + off, UKE_OTA_GPT_SECTOR_BYTES);
    return 1;
}

int main(int argc, char **argv) {
    const char *path = (argc > 1) ? argv[1] : "/home/tonghua/Code/mcOS/work/tablet-backup-20261103/gpt/sde-primary.bin";
    FILE *fp = fopen(path, "rb");
    assert(fp != NULL);
    fseek(fp, 0, SEEK_END);
    long sz = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    assert(sz > 8192 && sz <= 20480);

    // Real UFS LUN 4 holds 5 sectors (LBA 0..4 = 20480 B); backup dump was 17408 B with trailing unused entries all-zero.
    uint8_t disk_buf[20480];
    memset(disk_buf, 0, sizeof(disk_buf));
    assert(fread(disk_buf, 1, (size_t)sz, fp) == (size_t)sz);
    fclose(fp);

    mem_disk_t disk = { disk_buf, sizeof(disk_buf) };
    uint8_t scratch[UKE_OTA_GPT_SECTOR_BYTES];
    uke_ota_slots_t slots;
    int rc = uke_ota_probe_lun(UKE_OTA_LUN_BOOT, mem_read, &disk, scratch, &slots);

    char out[512];
    uke_ota_format_slots(&slots, out, sizeof(out));
    printf("[uke_ota_gpt_host] rc=%d\n  %s\n", rc, out);

    assert(rc == 0);
    assert(slots.header_crc_ok == 1);
    assert(slots.entries_crc_ok == 1);
    assert(slots.backup_lba == 499711ULL);
    assert(slots.num_entries == 96u);
    assert(slots.active_slot == 'a');
    assert(slots.target_slot == 'b');

    assert(slots.boot_a.first_lba == 75910ULL && slots.boot_a.blocks == 24576ULL);
    assert(slots.boot_a.flags_hi16 == 0x77u && slots.boot_a.priority == 3 && slots.boot_a.active == 1 && slots.boot_a.tries == 6 && slots.boot_a.successful == 1 && slots.boot_a.unbootable == 0);

    assert(slots.boot_b.first_lba == 256566ULL && slots.boot_b.blocks == 24576ULL);
    assert(slots.boot_b.flags_hi16 == 0xf3u && slots.boot_b.priority == 3 && slots.boot_b.active == 0 && slots.boot_b.tries == 6 && slots.boot_b.successful == 1 && slots.boot_b.unbootable == 1);

    assert(slots.vendor_boot_a.first_lba == 119910ULL && slots.vendor_boot_a.blocks == 24576ULL);
    assert(slots.vendor_boot_a.flags_hi16 == 0x7fu && slots.vendor_boot_a.active == 1 && slots.vendor_boot_a.unbootable == 0);

    assert(slots.vendor_boot_b.first_lba == 300566ULL && slots.vendor_boot_b.blocks == 24576ULL);
    assert(slots.vendor_boot_b.flags_hi16 == 0xfbu && slots.vendor_boot_b.active == 0 && slots.vendor_boot_b.unbootable == 1);

    // Negative test: flip 1 bit in GPT entries -> entries_crc_ok must become 0 and rc != 0.
    disk_buf[8192 + 56] ^= 0x01u;
    uke_ota_slots_t bad;
    int rc_bad = uke_ota_probe_lun(UKE_OTA_LUN_BOOT, mem_read, &disk, scratch, &bad);
    assert(rc_bad != 0 && bad.entries_crc_ok == 0);

    // Stage 2a command parser & image magic validator tests.
    uke_ota_part_kind_t kind = UKE_OTA_PART_NONE;
    uint8_t sha[32];
    char parsed_path[128];
    const char *good_cmd = "vendor_boot:443aed24ad126eb00497bcbaa2e8d1a9b526191fb852072dee6100bb6eed45b2:/tmp/vb.img";
    assert(uke_ota_parse_flash_cmd(good_cmd, &kind, sha, parsed_path, sizeof(parsed_path)));
    assert(kind == UKE_OTA_PART_VENDOR_BOOT && strcmp(parsed_path, "/tmp/vb.img") == 0);
    char hex_rt[65];
    uke_ota_format_sha256_hex(sha, hex_rt);
    assert(strcmp(hex_rt, "443aed24ad126eb00497bcbaa2e8d1a9b526191fb852072dee6100bb6eed45b2") == 0);

    // Reject path traversal, unknown partition (e.g. xbl_a), short sha.
    assert(!uke_ota_parse_flash_cmd("xbl_a:443aed24ad126eb00497bcbaa2e8d1a9b526191fb852072dee6100bb6eed45b2:/tmp/a", &kind, sha, parsed_path, sizeof(parsed_path)));
    assert(!uke_ota_parse_flash_cmd("vendor_boot:443aed24ad126eb00497bcbaa2e8d1a9b526191fb852072dee6100bb6eed45b2:/tmp/../etc/passwd", &kind, sha, parsed_path, sizeof(parsed_path)));
    assert(!uke_ota_parse_flash_cmd("boot:1234:/tmp/b.img", &kind, sha, parsed_path, sizeof(parsed_path)));

    // Header magic checks.
    assert(uke_ota_check_image_magic(UKE_OTA_PART_VENDOR_BOOT, (const uint8_t *)"VNDRBOOT\x00", 8));
    assert(!uke_ota_check_image_magic(UKE_OTA_PART_VENDOR_BOOT, (const uint8_t *)"ANDROID!\x00", 8));
    assert(uke_ota_check_image_magic(UKE_OTA_PART_BOOT, (const uint8_t *)"ANDROID!\x00", 8));
    assert(!uke_ota_check_image_magic(UKE_OTA_PART_BOOT, (const uint8_t *)"VNDRBOOT\x00", 8));

    // Stage 2b dual-GPT mutation tests (restore clean disk_buf first).
    disk_buf[8192 + 56] ^= 0x01u;
    uint8_t pri_hdr[UKE_OTA_GPT_SECTOR_BYTES];
    uint8_t bak_hdr[UKE_OTA_GPT_SECTOR_BYTES];
    uint8_t entries[UKE_OTA_GPT_ENTRIES_BUF_BYTES];
    memcpy(pri_hdr, disk_buf + 4096, UKE_OTA_GPT_SECTOR_BYTES);
    memcpy(bak_hdr, pri_hdr, UKE_OTA_GPT_SECTOR_BYTES);
    uke_ota_put_le64(bak_hdr + 24u, 499711ULL); // current_lba
    uke_ota_put_le64(bak_hdr + 32u, 1ULL);      // backup_lba
    uke_ota_put_le64(bak_hdr + 72u, 499708ULL); // entries_lba
    memcpy(entries, disk_buf + 8192, 96u * 128u);
    uke_ota_recompute_gpt_crcs(bak_hdr, entries, 96u, 128u);

    uint32_t np = 0, es = 0, ec = 0;
    uint64_t el = 0, bl = 0;
    assert(uke_ota_validate_gpt_header(pri_hdr, 1ULL, &np, &es, &el, &bl, &ec) && np == 96u && es == 128u && bl == 499711ULL);
    assert(uke_ota_validate_gpt_header(bak_hdr, 499711ULL, &np, &es, &el, &bl, &ec) && el == 499708ULL);

    // 1) mark_successful on slot A
    uint8_t orig_boot_a_guid[16], orig_boot_b_guid[16];
    memcpy(orig_boot_a_guid, entries + 10u * 128u, 16u);
    memcpy(orig_boot_b_guid, entries + 38u * 128u, 16u);
    assert(uke_ota_mutate_dual_gpt(UKE_OTA_GPT_OP_MARK_SUCCESSFUL, &slots, pri_hdr, bak_hdr, entries, 96u, 128u) == 0);
    memcpy(disk_buf + 4096, pri_hdr, UKE_OTA_GPT_SECTOR_BYTES);
    memcpy(disk_buf + 8192, entries, 96u * 128u);
    uke_ota_slots_t after_mark;
    assert(uke_ota_probe_lun(UKE_OTA_LUN_BOOT, mem_read, &disk, scratch, &after_mark) == 0);
    assert(after_mark.header_crc_ok == 1 && after_mark.entries_crc_ok == 1);
    assert(after_mark.active_slot == 'a' && after_mark.boot_a.flags_hi16 == 0x7fu && after_mark.boot_a.successful == 1);
    assert(uke_ota_validate_gpt_header(bak_hdr, 499711ULL, NULL, NULL, NULL, NULL, NULL));

    // 2) switch_slot A -> B (verifies TypeGUID swap + fallback flags + dual CRC32)
    assert(uke_ota_mutate_dual_gpt(UKE_OTA_GPT_OP_SWITCH_SLOT, &after_mark, pri_hdr, bak_hdr, entries, 96u, 128u) == 0);
    assert(memcmp(entries + 38u * 128u, orig_boot_a_guid, 16u) == 0); // boot_b now has active boot TypeGUID
    assert(memcmp(entries + 10u * 128u, orig_boot_b_guid, 16u) == 0); // boot_a now has inactive TypeGUID
    memcpy(disk_buf + 4096, pri_hdr, UKE_OTA_GPT_SECTOR_BYTES);
    memcpy(disk_buf + 8192, entries, 96u * 128u);
    uke_ota_slots_t on_b;
    assert(uke_ota_probe_lun(UKE_OTA_LUN_BOOT, mem_read, &disk, scratch, &on_b) == 0);
    assert(on_b.header_crc_ok == 1 && on_b.entries_crc_ok == 1);
    assert(on_b.active_slot == 'b' && on_b.target_slot == 'a');
    assert(on_b.boot_b.flags_hi16 == 0x1fu && on_b.boot_b.active == 1 && on_b.boot_b.tries == 3 && on_b.boot_b.successful == 0);
    assert(on_b.boot_a.flags_hi16 == 0x72u && on_b.boot_a.active == 0 && on_b.boot_a.successful == 1 && on_b.boot_a.unbootable == 0);
    assert(uke_ota_validate_gpt_header(bak_hdr, 499711ULL, NULL, NULL, NULL, NULL, NULL));

    // 3) switch_slot B -> A (round-trip back to A restores original TypeGUIDs)
    assert(uke_ota_mutate_dual_gpt(UKE_OTA_GPT_OP_SWITCH_SLOT, &on_b, pri_hdr, bak_hdr, entries, 96u, 128u) == 0);
    assert(memcmp(entries + 10u * 128u, orig_boot_a_guid, 16u) == 0);
    assert(memcmp(entries + 38u * 128u, orig_boot_b_guid, 16u) == 0);

    printf("[uke_ota_gpt_host] ALL ASSERTIONS PASSED!\n");
    return 0;
}
