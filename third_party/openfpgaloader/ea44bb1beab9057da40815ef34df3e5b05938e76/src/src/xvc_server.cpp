// SPDX-License-Identifier: Apache-2.0
/*
 * Copyright (C) 2022 Gwenhael Goavec-Merou <gwenhael.goavec-merou@trabucayre.com>
 */

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <arpa/inet.h>
#include <sys/socket.h>
#include <errno.h>
#include <netinet/tcp.h>
#include <unistd.h>
#endif

#ifdef interface
#undef interface
#endif

#include "xvc_server.hpp"

#include <chrono>
#include <cstring>
#include <stdexcept>

#include "ftdiJtagMPSSE.hpp"
#ifdef ENABLE_XILINX_PLATFORM_CABLE_USB
#include "xilinxPlatformCableUSB.hpp"
#endif
#ifdef ENABLE_LIBGPIOD
#include "libgpiodJtagBitbang.hpp"
#endif
#include "cable.hpp"
#include "display.hpp"

#ifndef _WIN32
#define SOCKET_ERROR   (-1)
#define INVALID_SOCKET (-1)
#endif

XVC_server::XVC_server(int port, const cable_t & cable,
	const jtag_pins_conf_t * pin_conf, std::string dev,
	const std::string & serial, uint32_t clkHZ, int8_t verbose,
	const std::string & ip_adr, const bool invert_read_edge,
	const std::string & firmware_path):_verbose(verbose > 1),
			_jtag(NULL), _port(port), _ip_adr(ip_adr), _xpcu(cable.type == MODE_XPCU),
			_sock(INVALID_SOCKET),
			_winsock_started(false),
			_is_stopped(false), _must_stop(false),
			_vector_bits(_xpcu ? 8192 : 1048576),
			_buffer_size(2 * ((_vector_bits + 7) / 8)), _state(Jtag::RUN_TEST_IDLE)
{
	(void)pin_conf;
	(void)firmware_path;
	if (_xpcu && (_ip_adr != "127.0.0.1" || clkHZ != 750000))
		throw std::runtime_error("XPCU XVC qualification requires loopback and 750 kHz");
	switch (cable.type) {
#ifdef ENABLE_XILINX_PLATFORM_CABLE_USB
	case MODE_XPCU:
		_jtag = new XilinxPlatformCableUSB(cable.vid, cable.pid, clkHZ, firmware_path, verbose);
		break;
#endif
	case MODE_FTDI_SERIAL:
		_jtag = new FtdiJtagMPSSE(cable, dev, serial, clkHZ,
					  invert_read_edge, _verbose);
		break;
#ifdef ENABLE_LIBGPIOD
	case MODE_LIBGPIOD_BITBANG:
		_jtag = new LibgpiodJtagBitbang(pin_conf, dev, clkHZ, verbose);
		break;
#endif
#if 0
	case MODE_ANLOGICCABLE:
		_jtag = new AnlogicCable(clkHZ);
		break;
	case MODE_FTDI_BITBANG:
		if (pin_conf == NULL)
			throw std::exception();
		_jtag =
			new FtdiJtagBitBang(cable.config, pin_conf, dev, serial,
					clkHZ, _verbose);
		break;
	case MODE_CH552_JTAG:
		_jtag =
			new CH552_jtag(cable.config, dev, serial, clkHZ, _verbose);
		break;
	case MODE_DIRTYJTAG:
		_jtag = new DirtyJtag(clkHZ, _verbose, cable.vid, cable.pid);
		break;
	case MODE_JLINK:
		_jtag = new Jlink(clkHZ, _verbose);
		break;
	case MODE_USBBLASTER:
		_jtag = new UsbBlaster(cable.config.vid, cable.config.pid,
					   firmware_path, _verbose);
		break;
#ifdef ENABLE_CMSISDAP
	case MODE_CMSISDAP:
		_jtag =
			new CmsisDAP(cable.config.vid, cable.config.pid, _verbose);
		break;
#endif
#endif
	default:
		std::cerr << "Jtag: unknown cable type" << std::endl;
		throw std::exception();
	}

	_tmstdi = (unsigned char *)malloc(sizeof(unsigned char) * _buffer_size);
	_result = (unsigned char *)malloc(sizeof(unsigned char) * (_buffer_size / 2));
	if (!_tmstdi || !_result) {
		free(_tmstdi);
		free(_result);
		delete _jtag;
		throw std::runtime_error("XVC buffer allocation failed");
	}
}

