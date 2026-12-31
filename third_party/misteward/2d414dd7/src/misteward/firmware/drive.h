/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DRIVE_H
#define DRIVE_H
int  drive_present(void);
int  drive_start(void);     /* 0 = the drive is ready. Then drive_name and drive_sectors are valid */
/* Sends count bytes of the drive to the MiSTer core, from the start of a sector on. 0 = all have arrived */
int  drive_to_core(unsigned int sector, unsigned int count);
void drive_use(void);       /* FatFs reads from the drive from now on */
extern char drive_name[29];
extern unsigned int drive_sectors;
#endif
