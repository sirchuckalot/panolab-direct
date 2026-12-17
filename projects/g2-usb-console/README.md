# G2 USB Console • R1.4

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

## R1.4 warm restart and observation

The return DCM stays reset until forward health qualifies, then counts
four raw CLKOUT edges before leaving reset. Residual edges while forward
lock is absent can no longer arm the sticky deskew-loss detector. This
does not prove the PHY input is stable or that the board fault was caused
by interrupted lock acquisition. Run tests/warm_tb.sv with board_tb.sv
and the staged usb.v and usb_startup.v using Icarus -g2012 -s warm_tb.
Run once normally and once with +interrupted to model a DCM requiring
reset after interrupted acquisition.

The board adds read-only words after the existing five registers. Same
framing applies. No diagnostic write arms capture or grants permission.

| Byte address | Readback |
| --- | --- |
| 0x814 | Last completed 12,500-sys-cycle window. Reference [13:0], raw return [27:14]. Each counts synchronized transitions of divider bit 1, one per two source cycles. Expect 1200 and 3000 at nominal 125 MHz sys. |
| 0x818 | First fault mask [9:0], saturating completed windows [17:10], observed events [25:18]. |
| 0x81c | Completed bank mask [3:0] in the order below. |
| 0x820, 0x860, 0x8a0, 0x8e0 | First PHY reset release, read acceptance, write acceptance and synchronized hub release. Each bank holds 16 consecutive rising ULPI samples at four-byte strides, starting one edge before trigger. |

First mask bits 0 through 9 mean startup deadline, busy deadline, missing
reference, missing return, reference outside range, return outside range,
forward lock deadline, forward health lost after acquisition, deskew health
lost after acquisition and diagnostic failure. Simultaneous causes share
the first mask. Event bits 18 through 25 record reset_hold low, forward
healthy, deskew qualified, sticky deskew fault, diagnostic failed, peer
reset caught, permit and logical hub release. Read before restart, which
clears evidence and rearms capture. A zero window count invalidates 0x814.
A source reset also invalidates trace banks. Only completed banks return
samples. A stopped ULPI clock cannot finish a bank.

Sample bits [7:0] are IOBUF DATA input. Bits 8 through 15 are DIR, NXT,
STP drive, DATA lane 0 OE after veto, PHY reset, link reset, synchronized
permit and synchronized hub release. OE represents the common intent at
one lane. Floating DATA is undefined. Two link stages sample permit and
hub release, and two sys stages publish completion after the final write.
These are digital observations, with no analog, pin skew or voltage proof.
