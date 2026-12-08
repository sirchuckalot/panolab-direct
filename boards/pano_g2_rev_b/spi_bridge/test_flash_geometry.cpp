// SPDX-License-Identifier: GPL-3.0-or-later
// Offline regression of the actual upstream SPIFlash implementation.
// The transport below never opens USB, network, or physical FPGA devices.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <vector>
#include "spiFlash.hpp"

struct Transfer {
    uint8_t op;
    uint32_t address, size, address_bytes;
    bool operator==(const Transfer &o) const {
        return op == o.op && address == o.address && size == o.size &&
               address_bytes == o.address_bytes;
    }
};

class MockFlash final : public FlashInterface {
public:
    explicit MockFlash(uint32_t id) : jedec(id) {}
    uint32_t jedec;
    uint32_t expected_id = jedec == 0x202018 ? jedec : 0;
    uint32_t required_jedec_id() const { return expected_id; }
    uint32_t payload_limit = UINT32_MAX;
    uint32_t max_spi_payload() const { return payload_limit; }
    bool strict_m25() const { return jedec == 0x202018; }
    unsigned busy_reads = 0;
    bool hold_busy = false;
    bool reject_mutation = false;
    bool hardware_protected = false;
    unsigned status_reads = 0;
    unsigned status_writes = 0;
    unsigned legacy_polls = 0;
    std::vector<uint8_t> commands;
    std::vector<unsigned> id_lengths;
    uint8_t status = 0;
    uint8_t fail_op = 0;
    bool fail_wait = false;
    bool fail_program_wait = false;
    bool fail_bulk_wait = false;
    bool fail_wren_wait = false;
    bool fail_after_unprotect = false;
    bool asleep = false;
    bool wake_fails = false;
    bool record_trace = false;
    uint8_t configuration = 0;
    std::vector<std::string> trace;
    bool four_byte_mode = false;
    unsigned flag_reads = 0;
    std::vector<uint8_t> mode_commands;
    bool fail_id = false;
    bool change_id_on_confirmation = false;
    std::vector<Transfer> transfers;
    unsigned enables = 0;
    unsigned unlocks = 0;
    unsigned waits = 0;

    // Optional stateful NOR model for the bounded qualification campaign.
    // This fixture is not the physical enforcement boundary.
    std::vector<uint8_t> storage;
    bool ignore_program = false;
    void enable_storage(uint32_t begin, uint32_t end) {
        assert(strict_m25() && begin < end && end <= 0x1000000);
        storage.resize(0x1000000);
        for (uint32_t i=0; i<storage.size(); ++i)
            storage[i] = static_cast<uint8_t>((i * 29u) ^ (i >> 8) ^ (i >> 16));
        std::fill(storage.begin()+begin, storage.begin()+end, 0xff);
        _spif_verify = true;
        _spif_verbose = -1;
        _spif_rd_burst = 256;
        payload_limit = 8190;
    }