XVC_server::~XVC_server()
{
	close_connection();
	if (_jtag)
		delete _jtag;
	free(_tmstdi);
	free(_result);
}

bool XVC_server::open_connection()
{
	struct sockaddr_in sock_addr = {};
	sock_addr.sin_family = AF_INET;
	sock_addr.sin_port = htons(_port);
	if (inet_pton(AF_INET, _ip_adr.c_str(), &sock_addr.sin_addr) != 1) {
		printError("Invalid XVC bind address");
		return false;
	}
#ifdef _WIN32
	WSADATA wsa_data;
	if (WSAStartup(MAKEWORD(2, 2), &wsa_data) != 0) {
		printError("Winsock initialization error");
		return false;
	}
	_winsock_started = true;
#endif

	_sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
	if (_sock == INVALID_SOCKET) {
		printError("Socket creation error");
		return false;
	}

	int i = 1;
	setsockopt(_sock, SOL_SOCKET, SO_REUSEADDR,
		reinterpret_cast<const char *>(&i), sizeof i);

	if (::bind(_sock, (struct sockaddr*) &sock_addr, sizeof(sock_addr)) < 0) {
		printError("Socket bind error");
		close_connection();
		return false;
	}

	if (listen(_sock, 1) < 0) {
		printError("Socket listen error");
		close_connection();
		return false;
	}

	char mess[512];
	snprintf(mess, sizeof(mess),
		"INFO: To connect to this xvcServer instance, use: TCP:%s:%d\n\n",
		_ip_adr.c_str(), _port);
	printInfo(mess);

	return true;
}

bool XVC_server::close_connection()
{
	if (_sock != INVALID_SOCKET) {
#ifdef _WIN32
		closesocket(static_cast<SOCKET>(_sock));
#else
		close(_sock);
#endif
		_sock = INVALID_SOCKET;
	}
#ifdef _WIN32
	if (_winsock_started) {
		WSACleanup();
		_winsock_started = false;
	}
#endif
	return true;
}

// The cable is one physical TAP. Admit at most one client and never
// interleave its clock vectors with a second connection.
static void close_client(xvc_server_socket_t fd)
{
#ifdef _WIN32
	closesocket(static_cast<SOCKET>(fd));
#else
	close(fd);
#endif
}

static bool send_response(xvc_server_socket_t fd, const void *data, size_t len)
{
	const char *p = static_cast<const char *>(data);
	while (len) {
		const auto n = send(fd, p, len,
#ifdef MSG_NOSIGNAL
			MSG_NOSIGNAL
#else
			0
#endif
		);
		if (n <= 0) return false;
		p += n;
		len -= n;
	}
	return true;
}

