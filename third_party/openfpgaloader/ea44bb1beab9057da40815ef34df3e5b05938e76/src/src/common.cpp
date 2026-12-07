// SPDX-License-Identifier: Apache-2.0
/*
 * Copyright (C) 2023 Gwenhael Goavec-Merou <gwenhael.goavec-merou@trabucayre.com>
 */


#include "common.hpp"

#include <cstdlib>
#include <stdexcept>
#include <string>
#include <vector>

/*!
 * \brief return shell environment variable value
 * \param[in] key: variable name
 * \return variable value or ""
 */
const std::string get_shell_env_var(const char* key,
		const char *def_val) noexcept {
	const char* ret = std::getenv(key);
	return std::string(ret ? ret : def_val);
}

/*!
 * \brief convert a string, separate by delim to a vector
 * \param[in] in: string to split
 * \param[in] delim: split caracter
 * \return vector a substring
 */
const std::vector<std::string> splitString(const std::string& in,
		const char delim) noexcept {
	std::vector<std::string> tokens;
	size_t start = 0, end = 0;

	while ((end = in.find(delim, start)) != std::string::npos) {
		tokens.push_back(in.substr(start, end - start));
		start = end + 1;
	}

	tokens.push_back(in.substr(start)); // Add the last token
	return tokens;
}

std::string spi_bridge_path(const std::string &explicit_path,
	const std::string &board_bridge, const std::string &device_package,
	const char *default_dir)
{
	if (!explicit_path.empty())
		return explicit_path;
	const auto &name = board_bridge.empty() ? device_package : board_bridge;
	if (name.empty())
		throw std::runtime_error("Can\x27t program SPI flash: missing device-package information");
	return get_shell_env_var("OPENFPGALOADER_SOJ_DIR", default_dir) +
		"/spiOverJtag_" + name + ".bit.gz";
}

unsigned spi_v2_header(uint32_t payload, uint8_t (&header)[2])
{
	if (payload > spi_v2_max_payload)
		return 0;
	const uint32_t length = payload + 1;
	const bool extended = length >= 32;
	header[0] = ((length & 31) << 3) | (extended ? 1 : 3);
	header[1] = extended ? length >> 5 : 0;
	return extended ? 2 : 1;
}