    int spi_put(uint8_t op, const uint8_t *tx, uint8_t *rx, uint32_t len) override {
        assert(len <= payload_limit);
        commands.push_back(op);
        if (record_trace)
            trace.push_back("transfer " + std::to_string(op) + " " + std::to_string(len));
        if (op == 0xab && !wake_fails)
            asleep = false;
        if (op == 0x9f && asleep) {
            assert(rx);
            std::memset(rx, 0, len);
            return -5;
        }
        if (op == 0x06 && fail_after_unprotect && status_writes != 0)
            return -5;
        if (strict_m25()) {
            const std::vector<uint8_t> allowed{0x9f,0x05,0x06,0x04,0x01,0x03,0x02,0xd8,0xc7};
            assert(std::find(allowed.begin(),allowed.end(),op) != allowed.end());
        }
        if (op == fail_op && fail_op)
            return -5;
        if (rx)
            std::memset(rx, 0, len);
        if (op == 0x9f) {
            if (fail_id) return -5;
            assert(rx && (len == 3 || len == 4));
            if (strict_m25()) assert(len == 3);
            id_lengths.push_back(len);
            for (int i = 0; i < 3; ++i)
                rx[i] = jedec >> (16 - i * 8);
            if (change_id_on_confirmation && id_lengths.size() == 2)
                rx[2] ^= 1;
        } else if (op == 0x05) {
            assert(rx && len == 1);
            ++status_reads;
            rx[0] = status;
            if (strict_m25() && busy_reads && !hold_busy && --busy_reads == 0)
                status &= ~3;
        } else if (op == 0x35) {
            assert(rx && len == 1);
            rx[0] = configuration;
        } else if (op == 0x70) {
            ++flag_reads;
            rx[0] = four_byte_mode ? 1 : 0;
        } else if (op == 0xb7 || op == 0xe9) {
            mode_commands.push_back(op);
        } else if (op == 0x06) {
            ++enables;
            if (strict_m25() && !(status & 1)) status |= 2;
        } else if (op == 0x04) {
            if (strict_m25()) status &= ~2;
        } else if (op == 0x98) {
            ++unlocks;
        } else if (op == 0x01) {
            assert(storage.empty()); // no protection mutation in campaign fixture
            assert(tx && len);
            ++status_writes;
            if (record_trace)
                trace.push_back("status write " + std::to_string(tx[0]));
            if (strict_m25()) {
                assert(status & 2);
                if (!hardware_protected && !reject_mutation) {
                    status = (tx[0] & 0x9c) | 3;
                    busy_reads = 2;
                }
            } else status = tx[0];
        } else if (op == 0xd8 || op == 0xdc || op == 0x20 || op == 0x21 ||
                   op == 0x02 || op == 0x12 || op == 0x03 || op == 0x13) {
            const unsigned n = (op == 0xdc || op == 0x21 || op == 0x12 ||
                                op == 0x13) ? 4 : 3;
            assert(tx && len >= n);
            uint32_t addr = 0;
            for (unsigned i = 0; i < n; ++i) addr = (addr << 8) | tx[i];
            transfers.push_back({op, addr, len-n, n});
            if (record_trace) {
                trace.push_back("address " + std::to_string(addr));
                if (op == 0x02 || op == 0x12) {
                    const char hex[] = "0123456789abcdef";
                    std::string payload = "program ";
                    for (unsigned j = n; j < len; ++j) {
                        payload.push_back(hex[tx[j] >> 4]);
                        payload.push_back(hex[tx[j] & 15]);
                    }
                    trace.push_back(payload);
                }
            }
            if (strict_m25() && (op == 0x02 || op == 0x12))
                assert((addr & 255) + len - n <= 256);
            if (!strict_m25() && !storage.empty()) {
                // Legacy NOR page programs wrap at the end of the starting page.
                for (uint32_t j = 0; (op == 0x02 || op == 0x12) && j < len - n; ++j)
                    storage.at((addr & ~255u) | ((addr + j) & 255u)) &= tx[n+j];
                if (op == 0xd8 || op == 0x20) {
                    const uint32_t unit = op == 0xd8 ? 0x10000 : 0x1000;
                    const uint32_t begin = addr & ~(unit - 1);
                    assert(begin + unit <= storage.size());
                    std::fill_n(storage.begin() + begin, unit, 0xff);
                }
            }
            if (strict_m25() && (op == 0x02 || op == 0xd8)) {
                assert(status & 2);
                assert(addr < 0x1000000);
                if (op == 0xd8) assert(addr % 0x40000 == 0);
                if (!reject_mutation) {
                    status |= 1; busy_reads = 2;
                    if (!storage.empty()) {
                        const uint32_t size = op == 0xd8 ? 0x40000u : len-n;
                        assert(uint64_t(addr)+size <= storage.size());
                        if (op == 0xd8)
                            std::fill(storage.begin()+addr, storage.begin()+addr+size, 0xff);
                        else if (!ignore_program)
                            for (uint32_t j=0; j<size; ++j) storage[addr+j] &= tx[n+j];
                    }
                }
            }
            if (rx) {
                if (!storage.empty()) {
                    assert((op == 0x03 || op == 0x13) && uint64_t(addr)+len-n <= storage.size());
                    std::copy_n(storage.begin()+addr, len-n, rx+n);
                } else {
                    for (unsigned i = n; i < len; ++i)
                        rx[i] = static_cast<uint8_t>(addr + i - n);
                }
            }
        } else if (op == 0xc7) {
            assert(storage.empty()); // no chip erase in campaign fixture
            transfers.push_back({op, 0, 0, 0});
            if (strict_m25()) {
                assert(status & 2);
                assert(!(status & 0x1c));
                if (!reject_mutation) { status |= 1; busy_reads = 2; }
            }
        }
        return 0;
    }