void XVC_server::thread_listen()
{
	xvc_server_socket_t client = INVALID_SOCKET;
	try {
#ifndef _WIN32
		if (_sock >= FD_SETSIZE) throw std::runtime_error("XVC listener fd out of range");
#endif
		while (!_must_stop) {
			fd_set ready;
			FD_ZERO(&ready);
			FD_SET(_sock, &ready);
			if (client != INVALID_SOCKET) FD_SET(client, &ready);
			const auto maxfd = client != INVALID_SOCKET && client > _sock ? client : _sock;
			struct timeval tv = {0, 250000};
			const int n = select(maxfd + 1, &ready, nullptr, nullptr, &tv);
			if (n < 0) throw std::runtime_error("XVC select failed");
			if (!n || _must_stop) continue;
			// Process a departed client before admitting its replacement.
			if (client != INVALID_SOCKET && FD_ISSET(client, &ready)) {
				const int ret = handle_data(client);
				if (ret) {
					close_client(client);
					client = INVALID_SOCKET;
					if (ret == 4) throw std::runtime_error("XVC backend transfer failed");
				}
			}
			if (FD_ISSET(_sock, &ready)) {
				const auto fd = accept(_sock, nullptr, nullptr);
				if (fd == INVALID_SOCKET) throw std::runtime_error("XVC accept failed");
				if (client != INVALID_SOCKET
#ifndef _WIN32
					|| fd >= FD_SETSIZE
#endif
				) {
					close_client(fd);
					continue;
				}
				client = fd;
#ifdef _WIN32
				DWORD timeout = 2000;
#else
				struct timeval timeout = {2, 0};
#endif
				int flag = 1;
				if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO,
					reinterpret_cast<const char *>(&timeout), sizeof(timeout)) != 0 ||
					setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO,
					reinterpret_cast<const char *>(&timeout), sizeof(timeout)) != 0 ||
					setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
					reinterpret_cast<const char *>(&flag), sizeof(flag)) != 0)
					throw std::runtime_error("XVC client socket setup failed");
				printInfo("XVC client connected");
			}
		}
	} catch (const std::exception &e) {
		printError(std::string("XVC server: ") + e.what());
		_thread_failed = true;
	}
	if (client != INVALID_SOCKET) close_client(client);
	_is_stopped = true;
}

bool XVC_server::listen_loop()
{
	_is_stopped = false;
	_must_stop = false;
	_thread_failed = false;
	_thread = new std::thread(&XVC_server::thread_listen, this);
	printInfo("Press to quit");
#ifdef _WIN32
	getchar();
#else
	// Also return when the cable fails, even if no newline is available.
	while (!_is_stopped) {
		fd_set input;
		FD_ZERO(&input);
		FD_SET(STDIN_FILENO, &input);
		struct timeval tv = {0, 250000};
		const int n = select(STDIN_FILENO + 1, &input, nullptr, nullptr, &tv);
		if (n < 0) { _thread_failed = true; break; }
		if (n > 0) { getchar(); break; }
	}
#endif
	_must_stop = true;
	_thread->join();
	delete _thread;
	close_connection();
	return !_thread_failed;
}

int XVC_server::sread(xvc_server_socket_t fd, void *target, int len)
{
	unsigned char *t = (unsigned char *)target;
	const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
	while (len) {
		if (_must_stop || std::chrono::steady_clock::now() >= deadline) return 3;
		int r =
#ifdef _WIN32
			recv(static_cast<SOCKET>(fd), reinterpret_cast<char *>(t), len, 0);
#else
			read(fd, t, len);
#endif
		if (r == 0){  // connection closed
			return 2;
		} else if (r < 0) {
			char err[256];
#ifdef _WIN32
			snprintf(err, 256, "Read error (%d) WSA error %d\n", r,
				WSAGetLastError());
#else
			snprintf(err, 256, "Read error (%d) %d %s\n", r,
				errno, strerror(errno));
#endif
			printError(err);
			return 3;
		}

		t += r;
		len -= r;
	}
	return 1;
}

