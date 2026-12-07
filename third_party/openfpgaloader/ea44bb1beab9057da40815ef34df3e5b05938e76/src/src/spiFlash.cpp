// SPDX-License-Identifier: Apache-2.0
/*
 * Copyright (C) 2019 Gwenhael Goavec-Merou <gwenhael.goavec-merou@trabucayre.com>
 */

#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <algorithm>
#include <climits>
#include <chrono>
#include <thread>
#include <map>
#include <iostream>

#include "progressBar.hpp"
#include "display.hpp"
#include "spiFlash.hpp"
#include "spiFlashdb.hpp"
#include "flashInterface.hpp"

/* read/write status register : 0B addr + 0 dummy */
#define FLASH_WRSR     0x01
#define FLASH_RDSR     0x05
#	define FLASH_RDSR_WIP	(0x01)
#	define FLASH_RDSR_WEL	(0x02)
/* flash program */
#define FLASH_PP       0x02
/* flash program with 4-byte address */
#define FLASH_4PP      0x12
/* read memory */
#define FLASH_READ     0x03
/* read memory with 4-byte address */
#define FLASH_4READ    0x13
/* write [en|dis]able : 0B addr + 0 dummy */
#define FLASH_WRDIS    0x04
#define FLASH_WREN     0x06
/* sector (4Kb) erase */
#define FLASH_SE       0x20
/* sector (4k) erase with 4-byte address*/
#define FLASH_4SE      0x21
/* read configuration register */
#define FLASH_RDCR     0x35
#define MX25L_RDCR     0x15
/* write function register (at least ISSI) */
#define FLASH_WRFR     0x42
/* read function register (at least ISSI) */
#define FLASH_RDFR     0x48
/* Read OTP : 3 B addr + 8 clk cycle*/
#define FLASH_ROTP     0x4B
/* block (32Kb) erase */
#define FLASH_BE32     0x52
/* block (32Kb) erase with 4-byte address */
#define FLASH_4BE32    0x5C
#define FLASH_POWER_UP 0xAB
#define FLASH_POWER_DOWN 0xB9
/* read/write non volatile register: 0B addr + 0 dummy */
#define FLASH_RDNVCR   0xB5
#define FLASH_WRNVCR   0xB1
/* read/write volatile register */
#define FLASH_RDVCR    0x85
#define FLASH_WRVCR    0x81
/* bulk erase */
#define FLASH_CE       0xC7
/* D8 block erase (device-specific size) */
#define FLASH_BE64     0xD8
/* D8 block erase with 4-byte address */
#define FLASH_4BE64    0xDC
/* read/write lock register : 3B addr + 0 dummy */
#define FLASH_WRLR     0xE5
#define FLASH_RDLR     0xE8
/* read/clear flag status register : 0B addr + 0 dummy */
#define FLASH_CLFSR    0x50
#define FLASH_RFSR     0x70
/* */
#define FLASH_WRVECR   0x61
#define FLASH_RDVECR   0x65
/* reset-enable + reset */
#define FLASH_RSTEN   0x66
#define FLASH_RST      0x99

/* microchip SST26VF032B / SST26VF032BA */
/* Read Block Protection Register */
#define FLASH_RBPR 0x72
/* Global Block Protection unlock */
#define FLASH_ULBPR 0x98

/* Micron N25Q with memory > 16MB */
#define EN4BYTEADDR 0xB7
#define EX4BYTEADDR 0xE9

SPIFlash::SPIFlash(FlashInterface *spi, bool unprotect, int8_t verbose):
	_spi(spi), _verbose(verbose), _jedec_id(0),
	_flash_model(NULL), _unprotect(unprotect), _must_relock(false),
	_status(0), _addr_4b_mode(false)
{
	/* A standard read-only ID probe allows devices with no reset or
	 * deep-power-down commands to opt out of legacy initialization.
	 * Unidentified/asleep devices retain the existing initialization path. */
	uint8_t probe[3] = {};
	if (_spi->spi_put(0x9f, NULL, probe, sizeof(probe)) != 0)
		throw std::runtime_error("Read initial flash ID failed");
	const uint32_t initial_id = (uint32_t(probe[0]) << 16) |
			(uint32_t(probe[1]) << 8) | probe[2];
	if (_spi->required_jedec_id() && initial_id != _spi->required_jedec_id())
		throw std::runtime_error("Board flash JEDEC identity mismatch");
	const auto match = flash_list.find(initial_id);
	if (match != flash_list.end() && !match->second.legacy_reset_wakeup) {
		_flash_model = &match->second;
		read_id();
		if ((_jedec_id >> 8) != initial_id)
			throw std::runtime_error("Flash identity changed during initialization");
		if (_spi->required_jedec_id() && (read_status_reg() & 0x03))
			throw std::runtime_error("Board flash unexpectedly busy or write-enabled");
	} else {
		reset();
		power_up();
		read_id();
	}

	/* A Micron flash larger than 16MB leaves reset in the address mode set
	 * by its nonvolatile configuration register, and Intel Active Serial
	 * configuration needs 4-byte address mode. In this mode every
	 * instruction takes a 4-byte address: check flag status register bit 0.
	 */
	if (_flash_model && (_jedec_id >> 24) == 0x20 &&
			_flash_model->capacity() > 0x1000000ULL) {
		uint8_t fsr;
		if (_spi->spi_put(FLASH_RFSR, NULL, &fsr, 1) != 0)
			throw std::runtime_error("Read flag status failed");
		_addr_4b_mode = (fsr & 0x01) != 0;
	}
}

int SPIFlash::wait_status(uint8_t mask, uint8_t value, uint32_t polls, uint32_t timeout_ms)
{
	if (!timeout_ms)
		return _spi->spi_wait(FLASH_RDSR, mask, value, polls) == 0 ? 0 : -1;

	/* Explicit device deadlines must not depend on JTAG/SPI clock rate or
	 * transport-specific poll counts. Each transaction is still bounded by
	 * the underlying transport's own execution/error handling. */
	using clock = std::chrono::steady_clock;
	const auto deadline = clock::now() + std::chrono::milliseconds(timeout_ms);
	const auto interval = std::chrono::milliseconds(timeout_ms >= 1000 ? 10 : 1);
	do {
		uint8_t status;
		if (_spi->spi_put(FLASH_RDSR, NULL, &status, 1) != 0)
			return -1;
		if (clock::now() > deadline)
			break;
		if ((status & mask) == value)
			return 0;
		std::this_thread::sleep_until(std::min(deadline, clock::now() + interval));
	} while (clock::now() < deadline);
	printError("Flash status deadline exceeded");
	return -1;
}

