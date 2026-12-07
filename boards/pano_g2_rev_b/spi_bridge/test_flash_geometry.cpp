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
    uint32_t payload_limit = UINT32_MAX;
    uint32_t max_spi_payload() const override { return payload_limit; }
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
    bool four_byte_mode = false;
    unsigned flag_reads = 0;
    std::vector<uint8_t> mode_commands;
    bool fail_id = false;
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
        } else if (op == 0x05) {
            assert(rx && len == 1);
            ++status_reads;
            rx[0] = status;
            if (strict_m25() && busy_reads && !hold_busy && --busy_reads == 0)
                status &= ~3;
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
            if (op == 0x02 || op == 0x12)
                assert((addr & 255) + len - n <= 256);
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
                    assert(op == 0x03 && uint64_t(addr)+len-n <= storage.size());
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

    int spi_wait(uint8_t, uint8_t mask, uint8_t, uint32_t, bool) override {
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

    // Transport v2 frame count includes opcode and address bytes.
    // Verify exact 3/4-byte boundaries and continuous data, not just count.
    bus.payload_limit = 8190;
    std::vector<uint8_t> readback(20000);
    assert(big.read(0x100, readback.data(), 20000) == 0);
    expect(bus, {{0x03,0x100,8187,3},{0x03,0x100+8187,8187,3},
                 {0x03,0x100+16374,3626,3}});
    for (size_t i=0; i<readback.size(); ++i)
        assert(readback[i] == static_cast<uint8_t>(0x100+i));
    assert(big.read(0xfffff0, readback.data(), 20000) == 0);
    expect(bus, {{0x03,0xfffff0,16,3},{0x13,0x1000000,8186,4},
                 {0x13,0x1000000+8186,8186,4},{0x13,0x1000000+16372,3612,4}});
    for (size_t i=0; i<readback.size(); ++i)
        assert(readback[i] == static_cast<uint8_t>(0xfffff0+i));
    bus.payload_limit = 3;
    assert(big.read(0, readback.data(), 1) == -1);
    assert(bus.transfers.empty());
    bus.payload_limit = 8190;
    bus.fail_op = 0x03;
    assert(big.read(0, readback.data(), 20000) != 0);
    assert(bus.transfers.empty());
    bus.fail_op = 0;
    bus.payload_limit = UINT32_MAX;
    std::cout << "OFL_TRANSPORT_READ_BOUNDARIES=PASS\n";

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

    // The real M25P128 production entry uses only documented commands.
    MockFlash m25(0x202018);
    DeviceProbe m25f(m25);
    assert((m25.commands == std::vector<uint8_t>{0x9f,0x9f}));
    assert((m25.id_lengths == std::vector<unsigned>{3,3}));
    assert(m25f.model.model == "M25P128" && m25f.model.nr_sector == 64);
    assert(m25f.model.capacity() == 0x1000000 && m25f.model.sector_size == 0x40000);
    assert(m25f.model.sector_erase && !m25f.model.subsector_erase);
    assert(m25f.model.status_timeout_ms >= 15 && m25f.model.program_timeout_ms >= 7);
    assert(m25f.model.erase_timeout_ms >= 6000 && m25f.model.bulk_timeout_ms >= 250000);
    m25f.reset(); m25f.power_up(); m25f.power_down();
    assert(m25.commands.size() == 2);
    m25f.read_id();
    assert(m25.id_lengths.back() == 3 && m25.commands.size() == 3);
    // Restore the private test descriptor after rereading the actual DB.
    // The subsequent test uses a fresh descriptor copy below for short timeouts.
    assert(m25f.sector_erase(0) == -1);
    assert(m25f.block32_erase(0) == -1);
    assert(!m25f.enter_4Byte_addr_mode() && !m25f.exit_4Byte_addr_mode());
    assert(m25.commands.size() == 3);
    assert(m25f.erase_and_prog(0x3ffff,bytes,2) == 0);
    expect(m25, {{0xd8,0,0,3},{0xd8,0x40000,0,3},{0x02,0x3ffff,1,3},{0x02,0x40000,1,3}});
    assert(m25f.erase_and_prog(0xffff00,bytes,256) == 0);
    expect(m25, {{0xd8,0xfc0000,0,3},{0x02,0xffff00,256,3}});
    assert(m25.status_reads >= 6 && m25.legacy_polls == 0);
    assert(m25f.read(0xffffff,bytes,1) == 0);
    expect(m25, {{0x03,0xffffff,1,3}});
    assert(m25f.read(0xffffff,bytes,2) == -1);
    assert(m25f.sectors_erase(0xffffff,2) == -1);
    for (unsigned code=1; code<=7; ++code) {
        const auto range = m25f.bp_to_len(code << 2,0);
        const uint32_t extent = 0x40000u << (code-1);
        assert(range.at("start") == 0x1000000u - extent);
        assert(range.at("end") == 0xffffff);
        assert(m25f.len_to_bp(extent) == (code << 2));
    }
    m25.status = 0x84;
    assert(m25f.erase_and_prog(0xfc0000,bytes,1) == -1);
    assert(m25.transfers.empty());
    assert(m25f.disable_protection() == 0 && m25.status == 0x80);
    assert(m25f.enable_protection(uint32_t(0x40001)) == 0 && m25.status == 0x88);
    assert(m25f.enable_protection(uint8_t(0x04)) == 0 && m25.status == 0x84);
    assert(!m25f.set_quad_bit(true));
    assert(m25f.disable_protection() == 0 && m25.status == 0x80);
    assert(m25f.bulk_erase() == 0);
    expect(m25, {{0xc7,0,0,0}});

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
        assert(m.sector_size == 0x10000 && m.protection_unit == 0x10000);
        assert(m.capacity() == uint64_t(m.nr_sector) * 0x10000);
        assert(m.sector_erase || m.subsector_erase);
        assert(m.block32_erase_supported && m.legacy_reset_wakeup && m.id_read_len == 4 && !m.completion_clears_wel);
        assert(!m.status_preserve_mask && !m.status_timeout_ms && !m.program_timeout_ms &&
               !m.erase_timeout_ms && !m.bulk_timeout_ms);
    }
    std::cout << "OFL_FLASH_GEOMETRY=PASS (mock transport only)\n";
}
