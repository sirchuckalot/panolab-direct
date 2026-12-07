// SPDX-License-Identifier: Apache-2.0
/*
 * Copyright (C) 2023 Gwenhael Goavec-Merou <gwenhael.goavec-merou@trabucayre.com>
 */

#ifndef SRC_COMMON_HPP_
#define SRC_COMMON_HPP_

#include <cstdint>
#include <string>
#include <vector>

/*!
 * \brief return shell environment variable value
 * \param[in] key: variable name
 * \param[in] def_val: value to return when not found
 * \return variable value or def_val
 */
const std::string get_shell_env_var(const char* key,
	const char *def_val="") noexcept;

/*!
 * \brief convert a string, separate by delim to a vector
 * \param[in] in: string to split
 * \param[in] delim: split caracter
 * \return vector a substring
 */
const std::vector<std::string> splitString(const std::string& in,
	const char delim) noexcept;

/* SPI bridge selection: explicit file, board suffix, then device/package. */
std::string spi_bridge_path(const std::string &explicit_path,
	const std::string &board_bridge, const std::string &device_package,
	const char *default_dir);

/* Native v2: 13-bit byte count including opcode; short form holds 1..31. */
constexpr uint32_t spi_v2_max_payload = 8190;
/* Return header byte count (1 or 2), or 0 for an unrepresentable payload. */
unsigned spi_v2_header(uint32_t payload, uint8_t (&header)[2]);

/* Temporary single-sector Gate F qualification, not a general board limit. */
constexpr uint32_t pano_f_begin = 0x3c0000;
constexpr uint32_t pano_f_end = 0x400000;
bool pano_f_range(uint32_t addr, uint64_t len);
bool pano_f_spi_allowed(bool active, uint8_t cmd, const uint8_t *tx,
	const uint8_t *rx, uint32_t len);

#endif  // SRC_COMMON_HPP_
