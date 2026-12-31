/* Keyboard, mouse and gamepads for the MiSTer core. Codes, packets and button names as in MiSTer's own Main_MiSTer.
 * Reports that come while a file is loading wait here.
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <generated/csr.h>
#include "input.h"
#include "mister.h"

enum { KEYBOARD, MOUSE, GAMEPAD };
enum { SEND_MOUSE = 0x04, SEND_KEY = 0x05 };
static const uint8_t send_joystick[4] = {0x02, 0x03, 0x10, 0x11};
#define XINPUT 4                /* dev_type of the USB core. Up is positive there, and negative on other gamepads */

/* USB key number to PS/2 code. 0x100 = with E0 in front, 0xe1 = pause, 0xe2 = print screen, 0 = none.
 * Made from MiSTer's table. F12 (0x45) is left out: it belongs to the menu */
static const uint16_t keys[] = {
    0x000, 0x000, 0x000, 0x000, 0x01c, 0x032, 0x021, 0x023, 0x024, 0x02b, 0x034, 0x033, 0x043, 0x03b, 0x042, 0x04b,
    0x03a, 0x031, 0x044, 0x04d, 0x015, 0x02d, 0x01b, 0x02c, 0x03c, 0x02a, 0x01d, 0x022, 0x035, 0x01a, 0x016, 0x01e,
    0x026, 0x025, 0x02e, 0x036, 0x03d, 0x03e, 0x046, 0x045, 0x05a, 0x076, 0x066, 0x00d, 0x029, 0x04e, 0x055, 0x054,
    0x05b, 0x05d, 0x05d, 0x04c, 0x052, 0x00e, 0x041, 0x049, 0x04a, 0x058, 0x005, 0x006, 0x004, 0x00c, 0x003, 0x00b,
    0x083, 0x00a, 0x001, 0x009, 0x078, 0x000, 0x0e2, 0x07e, 0x0e1, 0x170, 0x16c, 0x17d, 0x171, 0x169, 0x17a, 0x174,
    0x16b, 0x172, 0x175, 0x077, 0x14a, 0x07c, 0x07b, 0x079, 0x15a, 0x069, 0x072, 0x07a, 0x06b, 0x073, 0x074, 0x06c,
    0x075, 0x07d, 0x070, 0x071, 0x061, 0x12f, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000,
    0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000,
    0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x000, 0x051, 0x013, 0x06a, 0x064, 0x067,
};
static const uint16_t modifiers[8] = {
    0x014, 0x012, 0x011, 0x11f, 0x114, 0x059, 0x111, 0x127,
};

/* ---- Waiting reports ---- */

struct report {
    uint8_t kind, idx, buttons;
    int16_t dx, dy, wheel;      /* Mouse */
    uint32_t data[2];           /* Keyboard: as it came. Gamepad: pressed, see below */
};
#define ROOM 32
static struct report queue[ROOM];
static int first, count;
static uint32_t newest[3][4][2];        /* What each device said last */

static struct report *entry(int n) {
    return &queue[(first + n)%ROOM];
}

/* Gamepad, pressed: bits 0 to 3 right, left, down, up as MiSTer has them, from bit 4 on in this order */
static const char pad_names[12][7] = {"A", "B", "X", "Y", "L", "R", "Select", "Start", "L2", "R2", "L3", "R3"};

static uint32_t pressed(uint32_t data0, uint32_t data1, int type) {
    /* pad_btns by place, as on a SNES gamepad: right A, below B, above X, left Y. Bit 0, which gamepads with few
     * buttons use for their first one, counts as X */
    static const uint8_t from[12] = {2, 1, 4, 3, 5, 6, 7, 8, 31, 31, 10, 11};
    int x = (int8_t)data0, y = (int8_t)(data0 >> 8), i;
    uint32_t buttons = data0 >> 20, bits = data0 >> 16 & 15;

    if (type == XINPUT)
        y = -y;
    bits |= (x > 64) | (x < -64) << 1 | (y > 64) << 2 | (y < -64) << 3;
    for (i = 0; i < 12; i++)
        bits |= (buttons >> from[i] & 1) << (4 + i);
    bits |= (buttons & 1) << 6;
    bits |= (uint32_t)((data1 >> 16 & 0xff) > 128) << 12 | (uint32_t)((data1 >> 24) > 128) << 13;
    return bits;
}

