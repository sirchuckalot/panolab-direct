// SPDX-License-Identifier: GPL-3.0-or-later
// Offline regression of the actual upstream SPIFlash implementation.
// The transport below never opens USB, network, or physical FPGA devices.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdint>
#include <cstring>
#include <iostream>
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
    uint8_t status = 0;
    uint8_t fail_op = 0;
    bool fail_wait = false;
    bool fail_program_wait = false;
    bool four_byte_mode = false;
    unsigned flag_reads = 0;
    std::vector<uint8_t> mode_commands;
    bool fail_id = false;
    std::vector<Transfer> transfers;
    unsigned enables = 0;
    unsigned unlocks = 0;
    unsigned waits = 0;

    int spi_put(uint8_t op, const uint8_t *tx, uint8_t *rx, uint32_t len) override {
        if (op == fail_op && fail_op)
            return -5;
        if (rx)
            std::memset(rx, 0, len);
        if (op == 0x9f) {
            if (fail_id) return -5;
            assert(rx && len == 4);
            for (int i = 0; i < 3; ++i)
                rx[i] = jedec >> (16 - i * 8);
        } else if (op == 0x05) {
            assert(rx && len == 1);
            rx[0] = status;
        } else if (op == 0x70) {
            ++flag_reads;
            rx[0] = four_byte_mode ? 1 : 0;
        } else if (op == 0xb7 || op == 0xe9) {
            mode_commands.push_back(op);
        } else if (op == 0x06) {
            ++enables;
        } else if (op == 0x98) {
            ++unlocks;
        } else if (op == 0x01) {
            assert(tx && len);
            status = tx[0];
        } else if (op == 0xd8 || op == 0xdc || op == 0x20 || op == 0x21 ||
                   op == 0x02 || op == 0x12 || op == 0x03 || op == 0x13) {
            const unsigned n = (op == 0xdc || op == 0x21 || op == 0x12 ||
                                op == 0x13) ? 4 : 3;
            assert(tx && len >= n);
            uint32_t addr = 0;
            for (unsigned i = 0; i < n; ++i) addr = (addr << 8) | tx[i];
            transfers.push_back({op, addr, len-n, n});
            if (op == 0x02 || op == 0x12)
                assert((addr & 255) + len - n <= 256);
            if (rx)
                for (unsigned i = n; i < len; ++i)
                    rx[i] = static_cast<uint8_t>(addr + i - n);
        } else if (op == 0xc7) {
            transfers.push_back({op, 0, 0, 0});
        }
        return 0;
    }

    int spi_wait(uint8_t, uint8_t mask, uint8_t, uint32_t, bool) override {
        ++waits;
        const bool program = !transfers.empty() &&
            (transfers.back().op == 0x02 || transfers.back().op == 0x12);
        return mask == 1 && (fail_wait || (fail_program_wait && program)) ? -110 : 0;
    }
    bool prepare_flash_access() override { return true; }
    bool post_flash_access() override { return true; }
};

