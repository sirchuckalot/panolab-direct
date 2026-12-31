/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef MISTER_H
#define MISTER_H
#include <stdint.h>
#include <libfatfs/ff.h>
void mister_start(FATFS *fs, FIL *file);    /* Says which core is there and loads games/<core>/boot.rom into it */
int  mister_there(void);                    /* A core has answered */
void mister_command(int command, const uint16_t *words, int count);
#endif