static void keep(const struct report *r) {
    struct report *last = count ? entry(count - 1) : NULL;
    int n;

    if (r->kind == MOUSE) {
        /* Movement adds up, a click stays an event of its own */
        if (last && last->kind == MOUSE && last->idx == r->idx && last->buttons == r->buttons) {
            last->dx += r->dx;
            last->dy += r->dy;
            last->wheel += r->wheel;
            return;
        }
    } else {
        const uint32_t *before = newest[r->kind][r->idx];
        if (before[0] == r->data[0] && before[1] == r->data[1])
            return;
        memcpy(newest[r->kind][r->idx], r->data, sizeof(r->data));
    }
    if (count < ROOM) {
        *entry(count++) = *r;
        return;
    }
    /* No room: the newest state of a device takes the place of an older one, so that no key hangs */
    for (n = count - 1; n >= 0; n--)
        if (entry(n)->kind == r->kind && entry(n)->idx == r->idx) {
            *entry(n) = *r;
            return;
        }
    *last = *r;
}

void input_collect(void) {
    uint32_t report;
    while ((report = input_report_read()) & (1 << CSR_INPUT_REPORT_VALID_OFFSET)) {
        uint32_t data0 = input_data0_read(), data1 = input_data1_read();
        struct report r = {.kind = report >> CSR_INPUT_REPORT_KIND_OFFSET & 3, .idx = report >> CSR_INPUT_REPORT_IDX_OFFSET & 3};

        input_next_write(1);
        if (r.kind == MOUSE) {
            r.buttons = data0;
            r.dx = (int32_t)(data0 << 12) >> 20;
            r.dy = (int32_t)data0 >> 20;
            r.wheel = (int8_t)data1;
        } else if (r.kind == GAMEPAD) {
            r.data[0] = pressed(data0, data1, report >> CSR_INPUT_REPORT_TYPE_OFFSET & 7);
        } else {
            if ((data0 >> 8 & 0xff) == 1)       /* Too many keys at once: the keyboard cannot tell which */
                continue;
            r.data[0] = data0;
            r.data[1] = data1;
        }
        keep(&r);
    }
}

/* ---- To the core ---- */

static void key(int code, int down) {
    static const uint16_t pause[] = {0xe1, 0x14, 0x77, 0xe1, 0xf0, 0x14, 0xf0, 0x77};
    static const uint16_t print_down[] = {0xe0, 0x12, 0xe0, 0x7c}, print_up[] = {0xe0, 0xf0, 0x7c, 0xe0, 0xf0, 0x12};
    uint16_t words[3];
    int n = 0;

    if (code == 0)
        return;
    if (code == 0xe1) {                         /* Pause has no release */
        if (down)
            mister_command(SEND_KEY, pause, 8);
        return;
    }
    if (code == 0xe2) {
        mister_command(SEND_KEY, down ? print_down : print_up, down ? 4 : 6);
        return;
    }
    if (code & 0x100)
        words[n++] = 0xe0;
    if (!down)
        words[n++] = 0xf0;
    words[n++] = code & 0xff;
    mister_command(SEND_KEY, words, n);
}

static int has(const uint8_t *report, uint8_t k) {
    int i;
    for (i = 1; i < 7; i++)
        if (report[i] == k)
            return 1;
    return 0;
}

/* The keys of one report that are not in the other */
static void keys_only_in(const uint8_t *here, const uint8_t *there, int down) {
    int i;
    for (i = 1; i < 7; i++)
        if (here[i] < sizeof(keys)/sizeof(keys[0]) && !has(there, here[i]))
            key(keys[here[i]], down);
}

static void keyboard(const struct report *r) {
    static uint8_t sent[4][8];
    uint8_t *old = sent[r->idx], now[8];
    int i;

    memcpy(now, r->data, 8);
    keys_only_in(old, now, 0);
    for (i = 0; i < 8; i++)
        if ((old[0] ^ now[0]) >> i & 1)
            key(modifiers[i], now[0] >> i & 1);
    keys_only_in(now, old, 1);
    memcpy(old, now, 8);
}

static int limit(int value, int most) {
    return value > most ? most : value < -most ? -most : value;
}

