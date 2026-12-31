/* MiSTeward so far: list the files of the USB drive, load boot.rom into the MiSTer core, then pass on keyboard,
 * mouse and gamepads. Again after every plug.
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdio.h>
#include <irq.h>
#include <libbase/uart.h>
#include <libfatfs/ff.h>
#include "drive.h"
#include "input.h"
#include "mister.h"

static FATFS fs;
static FIL file;
static uint32_t text[128];      /* Words, because the data goes into memory four bytes at a time */

static int list(void) {
    DIR dir;
    FILINFO info;
    FRESULT r = f_opendir(&dir, "/");
    unsigned int count = 0;

    for (; r == FR_OK; count++) {
        r = f_readdir(&dir, &info);
        if (r != FR_OK || info.fname[0] == 0)
            break;
        if (info.fattrib & AM_DIR)
            printf("    <folder>  %s\n", info.fname);
        else if (info.fsize < 1000000000)
            printf("%12lu  %s\n", (unsigned long)info.fsize, info.fname);
        else    /* LiteX's small printf knows no 64-bit numbers */
            printf("%3lu%09lu  %s\n", (unsigned long)(info.fsize/1000000000),
                   (unsigned long)(info.fsize%1000000000), info.fname);
    }
    if (r == FR_OK)
        printf("%u entries\n", count);
    return r;
}

/* Proof that contents arrive as well: misteward.txt is shown if there is one */
static void show(void) {
    UINT got;
    if (f_open(&file, "misteward.txt", FA_READ) != FR_OK)
        return;
    printf("misteward.txt says:\n");
    while (f_read(&file, text, sizeof(text), &got) == FR_OK && got)
        for (UINT i = 0; i < got; i++)
            putchar(((char *)text)[i]);
    f_close(&file);
}

int main(void) {
#ifdef CONFIG_CPU_HAS_INTERRUPT
    irq_setmask(0);
    irq_setie(1);
#endif
    uart_init();
    printf("\nMiSTeward\n");
    drive_use();
    for (;;) {
        int r;
        printf("Waiting for a USB drive\n");
        while (!drive_present())
            input_run();
        if (drive_start() != 0) {
            printf("The drive does not answer as expected\n");
        } else {
            printf("%s, %u MB\n", drive_name, drive_sectors/2048);
            r = f_mount(&fs, "", 1);
            if (r == FR_OK)
                printf("File system: %s\n", fs.fs_type == FS_EXFAT ? "exFAT" : fs.fs_type == FS_FAT32 ? "FAT32" : "FAT");
            if (r == FR_OK)
                r = list();
            if (r == FR_OK)
                show();
            if (r == FR_NO_FILESYSTEM)
                printf("No FAT or exFAT file system found\n");
            else if (r != FR_OK)
                printf("FatFs error %d\n", r);
            else
                printf("LIST DONE\n");
            if (r == FR_OK)
                mister_start(&fs, &file);
            f_mount(NULL, "", 0);
        }
        while (drive_present())
            input_run();
        printf("Drive gone\n");
    }
}