int SPIFlash::wait_ready(uint32_t polls, uint32_t timeout_ms)
{
	const uint8_t mask = (_flash_model && _flash_model->completion_clears_wel) ?
			FLASH_RDSR_WIP | FLASH_RDSR_WEL : FLASH_RDSR_WIP;
	return wait_status(mask, 0, polls, timeout_ms);
}

int SPIFlash::bulk_erase(bool verbose, bool skip_bp_check)
{
	int ret = 0, ret2 = 0;
	uint8_t bp = 0;
    // timeout my be selected on flash size 
	uint32_t timeout=2000000;
	if (!skip_bp_check) {
		if (verbose)
			printInfo("Check Flash Protection: ", false);
		bp = get_bp();
		if (bp != 0) {
			if (!_unprotect) {
				printError("FAIL");
				printError("Error: Can't erase flash: block protection is set");
				printError("       can't unlock without --unprotect-flash");
				return -1;
			}

			ret = disable_protection();
		}

		if (verbose) {
			if (ret == 0)
				printSuccess("DONE");
			else
				printError("FAIL");
		}

		if (ret != 0)
			return ret;
	}

	if (verbose)
		printInfo("Bulk erase: ", false);
	if ((ret = write_enable()) != 0) {
		printError("FAIL");
		return ret;
	}
	ret2 = _spi->spi_put(FLASH_CE, NULL, NULL, 0);
	if (ret2 == 0)
		ret2 = wait_ready(timeout, _flash_model ? _flash_model->bulk_timeout_ms : 0);
	if (verbose) {
		if (ret2 == 0)
			printSuccess("DONE");
		else
			printError("FAIL");
	}

	if (ret2 == 0 && !skip_bp_check && (bp != 0))
		ret = enable_protection(bp);

	return ret | ret2;
}

/* sector -> subsector for micron */
int SPIFlash::sector_erase(int addr)
{
	if (!valid_range(addr, 0x1000) || addr % 0x1000 != 0 || (_flash_model && !_flash_model->subsector_erase))
		return -1;
	uint8_t tx[5];
	uint32_t len = 0;

	uint8_t cmd = (addr <= 0xffffff) ? FLASH_SE : FLASH_4SE;

	if (cmd == FLASH_4SE)
		tx[len++] = static_cast<uint8_t>(0xff & (addr >> 24));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >> 16));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >>  8));
	tx[len++] = static_cast<uint8_t>(0xff & (addr      ));

	return _spi->spi_put(cmd, tx, NULL, len) == 0 ? 0 : -1;
}

int SPIFlash::block32_erase(int addr)
{
	if (!valid_range(addr, 0x8000) || addr % 0x8000 != 0 ||
			(_flash_model && !_flash_model->block32_erase_supported))
		return -1;
	uint8_t tx[5];
	uint32_t len = 0;

	uint8_t cmd = (addr <= 0xffffff) ? FLASH_BE32 : FLASH_4BE32;

	if (cmd == FLASH_4BE32)
		tx[len++] = static_cast<uint8_t>(0xff & (addr >> 24));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >> 16));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >>  8));
	tx[len++] = static_cast<uint8_t>(0xff & (addr      ));

	return _spi->spi_put(cmd, tx, NULL, len) == 0 ? 0 : -1;
}

/* D8 block erase, historically named block64_erase. */
int SPIFlash::block64_erase(int addr)
{
	const uint32_t block = _flash_model ? _flash_model->sector_size : 0x10000;
	if (!block || block > INT_MAX || !valid_range(addr, block) || uint32_t(addr) % block != 0 ||
			(_flash_model && !_flash_model->sector_erase))
		return -1;
	uint8_t tx[5];
	uint32_t len = 0;

	uint8_t cmd = (addr <= 0xffffff) ? FLASH_BE64 : FLASH_4BE64;

	if (cmd == FLASH_4BE64)
		tx[len++] = static_cast<uint8_t>(0xff & (addr >> 24));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >> 16));
	tx[len++] = static_cast<uint8_t>(0xff & (addr >>  8));
	tx[len++] = static_cast<uint8_t>(0xff & (addr      ));

	return _spi->spi_put(cmd, tx, NULL, len) == 0 ? 0 : -1;
}

bool SPIFlash::valid_range(int addr, int len) const
{
	if (addr < 0 || len <= 0)
		return false;
	const uint64_t end = uint64_t(addr) + uint64_t(len);
	return end <= INT_MAX && (!_flash_model || end <= _flash_model->capacity());
}

bool SPIFlash::erase_bounds(int addr, int len, int &start, int &end) const
{
	if (!valid_range(addr, len))
		return false;
	const bool small = _flash_model && _flash_model->subsector_erase;
	const bool large = !_flash_model || _flash_model->sector_erase;
	const uint32_t block = _flash_model ? _flash_model->sector_size : 0x10000;
	if ((!small && !large) || !block || (block & (block - 1)) ||
			(large && block < 0x1000))
		return false;
	const uint32_t unit = small ? 0x1000 : block;
	const uint64_t first = uint64_t(addr) / unit * unit;
	const uint64_t last = (uint64_t(addr) + len + unit - 1) / unit * unit;
	if (last > INT_MAX || (_flash_model && last > _flash_model->capacity()))
		return false;
	start = static_cast<int>(first);
	end = static_cast<int>(last);
	return true;
}

int SPIFlash::sectors_erase(int base_addr, int size)
{
	int start_addr, end_addr;
	if (!erase_bounds(base_addr, size, start_addr, end_addr)) {
		printError("Invalid or unsupported flash erase range");
		return -1;
	}
	const bool small = _flash_model && _flash_model->subsector_erase;
	const bool large = !_flash_model || _flash_model->sector_erase;
	const uint32_t block = _flash_model ? _flash_model->sector_size : 0x10000;
	ProgressBar progress("Erasing", end_addr - start_addr, 50, _verbose < 0);
	printf("start addr: %08x, end_addr: %08x\n", start_addr, end_addr);
	for (int addr = start_addr; addr < end_addr;) {
		const bool use_large = large && (uint32_t(addr) % block == 0) &&
				(block <= uint32_t(end_addr - addr));
		if ((!use_large && !small) || write_enable() != 0 ||
				(use_large ? block64_erase(addr) : sector_erase(addr)) != 0 ||
				wait_ready(100000, _flash_model ? _flash_model->erase_timeout_ms : 0) != 0) {
			progress.fail();
			return -1;
		}
		addr += use_large ? block : 0x1000;
		progress.display(addr - start_addr);
	}
	progress.done();
	return 0;
}

