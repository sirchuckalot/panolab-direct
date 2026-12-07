// SPDX-License-Identifier: GPL-3.0-or-later
// Offline A6 wire-format checks of the production XPCU backend.
// Fake FX2 methods intentionally replace all USB I/O.
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <vector>
#include "xilinxPlatformCableUSB.hpp"

static unsigned wire_count, packets;
enum class Fault { none, control, write_error, write_short, read_error, read_short };
static Fault fault = Fault::none;
static std::vector<unsigned> tdi_bits, tms_bits, sampled;
static std::vector<uint8_t> response;
#ifdef OFL_FAKE_NATIVE
// Minimal independent IDCODE-only TAP for native XVC server/client testing.
static unsigned tap_state=0;
static uint32_t tap_dr=0;
static unsigned tap_step(unsigned tms, unsigned tdi) {
    static constexpr unsigned next[16][2]={{1,0},{1,2},{3,9},{4,5},{4,5},{6,8},{6,7},{4,8},{1,2},{10,0},{11,12},{11,12},{13,15},{13,14},{11,15},{1,2}};
    unsigned tdo=0;
    if (tap_state==3) tap_dr=0x3401d093;
    if (tap_state==4) { tdo=tap_dr&1; tap_dr=(tap_dr>>1)|(tdi<<31); }
    tap_state=next[tap_state][tms];
    return tdo;
}
#endif