int XVC_server::handle_data(xvc_server_socket_t fd)
{
	char xvcInfo[32];
	int ret;

	do {
		char cmd[16];
		memset(cmd, 0, 16);

		if ((ret = sread(fd, cmd, 2)) != 1) {
			return ret;
		}

		/* getinfo */
		if (memcmp(cmd, "ge", 2) == 0) {
			if ((ret = sread(fd, cmd, 6)) != 1)
				return ret;
			if (memcmp(cmd, "tinfo:", 6) != 0) return 1;
			snprintf(xvcInfo, sizeof(xvcInfo),
				"xvcServer_v1.0:%u\n", _vector_bits);
			if (!send_response(fd, xvcInfo, strlen(xvcInfo))) {
				perror("write");
				return 1;
			}
			if (_verbose) {
				printInfo(std::to_string((int)time(NULL)) +
							" : Received command: 'getinfo'");
				printInfo("\t Replied with " + std::string(xvcInfo));
			}
			break;
		/* settck */
		} else if (memcmp(cmd, "se", 2) == 0) {
			if ((ret = sread(fd, cmd, 9)) != 1)
				return ret;
			if (memcmp(cmd, "ttck:", 5) != 0) return 1;
			memcpy(_result, cmd + 5, 4);
			uint32_t clk_period =
				(static_cast<uint32_t>(_result[0]) <<  0) |
				(static_cast<uint32_t>(_result[1]) <<  8) |
				(static_cast<uint32_t>(_result[2]) << 16) |
				(static_cast<uint32_t>(_result[3]) << 24);

			if (clk_period == 0 || (_xpcu && clk_period > 1334)) return 1;
			const int actual = _jtag->setClkFreq(_xpcu ? 750000 : 1000000000u / clk_period);
			if (actual < 0 || (_xpcu && actual != 750000)) return 4;
			if (_xpcu) clk_period = (1000000000u + actual - 1) / actual;
			for (unsigned i = 0; i < 4; ++i) _result[i] = (clk_period >> (8*i)) & 255;
			if (!send_response(fd, _result, 4)) return 1;

			if (_verbose) {
				printInfo(std::to_string((int)time(NULL)) +
						" : Received command: 'settck'");
				printf("\t Replied with '%.*s'\n\n", 4,
					   cmd + 5);
			}
			break;
		} else if (memcmp(cmd, "de", 2) == 0) {	 // DEBUG CODE
			if ((ret = sread(fd, cmd, 3)) != 1)
				return ret;
			printf("%u : Received command: 'debug'\n",
				   (int)time(NULL));
			break;
		} else if (memcmp(cmd, "of", 2) == 0) {	 // DEBUG CODE
			if ((ret = sread(fd, cmd, 1)) != 1)
				return ret;
			printf("%u : Received command: 'off'\n",
				   (int)time(NULL));
			break;
		} else if (memcmp(cmd, "sh", 2) == 0) {
			if ((ret = sread(fd, cmd, 4)) != 1)
				return ret;
			if (memcmp(cmd, "ift:", 4) != 0) return 1;
			if (_verbose) {
				printInfo(std::to_string((int)time(NULL)) +
						" : Received command: 'shift'");
			}
		} else {
			printError("invalid cmd '" + std::string(cmd) + "'");
			return 1;
		}

		/* Handling for -> "shift:<num bits><tms vector><tdi vector>" */
		uint32_t len, nr_bytes;
		uint8_t length[4];
		/* 1. len */
		if ((ret = sread(fd, length, 4)) != 1) {
			printError("reading length failed");
			return ret;
		}

		len = 0;
		for (unsigned i = 0; i < 4; ++i) len |= uint32_t(length[i]) << (8*i);
		if (!len || len > _vector_bits) return 1;
		/* 2. convert len (in bits) to nr_bytes (in bytes) */
		nr_bytes = (len + 7) / 8;
		/* check buffer size */
		if (nr_bytes * 2 > _buffer_size) {
			printError("buffer size exceeded");
			return 1;
		}

		/* 3. receive 2 x nr_bytes (TMS + TDI) */
		if ((ret = sread(fd, _tmstdi, nr_bytes * 2)) != 1) {
			printError("reading data failed");
			return ret;
		}
		memset(_result, 0, nr_bytes);

		if (_verbose) {
			printInfo("\tNumber of Bits  : " + std::to_string(len));
			printInfo("\tNumber of Bytes : " + std::to_string(nr_bytes));
			printInfo("\n");
		}

		// Due to a weird bug(??) xilinx impacts goes through another
		// "capture_ir"/"capture_dr" cycle after reading IR/DR which
		// unfortunately sets IR to the read-out IR value.
		// Just ignore these transactions.
		// ref: https://github.com/tmbinc/xvcd/blob/ftdi/src/xvcd.c#L265
		if (_xpcu || !((_state == Jtag::EXIT1_IR && len == 5 && _tmstdi[0] == 0x17) ||
				(_state == Jtag::EXIT1_DR && len == 4 && _tmstdi[0] == 0x6b))) {
			// update state using tms sequence
			set_state(_tmstdi, len);
			if (!_jtag->writeTMSTDI(_tmstdi, _tmstdi + nr_bytes, _result, len))
				return 4;
		}

		/* send received TDO sequence */
		if (!send_response(fd, _result, nr_bytes)) {
			printError("write");
			return 1;
		}
	} while (1);
	return 0;
}