class SyntheticGeometry final : public SPIFlash {
public:
    explicit SyntheticGeometry(MockFlash &bus, uint32_t count, uint32_t block,
                               bool large, bool small, uint32_t protection = 0x10000)
        : SPIFlash(&bus, false, -1), model{} {
        model.nr_sector = count;
        model.sector_size = block;
        model.sector_erase = large;
        model.subsector_erase = small;
        model.protection_unit = protection;
        model.bp_len = 3;
        model.bp_offset[0] = 4;
        model.bp_offset[1] = 8;
        model.bp_offset[2] = 16;
        model.tb_register = NONER;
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
    assert(f4.block64_erase(0) == -1);

    // Synthetic 16 MiB / 256 KiB D8-only device, no production ID added.
    MockFlash bus(0x123456);
    SyntheticGeometry f(bus,64,0x40000,true,false,0x40000);
    assert(f.model.capacity() == 0x1000000);
    assert(f.sectors_erase(0,1) == 0);
    expect(bus, {{0xd8,0,0,3}});
    assert(f.sectors_erase(0x3ffff,2) == 0);
    expect(bus, {{0xd8,0,0,3},{0xd8,0x40000,0,3}});
    assert(f.sectors_erase(0xffffff,1) == 0);
    expect(bus, {{0xd8,0xfc0000,0,3}});
    auto no_writes = bus.enables;
    assert(f.sectors_erase(0xffffff,2) == -1);
    assert(f.sectors_erase(INT_MAX-1,10) == -1);
    assert(f.sectors_erase(-1,1) == -1);
    assert(f.sectors_erase(0,0) == -1);
    assert(f.sector_erase(0) == -1);
    assert(f.block64_erase(0x10000) == -1);
    assert(bus.enables == no_writes && bus.transfers.empty());

    SyntheticGeometry unsupported(bus,64,0x40000,false,false);
    assert(unsupported.sectors_erase(0,1) == -1);
    assert(bus.enables == no_writes);

    // Programming uses actual aligned erase extent and page boundaries.
    uint8_t bytes[300] = {};
    assert(f.erase_and_prog(0x3fff0,bytes,300) == 0);
    expect(bus, {{0xd8,0,0,3},{0xd8,0x40000,0,3},
                 {0x02,0x3fff0,16,3},{0x02,0x40000,256,3},
                 {0x02,0x40100,28,3}});
    assert(f.write_page(255,bytes,2) == -1);
    assert(f.erase_and_prog(0xffffff,bytes,2) == -1);
    assert(f.read(0xffffff,bytes,2) == -1);
    assert(f.read(0xffffff,bytes,1) == 0);
    expect(bus, {{0x03,0xffffff,1,3}});
    assert(bytes[0] == 0xff);
    assert(f.verify(0xffffff,bytes,1));
    expect(bus, {{0x03,0xffffff,1,3}});
    assert(!f.verify(0xffffff,bytes,2));
    bytes[0] = 0;
    assert(!f.verify(0xffffff,bytes,1));
    expect(bus, {{0x03,0xffffff,1,3}});

    // Sparse sections erase only touched sectors, once each; untouched
    // whole sectors in gaps must not be erased.
    FlashDataSection first(0x10), within_first(0x20010), second(0x80010);
    first.append(bytes,1); within_first.append(bytes,1); second.append(bytes,1);
    assert(f.erase_and_prog({first,within_first,second},false));
    expect(bus, {{0xd8,0,0,3},{0xd8,0x80000,0,3},
                 {0x02,0x10,1,3},{0x02,0x20010,1,3},{0x02,0x80010,1,3}});
    assert(!f.erase_and_prog({},false));
    assert(!f.erase_and_prog({second,first},false));
    assert(bus.transfers.empty());

    // Distinguish capacity and protection unit. Check rounded erase
    // intersects protected area even when requested bytes do not.
    SyntheticGeometry protect(bus,64,0x40000,true,false,0x10000);
    auto top = protect.bp_to_len(4,0);
    auto bottom = protect.bp_to_len(4,1);
    assert(top["start"] == 0xff0000 && top["end"] == 0xffffff);
    assert(bottom["start"] == 0 && bottom["end"] == 0xffff);
    assert(protect.len_to_bp(0x10001) == 8);
    assert(f.len_to_bp(0x40001) == 8);
    assert(f.bp_to_len(28,0)["start"] == 0);
    assert(f.bp_to_len(28,1)["end"] == 0xffffff);
    bus.status = 4;
    no_writes = bus.enables;
    assert(protect.erase_and_prog(0xfc0001,bytes,1) == -1);
    assert(bus.enables == no_writes && bus.transfers.empty());
    assert(protect.erase_and_prog(0xfbffff,bytes,1) == 0);
    expect(bus, {{0xd8,0xf80000,0,3},{0x02,0xfbffff,1,3}});
    bus.status = 0;

    // 3-byte to 4-byte transition on a larger geometry.
    SyntheticGeometry big(bus,128,0x40000,true,false);
    assert(big.sectors_erase(0xffffff,2) == 0);
    expect(bus, {{0xd8,0xfc0000,0,3},{0xdc,0x1000000,0,4}});
    assert(big.read(0xffffff,bytes,2) == 0);
    expect(bus, {{0x03,0xffffff,1,3},{0x13,0x1000000,1,4}});
    assert(bytes[0] == 255 && bytes[1] == 0);
    assert(big.erase_and_prog(0xffffff,bytes,2) == 0);
    expect(bus, {{0xd8,0xfc0000,0,3},{0xdc,0x1000000,0,4},
                 {0x02,0xffffff,1,3},{0x12,0x1000000,1,4}});

    // Full erase uses true capacity and checks complete protected extent.
    assert(f.erase_and_prog({first,second},true));
    expect(bus, {{0xc7,0,0,0},{0x02,0x10,1,3},{0x02,0x80010,1,3}});
    bus.status = 4;
    no_writes = bus.enables;
    assert(!f.erase_and_prog({first,second},true));
    assert(bus.enables == no_writes && bus.transfers.empty());
    bus.status = 0;
    assert(f.enable_protection(uint32_t(0x1000001)) == -1);
    assert(bus.enables == no_writes);

    // Real legacy >16 MiB database entry retains flag-status/mode handling.
    MockFlash micron(0x20ba19);
    micron.four_byte_mode = true;
    SPIFlash legacy_big(&micron,false,-1);
    assert(micron.flag_reads == 1);
    assert(legacy_big.erase_and_prog(0xffffff,bytes,2) == 0);
    expect(micron, {{0x20,0xfff000,0,3},{0x21,0x1000000,0,4},
                    {0x02,0xffffff,1,3},{0x12,0x1000000,1,4}});
    assert((micron.mode_commands == std::vector<uint8_t>{0xe9,0xb7}));

    // Transaction errors must not turn into success or later programming.
    bus.fail_op = 0xd8;
    assert(f.erase_and_prog(0,bytes,1) == -1 && bus.transfers.empty());
    bus.fail_op = 0;
    bus.fail_wait = true;
    assert(f.erase_and_prog(0,bytes,1) == -1);
    expect(bus, {{0xd8,0,0,3}});
    bus.fail_wait = false;
    bus.fail_op = 0x02;
    assert(f.erase_and_prog(0,bytes,1) == -1);
    expect(bus, {{0xd8,0,0,3}});
    bus.fail_op = 0;
    bus.fail_program_wait = true;
    assert(f.erase_and_prog(0,bytes,300) == -1);
    expect(bus, {{0xd8,0,0,3},{0x02,0,256,3}});
    bus.fail_program_wait = false;
    bus.fail_op = 0x03;
    assert(f.read(0,bytes,1) != 0);
    bus.fail_op = 0;

    // Wrapper must not report a failed range or exception as success.
    assert(old64.read(bytes,0,1));
    assert(!old64.read(bytes,INT_MAX,1));
    old64.fail_id = true;
    assert(!old64.read(bytes,0,1));

    // Every unchanged database entry retains its prior counting geometry.
    for (const auto &entry : flash_list) {
        const auto &m = entry.second;
        assert(m.sector_size == 0x10000 && m.protection_unit == 0x10000);
        assert(m.capacity() == uint64_t(m.nr_sector) * 0x10000);
        assert(m.sector_erase || m.subsector_erase);
    }
    std::cout << "OFL_FLASH_GEOMETRY=PASS (mock transport only)\n";
}
