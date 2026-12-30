/* usb_msc.c : USB drives (0x08/0x06/0x50, Bulk-Only Transport)
 *
 * The application sends SCSI commands through usb_msc_port.v. Here they get their USB envelope: CBW out, data, CSW in,
 * stalls and recovery. We never look at what a command means, and data bytes never pass through this CPU.
 * One run of packets per poll, and none while the application is busy, so keyboard and mouse keep going. */
#include "usb_msc.h"

#if CFG_MSC

#define MSC_RUN_MAX 32U /* Packets in one go: 2 KB, less than 2 ms at Full-Speed. High-Speed: 16 KB, less than 1 ms */

enum { PH_IDLE, PH_CBW, PH_DATA, PH_CSW };
enum { ST_GOOD = 0, ST_REFUSED = 1, ST_USB = 2, WAIT = 3, MORE = 4 };

#define g_csw g_ep0_buf /* Looked at right after it came in */
static uint8_t  g_cbw[31];
static uint8_t  g_ph, g_err;
static uint32_t g_left; /* Data bytes still to go */
static uint16_t g_pos;  /* Data bytes so far, only the low bits matter: place in the 2 x 512 byte buffer */

static void msc_unhalt(usb_slot_t *s, uint8_t in) {
    (void)usb_ctrl_xfer(s->dev, USB_REQ(0x02, 0x01), 0, in ? (s->ep_in | 0x80U) : s->ep_out, 0, NULL);
    s->flags &= (uint8_t)~(in ? SLOT_TOG_IN : SLOT_TOG_OUT);
}

static void msc_recover(usb_slot_t *s) { /* Bulk-Only Transport 5.3.4 */
    (void)usb_ctrl_xfer(s->dev, USB_REQ(0x21, 0xFF), 0, s->intf_num, 0, NULL);
    msc_unhalt(s, 1);
    msc_unhalt(s, 0);
}

static uint32_t le32(const uint8_t *p) {
    uint32_t v = 0;
    for (uint8_t i = 4; i--; ) v = (v << 8) | p[i];
    return v;
}

static void msc_start(void) {
    MSC_STAT = MSC_STAT_READY | MSC_STAT_RUN; /* From here on a cancel is seen, so the request cannot change */
    g_cbw[0] = 'U'; g_cbw[1] = 'S'; g_cbw[2] = 'B'; g_cbw[3] = 'C';
    g_cbw[4]++;
    for (uint8_t i = 8; i < 31U; i++) g_cbw[i] = (uint8_t)MSC_CBW(i);
    g_left = le32(&g_cbw[8]);
    g_pos  = 0;
    g_err  = 0;
    g_ph   = PH_CBW;
}

