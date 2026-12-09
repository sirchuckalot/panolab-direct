// SPDX-License-Identifier: GPL-3.0-or-later
// Offline tests of the production SPI bridge resolver and bitstream reader.
// No JTAG objects, physical transports, or programming calls are used.
#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include "board.hpp"
#include "common.hpp"
#include "bitparser.hpp"
#include "xilinx.hpp"

int main(int argc, char **argv)
{
    assert(argc == 2 || argc == 3);
    // Full device address space and transaction-specific erase bounds.
    assert(pano_g2_campaign::range(0x3c0000, 0x40000));
    assert(pano_g2_campaign::range(0x3fffff, 1));
    assert(pano_g2_campaign::range(0x8c0000, 0x40000));
    assert(!pano_g2_campaign::range(0x1000000, 1));
    assert(!pano_g2_campaign::range(0xffffff, 2));
    assert(!pano_g2_campaign::range(0x3c0000, 0));
    assert(!pano_g2_campaign::range(0x3c0000, UINT64_MAX));
    uint8_t frame[260] = {0x3c,0,0};
    uint8_t rx = 0;
    for (unsigned op=0; op<256; ++op) {
        bool read = op==0x9f || op==5 || op==3;
        assert(pano_g2_campaign::spi_allowed(false,op,frame,nullptr,3)==read);
        assert(pano_g2_campaign::spi_allowed(true,op,frame,nullptr,3)==(read || op==0xd8));
    }
    assert(pano_g2_campaign::spi_allowed(true,6,nullptr,nullptr,0));
    assert(!pano_g2_campaign::spi_allowed(false,6,nullptr,nullptr,0));
    assert(!pano_g2_campaign::spi_allowed(true,6,frame,nullptr,1));
    assert(!pano_g2_campaign::spi_allowed(true,0xd8,frame,&rx,3));
    assert(!pano_g2_campaign::spi_allowed(true,0xd8,frame,nullptr,4));
    assert(pano_g2_campaign::spi_allowed(true,2,frame,nullptr,259));
    assert(!pano_g2_campaign::spi_allowed(true,2,frame,nullptr,260));
    frame[2]=255;
    assert(pano_g2_campaign::spi_allowed(true,2,frame,nullptr,4));
    assert(!pano_g2_campaign::spi_allowed(true,2,frame,nullptr,5));
    assert(!pano_g2_campaign::spi_allowed(true,0xd8,frame,nullptr,3));
    frame[0]=0x3f; frame[1]=255;
    assert(pano_g2_campaign::spi_allowed(true,2,frame,nullptr,4));
    assert(!pano_g2_campaign::spi_allowed(true,2,frame,nullptr,5));
    frame[0]=0x40; frame[1]=0; frame[2]=0;
    assert(pano_g2_campaign::spi_allowed(true,2,frame,nullptr,4));
    assert(pano_g2_campaign::spi_allowed(true,0xd8,frame,nullptr,3));
    assert(!pano_g2_campaign::spi_allowed(true,0xd8,frame,nullptr,3,0x3c0000,0x400000));
    frame[0]=0x8c;
    assert(pano_g2_campaign::spi_allowed(true,0xd8,frame,nullptr,3,0x8c0000,0x900000));
    assert(!pano_g2_campaign::spi_allowed(true,2,frame,nullptr,4,0x3c0000,0x400000));
    assert(!pano_g2_campaign::spi_allowed(true,2,nullptr,nullptr,4));
    std::cout << "OFL_F1_SCOPE_PREDICATES=PASS\n";
    // Exercise the exact production header generator across every
    // representable length and the previously broken 32-byte boundary.
    for (uint32_t payload = 0; payload <= spi_v2_max_payload; ++payload) {
        uint8_t h[2] = {};
        unsigned n = spi_v2_header(payload, h);
        uint32_t frame = payload + 1;
        assert(n == (frame < 32 ? 1U : 2U));
        assert((h[0] & 7) == (n == 1 ? 3 : 1));
        assert(((h[0] >> 3) | (uint32_t(h[1]) << 5)) == frame);
    }
    uint8_t invalid[2] = {0xaa, 0x55};
    assert(spi_v2_header(8191, invalid) == 0);
    assert(spi_v2_header(UINT32_MAX, invalid) == 0);
    assert(invalid[0] == 0xaa && invalid[1] == 0x55);
    std::cout << "OFL_V2_HEADER_BOUNDARIES=PASS (no hardware access)\n";
    const std::string dir = argv[1];
    assert(std::filesystem::is_directory(dir));
    assert(unsetenv("OPENFPGALOADER_SOJ_DIR") == 0);
    const auto &pano = board_list.at("pano_g2_rev_b");
    assert(pano.fpga_part == "xc6slx150fgg484");
    assert(pano.spi_bridge == "pano_g2_rev_b");
    assert(pano.spi_bpi == SPI_FLASH && pano.mode == COMM_JTAG);
    auto select = [&](const target_board_t &board, const std::string &path = "") {
        return spi_bridge_path(path, board.spi_bridge, board.fpga_part, dir.c_str());
    };
    const auto selected = dir + "/spiOverJtag_pano_g2_rev_b.bit.gz";
    assert(select(pano) == selected);
    for (const auto &entry : board_list) {
        if (entry.first == "pano_g2_rev_b") continue;
        assert(entry.second.spi_bridge.empty());
        if (!entry.second.fpga_part.empty())
            assert(select(entry.second) == dir + "/spiOverJtag_" +
                   entry.second.fpga_part + ".bit.gz");
    }
    assert(spi_bridge_path("", "", "xc6slx150fgg484", dir.c_str()) ==
           dir + "/spiOverJtag_xc6slx150fgg484.bit.gz");
    assert(select(pano, "/explicit/bridge.bit") == "/explicit/bridge.bit");
    assert(spi_bridge_path("/override.bit", "", "", dir.c_str()) == "/override.bit");
    bool no_part = false;
    try { spi_bridge_path("", "", "", dir.c_str()); }
    catch (const std::runtime_error &e) {
        no_part = std::string(e.what()).find("missing device-package") != std::string::npos;
    }
    assert(no_part);
    assert(setenv("OPENFPGALOADER_SOJ_DIR", "/alternate", 1) == 0);
    assert(select(pano) == "/alternate/spiOverJtag_pano_g2_rev_b.bit.gz");
    assert(select(pano, "/explicit/bridge.bit") == "/explicit/bridge.bit");
    assert(unsetenv("OPENFPGALOADER_SOJ_DIR") == 0);

    // Tiny parser fixture, not FPGA configuration data. Generic package file
    // exists; board-specific selection must still fail when its file is absent.
    const unsigned char sample[] = {0,1,0, 0,1, 'b',0,1,'x', 'e',0,0,0,1,0};
    auto write = [&](const std::string &file) {
        std::ofstream out(file, std::ios::binary);
        out.write(reinterpret_cast<const char *>(sample), sizeof(sample));
        assert(out.good());
    };
    const auto generic = dir + "/spiOverJtag_xc6slx150fgg484.bit";
    const auto board_file = dir + "/spiOverJtag_pano_g2_rev_b.bit";
    write(generic);
    bool missing = false;
    try { BitParser bridge(select(pano), true, false); }
    catch (const std::runtime_error &e) {
        missing = std::string(e.what()).find(selected) != std::string::npos;
    }
    assert(missing);
    // The parser must not use the generic package file for a corrupt board file.
    { std::ofstream broken(board_file, std::ios::binary); broken.put(0); }
    BitParser broken_parser(select(pano), true, false);
    assert(broken_parser.getFilename() == board_file && broken_parser.parse() != 0);
    write(board_file);
    BitParser board_parser(select(pano), true, false);
    assert(board_parser.getFilename() == board_file && board_parser.parse() == 0);
    BitParser explicit_parser(select(pano, generic), true, false);
    assert(explicit_parser.getFilename() == generic && explicit_parser.parse() == 0);
    std::filesystem::remove(board_file);
    std::filesystem::remove(generic);
    std::cout << "OFL_D3_BRIDGE_SELECTION=PASS (no hardware access)\n";
    if (argc == 3) {
        // Optional exact vendor artifact directory, never load hardware.
        assert(setenv("OPENFPGALOADER_SOJ_DIR", argv[2], 1) == 0);
        const auto path = select(pano);
        assert(path == std::string(argv[2]) + "/spiOverJtag_pano_g2_rev_b.bit.gz");
        BitParser actual(path, true, false);
        assert(actual.getFilename() == path && actual.parse() == 0);
        assert(std::string(actual.getHeaderVal("part_name").c_str()) == "6slx150fgg484");
        assert(actual.getLength() == 4220212 * 8);
        std::cout << "OFL_D5_VENDOR_BRIDGE_PARSE=PASS (no hardware access)\n";
    }
}
