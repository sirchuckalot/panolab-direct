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

struct libusb_device { uint16_t pid; uint8_t port; };
struct libusb_context { std::vector<libusb_device *> devices; };
struct libusb_device_handle { libusb_device *device; };
static libusb_device cold{0x000d, 9}, warm{0x0008, 9}, other{0x0008, 8};
static std::string mode;
static int contexts, exits, handles, closed, writes, starts, stops, sleeps;
static bool reloaded;

extern "C" {
int libusb_init(libusb_context **ctx) {
    ++contexts;
    *ctx = new libusb_context;
    auto &devices = (*ctx)->devices;
    if (mode == "warm") devices = {&warm};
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
int libusb_control_transfer(libusb_device_handle *handle, uint8_t, uint8_t request,
    uint16_t value, uint16_t, unsigned char *data, uint16_t len, unsigned int) {
    assert(handle->device == &cold && !reloaded && request == 0xa0);
    ++writes;
    if (value == 0xe600) {
        assert(len == 1);
        if (*data) ++starts;
        else { ++stops; reloaded = true; }
    } else if (mode == "short-write") return 0;
    return len;
}
int libusb_set_interface_alt_setting(libusb_device_handle *, int, int) { return 0; }
int libusb_bulk_transfer(libusb_device_handle *, unsigned char, unsigned char *, int,
    int *, unsigned int) { return LIBUSB_ERROR_NOT_SUPPORTED; }
const char *libusb_error_name(int err) {
    switch (err) {
    case LIBUSB_ERROR_NOT_FOUND: return "NOT_FOUND";
    case LIBUSB_ERROR_ACCESS: return "ACCESS";
    case LIBUSB_ERROR_NO_DEVICE: return "NO_DEVICE";
    case LIBUSB_ERROR_BUSY: return "BUSY";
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
}