static void mouse(const struct report *r) {
    int b = r->buttons, x = r->dx, y = -r->dy;
    uint16_t words[3];

    words[0] = (b & 7) | 8 | (x < 0) << 4 | (y < 0) << 5 | (x > 255 || x < -255) << 6 | (y > 255 || y < -255) << 7
             | (limit(r->wheel, 63) & 0x7f) << 8;
    words[1] = (limit(x, 255) & 0xff) | (b << 5 & 0xf00);
    words[2] = (limit(y, 255) & 0xff) | (b << 1 & 0x100);
    mister_command(SEND_MOUSE, words, 3);
}

static uint8_t button[28];              /* For each button of the core: its bit in pressed(), 0 = none */
static int player[4], players;          /* For each USB slot: 1 to 4, in the order of the first press */

static void gamepad(const struct report *r) {
    uint32_t in = r->data[0], out = in & 15;
    uint16_t words[2];
    static int wide;
    int i;

    if (!player[r->idx]) {
        if (!in)
            return;
        player[r->idx] = ++players;
        printf("Gamepad in USB slot %d is player %d\n", r->idx, players);
    }
    for (i = 0; i < 28; i++)
        if (button[i])
            out |= (in >> button[i] & 1) << (4 + i);
    words[0] = out;
    words[1] = out >> 16;
    wide |= words[1];                   /* As MiSTer does: the upper half only for cores that use it */
    mister_command(send_joystick[player[r->idx] - 1], words, wide ? 2 : 1);
}

void input_run(void) {
    input_collect();
    if (!mister_there())
        count = 0;
    while (count) {
        struct report r = *entry(0);
        first = (first + 1)%ROOM;
        count--;
        if (r.kind == KEYBOARD)
            keyboard(&r);
        else if (r.kind == MOUSE)
            mouse(&r);
        else
            gamepad(&r);
        input_collect();
    }
}

/* ---- Names of the core's buttons ---- */

/* Copies the next name, without what stands behind | or in brackets. 0 = the list has ended */
static int next_name(const char **list, char *name, int size) {
    const char *p = *list;
    int n = 0, skip = 0;

    if (*p == 0)
        return 0;
    for (p++; *p && *p != ','; p++) {   /* Every name has a comma in front, also the first one */
        skip |= *p == '|' || *p == '(';
        if (!skip && n < size - 1 && (n || *p != ' '))
            name[n++] = *p;
    }
    while (n && name[n - 1] == ' ') n--;
    name[n] = 0;
    *list = p;
    return 1;
}

/* Large and small letters are the same. LiteX's small C library has nothing for that */
static int starts(const char *name, const char *with) {
    for (; *with; name++, with++)
        if (toupper((unsigned char)*name) != toupper((unsigned char)*with))
            return 0;
    return 1;
}

static int same(const char *a, const char *b) {
    return strlen(a) == strlen(b) && starts(a, b);
}

static int find(const char *name) {
    static const struct { char name[12]; uint8_t n; } others[] = {
        {"Jump", 0}, {"Fire", 0}, {"Button", 0}, {"C", 2}, {"D", 3}, {"RT", 5}, {"Coin", 5}, {"LT", 4}, {"Mode", 6},
        {"Game Select", 6}, {"Start 2P", 6}, {"Run", 7}, {"Pause", 7}, {"Start 1P", 7}};
    unsigned int i;

    for (i = 0; i < 12; i++)
        if (same(name, pad_names[i]))
            return 4 + i;
    for (i = 0; i < sizeof(others)/sizeof(others[0]); i++)
        if (same(name, others[i].name))
            return 4 + others[i].n;
    if (starts(name, "fire") || starts(name, "button"))
        for (; *name; name++)
            if (*name >= '1' && *name <= '4')
                return 4 + *name - '1';
    return 0;
}

void input_buttons(const char *names, const char *defaults) {
    char name[24], use[24];
    int i, given = *defaults != 0;

    memset(button, 0, sizeof(button));
    while (*names && *names != ',') names++;
    while (*defaults && *defaults != ',') defaults++;
    if (*names)
        printf("Buttons:");
    for (i = 0; i < 28 && next_name(&names, name, sizeof(name)) && name[0]; i++) {
        if (!strcmp(name, "-"))
            continue;
        if (!given)
            strcpy(use, name);
        else if (!next_name(&defaults, use, sizeof(use)))
            strcpy(use, strlen(name) == 2 && find(name) >= 12 ? name : "");     /* Only L2, R2, L3 and R3 go without */
        button[i] = find(use);
        printf(" %s=%s", name, button[i] ? pad_names[button[i] - 4] : "none");
    }
    if (i)
        printf("\n");
}
