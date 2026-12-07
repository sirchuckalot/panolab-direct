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

int main(int argc, char **argv)
{
    assert(argc == 2 || argc == 3);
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
