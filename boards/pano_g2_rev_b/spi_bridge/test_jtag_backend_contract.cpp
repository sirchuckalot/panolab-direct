// SPDX-License-Identifier: GPL-3.0-or-later
// Replace the remote-bitbang transport with a scripted backend. Jtag is real.
#include <cassert>
#include <cstring>
#include <exception>
#include <stdexcept>
#include <string>
#include <typeinfo>

#include "jtag.hpp"
#include "remoteBitbang_client.hpp"
#include "xvc_client.hpp"

namespace {
std::string calls;
int result = 0;
}

RemoteBitbang_client::RemoteBitbang_client(const std::string &, int, int8_t) {}
RemoteBitbang_client::~RemoteBitbang_client() = default;

int RemoteBitbang_client::setClkFreq(uint32_t hz) { return hz; }

int RemoteBitbang_client::writeTMS(const uint8_t *, uint32_t len, bool flush,
                                  uint8_t)
{
    assert(len > 0);
    calls += flush ? 'M' : 'm';
    return result;
}

int RemoteBitbang_client::writeTDI(const uint8_t *, uint8_t *rx,
                                  uint32_t len, bool)
{
    calls += 'd';
    if (rx)
        std::memset(rx, 0xff, (len + 7) / 8);
    return result;
}

int RemoteBitbang_client::toggleClk(uint8_t, uint8_t, uint32_t)
{
    calls += 'c';
    return result;
}

int RemoteBitbang_client::flush()
{
    calls += 'f';
    return result;
}

XVC_client::XVC_client(const std::string &, int, uint32_t, int8_t) {}
XVC_client::~XVC_client() = default;

int XVC_client::setClkFreq(uint32_t hz) { return hz; }

int XVC_client::writeTMS(const uint8_t *, uint32_t, bool flush, uint8_t)
{
    calls += flush ? 'M' : 'm';
    return result;
}

int XVC_client::writeTDI(const uint8_t *, uint8_t *rx, uint32_t len, bool)
{
    calls += 'd';
    if (rx)
        std::memset(rx, 0xff, (len + 7) / 8);
    return result;
}

int XVC_client::toggleClk(uint8_t, uint8_t, uint32_t)
{
    calls += 'c';
    return result;
}

int XVC_client::flush()
{
    calls += 'f';
    return result;
}

static void test_xvc_failure()
{
    cable_t cable{};
    cable.type = MODE_XVC_CLIENT;
    Jtag jtag(cable, nullptr, "", "", 750000, 0, "", 0);
    jtag.flush();

    result = -1;
    calls.clear();
    try {
        jtag.read_write(nullptr, nullptr, 8, 0);
        assert(false);
    } catch (const std::runtime_error &error) {
        assert(std::string(error.what()) == "JTAG TDI transfer failed");
    }
    assert(calls == "d");

    calls.clear();
    jtag.setTMS(1);
    try {
        jtag.read_write(nullptr, nullptr, 8, 0);
        assert(false);
    } catch (const std::runtime_error &error) {
        assert(std::string(error.what()) == "JTAG TMS transfer failed");
    }
    assert(calls == "m");

    calls.clear();
    try {
        jtag.flush();
        assert(false);
    } catch (const std::runtime_error &error) {
        assert(std::string(error.what()) == "JTAG flush failed");
    }
    assert(calls == "f");
}

int main(int argc, char **argv)
{
    if (argc == 2 && std::string(argv[1]) == "xvc") {
        test_xvc_failure();
        return 0;
    }
    assert(argc == 1);

    cable_t cable{};
    cable.type = MODE_REMOTEBITBANG;
    Jtag jtag(cable, nullptr, "", "", 750000, 0, "", 0);
    jtag.flush();

    calls.clear();
    jtag.setTMS(1);
    jtag.flush();
    assert(calls == "mf");

    calls.clear();
    jtag.setTMS(1);
    assert(jtag.read_write(nullptr, nullptr, 8, 0) == 0);
    jtag.toggleClk(8);
    assert(calls == "mdc");

    result = -1;
    calls.clear();
    jtag.setTMS(1);
    assert(jtag.flushTMS() == -1);
    assert(jtag.read_write(nullptr, nullptr, 8, 0) == 0);
    jtag.flush();
    jtag.setTMS(1);
    try {
        jtag.toggleClk(8);
        assert(false);
    } catch (const std::exception &error) {
        assert(typeid(error) == typeid(std::exception));
    }
    assert(calls == "mdfmc");
}
