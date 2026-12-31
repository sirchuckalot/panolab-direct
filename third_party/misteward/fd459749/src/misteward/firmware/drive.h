/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DRIVE_H
#define DRIVE_H
int  drive_present(void);
int  drive_start(void);     /* 0 = the drive is ready. Then drive_name and drive_sectors are valid */
void drive_use(void);       /* FatFs reads from the drive from now on */
extern char drive_name[29];
extern unsigned int drive_sectors;
#endif
