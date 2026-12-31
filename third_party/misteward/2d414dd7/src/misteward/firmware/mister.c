/* Talks to the hps_io of a MiSTer core, with the same words in the same order as MiSTer's own Main_MiSTer.
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <system.h>
#include <generated/csr.h>
#include "drive.h"
#include "input.h"
#include "mister.h"

enum { NONE = 0, FILES = 1, COMMANDS = 2 };                     /* What the next words are for */
enum { GET_STRING = 0x14, SET_STATUS = 0x1e, FILE_TX = 0x53, FILE_TX_DAT = 0x54, FILE_INDEX = 0x55, FILE_INFO = 0x56 };

static int answered;            /* 0: does not take words any more, 1: nothing heard yet, 2: there */

static uint16_t finish(void) {
    unsigned int n;
    /* A core may let us wait. One that is not there never answers */
    for (n = 0; answered && (mister_state_read() & (1 << CSR_MISTER_STATE_BUSY_OFFSET)); n++) {
        if (n > 1000)
            busy_wait(1);
        if (n > (answered == 2 ? 4000 : 1010))
            answered = 0;
    }
    if (answered)
        answered = 2;
    return mister_answer_read();
}

static void use(int what) {
    if (answered) {
        mister_select_write(what);
        finish();
    }
}

static uint16_t word(uint16_t value) {
    if (!answered)
        return 0;
    mister_word_write(value);
    return finish();
}

int mister_there(void) {
    return answered == 2;
}

void mister_command(int command, const uint16_t *words, int count) {
    use(COMMANDS);
    word(command);
    while (count--)
        word(*words++);
    use(NONE);
}

/* The core's description. Its first part is the core's name, as in the folder names of a MiSTer SD card.
 * The parts that start with J and jn name its buttons */
static int read_name(char *name, int size) {
    static char buttons[256], defaults[256];
    char *to = NULL, *end = NULL;
    int n = 0, parts = 0, at = 0, c;

    buttons[0] = defaults[0] = 0;

    use(COMMANDS);
    word(GET_STRING);
    printf("Menu text of the core: ");
    while (answered && (c = word(0) & 0xff) != 0) {
        putchar(c);
        if (c == ';') {
            parts++;
            at = 0;
            to = NULL;
            continue;
        }
        if (parts == 0 && n < size - 1)
            name[n++] = c;
        if (parts && at == 0 && c == 'J' && !buttons[0])
            to = buttons, end = buttons + sizeof(buttons) - 1;
        if (parts && at == 0 && c == 'j')
            at = -1;                                /* jn or jp */
        else if (at == -1) {
            if (c == 'n' && !defaults[0])
                to = defaults, end = defaults + sizeof(defaults) - 1;
            at = 1;
        } else
            at = 1;
        if (to && to < end) {
            *to++ = c;
            *to = 0;
        }
    }
    name[n] = 0;
    use(NONE);
    printf("\n");
    if (answered && n > 0)
        input_buttons(buttons, defaults);
    return answered && n > 0;
}

/* Every piece of the file, one after the other, straight from the drive into the core */
static int send_pieces(FATFS *fs, FIL *file) {
    static DWORD map[128];      /* Room for 63 pieces */
    DWORD *piece = map + 1;
    FSIZE_t left = f_size(file);
    int result;

    map[0] = 128;
    file->cltbl = map;
    result = f_lseek(file, CREATE_LINKMAP);
    file->cltbl = NULL;
    if (result != FR_OK) {
        printf(result == FR_NOT_ENOUGH_CORE ? "The file lies in too many pieces on the drive\n" : "FatFs error %d\n", result);
        return -1;
    }
    for (; left && piece[0]; piece += 2) {
        FSIZE_t bytes = (FSIZE_t)piece[0]*fs->csize*512;
        if (bytes > left)
            bytes = left;
        if (drive_to_core(fs->database + (piece[1] - 2)*fs->csize, bytes) != 0) {
            printf("The drive does not deliver the file\n");
            return -1;
        }
        left -= bytes;
    }
    return 0;
}

/* The settings of the core, 128 bits. Bit 0 is reset. All others are 0, the first choice of every menu entry */
static void hold_in_reset(int on) {
    const uint16_t status[8] = {on};
    mister_command(SET_STATUS, status, 8);
}

/* 0 = loaded or not there */
static int load(FATFS *fs, FIL *file, const char *path, int index, int needed) {
    const char *type = path + strlen(path);
    int i, result;

    while (type > path && *type != '.') type--;

    if (f_open(file, path, FA_READ) != FR_OK) {
        if (needed)
            printf("There is no %s\n", path);
        return 0;
    }
    printf("Loading %s, %lu bytes\n", path, (unsigned long)f_size(file));
    use(FILES); word(FILE_INDEX); word(index); use(NONE);
    use(FILES); word(FILE_INFO);                /* ".ROM", with the dot, as MiSTer does */
    for (i = 0; i < 2; i++) {
        int a = *type ? toupper((unsigned char)*type++) : 0, b = *type ? toupper((unsigned char)*type++) : 0;
        word(a << 8 | b);
    }
    use(NONE);
    use(FILES); word(FILE_TX); word(0xff); use(NONE);
    use(FILES); word(FILE_TX_DAT);
    result = send_pieces(fs, file);
    use(NONE);
    use(FILES); word(FILE_TX); word(0); use(NONE);
    f_close(file);
    if (!answered) {
        printf("The core has stopped answering\n");
        return -1;
    }
    return result;
}

void mister_start(FATFS *fs, FIL *file) {
    static char path[64];
    char name[32], *end;
    int result;

    answered = 1;
    if (!read_name(name, sizeof(name))) {
        printf("No MiSTer core\n");
        return;
    }
    memcpy(path, "games/", 6);
    memcpy(path + 6, name, strlen(name));
    end = path + 6 + strlen(name);
    /* As MiSTer starts an arcade machine: reset, ROM, switches, go. Index 254 is MiSTer's number for the switches */
    hold_in_reset(1);
    memcpy(end, "/boot.rom", 10);
    result = load(fs, file, path, 0, 1);
    memcpy(end, "/switches.dip", 14);
    if (result == 0)
        result = load(fs, file, path, 254, 0);
    hold_in_reset(0);
    if (result == 0 && mister_there())
        printf("CORE READY\n");
}