    int spi_wait(uint8_t opcode, uint8_t mask, uint8_t condition, uint32_t budget, bool verbose) override {
        if (record_trace)
            trace.push_back("wait " + std::to_string(opcode) + " " + std::to_string(mask) +
                            " " + std::to_string(condition) + " " + std::to_string(budget) +
                            " " + std::to_string(verbose));
        if (mask == 2 && (fail_wren_wait || (fail_after_unprotect && status_writes != 0)))
            return -110;
        if (mask == 1 && fail_bulk_wait && !transfers.empty() && transfers.back().op == 0xc7)
            return -110;
        ++waits;
        ++legacy_polls;
        assert(!strict_m25());
        const bool program = !transfers.empty() &&
            (transfers.back().op == 0x02 || transfers.back().op == 0x12);
        return mask == 1 && (fail_wait || (fail_program_wait && program)) ? -110 : 0;
    }
    bool prepare_flash_access() override { return true; }
    bool post_flash_access() override { return true; }
};

#ifdef OFL_LEGACY_DIFFERENTIAL
static void report(const char *scenario, const MockFlash &bus, int result) {
    for (const auto &line : bus.trace)
        std::cout << "OFL_TRACE " << scenario << ' ' << line << '\n';
    std::cout << "OFL_TRACE " << scenario << " result " << result
              << " status " << unsigned(bus.status) << '\n';
}

int main() {
    for (unsigned state = 0; state != 3; ++state) {
        MockFlash bus(state == 0 ? 0x202014 : 0x123456);
        bus.record_trace = true;
        bus.asleep = true;
        bus.wake_fails = state == 2;
        int result = 0;
        try {
            SPIFlash flash(&bus, false, -1);
        } catch (const std::runtime_error &) {
            result = -1;
        }
        assert(result == (state == 2 ? -1 : 0));
        const std::vector<uint8_t> init{0xff, 0x66, 0x99, 0xab, 0x9f};
        assert(bus.commands == init);
        report(state == 0 ? "asleep-known" : state == 1 ? "asleep-unknown" : "unresponsive",
               bus, result);
    }

    for (const auto id : {0x202014u, 0x010216u, 0xbf2642u}) {
        MockFlash bus(id);
        bus.record_trace = true;
        SPIFlash flash(&bus, false, -1);
        const int result = flash.sectors_erase(0xf001, 0x12000);
        assert(result == 0);
        report(id == 0x202014 ? "D8" : id == 0x010216 ? "mixed" : "4K", bus, result);
    }

    for (unsigned layout = 0; layout != 3; ++layout) {
        MockFlash bus(0x202014);
        bus.record_trace = true;
        bus.storage.assign(0x100000, 0x19);
        SPIFlash flash(&bus, false, -1);
        std::vector<uint8_t> data(300, 0x42);
        // Keep the outer addresses ordered while testing an out-of-order
        // and overlapping interior, so the pinned unsigned span is defined.
        FlashDataSection first(0xf1), second(0x20110), third(0x200f0), last(0x50000);
        first.append(data.data(), data.size());
        second.append(data.data(), data.size());
        third.append(data.data(), data.size());
        last.append(data.data(), data.size());
        const std::vector<FlashDataSection> sparse = layout == 0 ?
            std::vector<FlashDataSection>{first, second, last} :
            layout == 1 ? std::vector<FlashDataSection>{first, second, third, last} :
                          std::vector<FlashDataSection>{first, third, second, last};
        assert(flash.erase_and_prog(sparse));
        uint32_t digest = 2166136261u;
        for (uint8_t byte : bus.storage)
            digest = (digest ^ byte) * 16777619u;
        bus.trace.push_back("NOR state " + std::to_string(digest));
        report(layout == 0 ? "sparse-unaligned" : layout == 1 ? "out-of-order" : "overlap",
               bus, 1);
    }

    for (bool flag : {false, true}) {
        MockFlash bus(0x20ba19);
        bus.record_trace = true;
        bus.four_byte_mode = flag;
        SPIFlash flash(&bus, false, -1);
        uint8_t data[2] = {};
        assert(flash.read(0xffffff, data, 2) == 0);
        assert(data[0] == 0xff && data[1] == 0);
        assert(flash.read(0x1000000, data, 2) == 0);
        assert(flash.erase_and_prog(0xffffff, data, 2) == 0);
        assert(bus.flag_reads == 1);
        report(flag ? "flag-4byte" : "flag-3byte", bus, 0);
    }

    for (bool bottom : {false, true}) {
        MockFlash bus(0x010216);
        bus.record_trace = true;
        bus.status = 4;
        bus.configuration = bottom ? 0x20 : 0;
        SPIFlash flash(&bus, false, -1);
        const auto extent = flash.bp_to_len(4, bottom);
        bus.trace.push_back("protection " + std::to_string(extent.at("start")) + " " +
                            std::to_string(extent.at("end")));
        const uint8_t byte = 0;
        assert(flash.erase_and_prog(extent.at("start"), &byte, 1) == -1);
        assert(bus.enables == 0 && bus.transfers.empty());
        report(bottom ? "bottom-protection" : "top-protection", bus, -1);
    }

    for (unsigned failure = 0; failure != 5; ++failure) {
        MockFlash bus(0x202014);
        bus.record_trace = true;
        bus.status = 4;
        SPIFlash flash(&bus, true, -1);
        if (failure == 1) bus.fail_op = 0xc7;
        if (failure == 2) bus.fail_bulk_wait = true;
        if (failure == 3) bus.fail_after_unprotect = true;
        if (failure == 4) bus.fail_op = 0x06;
        const int result = flash.bulk_erase(false);
        if (failure == 3) {
            assert(bus.status_writes == 1 && bus.status == 0 && result != 0);
        } else {
            assert(bus.status_writes == 2 && bus.status == 4);
            assert((result == 0) == (failure == 0 || failure == 4));
        }
        const char *names[] = {"bulk-success", "bulk-command-failure", "bulk-wait-failure",
                               "bulk-wren-wait-failure", "legacy-wren-command-failure"};
        report(names[failure], bus, result);
    }
}
#else