int SPIFlash::write_page(int addr, const uint8_t *data, int len)
{
	if (!data || !valid_range(addr, len) || len > 256 - (addr & 0xff))
		return -1;
	uint32_t addr_len;
	uint8_t write_cmd;
	uint32_t i = 0;

	if (addr <= 0xffffff) {
		addr_len = 3;
		write_cmd = FLASH_PP;
	} else {
		addr_len = 4;
		write_cmd = FLASH_4PP;
	}

	uint8_t tx[len+addr_len];

	if (write_cmd == FLASH_4PP)
		tx[i++] = (uint8_t)(0xff & (addr >> 24));
	tx[i++] = (uint8_t)(0xff & (addr >> 16));
	tx[i++] = (uint8_t)(0xff & (addr >>  8));
	tx[i++] = (uint8_t)(0xff & (addr      ));

	memcpy(tx+addr_len, data, len);

	if (write_enable() == -1)
		return -1;

	if (_spi->spi_put(write_cmd, tx, NULL, len+addr_len) != 0)
		return -1;
	return wait_ready(1000, _flash_model ? _flash_model->program_timeout_ms : 0);
}

int SPIFlash::read(int base_addr, uint8_t *data, int len)
{
	if (!data || !valid_range(base_addr, len))
		return -1;
	/* Bound each command by address width, buffer size and transport framing. */
	for (int done = 0; done < len;) {
		const uint32_t address = base_addr + done;
		const uint32_t addr_len = address < 0x1000000 ? 3 : 4;
		const uint8_t read_cmd = addr_len == 3 ? FLASH_READ : FLASH_4READ;
		const uint32_t limit = _spi->max_spi_payload();
		if (limit <= addr_len)
			return -1;
		uint32_t n = std::min<uint32_t>(len - done, 0x100000);
		n = std::min(n, limit - addr_len);
		if (addr_len == 3)
			n = std::min(n, 0x1000000U - address);

		std::vector<uint8_t> tx(n + addr_len, 0);
		std::vector<uint8_t> rx(n + addr_len);
		for (uint32_t i = 0; i < addr_len; ++i)
			tx[i] = (address >> (8 * (addr_len - 1 - i))) & 0xff;
		int ret = _spi->spi_put(read_cmd, tx.data(), rx.data(), n + addr_len);
		if (ret != 0)
			return ret;
		memcpy(data + done, rx.data() + addr_len, n);
		done += n;
	}
	return 0;
}

bool SPIFlash::dump(const std::string &filename, const int &base_addr,
		const int &len, int rd_burst)
{
	if (!valid_range(base_addr, len) || rd_burst < 0)
		return false;
	if (rd_burst == 0)
		rd_burst = len;

	/* segfault with buffer > 1M */
	if (rd_burst > 0x100000)
		rd_burst = 0x100000;

	/* For Micron N25Q with memory > 16MB */
	if (_addr_4b_mode) {
		if (!exit_4Byte_addr_mode()) {
			printError("SpiFlash: failed to exit 4 Byte Address Mode");
			return false;
		}
	}

	std::string data;
	data.resize(rd_burst);

	printInfo("dump flash (May take time)");

	printInfo("Open dump file ", false);
	FILE *fd = fopen(filename.c_str(), "wb");
	if (!fd) {
		printError("FAIL");
		return false;
	} else {
		printSuccess("DONE");
	}

	ProgressBar progress("Read flash ", len, 50, _verbose < 0);
	for (int i = 0; i < len; i += rd_burst) {
		if (rd_burst > len - i)
			rd_burst = len - i;
		if (0 != read(base_addr + i, (uint8_t*)&data[0], rd_burst)) {
			progress.fail();
			printError("Failed to read flash");
			fclose(fd);
			return false;
		}
		if (fwrite(data.c_str(), sizeof(uint8_t), rd_burst, fd) != static_cast<size_t>(rd_burst)) {
			progress.fail();
			printError("Failed to write flash dump");
			fclose(fd);
			return false;
		}
		progress.display(i);
	}

	if (fclose(fd) != 0) {
		progress.fail();
		printError("Failed to close flash dump");
		return false;
	}
	progress.done();

	/* For Micron N25Q with memory > 16MB */
	if (_addr_4b_mode) {
		if (!enter_4Byte_addr_mode()) {
			printError("SpiFlash: failed to enter 4 Byte Address Mode");
			return false;
		}
	}

	return true;
}

