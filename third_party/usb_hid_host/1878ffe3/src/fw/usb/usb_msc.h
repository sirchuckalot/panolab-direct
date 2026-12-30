/* usb_msc.h : USB drives (0x08/0x06/0x50, Bulk-Only Transport) */
#ifndef USB_HOST_MINI_MSC_H
#define USB_HOST_MINI_MSC_H

#include "usb_core.h"

int  usb_msc_bind(usb_slot_t *s);
void usb_msc_poll(usb_slot_t *s);

#endif /* USB_HOST_MINI_MSC_H */
