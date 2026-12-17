# G2 USB Console • R1.3c

From the repository root, choose a fresh ignored output directory.

```sh
python3 -B shared/source_registry.py run --project projects/g2-usb-console/project.toml -- python3 projects/g2-usb-console/soc/elaborate.py build/g2usb-execution/harness
```

The manifest selects the private owner ZIP already imported under
`build/artifacts/<id>/`. The entry point checks its SHA-256 and extracts only
the three original portable RTL members to the output. No redistribution
license was found for those members. Keep them out of published source.
Run the original `bash tests/ulpi/run.sh` from the extracted archive root
for the full historical simulation suite.

The offline design uses synthetic PMC identity with reconfiguration disabled.
Use only the generated `stage/` directory as the private ISE project.
Its `build.json` lists the four Verilog inputs and UCF for the Rev B -2 part.
The adjacent `source-evidence.json` binds their hashes to the archive and
registry inputs. The portable tristate wrappers outside the stage are for
simulation only. The board owns eight IOBUFs and instantiates the qualified
register engine directly. No deployment or physical qualification.
The register timing overlay is applied to the extracted private copy only.

## Register diagnostic

Use classic 32-bit Wishbone transfers with all lanes selected, CTI and BTE
zero. Drop CYC or STB between accesses. Each assertion gets one combinational
ACK or ERR in sys. The management router translates ERR to ACK with all
ones. Wrong direction, reserved fields, unsupported commands and unavailable
operations have no side effects.

| Byte address | Access | Layout |
| --- | --- | --- |
| 0x800 | W | Command. Address [5:0], write [6], byte [14:7]. Read 0x00–03 or 0x16 with byte zero. Write only Scratch 0x16. |
| 0x804 | R | Ready [0], busy [1], latched fault [2]. |
| 0x808 | R | Data [7:0], valid [8], error [9], uncertain write [10]. |
| 0x80c | W | 1 acknowledges a valid result. 2 requests restart while idle, preserving any result. |
| 0x810 | R/W | Read permit latch [0] and idle qualification [1]. Write 0 to revoke and clear checks or 1 to request release. |

With the hub held, read and consume successful ID results 24 04 04 00 hex
at addresses 0 through 3. Write Scratch, consume its result, then read
and consume a matching byte. Acknowledge each result. A separate write
of 1 while ready attests external prerequisites. Restart, fault and reset
invalidate that authorization. No strap, rail or VBUS sensing is implied.

Other bits are zero. Launch only when ready. Poll valid, consume once,
then acknowledge. Only a successful valid read supplies data. An error
invalidates the byte even if capture succeeded. A failed write may have
reached the PHY. Inspect Scratch after recovery before deciding what to do.
A fault requires explicit restart. No command runs automatically.

The command and result each use two payload stages and three control stages.
The requester holds its word through request high, completion high, request
low and completion low. The responder holds its result through that exchange.
Busy includes the return to idle. The sys deadline is 125000 cycles (1 ms
at 125 MHz), including admission and handshake drain. Timeout aborts and
forces reset. Sys reset discards results and outstanding reads. An outstanding
write survives as an uncertain error after sys reset within the same image.

The board derives 24 MHz from the shared Ethernet reference and uses
the PHY CLKOUT via BUFG. The startup guard monitors both clocks. Raw
loss inhibits the pads and guard readiness crosses into sys. The adapter
exports restart (one sys cycle), busy, ready, fault and safe_reset. Reset
asserts asynchronously at the ULPI synchronizer and releases on ULPI edges.
The adapter masks old return samples for five sys cycles and waits for the
peer to drain its request pipeline over four ULPI cycles after reset release.
An absent clock cannot complete rearm. The guard owns clock monitoring,
pin safety and hub permission. Routed timing remains open.

For direct simulation use the same registry invocation with a fresh output
file followed by `--simulate 125000 direct`. Compile that Verilog, the three
extracted modules and `tests/diagnostic_tb.sv` with Icarus Verilog
`-g2012 -DLIMIT=125000 -s diagnostic_tb`. The `router` mode adds the real
management decoder with a constant common-slave response. Define `-Drouter`
for that test. The bench models only the reset flip-flops functionally.


For board simulation use `--simulate 125000 board`. Compile the generated
DUT with staged usb.v, usb_startup.v and ulpi_reg_access.v plus
tests/board_tb.sv and tests/diagnostic_tb.sv (FDPE model), using
`-g2012 -DLIMIT=125000 -s board_tb`. Clock primitives are functional models.