bool SPIFlash::prepare_flash(const int base_addr, const int len, const int requested_addr)
{
	if (!valid_range(base_addr, len)) {
		printError("flash overflow");
		return false;
	}
	_must_relock = false;
	/* If flash not already detected: do that here */
	if (_jedec_id == 0) {
		try {
			read_id();
		} catch(std::exception &e) {
			printError(e.what());
			return false;
		}
	}

	/* For Micron N25Q with memory > 16MB */
	if (_addr_4b_mode) {
		if (!exit_4Byte_addr_mode()) {
			printError("SpiFlash: failed to exit 4 Byte Address Mode");
			return false;
		}
	}

	/* check Block Protect Bits (hide WIP/WEN bits) */
	const uint8_t current_status = read_status_reg();
	if (_flash_model && _flash_model->completion_clears_wel && (current_status & 0x01))
		return false;
	_status = current_status & ~0x03;
	if (_verbose > 0)
		display_status_reg(_status);

	/* if known chip */
	if (_flash_model) {
		/* microchip SST26VF032B/64B have global lock set
		 * at powerup. global unlock must be send unconditionally
		 * with or without block protection
		 */
		if (_flash_model->global_lock) {
			if (!global_unlock())
				return false;
		}

		// if device has block protect
		if (_flash_model->bp_len != 0) {
			/* compute protected area */
			int8_t tb = get_tb();
			if (tb == -1)
				return false;
			std::map<std::string, uint32_t> lock_len = bp_to_len(_status, tb);
			printf("%08x %08x %08x %02x\n", base_addr,
					lock_len["start"], lock_len["end"], _status);

			/* if some blocks are locked */
			if (lock_len["start"] != 0 || lock_len["end"] != 0) {
				/* if overlap */
				if (tb == 1) {  // bottom blocks are protected
								// check if start is in protected blocks
					if ((uint32_t)base_addr <= lock_len["end"])
						_must_relock = true;
				} else {  // top blocks
					if (uint32_t(base_addr + len) > lock_len["start"])
						_must_relock = true;
				}
			}
			const uint32_t jedec = _jedec_id >> 8;
			/* ISSI IS25LP032 seems have a bug:
			 * block protection is always in top mode regardless of
			 * the TB bit: if write is not at offset 0 -> force unlock
			 */
			if (jedec == 0x9d6016 && tb == 1 && requested_addr != 0) {
				_unprotect = true;
				_must_relock = true;
			}
			/* ST M25P16 / MX25L6045 have not TB bit:
			 * block protection is always in top mode:
			 * if write is not at offset 0 -> force unlock
			 */
			if (((jedec == 0x202015) || (jedec == 0xC22017))
				&& tb == 1 && requested_addr != 0) {
				_unprotect = true;
				_must_relock = true;
			}
		}
	} else {  // unknown chip: basic test
		printWarn("flash chip unknown: use basic protection detection");
		if (get_bp() != 0)
			_must_relock = true;
	}

	/* if it's needs to unlock... */
	/* Checks if unlock is asked/allowed by the user */
	if (_must_relock) {
		printf("unlock blocks\n");
		if (!_unprotect) {
			printError("Error: block protection is set");
			printError("       can't unlock without --unprotect-flash");
			return false;
		} else  {
			if (disable_protection() != 0)
				return false;
		}
	}

	return true;
}

bool SPIFlash::erase_and_prog(const std::vector<FlashDataSection> &sections, bool full_erase)
{
	if (sections.empty())
		return false;
	uint64_t len = 0;
	int base_addr = 0, flash_len = 0;
	std::vector<std::pair<int, int>> erase_ranges;
	uint64_t first = sections.front().getStartAddr();
	uint64_t last = first;
	for (const FlashDataSection &sec: sections) {
		const uint64_t addr = sec.getStartAddr();
		const uint64_t size = sec.getLength();
		if (!size || addr < last || addr > INT_MAX || size > INT_MAX ||
				addr + size > INT_MAX || !valid_range(addr, size))
			return false;
		last = addr + size;
		len += size;
		if (!full_erase || !_flash_model) {
			int start, end;
			if (!erase_bounds(addr, size, start, end))
				return false;
			/* Merge overlapping/adjacent erase units, not untouched gaps. */
			if (!erase_ranges.empty() && start <= erase_ranges.back().second)
				erase_ranges.back().second = std::max(end, erase_ranges.back().second);
			else
				erase_ranges.emplace_back(start, end);
		}
	}
	if (_flash_model && full_erase) {
		if (_flash_model->capacity() > INT_MAX)
			return false;
		flash_len = _flash_model->capacity();
	} else {
		full_erase = false;
		base_addr = erase_ranges.front().first;
		flash_len = erase_ranges.back().second - base_addr;
	}
	if (!prepare_flash(base_addr, flash_len, full_erase ? 0 : first))
		return false;

	/* instead of sector erase => perform a full flash erase */
	if (full_erase) {
		if (bulk_erase(true, true) != 0)
			return false;
	} else {
		printInfo("Erase Flash: ", false);
		for (const auto &range : erase_ranges)
			if (sectors_erase(range.first, range.second - range.first) != 0)
				return false;
	}

	ProgressBar progress("Writing", len, 50, _verbose < 0);
	uint32_t len_done = 0;
	for (const FlashDataSection &sec: sections) {
		int size = 0;
		/* prepare section write */
		const uint32_t base_addr = sec.getStartAddr(); // start address
		const uint32_t sec_len = sec.getLength(); // section length
		const uint8_t *ptr = sec.getRecord().data(); // data
		for (uint32_t addr = 0; addr < sec_len; addr += size, ptr+=size, len_done+=size) {
			size = std::min(sec_len - addr, 256u - ((base_addr + addr) & 0xff));
			if ((_jedec_id >> 8) == 0xbf258d) {
				size = 1;
			}
			if (write_page(base_addr + addr, ptr, size) == -1)
				return false;
			progress.display(len_done);
		}
	}
	progress.done();

	/* and if required: relock blocks */
	if (_must_relock) {
		if (enable_protection(_status) != 0)
			return false;
		if (_verbose > 0)
			display_status_reg(read_status_reg());
	}

	/* For Micron N25Q re-enter 4Byte addr mode
	 * when required
	 */
	if (_addr_4b_mode) {
		if (!enter_4Byte_addr_mode()) {
			printError("SPIFlash: Failed to enter 4Byte Address mode");
			return false;
		}
	}

	return true;
}

int SPIFlash::erase_and_prog(int base_addr, const uint8_t *data, int len)
{
	int start, end;
	if (!data || !erase_bounds(base_addr, len, start, end) || !prepare_flash(start, end - start, base_addr))
		return -1;

	/* Now we can erase sector and write new data */
	ProgressBar progress("Writing", len, 50, _verbose < 0);
	if (sectors_erase(base_addr, len) == -1)
		return -1;

	const uint8_t *ptr = data;
	int size = 0;
	for (int addr = 0; addr < len; addr += size, ptr+=size) {
		size = std::min(len - addr, 256 - ((base_addr + addr) & 0xff));
		if ((_jedec_id >> 8) == 0xbf258d) {
			size = 1;
		}
		if (write_page(base_addr + addr, ptr, size) == -1)
			return -1;
		progress.display(addr);
	}
	progress.done();

	/* and if required: relock blocks */
	if (_must_relock) {
		if (enable_protection(_status) != 0)
			return -1;
		if (_verbose > 0)
			display_status_reg(read_status_reg());
	}

	/* For Micron N25Q re-enter 4Byte addr mode
	 * when required
	 */
	if (_addr_4b_mode) {
		if (!enter_4Byte_addr_mode()) {
			printError("SPIFlash: Failed to enter 4Byte Address mode");
			return -1;
		}
	}
	return 0;
}

