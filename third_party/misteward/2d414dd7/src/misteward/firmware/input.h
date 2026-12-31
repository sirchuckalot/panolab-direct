/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef INPUT_H
#define INPUT_H
void input_collect(void);   /* Takes reports from the USB side and keeps them. Call it often */
void input_run(void);       /* Collects, and passes everything on to the MiSTer core */
void input_buttons(const char *names, const char *defaults);    /* The J and jn parts of the core's menu text */
#endif
