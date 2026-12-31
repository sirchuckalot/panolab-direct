/* The USB drive under LiteX's FatFs. Read only: there is no command here that writes.
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdint.h>
#include <string.h>
#include <system.h>
#include <generated/csr.h>
#include <libfatfs/ff.h>
#include <libfatfs/diskio.h>
#include "drive.h"
#include "input.h"

#define SECTOR 512U
#define GOOD 0
#define REFUSED 1
#define FAILED 2

char drive_name[29];
unsigned int drive_sectors;

static uint32_t be32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

int drive_present(void) {
    return drive_state_read() >> CSR_DRIVE_STATE_READY_OFFSET & 1;
}

static void wait_ms(unsigned int ms) {
    busy_wait(ms);
}

/* One SCSI command. Where its data goes is set before */
static int transfer(const uint8_t *cdb, int cdb_len, uint32_t length) {
    uint32_t word[3] = {0, 0, 0}, state;
    unsigned int ms = 0;
    int result = FAILED;

    memcpy(word, cdb, cdb_len);
    drive_cdb0_write(word[0]);
    drive_cdb1_write(word[1]);
    drive_cdb2_write(word[2]);
    drive_cdb_len_write(cdb_len);
    drive_length_write(length);
    timer0_en_write(0);
    timer0_reload_write(0);
    timer0_load_write(0);
    drive_go_write(1);
    /* The port ends every command by itself when the drive is pulled out. A drive may still think forever */
    for (;;) {
        input_collect();
        state = drive_state_read();
        if (state & (1 << CSR_DRIVE_STATE_DONE_OFFSET)) {
            result = (state >> CSR_DRIVE_STATE_STATUS_OFFSET) & 3;
            if (result != GOOD || length == 0 || (state & (1 << CSR_DRIVE_STATE_STORED_OFFSET)))
                break;
            if (drive_residue_read() != 0) {
                result = FAILED;
                break;
            }
        } else if (ms < 10000) {
            timer0_update_value_write(1);
            if (timer0_value_read() == 0) {
                timer0_en_write(0);
                timer0_load_write(CONFIG_CLOCK_FREQUENCY/1000);
                timer0_en_write(1);
                ms++;
            }
        } else {
            result = FAILED;
            break;
        }
    }
    return result;
}

/* A command with data for the CPU. Both buffer and length are multiples of 4 */
static int command(const uint8_t *cdb, int cdb_len, void *buffer, uint32_t length) {
    int result;
    drive_to_core_write(0);
    drive_address_write((uint32_t)buffer);
    result = transfer(cdb, cdb_len, length);
    drive_go_write(0);
    return result;
}

static int test_ready(void) {
    static const uint8_t cdb[6] = {0x00};
    return command(cdb, 6, NULL, 0);
}

/* A drive that refused something wants to be asked why, or it goes on refusing */
static void ask_why(void) {
    static const uint8_t cdb[6] = {0x03, 0, 0, 0, 16, 0};
    uint32_t sense[4];
    command(cdb, 6, sense, 16);
}

int drive_start(void) {
    static const uint8_t inquiry[6] = {0x12, 0, 0, 0, 36, 0};
    static const uint8_t capacity[10] = {0x25};
    uint32_t answer[9];
    const uint8_t *a = (const uint8_t *)answer;
    int i;

    for (i = 0; i < 40 && drive_present(); i++) {
        if (test_ready() == GOOD)
            break;
        ask_why();
        wait_ms(i ? 250 : 1);
    }
    if (command(inquiry, 6, answer, 36) != GOOD)
        return -1;
    memcpy(drive_name, a + 8, 28);
    for (i = 28; i > 0 && drive_name[i - 1] == ' '; i--) ;
    drive_name[i] = 0;
    if (command(capacity, 10, answer, 8) != GOOD || be32(a + 4) != SECTOR)
        return -1;
    drive_sectors = be32(a) + 1;
    return 0;
}

static DSTATUS status(BYTE n) {
    return n == 0 && drive_present() ? 0 : STA_NOINIT;
}

static DRESULT read(BYTE n, BYTE *buffer, LBA_t sector, UINT count) {
    uint8_t cdb[10] = {0x28, 0, sector >> 24, sector >> 16, sector >> 8, sector, 0, count >> 8, count, 0};
    int i;

    if (n != 0 || count == 0 || count > 0xffff || ((uint32_t)buffer & 3))
        return RES_PARERR;
    for (i = 0; i < 3; i++) {
        int result = command(cdb, 10, buffer, count*SECTOR);
        if (result == GOOD)
            return RES_OK;
        if (result == REFUSED)
            ask_why();
    }
    return RES_ERROR;
}

int drive_to_core(unsigned int sector, unsigned int count) {
    unsigned int skip = 0, tries = 3;

    while (count) {
        /* 64 KB at once. After a failure it goes on behind the last byte that the core has got */
        unsigned int part = count + skip > 0x10000 ? 0x10000 - skip : count, sectors = (part + skip + SECTOR - 1)/SECTOR, moved;
        uint8_t cdb[10] = {0x28, 0, sector >> 24, sector >> 16, sector >> 8, sector, 0, sectors >> 8, sectors, 0};
        int result;

        drive_to_core_write(1);
        drive_skip_write(skip);
        drive_count_write(part);
        result = transfer(cdb, 10, sectors*SECTOR);
        moved = drive_moved_read();
        drive_go_write(0);
        count -= moved;
        sector += (skip + moved)/SECTOR;
        skip = (skip + moved)%SECTOR;
        if (result == GOOD)
            tries = 3;
        else if (--tries == 0)
            return -1;
        else if (result == REFUSED)
            ask_why();
    }
    return 0;
}

static DISKOPS ops = {.disk_initialize = status, .disk_status = status, .disk_read = read};

void drive_use(void) {
    FfDiskOps = &ops;
}