bool SPIFlash::verify(const int &base_addr, const uint8_t *data,
		const int &len, int rd_burst)
{
	if (!data || !valid_range(base_addr, len) || rd_burst < 0)
		return false;
	if (rd_burst == 0) {
		rd_burst = len;
		if (rd_burst > 65536)
			rd_burst = 65536;
	}

	/* For Micron N25Q with memory > 16MB */
	if (_addr_4b_mode) {
		if (!exit_4Byte_addr_mode()) {
			printError("SpiFlash: failed to exit 4 Byte Address Mode");
			return false;
		}
	}

	printInfo("Verifying write (May take time)");

	std::string verify_data;
	verify_data.resize(rd_burst);

	ProgressBar progress("Reading", len, 50, false);
	for (int i = 0; i < len; i += rd_burst) {
		if (rd_burst > len - i)
			rd_burst = len - i;
		if (0 != read(base_addr + i, (uint8_t*)&verify_data[0], rd_burst)) {
			progress.fail();
			printError("Failed to read flash");
			return false;
		}


		for (int ii = 0; ii < rd_burst; ii++) {
			if ((uint8_t)verify_data[ii] != data[i+ii]) {
				progress.fail();
				printError("Verification failed at " +
						std::to_string(base_addr + i + ii));
				return false;
			}
		}
		progress.display(i);
	}

	progress.done();

	/* For Micron N25Q with memory > 16MB */
	if (_addr_4b_mode) {
		if (!enter_4Byte_addr_mode()) {
			printError("SpiFlash: failed to enter 4 Byte Address Mode");
			return false;
		}
	}

	return true;
}

void SPIFlash::reset()
{
	if (_flash_model && !_flash_model->legacy_reset_wakeup)
		return;
	uint8_t data[8];
	memset(data, 0xff, 8);
	_spi->spi_put(0xff, data, NULL, 8);
	_spi->spi_put(FLASH_RSTEN, NULL, NULL, 0);
	_spi->spi_put(FLASH_RST, NULL, NULL, 0);
}

void SPIFlash::read_id()
{
	int len = _flash_model ? _flash_model->id_read_len : 4;
	uint8_t rx[512] = {};
	bool has_edid = false;

	if (_spi->spi_put(0x9F, NULL, rx, len) != 0)
		throw std::runtime_error("Read ID failed");
	_flash_model = NULL;
	_jedec_id = 0;
	for (int i=0; i < 4; i++) {
		_jedec_id = _jedec_id << 8;
		_jedec_id |= (0x00ff & (int)rx[i]);
		if (_verbose > 0)
			printf("%x ", rx[i]);
	}

	/* something wrong with read */
	if ((_jedec_id >> 8) == 0xffffff || (_jedec_id >> 8) == 0xffff || (_jedec_id >> 8) == 0x0000)
		throw std::runtime_error("Read ID failed");

	if (_verbose > 0)
		printf("read %x\n", _jedec_id);
	auto t = flash_list.find(_jedec_id >> 8);
	if (t != flash_list.end()) {
		_flash_model = &(*t).second;
		char content[256];
		snprintf(content, 256, "JEDEC ID: 0x%06x", _jedec_id >> 8);
		printInfo(content);
		snprintf(content, 256, "Detected: %s %s %u units of %u bytes size: %uMb",
				_flash_model->manufacturer.c_str(), _flash_model->model.c_str(),
				_flash_model->nr_sector, _flash_model->sector_size, static_cast<unsigned>(_flash_model->capacity() / 131072));
		printInfo(content);
	} else {
		/* read extended */
		/*if ((_jedec_id & 0xff) != 0) {
			has_edid = true;
			len += (_jedec_id & 0x0ff);
			_spi->spi_put(0x9F, NULL, rx, len);
		}*/

		/* must be 0x20BA1810 ... */

		printf("Detail: \n");
		printf("Jedec ID          : %02x\n", rx[0]);
		printf("memory type       : %02x\n", rx[1]);
		printf("memory capacity   : %02x\n", rx[2]);
		if (has_edid) {
			printf("EDID + CFD length : %02x\n", rx[3]);
			printf("EDID              : %02x%02x\n", rx[5], rx[4]);
			printf("CFD               : ");
			if (_verbose > 0) {
				for (int i = 6; i < len; i++)
					printf("%02x ", rx[i]);
				printf("\n");
			} else {
				printf("\n");
			}
		}
	}
}