/* One command, one status, or a run of data packets */
static uint8_t msc_step(usb_slot_t *s) {
    uint8_t  dir_in = g_cbw[12] != 0;
    uint8_t  in     = (g_ph == PH_CSW) || (g_ph == PH_DATA && dir_in);
#if CFG_HS
    uint8_t  sh     = (USB_STAT & USB_STAT_HS) ? 9U : 6U; /* Packets of 512 or 64 bytes */
#else
    const uint8_t sh = 6U;
#endif
    uint16_t full   = (uint16_t)(1U << sh);
    uint16_t n      = (g_ph == PH_CBW) ? 31U : (g_left > full) ? full : (uint16_t)g_left;
    uint8_t  buf    = (uint8_t)(g_pos >> 9) & 1U;
    uint8_t  rx     = 0;
    uint8_t  ph     = g_ph;
    void    *p      = in ? g_csw : g_cbw;
    uint32_t desc   = USB_DEV_BASE(s->dev);

    if (in) desc |= USB_XFER_IN  | USB_XFER_ENDP(s->ep_in)  | ((s->flags & SLOT_TOG_IN)  ? USB_XFER_DATA1 : 0U);
    else    desc |= USB_XFER_OUT | USB_XFER_ENDP(s->ep_out) | ((s->flags & SLOT_TOG_OUT) ? USB_XFER_DATA1 : 0U) |
                    USB_XFER_LEN(n);
    if (ph == PH_DATA) {
        if (!(MSC_REQ & MSC_REQ_BUF(buf))) return WAIT; /* The application is not that far yet */
        desc   |= USB_XFER_MSC(g_pos >> 6);
        usb_run = (g_left < full) ? 1U : ((g_left >> sh) >= MSC_RUN_MAX) ? MSC_RUN_MAX : (uint8_t)(g_left >> sh);
        p       = NULL;
        if (in && CFG_HS) desc |= USB_XFER_LEN(full); /* Tells the engine that 512 bytes are fine */
    }

    uint32_t res = usb_txn(desc, p, &rx);

    if (ph == PH_DATA) {
        /* usb_msc_port has sent the packets, kept DATA0/1 and handed over full buffers */
        uint32_t run  = MSC_RUN;
        uint16_t done = (uint16_t)((run & 63U) << sh);
        uint8_t  tog  = in ? SLOT_TOG_IN : SLOT_TOG_OUT;
        if (run & MSC_RUN_SHORT) done -= (uint16_t)(full - (in ? USB_STAT_LEN512(USB_STAT) : n));
        if (done > g_left) return ST_USB;
        s->flags = (uint8_t)((s->flags & ~tog) | ((run & MSC_RUN_DATA1) ? tog : 0U));
        g_left  -= done;
        g_pos   += done;
        if (run & 63U) g_err = 0;
        if (g_left == 0 || (run & MSC_RUN_SHORT) || res == USB_RES_STALL) {
            g_ph = PH_CSW;
            if (g_pos & 511U) MSC_BUF = ((uint32_t)((g_pos >> 9) & 1U) << 16) | (g_pos & 511U);
        }
        if (res == USB_RES_ACK) return (g_ph == PH_CSW) ? MORE : WAIT; /* Let the others have a turn */
    }

    if (res == USB_RES_NAK) return WAIT;
    if (res == USB_RES_STALL && ph != PH_CBW && g_err < 2U) {
        msc_unhalt(s, in);
        if (ph == PH_CSW) g_err = 2; /* Only one more try for the CSW */
        return MORE;
    }
    if (res != USB_RES_ACK) return (res == USB_RES_STALL || ++g_err > 2U) ? ST_USB : MORE;

    g_err = 0;
    if (!in) {
        s->flags ^= SLOT_TOG_OUT;
        g_ph = g_left ? PH_DATA : PH_CSW;
        return MORE;
    }
    /* If our ACK got lost, the drive sends the last packet again: same DATA0/1, not new */
    if (!(USB_STAT & USB_STAT_DATA1) != !(s->flags & SLOT_TOG_IN)) return MORE;
    s->flags ^= SLOT_TOG_IN;
    if (rx != 13U || g_csw[0] != 'U' || g_csw[3] != 'S' || g_csw[4] != g_cbw[4] || g_csw[12] > 1U) return ST_USB;
    uint32_t r = le32(&g_csw[8]);
    MSC_RESIDUE = (r > g_left) ? r : g_left; /* Some drives report less than they left out, some send padding */
    return g_csw[12];
}

int usb_msc_bind(usb_slot_t *s) {
    if (!s->ep_out) return -1;
    s->dev_type = DEV_TYPE_MSC;
    g_ph     = PH_IDLE;
    MSC_STAT = MSC_STAT_READY;
    return 0;
}

void usb_msc_poll(usb_slot_t *s) {
    uint32_t req = MSC_REQ;
    if (req & MSC_REQ_CANCEL) {
        if (g_ph != PH_IDLE) msc_recover(s);
        g_ph     = PH_IDLE;
        MSC_STAT = MSC_STAT_READY;
        return;
    }
    if (g_ph == PH_IDLE) {
        if (!(req & MSC_REQ_START)) return;
        msc_start();
    }

    uint8_t rc = MORE;
    for (uint8_t k = 0; k < 8U && rc == MORE; k++) rc = msc_step(s);
    if (rc >= WAIT) return;

    if (rc == ST_USB) msc_recover(s);
    g_ph     = PH_IDLE;
    MSC_STAT = MSC_STAT_READY | MSC_STAT_DONE | rc;
}

#endif /* CFG_MSC */