class DeviceProbe final : public SPIFlash {
public:
    explicit DeviceProbe(MockFlash &bus) : SPIFlash(&bus,false,-1), model(*_flash_model) {
        _flash_model = &model;
    }
    flash_t model;
    using SPIFlash::len_to_bp;
};

static void expect(MockFlash &bus, std::initializer_list<Transfer> expected) {
    assert(bus.transfers == std::vector<Transfer>(expected));
    bus.transfers.clear();
}

int main() {
    // Existing database: 64 KiB only, mixed 4/64 KiB, 4 KiB only.
    MockFlash old64(0x202014);
    SPIFlash f64(&old64, false, -1);
    assert(f64.sectors_erase(1, 0x10000) == 0);
    expect(old64, {{0xd8,0,0,3},{0xd8,0x10000,0,3}});
    MockFlash mixed(0x010216);
    SPIFlash fm(&mixed, false, -1);
    assert(fm.sectors_erase(0xf000, 0x12000) == 0);
    expect(mixed, {{0x20,0xf000,0,3},{0xd8,0x10000,0,3},
                   {0x20,0x20000,0,3}});
    MockFlash old4(0xbf2642);
    SPIFlash f4(&old4, false, -1);
    assert(f4.sectors_erase(0x1001, 0x1000) == 0);
    expect(old4, {{0x20,0x1000,0,3},{0x20,0x2000,0,3}});
    assert(f4.block64_erase(0) == 0);
    expect(old4, {{0xd8,0,0,3}});

    uint8_t bytes[300] = {};
    // Pinned M25P80 begins with reset, wake and a four-byte RDID.
    assert((std::vector<uint8_t>(old64.commands.begin(), old64.commands.begin() + 5) ==
            std::vector<uint8_t>{0xff, 0x66, 0x99, 0xab, 0x9f}));
    assert(old64.id_lengths == std::vector<unsigned>{4});
    // Legacy explicit erase helper and cross-boundary READ return the pinned result.
    MockFlash micron(0x20ba19);
    micron.four_byte_mode = true;
    SPIFlash legacy_big(&micron, false, -1);
    assert(micron.flag_reads == 1);
    assert(legacy_big.read(0xffffff, bytes, 2) == 0);
    expect(micron, {{0x03,0xffffff,2,3}});

    // Initial admission is read-only and requires exact identity and idle status.
    for (uint8_t status : {0, 1, 2}) {
        MockFlash invalid(status == 0 ? 0x202017 : 0x202018);
        invalid.expected_id = 0x202018;
        invalid.status = status;
        bool rejected = false;
        try {
            SPIFlash flash(&invalid, false, -1);
        } catch (const std::runtime_error &) {
            rejected = true;
        }
        assert(rejected && invalid.enables == 0);
        const std::vector<uint8_t> trace = status == 0 ?
            std::vector<uint8_t>{0x9f} : std::vector<uint8_t>{0x9f, 0x9f, 0x05};
        assert(invalid.commands == trace);
    }

    MockFlash no_reply(0x202018);
    no_reply.fail_id = true;
    bool rejected = false;
    try {
        SPIFlash flash(&no_reply, false, -1);
    } catch (const std::runtime_error &) {
        rejected = true;
    }
    assert(rejected && no_reply.commands == std::vector<uint8_t>{0x9f});

    MockFlash changed_id(0x202018);
    changed_id.change_id_on_confirmation = true;
    rejected = false;
    try {
        SPIFlash flash(&changed_id, false, -1);
    } catch (const std::runtime_error &error) {
        rejected = std::string(error.what()) == "Flash identity changed during initialization";
    }
    assert(rejected && changed_id.enables == 0);
    assert((changed_id.commands == std::vector<uint8_t>{0x9f, 0x9f}));

    // The real M25P128 production entry uses only documented commands.
    MockFlash m25(0x202018);
    DeviceProbe m25f(m25);
    assert((m25.commands == std::vector<uint8_t>{0x9f,0x9f,0x05}));
    assert((m25.id_lengths == std::vector<unsigned>{3,3}));
    const auto admission_commands = m25.commands;
    assert(m25f.model.model == "M25P128" && m25f.model.nr_sector == 64);
    assert(m25f.model.capacity() == 0x1000000 && m25f.model.sector_size == 0x40000);
    assert(m25f.model.sector_erase && !m25f.model.subsector_erase);
    assert(m25f.model.status_timeout_ms >= 15 && m25f.model.program_timeout_ms >= 7);
    assert(m25f.model.erase_timeout_ms >= 6000 && m25f.model.bulk_timeout_ms >= 250000);
    m25f.reset(); m25f.power_up(); m25f.power_down();
    assert(m25.commands == admission_commands);
    m25f.read_id();
    auto reidentified_commands = admission_commands;
    reidentified_commands.push_back(0x9f);
    assert(m25.commands == reidentified_commands);
    assert((m25.id_lengths == std::vector<unsigned>{3,3,3}));
    assert(m25f.sector_erase(0) == -1);
    assert(m25f.block32_erase(0) == -1);
    assert(!m25f.enter_4Byte_addr_mode() && !m25f.exit_4Byte_addr_mode());
    assert(m25.commands == reidentified_commands);
    assert(m25f.erase_and_prog(0x3ffff,bytes,2) == 0);
    expect(m25, {{0xd8,0,0,3},{0xd8,0x40000,0,3},{0x02,0x3ffff,1,3},{0x02,0x40000,1,3}});
    assert(m25f.erase_and_prog(0xffff00,bytes,256) == 0);
    expect(m25, {{0xd8,0xfc0000,0,3},{0x02,0xffff00,256,3}});
    assert(m25.status_reads >= 6 && m25.legacy_polls == 0);
    assert(m25f.read(0xffffff,bytes,1) == 0);
    expect(m25, {{0x03,0xffffff,1,3}});
    assert(m25f.read(0xffffff,bytes,2) == -1);
    assert(m25f.sectors_erase(0xffffff,2) == -1);
    const auto enables_before_bounds = m25.enables;
    const auto commands_before_bounds = m25.commands.size();
    assert(m25f.read(0, nullptr, 1) == -1);
    assert(m25f.write_page(0, nullptr, 1) == -1);
    assert(m25f.erase_and_prog(0, nullptr, 1) == -1);
    assert(!m25f.verify(0, nullptr, 1));
    assert(!m25f.verify(0, bytes, 1, -1));
    assert(!m25f.verify(0xffffff, bytes, 2));
    assert(!m25f.dump("/dev/full", 0, 1, -1));
    assert(!m25f.dump("/dev/full", 0xffffff, 2));
    assert(m25f.sectors_erase(INT_MAX - 1, 10) == -1);
    assert(m25f.sectors_erase(-1, 1) == -1);
    assert(m25f.sectors_erase(0, 0) == -1);
    assert(m25f.block64_erase(0x10000) == -1);
    assert(m25f.write_page(255, bytes, 2) == -1);
    assert(m25f.erase_and_prog(0xffffff, bytes, 2) == -1);
    assert(m25f.enable_protection(uint32_t(0x1000001)) == -1);
    assert(m25.enables == enables_before_bounds && m25.transfers.empty());

    assert(m25.commands.size() == commands_before_bounds);

    FlashDataSection first(0x10), same_sector(0x20010), distant(0x80010), invalid(0xffffff);
    first.append(bytes, 1);
    same_sector.append(bytes, 1);
    distant.append(bytes, 1);
    invalid.append(bytes, 2);
    assert(!m25f.erase_and_prog({first, invalid}));
    assert(m25.enables == enables_before_bounds && m25.transfers.empty());
    assert(m25f.erase_and_prog({first, same_sector, distant}));
    expect(m25, {{0xd8,0,0,3},{0xd8,0x80000,0,3},
                 {0x02,0x10,1,3},{0x02,0x20010,1,3},{0x02,0x80010,1,3}});
    for (unsigned code=1; code<=7; ++code) {
        const auto range = m25f.bp_to_len(code << 2,0);
        const uint32_t extent = 0x40000u << (code-1);
        assert(range.at("start") == 0x1000000u - extent);
        assert(range.at("end") == 0xffffff);
        assert(m25f.len_to_bp(extent) == (code << 2));
    }
    m25.status = 0x84;
    assert(m25f.erase_and_prog(0xfc0000,bytes,1) == -1);
    assert(!m25f.erase_and_prog({first}, true));
    assert(m25.transfers.empty());
    assert(m25f.erase_and_prog(0xfbffff, bytes, 1) == 0);
    expect(m25, {{0xd8,0xf80000,0,3},{0x02,0xfbffff,1,3}});
    assert(m25f.disable_protection() == 0 && m25.status == 0x80);
    assert(m25f.enable_protection(uint32_t(0x40001)) == 0 && m25.status == 0x88);
    assert(m25f.enable_protection(uint8_t(0x04)) == 0 && m25.status == 0x84);
    assert(!m25f.set_quad_bit(true));
    assert(m25f.disable_protection() == 0 && m25.status == 0x80);
    assert(m25f.bulk_erase() == 0);
    expect(m25, {{0xc7,0,0,0}});

    // Native verify uses the maximum safe frame, including its 24-bit address.
    m25.payload_limit = 8190;
    std::vector<uint8_t> readback(20000);
    for (uint32_t i = 0; i < readback.size(); ++i)
        readback[i] = static_cast<uint8_t>(0x100 + i);
    assert(m25f.verify(0x100, readback.data(), readback.size()));
    expect(m25, {{0x03,0x100,8187,3},{0x03,0x100+8187,8187,3},
                 {0x03,0x100+16374,3626,3}});
    // A buffered byte fails at close, while a large burst fails at write.
    assert(!m25f.dump("/dev/full", 0x100, 1));
    expect(m25, {{0x03,0x100,1,3}});
    assert(!m25f.dump("/dev/full", 0x100, 20000));
    expect(m25, {{0x03,0x100,8187,3}});

    m25.fail_op = 0x03;
    assert(!m25f.verify(0x100, readback.data(), readback.size()));
    assert(m25.transfers.empty());
    m25.fail_op = 0;

    // Negative timing tests use an intentionally short local copy of the
    // real descriptor, never shorten production limits to pass simulation.
    DeviceProbe short_timeout(m25);
    short_timeout.model.erase_timeout_ms = 5;
    short_timeout.model.program_timeout_ms = 5;
    short_timeout.model.status_timeout_ms = 5;
    m25.reject_mutation = true;
    assert(short_timeout.erase_and_prog(0,bytes,1) == -1);
    expect(m25, {{0xd8,0,0,3}});
    assert(m25.status & 2); // WEL remained set: ignored operation, not success
    m25.reject_mutation = false;
    m25.status = 0x80;
    m25.hold_busy = true;
    assert(short_timeout.erase_and_prog(0,bytes,1) == -1);
    expect(m25, {{0xd8,0,0,3}});
    const auto before_busy = m25.enables;
    assert(short_timeout.write_enable() == -1 && m25.enables == before_busy);
    m25.hold_busy = false; m25.busy_reads = 0; m25.status = 0x84;
    m25.hardware_protected = true;
    assert(short_timeout.disable_protection() == -1);
    assert((m25.status & 0x9c) == 0x84);
    m25.hardware_protected = false;

    m25.status = 0;
    auto enables_before_failure = m25.enables;
    m25.fail_op = 0xd8;
    assert(short_timeout.erase_and_prog(0, bytes, sizeof(bytes)) == -1);
    assert(m25.transfers.empty());
    assert(m25.enables == enables_before_failure + 1);
    m25.status = 0;
    enables_before_failure = m25.enables;
    m25.fail_op = 0x02;
    assert(short_timeout.erase_and_prog(0, bytes, sizeof(bytes)) == -1);
    expect(m25, {{0xd8,0,0,3}});
    assert(m25.enables == enables_before_failure + 2);
    m25.status = 0;
    enables_before_failure = m25.enables;
    m25.fail_op = 0x06;
    assert(short_timeout.erase_and_prog(0, bytes, sizeof(bytes)) == -1);
    assert(m25.transfers.empty() && m25.enables == enables_before_failure);
    m25.fail_op = 0;

    // F1 campaign rehearsal: actual FlashInterface::write -> SPIFlash
    // erase_and_prog -> verify with a persistent NOR array. Entire-sector
    // contents (including bytes outside each requested payload) matter.
    // Synthetic non-FF neighboring data detects over-erase in this model;
    // it does not replace physical adjacent-sector evidence.
    MockFlash scoped(0x202018);
    constexpr uint32_t begin = 0x3c0000, extent = 0x40000, end = begin+extent;
    scoped.enable_storage(begin,end);
    const auto original = scoped.storage;
    auto expected = original;
    auto perform = [&](uint32_t offset, const std::vector<uint8_t> &pattern) {
        assert(offset >= begin && uint64_t(offset)+pattern.size() <= end);
        scoped.transfers.clear();
        assert(scoped.write(offset,pattern.data(),pattern.size(),false));
        std::fill(expected.begin()+begin,expected.begin()+end,0xff);
        std::copy(pattern.begin(),pattern.end(),expected.begin()+offset);
        assert(scoped.storage == expected);
        unsigned erases = 0, writes = 0;
        uint32_t next = offset;
        for (const auto &t:scoped.transfers) {
            if (t.op == 0xd8) {
                ++erases;
                assert(t.address == begin && t.address_bytes == 3 && t.size == 0);
            } else if (t.op == 0x02) {
                ++writes;
                assert(t.address == next && t.address_bytes == 3 && t.size > 0);
                assert(uint64_t(t.address)+t.size <= end &&
                       (t.address & 255)+t.size <= 256);
                next += t.size;
            } else {
                assert(t.op == 0x03);
            }
        }
        assert(erases == 1 && writes > 0 && next == offset+pattern.size());
        assert(scoped.status == 0 && scoped.status_writes == 0);
    };
    // Seed every page, including first/last bytes. An all-FF payload
    // alone cannot set previously programmed 0 bits back to 1.
    std::vector<uint8_t> seed(extent,0xff);
    for (uint32_t i=0;i<extent;i+=256) seed[i]=0x5a;
    seed.back()=0xa5;
    perform(begin,seed);
    perform(begin,{0xff}); // ordinary native erase+program; erase is required
    assert(scoped.storage == original);
    perform(begin+17,std::vector<uint8_t>(29,0x35));
    perform(begin+0x100,std::vector<uint8_t>(256,0xc3));
    perform(begin+0x1f0,std::vector<uint8_t>(513,0x69));
    perform(end-1,{0x00});
    perform(begin,{0xff});
    assert(scoped.storage == original);
    // False device success (status cleared but data unchanged) must fail
    // the actual native verify rather than only checking WIP/WEL.
    scoped.ignore_program = true;
    const uint8_t zero=0;
    assert(!scoped.write(begin,&zero,1,false));
    assert(scoped.storage == original);
    scoped.ignore_program = false;
    std::cout << "OFL_F1_STATEFUL_REHEARSAL=PASS (mock transport only)\n";

    // Every unchanged database entry retains its prior counting geometry
    // and initialization/poll policy.
    for (const auto &entry : flash_list) {
        if (entry.first == 0x202018) continue;
        const auto &m = entry.second;
        assert(m.sector_size == 0x10000);
        assert(m.capacity() == uint64_t(m.nr_sector) * 0x10000);
        assert(m.sector_erase || m.subsector_erase);
        assert(!m.status_preserve_mask && !m.status_timeout_ms && !m.program_timeout_ms &&
               !m.erase_timeout_ms && !m.bulk_timeout_ms);
    }
    std::cout << "OFL_FLASH_GEOMETRY=PASS (mock transport only)\n";
}
#endif