/* loops over tms_seq, extracts bit by bit values and update
 * jtag "virtual" state accordingly.
 */
Jtag::tapState_t XVC_server::set_state(const uint8_t *tms_seq, uint32_t len)
{
	for (uint32_t i = 0; i < len; i++) {
		uint8_t tms = !!(tms_seq[i >> 3] & (1 << (i & 0x07)));
		switch (_state) {
			case Jtag::TEST_LOGIC_RESET:
				_state = (tms) ? Jtag::TEST_LOGIC_RESET : Jtag::RUN_TEST_IDLE;
				break;
			case Jtag::RUN_TEST_IDLE:
				_state = (tms) ? Jtag::SELECT_DR_SCAN : Jtag::RUN_TEST_IDLE;
				break;
			case Jtag::SELECT_DR_SCAN:
				_state = (tms) ? Jtag::SELECT_IR_SCAN: Jtag::CAPTURE_DR;
				break;
			case Jtag::CAPTURE_DR:
				_state = (tms) ? Jtag::EXIT1_DR : Jtag::SHIFT_DR;
				break;
			case Jtag::SHIFT_DR:
				_state = (tms) ? Jtag::EXIT1_DR : Jtag::SHIFT_DR;
				break;
			case Jtag::EXIT1_DR:
				_state = (tms) ? Jtag::UPDATE_DR : Jtag::PAUSE_DR;
				break;
			case Jtag::PAUSE_DR:
				_state = (tms) ? Jtag::EXIT2_DR : Jtag::PAUSE_DR;
				break;
			case Jtag::EXIT2_DR:
				_state = (tms) ? Jtag::UPDATE_DR : Jtag::SHIFT_DR;
				break;
			case Jtag::UPDATE_DR:
			case Jtag::UPDATE_IR:
				_state = (tms) ? Jtag::SELECT_DR_SCAN : Jtag::RUN_TEST_IDLE;
				break;

			case Jtag::SELECT_IR_SCAN:
				_state = (tms) ? Jtag::TEST_LOGIC_RESET : Jtag::CAPTURE_IR;
				break;
			case Jtag::CAPTURE_IR:
				_state = (tms) ? Jtag::EXIT1_IR : Jtag::SHIFT_IR;
				break;
			case Jtag::SHIFT_IR:
				_state = (tms) ? Jtag::EXIT1_IR : Jtag::SHIFT_IR;
				break;
			case Jtag::EXIT1_IR:
				_state = (tms) ? Jtag::UPDATE_IR : Jtag::PAUSE_IR;
				break;
			case Jtag::PAUSE_IR:
				_state = (tms) ? Jtag::EXIT2_IR : Jtag::PAUSE_IR;
				break;
			case Jtag::EXIT2_IR:
				_state = (tms) ? Jtag::UPDATE_IR : Jtag::SHIFT_IR;
				break;
			default:
				/* pass */
				break;
		}
	}

	return _state;
}