void SPIFlash::display_status_reg(uint8_t reg)
{
	const uint16_t dev_id = (_jedec_id >> 16) & 0xffff;
	uint8_t tb, bp;
	if (!_flash_model) {
		tb = (reg >> 5) & 0x01;
		bp = (((reg >> 6) & 0x01) << 3) | ((reg >> 2) & 0x07);
	} else if (_flash_model->bp_len == 0) {
		tb = 0;
		bp = 0;
	} else {
		tb = (reg & _flash_model->tb_offset) ? 1 : 0;
		bp = 0;
		for (int i = 0; i < _flash_model->bp_len; i++)
			if (reg & _flash_model->bp_offset[i])
				bp |= 1 << i;
	}

	// status register
	printf("RDSR : 0x%02x\n", reg);
	if ((_jedec_id >> 8) != 0xBF26) {
		printf("WIP  : %d\n", reg&0x01);
		printf("WEL  : %d\n", (reg>>1)&0x01);
		printf("BP   : %x\n", bp);
		if (dev_id != 0x9d60 && dev_id != 0xc220) {
			printf("TB   : %d\n", tb);
		} else {  // ISSI IS25LP
			printf("QE   : %d\n", ((reg >> 6) & 0x01));
		}
		printf("SRWD : %d\n", ((reg >> 7) & 0x01));
	} else {
		printf("BUSY : %d\n", (reg >> 0) & 0x01);
		printf("WEL  : %d\n", (reg >> 1) & 0x01);
		printf("WSE  : %d\n", (reg >> 2) & 0x01);
		printf("WSP  : %d\n", (reg >> 3) & 0x01);
		printf("WPLD : %d\n", (reg >> 4) & 0x01);
		printf("SEC  : %d\n", (reg >> 5) & 0x01);
		printf("BUSY : %d\n", (reg >> 7) & 0x01);
	}

	/* function and/or configuration register */
	switch (dev_id) {
		case 0x9d60:
			_spi->spi_put(FLASH_RDFR, NULL, &reg, 1);
			printf("\nFunction Register\n");
			printf("RDFR : %02x\n", reg);
			printf("RES  : %d\n", ((reg >> 0) & 0x01));
			printf("TBS  : %d\n", ((reg >> 1) & 0x01));
			printf("PSUS : %d\n", ((reg >> 2) & 0x01));
			printf("ESUS : %d\n", ((reg >> 3) & 0x01));
			printf("IRL  : %x\n", ((reg >> 4) & 0x0f));
			break;
		case 0x0102:
		case 0x0120:
			_spi->spi_put(FLASH_RDCR, NULL, &reg, 1);
			printf("\nConfiguration Register\n");
			printf("RDCR   : %02x\n", reg);
			printf("FREEZE : %d\n", ((reg >> 0) & 0x01));
			printf("QUAD   : %d\n", ((reg >> 1) & 0x01));
			printf("TBPARM : %d\n", ((reg >> 2) & 0x01));
			printf("BPNV   : %d\n", ((reg >> 3) & 0x01));
			printf("TBPROT : %d\n", ((reg >> 5) & 0x01));
			if (dev_id == 0x0120)
				printf("LC     : %d\n", ((reg >> 6) & 0x03));
			break;
		case 0x0160:
			_spi->spi_put(FLASH_RDCR, NULL, &reg, 1);
			printf("\nConfiguration Register\n");
			printf("RDCR    : %02x\n", reg);
			printf("SUS_D   : %d\n", ((reg >> 7) & 0x01));
			printf("CMP_NV  : %d\n", ((reg >> 6) & 0x01));
			printf("LB      : %d\n", ((reg >> 2) & 0x0f));
			printf("QUAD_NV : %d\n", ((reg >> 1) & 0x01));
			printf("SRP1_D  : %d\n", ((reg >> 0) & 0x01));
			break;
		case 0x20BA:
			uint16_t nv_reg;
			_spi->spi_put(FLASH_RDNVCR, NULL, (uint8_t*)&nv_reg, 2);
			printf("\nNonvolatile Configuration Register\n");
			printf("RDNVCR                   : %02x\n", nv_reg);
			printf("Dummy Clock Cycles       : %d\n", ((nv_reg >> 12) & 0x0f));
			printf("XIP mode at power-on/rst : %d\n", ((nv_reg >>  9) & 0x07));
			printf("Output Driver strength   : %d\n", ((nv_reg >>  6) & 0x07));
			/* 5: reserved */
			printf("RST/HLD                  : %d\n", ((nv_reg >> 4) & 0x01));
			printf("QUAD                     : %d\n", ((nv_reg >> 3) & 0x01));
			printf("DUAL                     : %d\n", ((nv_reg >> 2) & 0x01));
			/* 1:0: reserved */
			break;
		case 0xC220:
			_spi->spi_put(MX25L_RDCR, NULL, &reg, 1);
			printf("\nConfiguration Register\n");
			printf("RDCR : %02x\n", reg);
			printf("DC   : %d\n", ((reg >> 6) & 0x03));
			printf("TB   : %d\n", ((reg >> 3) & 0x01));
			printf("ODS  : %d\n", ((reg >> 0) & 0x07));
	}
}

uint8_t SPIFlash::read_status_reg()
{
	uint8_t rx;
	if (_spi->spi_put(FLASH_RDSR, NULL, &rx, 1) != 0)
		throw std::runtime_error("Read status failed");
	return rx;
}

uint16_t SPIFlash::readNonVolatileCfgReg()
{
	uint8_t rx[2];
	_spi->spi_put(FLASH_RDNVCR, NULL, rx, 2);
	if (_verbose > 0)
		printf("Non Volatile %x %x\n", rx[0], rx[1]);
	return (rx[1] << 8) | rx[0];
}

uint16_t SPIFlash::readVolatileCfgReg()
{
	uint8_t rx[2];
	_spi->spi_put(FLASH_RDVCR, NULL, rx, 2);
	if (_verbose > 0)
		printf("Volatile %x %x\n", rx[0], rx[1]);
	return (rx[1] << 8) | rx[0];
}

void SPIFlash::power_up()
{
	if (_flash_model && !_flash_model->legacy_reset_wakeup)
		return;
	_spi->spi_put(FLASH_POWER_UP, NULL, NULL, 0);
}

void SPIFlash::power_down()
{
	if (_flash_model && !_flash_model->legacy_reset_wakeup)
		return;
	_spi->spi_put(FLASH_POWER_DOWN, NULL, NULL, 0);
}

int SPIFlash::write_enable()
{
	const bool strict = _flash_model && _flash_model->completion_clears_wel;
	if (strict && (read_status_reg() & FLASH_RDSR_WIP)) {
		printError("Flash is busy; write-enable refused");
		return -1;
	}
	if (_spi->spi_put(FLASH_WREN, NULL, NULL, 0) != 0)
		return -1;
	/* wait WEL */
	if (wait_status(strict ? FLASH_RDSR_WIP | FLASH_RDSR_WEL : FLASH_RDSR_WEL,
			FLASH_RDSR_WEL, 1000, _flash_model ? _flash_model->status_timeout_ms : 0) != 0) {
		printf("write en: Error\n");
		return -1;
	}

	return 0;
}

int SPIFlash::write_disable()
{
	if (_spi->spi_put(FLASH_WRDIS, NULL, NULL, 0) != 0)
		return -1;
	/* wait ! WEL */
	int ret = wait_status(FLASH_RDSR_WEL, 0, 1000, _flash_model ? _flash_model->status_timeout_ms : 0);
	if (ret == -1)
		printf("write disable: Error\n");
	else if (_verbose > 0)
		printf("write disable: Success\n");
	return ret;
}

int SPIFlash::disable_protection()
{
	// nothing to do
	if (_flash_model && _flash_model->bp_len == 0)
		return 0;
	uint8_t data = read_status_reg();

	/* only set to 0 bp bits */
	uint8_t mask = get_bp_mask();
	data &= ~mask;
	if (_flash_model && _flash_model->status_preserve_mask)
		data &= _flash_model->status_preserve_mask;

	if (write_enable() == -1)
		return -1;
	if (_spi->spi_put(FLASH_WRSR, &data, NULL, 1) != 0 ||
			wait_status(0xff, data, 1000, _flash_model ? _flash_model->status_timeout_ms : 0) != 0)
		return -1;

	/* read status */
	if (read_status_reg() != data) {
		std::cout << "disable protection failed" << std::endl;
		return -1;
	}

	return 0;
}

