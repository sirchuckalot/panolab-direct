// SPDX-License-Identifier: GPL-3.0-or-later
// Offline FX2 lifecycle regression: links the actual patched loader against a
// synthetic libusb backend. No hardware, vendor firmware or USB access.
#include <libusb.h>
#include <cassert>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include "fx2_ll.hpp"
#include "jtag.hpp"
#include "xilinxPlatformCableUSB.hpp"

struct libusb_device { uint16_t pid; uint8_t port; };
struct libusb_context { std::vector<libusb_device *> devices; };
struct libusb_device_handle { libusb_device *device; };
static libusb_device cold{0x000d, 9}, warm{0x0008, 9}, other{0x0008, 8};
static std::string mode;
static int contexts, exits, handles, closed, writes, starts, stops, sleeps;
static bool reloaded;
static int bulk_out, bulk_in, gpio, disabled, sampled;
static bool chain_mode;
static int packet_size = 512;

extern "C" {
int libusb_init(libusb_context **ctx) {
    ++contexts;
    *ctx = new libusb_context;
    auto &devices = (*ctx)->devices;
    if (mode == "warm" || chain_mode) devices = {&warm};
    else if (mode == "ambiguous") devices = {&cold, &warm};
    else if (mode == "two-warm") devices = {&warm, &other};
    else if (!reloaded || contexts == 2) devices = {&cold};
    else if (mode == "timeout" || contexts == 3) {}
    else if (mode == "wrong-port") devices = {&other};
    else if (mode == "reload-ambiguous") devices = {&warm, &other};
    else devices = {&warm};
    return 0;
}
void libusb_exit(libusb_context *ctx) {
    assert(handles == 0);
    ++exits;
    delete ctx;
}
ssize_t libusb_get_device_list(libusb_context *ctx, libusb_device ***list) {
    if (mode == "enum-error") return LIBUSB_ERROR_IO;
    *list = new libusb_device *[ctx->devices.size() + 1]{};
    for (size_t i = 0; i < ctx->devices.size(); ++i) (*list)[i] = ctx->devices[i];
    return ctx->devices.size();
}
void libusb_free_device_list(libusb_device **list, int) { delete[] list; }
int libusb_get_device_descriptor(libusb_device *dev, libusb_device_descriptor *desc) {
    std::memset(desc, 0, sizeof(*desc));
    desc->idVendor = 0x03fd;
    desc->idProduct = dev->pid;
    return 0;
}
uint8_t libusb_get_bus_number(libusb_device *) { return 3; }
int libusb_get_port_numbers(libusb_device *dev, uint8_t *ports, int len) {
    assert(len >= 1);
    if (mode == "no-port") return 0;
    ports[0] = dev->port;
    return 1;
}
int libusb_open(libusb_device *dev, libusb_device_handle **handle) {
    if (mode == "access-race" && dev == &warm && contexts == 4)
        return LIBUSB_ERROR_ACCESS;
    if (mode == "cold-denied") return LIBUSB_ERROR_ACCESS;
    *handle = new libusb_device_handle{dev};
    ++handles;
    return 0;
}
int libusb_claim_interface(libusb_device_handle *handle, int) {
    if (mode == "claim-fail" || (mode == "warm-claim-fail" && handle->device == &warm))
        return LIBUSB_ERROR_BUSY;
    return 0;
}
int libusb_release_interface(libusb_device_handle *handle, int) {
    if (mode == "release-fail") return LIBUSB_ERROR_IO;
    return handle->device == &cold && reloaded ? LIBUSB_ERROR_NO_DEVICE : 0;
}
void libusb_close(libusb_device_handle *handle) {
    assert(handles > 0);
    --handles;
    ++closed;
    delete handle;
}
int libusb_control_transfer(libusb_device_handle *handle, uint8_t request_type, uint8_t request,
    uint16_t value, uint16_t index, unsigned char *data, uint16_t len, unsigned int) {
    if (chain_mode) {
        assert(handle->device == &warm && request == 0xb0);
        if (request_type & LIBUSB_ENDPOINT_IN) {
            if (mode == "short-control") return 0;
            if (value == 0x38) { assert(len == 1); data[0] = 0x42; }
            else { assert(len == 2); data[0] = 0x04; data[1] = 0x04; }
            return len;
        }
        if (value == 0xa6) { ++gpio; sampled = 0; }
        if (value == 0x10) ++disabled;
        return len;
    }
    assert(handle->device == &cold && !reloaded && request == 0xa0);
    ++writes;
    if (value == 0xe600) {
        assert(len == 1);
        if (*data) ++starts;
        else { ++stops; reloaded = true; }
    } else if (mode == "short-write") return 0;
    return len;
}
int libusb_set_interface_alt_setting(libusb_device_handle *, int, int) {
    return mode == "only-alt-zero" || mode == "alt-denied" ? LIBUSB_ERROR_NOT_FOUND : 0;
}
libusb_device *libusb_get_device(libusb_device_handle *handle) { return handle->device; }
int libusb_get_max_alt_packet_size(libusb_device *dev, int interface, int alt, unsigned char ep) {
    assert(dev == &warm && interface == 0 && ep == 0x86);
    if (mode == "only-alt-zero") return alt == 0 ? packet_size : LIBUSB_ERROR_NOT_FOUND;
    if (mode == "alt-denied") return packet_size;
    assert(alt == 1);
    return mode == "packet-error" ? LIBUSB_ERROR_NOT_FOUND : packet_size;
}
int libusb_bulk_transfer(libusb_device_handle *, unsigned char ep, unsigned char *data, int len,
    int *actual, unsigned int) {
    assert(chain_mode);
    if (ep == 0x02) {
        ++bulk_out;
        if (mode == "short-bulk-write") { *actual = len-1; return 0; }
        for (int i=1; i<len; i+=2)
            for (int b=4; b<8; ++b) sampled += !!(data[i] & (1<<b));
        *actual = len;
        return 0;
    }
    assert(ep == 0x86 && len % packet_size == 0 && sampled == 32);
    ++bulk_in;
    std::memset(data, 0, len);
    const uint32_t value = bulk_in == 1 ? 0x0401d093u : 0xffffffffu;
    for (int i=0; i<4; ++i) data[i] = (value>>(8*i)) & 0xff;
    if (mode == "overflow") return LIBUSB_ERROR_OVERFLOW;
    if (mode == "bulk-timeout") return LIBUSB_ERROR_TIMEOUT;
    *actual = mode == "oversize" ? 6 : mode == "short-bulk-read" ? 2 : 4;
    return 0;
}
const char *libusb_error_name(int err) {
    switch (err) {
    case LIBUSB_ERROR_NOT_FOUND: return "NOT_FOUND";
    case LIBUSB_ERROR_ACCESS: return "ACCESS";
    case LIBUSB_ERROR_NO_DEVICE: return "NO_DEVICE";
    case LIBUSB_ERROR_BUSY: return "BUSY";
    case LIBUSB_ERROR_OVERFLOW: return "OVERFLOW";
    case LIBUSB_ERROR_TIMEOUT: return "TIMEOUT";
    default: return "IO";
    }
}
unsigned int sleep(unsigned int n) { assert(n == 1); ++sleeps; return 0; }
}
static void run(const std::string &scenario, const std::string &firmware,
                bool success, int expected_contexts, int expected_writes,
                const std::string &message = "") {
    mode = scenario;
    contexts = exits = handles = closed = writes = starts = stops = sleeps = 0;
    reloaded = false;
    bool accepted = false;
    try {
        FX2_ll fx2(0x03fd, 0x000d, 0x03fd, 0x0008, firmware);
        accepted = true;
    } catch (const std::runtime_error &e) {
        assert(!success);
        assert(std::string(e.what()).find(message) != std::string::npos);
    }
    assert(accepted == success);
    assert(contexts == expected_contexts && exits == contexts && handles == 0);
    assert(writes == expected_writes && starts <= 1 && stops <= 1);
    if (scenario == "cold" || scenario == "access-race")
        assert(starts == 1 && stops == 1 && closed == 2);
    if (scenario == "timeout") assert(sleeps == 99 && closed == 1);
    std::cout << "FX2_TEST_PASS " << scenario << "\n";
}
static void run_chain(const std::string &scenario, const std::string &firmware,
                      bool success, int expected_out, int expected_in, int packet = 512) {
    mode = scenario;
    chain_mode = true;
    packet_size = packet;
    contexts = exits = handles = closed = 0;
    bulk_out = bulk_in = gpio = disabled = sampled = 0;
    bool accepted = false;
    try {
        const cable_t cable = CABLE_DEF(MODE_XPCU, 0x03fd, 0x000d);
        const std::map<uint32_t, misc_device> misc;
        Jtag jtag(cable, nullptr, "", "", 750000, 0, "", 0, false, firmware, misc);
        assert(jtag.get_devices_list() == std::vector<uint32_t>{0x0401d093u});
        accepted = true;
    } catch (const std::runtime_error &e) {
        assert(!success);
        std::string msg(e.what());
        if (scenario == "short-control") assert(msg.find("Unable to read constant") != std::string::npos);
        else if (scenario == "alt-denied") assert(msg.find("Unable to select XPCU alternate") != std::string::npos);
        else assert(msg.find("JTAG data transfer failed; reply discarded") != std::string::npos);
    }
    assert(accepted == success && contexts == exits && handles == 0);
    assert(bulk_out == expected_out && bulk_in == expected_in);
    // Failed scan must release ownership and never resend the buffered transfer.
    assert(disabled == (scenario == "short-control" || scenario == "alt-denied" ? 0 : 1));
    std::cout << "FX2_TEST_PASS " << scenario << "\n";
    chain_mode = false;
}
int main(int argc, char **argv) {
    assert(argc == 2);
    std::string firmware = argv[1];
    run("warm", firmware, true, 1, 0);
    run("cold", firmware, true, 4, 3);
    run("access-race", firmware, true, 5, 3);
    run("ambiguous", firmware, false, 1, 0, "ambiguous");
    run("two-warm", firmware, false, 1, 0, "ambiguous");
    run("wrong-port", firmware, false, 4, 3, "different USB port");
    run("reload-ambiguous", firmware, false, 4, 3, "ambiguous");
    run("timeout", firmware, false, 101, 3, "firmware not retried");
    run("cold-denied", firmware, false, 1, 0, "ACCESS");
    run("claim-fail", firmware, false, 1, 0, "claim interface");
    run("warm-claim-fail", firmware, false, 4, 3, "claim interface");
    run("release-fail", firmware, false, 1, 3, "release failed");
    run("no-port", firmware, false, 1, 0, "port path unavailable");
    run("enum-error", firmware, false, 1, 0, "enumeration failed");
    run("short-write", firmware, false, 1, 2, "firmware load failed");
    run("missing-firmware", firmware + "-absent.hex", false, 1, 0, "fail to open");
    run_chain("valid-chain", firmware, true, 4, 2);
    run_chain("valid-chain-fullspeed", firmware, true, 4, 2, 64);
    run_chain("overflow", firmware, false, 2, 1);
    run_chain("oversize", firmware, false, 2, 1);
    run_chain("short-bulk-read", firmware, false, 2, 1);
    run_chain("bulk-timeout", firmware, false, 2, 1);
    run_chain("packet-error", firmware, false, 2, 0);
    run_chain("short-bulk-write", firmware, false, 1, 0);
    run_chain("short-control", firmware, false, 0, 0);
    run_chain("only-alt-zero", firmware, true, 4, 2);
    run_chain("alt-denied", firmware, false, 0, 0);
}