FX2_ll::FX2_ll(uint16_t, uint16_t, uint16_t, uint16_t, const std::string &) {}
FX2_ll::~FX2_ll() {}
bool FX2_ll::set_interface_alt_setting(int, int) { return true; }
int FX2_ll::write_ctrl(uint8_t req, uint16_t value, uint8_t *, uint16_t, uint16_t index) {
    assert(req == 0xb0);
    if (value == 0xa6) {
        assert(index > 0 && index <= 8191 && index % 4 != 0);
        wire_count = index;
        ++packets;
        if (fault == Fault::control) return 0;
#ifdef OFL_FAKE_NATIVE
        if (std::getenv("OFL_FAKE_XVC_FAULT")) return 0;
#endif
    }
    return 1;
}
int FX2_ll::read_ctrl(uint8_t, uint16_t, uint8_t *buf, uint16_t len, uint16_t) {
    std::memset(buf, 0, len);
    return 1;
}
int FX2_ll::write(uint8_t ep, uint8_t *buf, uint16_t len) {
    assert(ep == 2 && len == ((wire_count+3)/4)*2);
    if (fault == Fault::write_error) return -1;
    if (fault == Fault::write_short) return len-1;
    sampled.clear();
    for (unsigned i=0; i < len*2u; ++i) {
        unsigned j=(i/4)*2, b=i%4;
        unsigned tdi=(buf[j]>>b)&1, tms=(buf[j]>>(b+4))&1;
        unsigned clk=(buf[j+1]>>b)&1, rd=(buf[j+1]>>(b+4))&1;
        if (i >= wire_count || !clk) {
            assert(!tdi && !tms && !clk && !rd);
            continue;
        }
        tdi_bits.push_back(tdi);
        tms_bits.push_back(tms);
        #ifdef OFL_FAKE_NATIVE
        const unsigned tdo=std::getenv("OFL_FAKE_TAP_IDCODE")?tap_step(tms,tdi):(tdi^1);
#else
        const unsigned tdo=tdi^1;
#endif
        if (rd) sampled.push_back(tdo);
    }
    response.clear();
    for (unsigned base=0; base<sampled.size(); base+=32) {
        unsigned n=std::min<unsigned>(32,sampled.size()-base);
        unsigned width=n>16?32:16;
        uint32_t word=0;
        for (unsigned i=0;i<n;++i) word|=sampled[base+i]<<(width-n+i);
        for (unsigned i=0;i<width/8;++i) response.push_back(word>>(8*i));
    }
    return len;
}
int FX2_ll::read(uint8_t ep, uint8_t *buf, uint16_t len) {
    assert(ep==0x86 && len==response.size());
    if (fault == Fault::read_error) return -1;
    if (fault == Fault::read_short) return len-1;
    std::memcpy(buf,response.data(),len);
    return len;
}
#ifndef OFL_FAKE_NATIVE
int main() {
    XilinxPlatformCableUSB cable(0x03fd,0x000d,750000,"synthetic");
    for (unsigned n: {1u,3u,4u,5u,6u,7u,8u,15u,16u,17u,31u,32u,33u,8190u,8191u,8192u,8193u,16382u,337616u}) {
        for (bool read: {false,true}) {
            std::vector<uint8_t> tx((n+7)/8), rx((n+7)/8,0);
            for (unsigned i=0;i<tx.size();++i) tx[i]=(i*37+19)&255;
            tdi_bits.clear();tms_bits.clear();
            // Restore TMS low before an independent shift.
            uint8_t zero=0;
            assert(cable.writeTMS(&zero,1,true,0)==1);
            tdi_bits.clear();tms_bits.clear();
            assert(cable.writeTDI(tx.data(),read?rx.data():nullptr,n,true)==int(n));
            assert(cable.flush()==0);
            assert(tdi_bits.size()==n && tms_bits.size()==n);
            for (unsigned i=0;i<n;++i) {
                unsigned bit=(tx[i/8]>>(i%8))&1;
                assert(tdi_bits[i]==bit && tms_bits[i]==(i==n-1));
                if (read) assert(((rx[i/8]>>(i%8))&1)==(bit^1));
            }
        }
    }
    // Run identical direct cases against the pinned driver, which has no mixed API.
#ifndef OFL_XPCU_DIRECT_ONLY
    for (unsigned n: {1u, 4u, 17u, 8190u, 8191u, 8192u, 16383u}) {
        std::vector<uint8_t> tx((n+7)/8), tms(tx.size()), rx(tx.size(),0xff);
        for (unsigned i=0;i<tx.size();++i) {
            tx[i]=(i*37+19)&255; tms[i]=(i*73+107)&255;
        }
        tdi_bits.clear(); tms_bits.clear();
        assert(cable.writeTMSTDI(tms.data(),tx.data(),rx.data(),n));
        assert(tdi_bits.size()==n && tms_bits.size()==n && cable.flush()==0);
        for (unsigned i=0;i<n;++i) {
            unsigned bit=(tx[i/8]>>(i%8))&1;
            assert(tdi_bits[i]==bit && tms_bits[i]==((tms[i/8]>>(i%8))&1));
            assert(((rx[i/8]>>(i%8))&1)==(bit^1));
        }
        if(n%8) assert((rx.back()>>(n%8))==0);
    }
#endif
    for (auto failure : {Fault::control, Fault::write_error, Fault::write_short,
                         Fault::read_error, Fault::read_short}) {
        // Independent backend instance for each injected fault.
        fault=Fault::none;
        XilinxPlatformCableUSB broken(0x03fd,0x000d,750000,"synthetic");
        uint8_t tx=0x5a, rx=0;
        unsigned before=packets;
        fault=failure;
        assert(broken.writeTDI(&tx,&rx,8,true)<0);
        assert(packets==before+1);
        fault=Fault::none;
        // Once uncertain, fail closed even after the transport resumes.
        assert(broken.flush()<0);
        assert(broken.writeTDI(&tx,&rx,8,true)<0);
        assert(packets==before+1);
        XilinxPlatformCableUSB reopened(0x03fd,0x000d,750000,"synthetic");
        assert(reopened.writeTDI(&tx,&rx,8,true)==8);
        assert(reopened.flush()==0 && rx==uint8_t(tx^255));
    }
#ifndef OFL_XPCU_DIRECT_ONLY
    for (auto failure : {Fault::control, Fault::write_error, Fault::write_short,
                         Fault::read_error, Fault::read_short}) {
        fault=Fault::none;
        XilinxPlatformCableUSB broken(0x03fd,0x000d,750000,"synthetic");
        uint8_t tx=0x5a, tms=0x3c, rx=0;
        unsigned before=packets;
        fault=failure;
        assert(!broken.writeTMSTDI(&tms,&tx,&rx,8));
        assert(packets==before+1);
        fault=Fault::none;
        assert(!broken.writeTMSTDI(&tms,&tx,&rx,8));
        assert(packets==before+1);
    }
    std::cout<<"OFL_XPCU_FRAMING=PASS 38 direct, 7 mixed-vector, 10 fault/no-replay cases\n";
#else
    std::cout<<"OFL_XPCU_FRAMING=PASS 38 direct, 5 fault/no-replay cases\n";
#endif
}

#endif // OFL_FAKE_NATIVE