/* write protect code to status register
 * no check for TB
 */
int SPIFlash::enable_protection(uint8_t protect_code)
{
	// known device but no bp
	if (_flash_model && _flash_model->bp_len == 0) {
		printWarn("device has no block protection");
		return -1;
	}

	/* Preserve hardware status-protect bits on devices with an explicit
	 * preserve mask; the generic BP interface must not change them. */
	if (_flash_model && _flash_model->status_preserve_mask)
		protect_code = (protect_code & get_bp_mask()) |
				(read_status_reg() & _flash_model->status_preserve_mask);

	/* enable write (required to access WRSR) */
	if (write_enable() == -1) {
		printError("Error: can't enable write");
		return -1;
	}

	/* write status register and wait until Flash idle */
	if (_spi->spi_put(FLASH_WRSR, &protect_code, NULL, 1) != 0 ||
			wait_status(0xff, protect_code, 1000, _flash_model ? _flash_model->status_timeout_ms : 0) != 0) {
		printError("Error: enable protection failed\n");
		return -1;
	}

	/* check status register update */
	if (read_status_reg() != protect_code) {
		printError("disable protection failed");
		return -1;
	}
	if (_verbose > 0)
		display_status_reg(read_status_reg());

	return 0;
}

int SPIFlash::enable_protection(uint32_t length)
{
	/* flash device is not listed: can't know BPx position, nor
	 * TB offset, nor TB non-volatile vs OTP */
	if (!_flash_model) {
		printError("unknown spi flash model: can't lock sectors");
		return -1;
	}

	// if device has no block protect
	if (_flash_model->bp_len == 0 || length > _flash_model->capacity()) {
		printWarn("device has no block protection or requested length exceeds capacity");
		return -1;
	}

	/* keep existing STATR by reading register
	 * and applying mask
	 */
	uint8_t mask = get_bp_mask();
	uint8_t tmp = read_status_reg();
	tmp &= ~mask;

	/* convert number of sectors to bp[3:0] mask */
	uint8_t bp;
	try {
		bp = tmp | len_to_bp(length);
	} catch (const std::runtime_error &e) {
		printError(e.what());
		return -1;
	}

	/* TB bit is OTP: this modification can't be revert!
	 * check if tb is already set and if not warn
	 * current (temporary) policy: do nothing
	 */
	if (_flash_model->tb_otp && _flash_model->tb_register != NONER) {
		uint8_t tb = get_tb();
		/* check if TB is set */
		if (tb == 0) {
			std::string confirm{};
			printError("TOP/BOTTOM bit is OTP: changing this bit is irreversible");
			printError("Please confirm modification y/n");
			std::cin >> confirm;

			if (confirm != "y")
				return -1;
		}
	}

	/* spansion devices have only one instruction to write
	 * both status register and configuration register
	 * we have to write 2 bytes:
	 * 0: status register
	 * 1: configuration register
	 */
	if ((_jedec_id >> 8) == 0x010216) {
		int ret = 0;
		uint8_t status;
		_spi->spi_put(FLASH_RDCR, NULL, &status, 1);
		uint8_t cfg[2] = {bp, status};
		cfg[1] |= _flash_model->tb_offset;
		_spi->spi_put(FLASH_WRSR, cfg, NULL, 2);
		if (_spi->spi_wait(FLASH_RDSR, 0x03, 0, 1000) < 0) {
			printError("Error: enable protection failed\n");
			return -1;
		}

		return ret;
	}

	/* if TB is located in status register -> set to 1 */
	if (_flash_model->tb_register == STATR)
		bp |= _flash_model->tb_offset;

	/* update status register */
	int ret = enable_protection(bp);

	/* No TB available -> nothing to do */
	if (_flash_model->tb_register == NONER)
		return ret;

	/* tb is in different register */
	if (_flash_model->tb_register != STATR) {
		if (ret == -1)  // check if enable_protection has failed
			return ret;
		/* update register */
		uint8_t reg_wr, reg_rd, val;
		if (_flash_model->tb_register == FUNCR) {
			val = _flash_model->tb_offset;
			reg_wr = FLASH_WRFR;
			reg_rd = FLASH_RDFR;
		} else {
			printError("Unknown TOP/BOTTOM register");
			return -1;
		}

		/* write status register and wait until Flash idle */
		if (write_enable() != 0) {
			printError("Error: failed to enable write");
			return -1;
		}
		_spi->spi_put(reg_wr, &val, NULL, 1);
		if (_spi->spi_wait(FLASH_RDSR, 0x03, 0, 1000) < 0) {
			printError("Error: enable protection failed\n");
			return -1;
		}
		uint8_t rd_val;
		_spi->spi_put(reg_rd, NULL, &rd_val, 1);
		if ((rd_val & val) == 0) {
			printError("failed to update TB bit");
			return -1;
		}
	}

	return ret;
}

bool SPIFlash::set_quad_bit(bool set_quad)
{
	uint8_t reg_wr, reg_rd; // read/write registers code.
	uint16_t reg_val = 0; // set to 0: avoid random when 8bits are read.
	uint32_t nb_rd_byte = 1; // read bytes len (may differ from Flash models).
	uint32_t nb_wr_byte = 1; // write bytes len.
	uint16_t quad_bit = 0; // quad_mask copy when bit must be set.

	if (!_flash_model) {
		printError("spiFlash Error: can't configure Quad mode on unknown SPI Flash");
		return false;
	}

	if (_flash_model->quad_mask == 0 || _flash_model->quad_register == NONER) {
		printError("spiFlash Error: SPI Flash has no Quad bit (or spiFlashdb must be updated)");
		return false;
	}

	switch (_flash_model->quad_register) {
		case STATR:
			reg_rd = FLASH_RDSR;
			reg_wr = FLASH_WRSR;
			break;
		case NVCONFR:
			reg_rd = FLASH_RDNVCR;
			reg_wr = FLASH_WRNVCR;
			nb_rd_byte = nb_wr_byte = 2;
			break;
		case CONFR:
			reg_rd = FLASH_RDCR;
			reg_wr = FLASH_WRSR;
			nb_wr_byte = 2;
			break;
		default:
			printError("spiFlash Error: Unsupported register for Quad Enable bit configuration");
			return false;
	}

	/* Read current register value */
	_spi->spi_put(reg_rd, NULL, (uint8_t *)&reg_val, nb_rd_byte);
	reg_val &= ~_flash_model->quad_mask; // mask quad bit

	/* Micron: enable 0, disable 1 */
	if (_jedec_id == 0x20BA)
		set_quad = !set_quad;
	if (set_quad) // set quad_bit when required
		quad_bit = _flash_model->quad_mask;

	/* update Quad bit */
	reg_val |= quad_bit;

	/* enable write access */
	if (write_enable() != 0) {
		printError("SPIFlash Error: failed to enable write");
		return false;
	}

	/* Configuration register has no dedicated write instruction
	 * -> a 16bits sequence must be sent to status register
	 */
	switch (_flash_model->quad_register) {
		case CONFR:
			reg_val = ((reg_val & 0xff) << 8) | read_status_reg();
			break;
		default: /* -Wswitch */
			break;
	}

	/* Write register with the updated value */
	_spi->spi_put(reg_wr, (uint8_t *)&reg_val, NULL, nb_wr_byte);

	/* Wait for completion */
	if (_spi->spi_wait(FLASH_RDSR, FLASH_RDSR_WIP, 0x00, 10000) != 0) {
		printError("SPIFlash Error: failed to disable write");
		return false;
	}

	/* Check if register is correctly updated */
	reg_val = 0; // 16 bits but only LSB may be updated
	_spi->spi_put(reg_rd, NULL, (uint8_t *)&reg_val, nb_rd_byte);

	if ((reg_val & _flash_model->quad_mask) != quad_bit) {
		printf("%04x %04x %04x\n", reg_val, reg_val & _flash_model->quad_mask, quad_bit);
		printError("SPIFlash Error: failed to update Quad bit");
		return false;
	}
	return true;
}

/* retrieve TB (Top/Bottom) bit from register */
int8_t SPIFlash::get_tb()
{
	uint8_t status;
	/* read TB: not always in status register */
	switch (_flash_model->tb_register) {
	case STATR:  // status register
		status = read_status_reg();
		break;
	case FUNCR:  // function register
		if (_spi->spi_put(FLASH_RDFR, NULL, &status, 1) != 0)
			return -1;
		break;
	case CONFR:  // function register
		if (_spi->spi_put((_jedec_id >> 8) == 0xC220 ? MX25L_RDCR : FLASH_RDCR,
				NULL, &status, 1) != 0)
			return -1;
		break;
	case NONER:  // no TB bit
		return 0;
		break;
	default:  // unknown
		printError("Unknown Top/Bottom register");
		return -1;
	}

	return (status & _flash_model->tb_offset) ? 1 : 0;
}

/* read status register and extract bp area */
uint8_t SPIFlash::get_bp()
{
	uint8_t status = read_status_reg();
	return (status & get_bp_mask());
}

/* convert bp area (status register) to len in byte */
std::map<std::string, uint32_t> SPIFlash::bp_to_len(uint8_t bp, uint8_t tb)
{
	std::map<std::string, uint32_t> protect_area;
	protect_area["start"] = 0;
	protect_area["end"] = 0;
	/* 0 -> no block protected */
	if (bp == 0)
		return protect_area;

	/* reconstruct code based on each BPx bit */
	uint8_t tmp = 0;
	for (int i = 0; i < 4; i++)
		if ((bp & _flash_model->bp_offset[i]))
			tmp |= (1 << i);
	/* 0 -> no block protected */
	if (tmp == 0)
		return protect_area;
	/* bp code is 2^(bp-1) blocks */
	const uint64_t units = uint64_t(1) << (tmp-1);
	const uint32_t len = std::min(units * _flash_model->protection_unit, _flash_model->capacity());
	if (tb == 1) {
		protect_area["start"] = 0;
		protect_area["end"] = len - 1;
	} else {
		protect_area["end"] = _flash_model->capacity() - 1;
		protect_area["start"] = (protect_area["end"] + 1) - len;
	}

	return protect_area;
}

/* convert len (in byte) to bp (block protection) */
uint8_t SPIFlash::len_to_bp(uint32_t len)
{
	/* 0 -> no block to protect */
	if (len == 0)
		return 0;

	/* Protection granularity is independent of erase size. */
	const uint32_t unit = _flash_model->protection_unit;
	if (!unit || len > _flash_model->capacity())
		throw std::runtime_error("Invalid protection length");
	uint64_t covered = unit;
	uint8_t bp = 1;
	while (covered < len) {
		covered *= 2;
		++bp;
	}
	if (bp >= (1u << _flash_model->bp_len))
		throw std::runtime_error("Protection length not representable");
	/* reconstruct code based on each BPx bit */
	uint8_t tmp = 0;
	for (int i = 0; i < 4; i++)
		if (bp & (1 << i))
			tmp |= _flash_model->bp_offset[i];

	return tmp;
}

/* return bitmask (default for unknown device)
 * or based on bp_offset (see spiFlashdb)
 */
uint8_t SPIFlash::get_bp_mask()
{
	if (!_flash_model)
		return 0x1C;

	uint8_t mask = 0;
	for (int i = 0; i < _flash_model->bp_len; i++)
		mask |= _flash_model->bp_offset[i];
	return mask;
}

/* microchip SST26VF032B has a dedicated register
 * to read sectors (un)lock status and another one to unlock
 * sectors
 */

bool SPIFlash::global_unlock()
{
	if (write_enable() != 0)
		return false;
	_spi->spi_put(FLASH_ULBPR, NULL, NULL, 0);

	if (_spi->spi_wait(FLASH_RDSR, 0xff, 0, 1000) < 0)
		return false;

	/* check if all sectors are unlocked */
	uint8_t rx2[10];
	_spi->spi_put(FLASH_RBPR, NULL, rx2, 10);
	printf("Non Volatile\n");
	for (int i = 0; i < 10; i++) {
		if (rx2[i] != 0)
			return false;
	}
	return true;
}

bool SPIFlash::enter_4Byte_addr_mode()
{
	if (_flash_model && _flash_model->capacity() <= 0x1000000)
		return false;
	if (write_enable() != 0)
		return false;
	return _spi->spi_put(EN4BYTEADDR, NULL, NULL, 0) == 0;
}

bool SPIFlash::exit_4Byte_addr_mode()
{
	if (_flash_model && _flash_model->capacity() <= 0x1000000)
		return false;
	if (write_enable() != 0)
		return false;
	return _spi->spi_put(EX4BYTEADDR, NULL, NULL, 0) == 0;
}
