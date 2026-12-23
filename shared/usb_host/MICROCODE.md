# R2 transaction map and control store

These are modeled packet traces, not captures. The direct packet test exercises the shared engine at its byte interface.
RegisterSlice remains a PHY register interface.
Assume a direct device at address 5, EP0 max packet 64, and successful
handshakes unless shown. H and D denote host and device.

| Routine | Ordered wire events | Commit point |
|---|---|---|
| Control read, setup | H SETUP(5,0), H DATA0[80 06 00 02 00 00 64 00], D ACK | Select configuration descriptor 0, remaining 100, next IN DATA1 |
| Data | H IN(5,0), D DATA1[64], H ACK, H IN(5,0), D DATA0[36], H ACK | Publish bytes 0–63 then 64–99 once. Short packet ends data |
| Status | H OUT(5,0), H DATA1[0 bytes], D ACK | Opposite direction, retire success with actual 100 |
| Interrupt poll | At interval H IN(5,1), D NAK. Next interval H IN(5,1), D DATA0[8], H ACK | Preserve toggle on NAK, enqueue report once and advance to DATA1 |
| Bulk send | H OUT(5,2), H DATA0[64], D NAK. Retry OUT and identical DATA0, D ACK | Keep TX buffer pinned through retry, advance offset and toggle only on ACK |

For a full-speed bulk device behind high-speed hub 3 port 2, replace a
single direct transaction with the following translator routine. Preserve
the hub, port, endpoint type, direction and scheduled microframe across
both halves. The translator performs the downstream direct exchange.

* IN starts with H SSPLIT(3,2), IN(5,1), hub ACK. Later H CSPLIT(3,2),
  IN(5,1), hub NYET. Retry only the complete split in a legal slot.
  Hub DATA0[32] completes that IN on the upstream link. The translator
  already ACKed the device downstream. No extra upstream host ACK.
* OUT starts with H SSPLIT(3,2), OUT(5,2), DATA0[32], hub ACK.
  Later H CSPLIT(3,2), OUT(5,2), hub ACK. Do not resend payload
  during completion. Only the downstream result commits the transfer.
  A completed NAK requires a new start on retry.

Both a native caller and a bridge submitting the same control read use
submit(id, generation, route, setup, RX capacity 100), claim buffer,
setup → data → status, complete(id, generation, status, actual, RX),
consume and retire. Native delivery transfers local buffer ownership.
Bridge delivery correlates the remote request, returns the same bytes
and retains the buffer until transport consumption. These are semantic
operations, with no assumed bridge encoding. For cancellation after 64
bytes, inhibit new issue, drain any outstanding packet or translator
result, reconcile accepted bytes and toggle, then publish one terminal
result. If completion won the race, cancel cannot retire it again.
Discard late events for a retired generation before buffer reuse.

The shared primitives are claim, wait for slot, issue token or split,
send pinned data, receive and check PID/CRC/length, handshake, classify
result, commit, retry and retire. Keep route, max packet, interval and
toggle per endpoint. Keep stage, direction, remaining, actual, deadline,
retry and split phase, cancellation and ownership per request. Retain
eight setup bytes, one pending packet and caller payload storage outside
control RAM. ACK but discard a duplicate valid direct IN. Never commit
corrupt data. STALL terminates with error. This map defines no ISA.

## Loader contract

Use MicrocodeStore.bus as the PMC ManagementBus designated slave, with
a local 0x6000-byte window. No base address is assigned here. Include
microcode_store.v alongside the Migen wrapper. Classic full-width
32-bit cycles only, CTI/BTE zero, drop STB or CYC between requests.
The router converts ERR to all ones. Check status after each phase.

| Local byte offset | Operation |
|---|---|
| 0 read | Generation [31:18], reserved [17:14], next index [13:3], state [2:0] |
| 0 write | Current generation [31:18], command [17:0] |
| 0x2000 + 4i write | Current generation and 18-bit word i |
| 0x4000 + 4i read | Actual RAM word i [17:0], zero extended, current checking index only |
| 0x4000 + 4i write | Current generation and expected 18-bit word i, synchronous RAM compare |

States in order 0–7 are waiting for halt, held invalid, loading,
checking, verified, valid, starting and running. Command 1 begins from
held and increments the generation. Read back the new tag. Write all
2048 words in ascending order. For each index 0 through 2047 in order,
read the checking window, compare the full return on the laptop with
the zero-extended assembled word, then write that tagged assembled
word to the same offset for an independent RAM comparison. Abort on
transport error or laptop mismatch. Never echo the read as the expected
value. Reads can repeat without advancing. Only a matching write after
a completed read advances. Hardware mismatch invalidates the upload.
RAM reads and compares each wait one sys cycle. Keep the classic request
stable through termination, including tag and payload on writes. Dropping
CYC/STB while pending cancels without response. Changing the request
while asserted returns ERR. Both invalidate the upload. Reads carry no
tag, so serialize sessions and check status generation before validation.
Running permits only status and tagged STOP. The two
high bits are ordinary data. Command 2 explicitly validates after the
last match. Command 3 releases only a validated image. This checks
identity with supplied words, not program semantics or authenticity.
Command 4 stops a running image and invalidates it. Command 5 aborts
loading through valid. A rejected stale or out-of-order word cannot
advance the cursor. Generation persists across sys reset and saturates
at 16383 accepted BEGINs, including abandoned attempts. The final tag
is usable. Further BEGINs fail even after warm reset. To load again,
discard old transport requests and reconfigure before tag reuse.

The wrapper connects sys_rst to the sys domain reset. Integration must
provide a loader reset covering startup, execution-domain reset and
detected clock/lock loss, asserted across a sys edge with sys-synchronous
release. If PMC must stay live, combine the supervisor fault locally at
the loader reset input. A stopped clock alone does not assert reset.
An independent watchdog must isolate adapter outputs immediately on
fault, inhibit commands and require fresh startup and upload on recovery.
Do not use abort_upload as a running fault reset. Gate RELEASE externally
on qualified PHY startup and returned clock readiness. A pending release
otherwise resumes automatically when USB edges return.

Assert sys_rst across at least one sys edge. It asserts execution reset asynchronously even without USB
edges. Deassertion is synchronized locally. The USB supervisor must
keep clocking independently of execution reset when making progress.
Supply quiescent in the USB domain only after ownership has drained,
including when already reset. Hold it through acknowledgment. Run
and held cross as synchronized levels. Starting must see held fall
before STOP is legal. A fresh halt requires held to rise after fetch
has stopped. A stopped clock cannot manufacture either transition.
Once held, both programming passes can finish without USB edges.
PC is sampled on USB rising edges. Consume synchronous instruction
only with fetch_valid. RAM contents have no initialization.

Wire abort_upload to a sys-domain interruption indication (including
management session loss) until invalidation is observed. Silence alone
cannot distinguish a paused transfer from disconnect. Partial images
remain non-executable. STOP requires a live USB clock to drain, while
sys reset discards execution immediately. Integration must provide these
signals, CDC constraints and an independent check of RAM inference.

Run `python3 -B projects/g2-usb-console/tests/test_microcode_store.py`
from the repository root. This elaborates the wrapper and simulates
the RTL directly, without Etherbone, physical timing or board evidence.

## Common sequencer subset (R2, provisional)

Run `python3 -B projects/g2-usb-console/tests/test_microsequencer.py`
from the root for both address/word/source listings and the integrated
loader simulation. The assembler links each profile to common.usb and
fills unused addresses with illegal 0x3c000. No extensions, separate
literals or tables. Native uses 30 instructions and 2018 padding words,
bridge 34 and 2014. Eight native setup constants are immediate operands.
Measured claim edge to first service-valid assertion in USB cycles with
resume enabled is 24 for native control, 20 for bridge control and 10
for bridge poll/send. Each unstalled instruction takes two edges,
including refetch. These counts exclude service and consumer latency.

Branch prefix 0000 uses conditions 0–5 for always, matched, NAK,
non-OK, more full-packet data pending and zero remaining, with absolute low 11 bits.
Remaining instructions use decimal high-five-bit opcodes below.
Unspecified bits must be zero. Unallocated words trap. All adapter escapes remain unallocated on Rev B. Fault holds the offending PC
until reset and reports error if a request is owned.

| Code | Operation |
|---|---|
| 2, 3 | CALL absolute low 11 bits saves PC+1, RET consumes the single link. Overflow, underflow and sequential PC wrap trap. |
| 4 | CLAIM selects an eligible request or restores its continuation. |
| 5 | KIND compares low two bits with control read (0), interrupt IN (1) or bulk OUT (2). |
| 6, 14 | BYTE compares or PUT replaces setup byte [10:8] with immediate [7:0]. Byte zero is first on wire. |
| 7–10 | SETUP, IN, opposite DATA1 status, data OUT. Wait for matching response. |
| 11, 12 | PUBLISH holds terminal result until consumed, REJECT sets unsupported status. |
| 13 | YIELD saves the next PC in application mode. Standalone tests hold until resume_ready. |

The caller supplies a unique 16-bit request tag incorporating generation,
including across reset, and reserves the selected pipe and buffer before
claim. Do not reuse a tag while stale events can exist. This subset
accepts indices 0–6, MPS 1–512 (control up to 64), lengths through 512, one packet for
non-control. The caller must check actual capabilities, bank capacity,
route and endpoint type. Native kind 0 requests the fixed 100-byte
descriptor procedure. Bridge accepts no-data control or device IN setup byte 0x80 and
requires wLength equal to reserved length. The witnesses assume an
already configured direct pipe.

Service op 0–3 follows opcode order 7–10. Sample tag, serial, pipe,
bank, setup, actual (payload offset) and service_length on valid/ready.
Cancellation or halt can withdraw an unaccepted offer. Return one
response on a later edge with both identifiers, code 0 success, 1 NAK
or other error, and committed byte count (8 for setup, zero for status).
The service must guarantee bounded completion including timeout and
own all wire timing, toggle and byte commits. Unmatched responses drain
without changing state. Only checked successful data counts advance
actual and remaining. Short IN ends the stage. Three retries per packet,
2047 service issues maximum per claim. Result codes are 0 success,
2 error, 3 cancelled, 4 rejected, 5 STALL and 6 timeout. A matching cancel or halt drains
accepted work before reporting. Published completion wins over later
cancel. Result ready retires and releases the bank. STOP therefore needs
a live retirement consumer. Execution reset discards the slot and
requires external service isolation and ownership reconciliation.
Connect loader quiescent to the conjunction of sequencer quiescence
and actual service/buffer drain in the integrated design.

The sequencer-only regression double checks command metadata and returns scripted counts.
It supplies no packets, data movement, scheduler, PHY, or production
application aperture. This is instruction-level evidence only.

## M2-entry assembly/link witness

Run `python3 -B projects/g2-usb-console/tests/test_adapter_witness.py` from
the repository root. The test assembles the exact bytes of `witness.usb`
followed by either `witness_a.usb` or `witness_b.usb`. Both use the same
compiled sequencer and synchronous store, uploaded and compared through
the loader. There is no runtime selector. The only permitted address
fixups are existing absolute branch and CALL targets. Both layouts
resolve CALL at PC 3 to the same leaf at 8, with RET at 9 returning to 4.
Only PC 8 differs. Each image occupies 10 instructions, 0 extensions,
0 literals, 0 tables and 2038 illegal padding words (0x3c000).

The assembler requires explicit `adapter_services=True` for
`escape subop argument`. Encoding is 11111, five service bits and eight
argument bits. Service bit 4 selects portable (0) or private (1).
ADAPTER_SERVICES describes endpoint capability and is identical for A
and B. When enabled, service_op widens to six bits. Packet operations
remain 0–3. An escape presents {1, subop} and service_length carries
{00, argument}. The existing valid/ready, tag, serial and response
handshake applies. The endpoint interprets the payload. Return zero
bytes and status OK (0), error (2), unsupported (4) or timeout (6).
Other codes or nonzero counts become errors. No packet retry, split
resumption or byte commit occurs on these results. The endpoint owns
the deadline. There is no independent sequencer watchdog.

Rev B supplies packet bytes and an independently synchronized root
request that can revoke packet service. Neither requires an escape.
Default RTL traps even an owned escape before issue. The following
semantics belong exclusively to the abstract double.

* First complete a modeled IN with five committed bytes. While the
  packet is admitted the double holds its result back and checks that
  the packet remains selected without an intervening service.
* The mandatory leaf qualifies this request using A (16, 0x3c) or
  B (29, 0xc3). The key must match the endpoint and qualification
  must succeed. RET preserves the status. FAILED skips the portable
  check on any failure. Service (1, 0xa5) checks qualification and
  returns a terminal status. Neither failure can become success.
* From the CLAIM handshake edge, both successful traces offer the
  private command at +22 USB clocks and portable check at +41, then
  assert result_valid at +49. This includes scripted stalls and stale
  tag and serial replies. The normal private response takes 12 clocks
  from acceptance, the portable one 4. Unsupported, malformed key and
  failed qualification publish at +42. A failed portable check publishes
  at +49. With no qualification event the double responds at its
  16-clock bound and publishes at +46. Cancellation drains at +37
  (publication). Reset discards the pending command. After reload a
  stale reply from the previous request is ignored. These are modeled
  clock counts with standalone ownership, without physical timing evidence.

SHA-256 uses raw source bytes, the assembler listing without a trailing
newline and the full ROM as five lowercase hex digits plus LF per word.

| Input | SHA-256 |
|---|---|
| Common | `236199eec8ab822f2bd78a75836fe59a532dddfe4b721fbefb093ca50470e447` |
| A fragment | `d902db14daf90674add4701bf61ca28dfe908810a6308922fa1cb79cda72ad5c` |
| A linked source | `4e71b9ceac991e638aae39cb96fba0685926bac8abb58bcda2ee3132dec7fd0f` |
| A listing | `d7c0d45bed0a03577420f4e0f658df65fa66736f931aa3b09f98e6518bca1016` |
| A ROM | `9f2191a88322c6c6d6932101fc37079479ff8575026bfd05efbbeff06f618058` |
| B fragment | `092709be223e9a47dbfeb48405163c54954fb98b7f5de7d83328e248fcc4d640` |
| B linked source | `850e2f493ae3f338c343fdfcdda16a300a33f0960b868e14a3b8e002478ccc3e` |
| B listing | `37570c9aff473f420e77600e10262481c4f139cfed990d1c56389489ac9dd886` |
| B ROM | `ed3bb5115c6979cab4a642df8091915eaf85a64d1d4b125da2f30c7ec1b0b6fd` |

## Direct service (R2 component)

Run `python3 -B projects/g2-usb-console/tests/test_direct_packet.py`.
Both profiles use direct_host with the real loader and the same byte peer.
The adapter supplies qualified packet boundaries, spacing and turnaround.
TX transfers one byte on valid and ready, including last. Ready on last
means irrevocable acceptance. RX has no ready. Assert last with the final
byte and rx_error on a damaged transfer. Flush on adapter_abort and fence
late traffic before accepting another token. DEADLINE bounds the complete
transaction including stalls in USB clocks (1–65536, provisional).
This watchdog does not qualify speed-specific wire timing.

The caller binds a pipe index to one configured address, endpoint and
direction until reset. SETUP selects DATA0 and seeds DATA1 after ACK.
Duplicate IN returns internal code 7 after ACK without advancing storage
or toggle. It shares the bounded retry branch with NAK. detail retains
the last service disposition through retirement, including 8 for CRC
and 9 for overflow. Cancellation drains an issued transaction. Never
replay an OUT after ambiguous disposition.

For the standalone single-request interface, banks 0–1 hold 512 bytes each and 2–6 hold 64 each. Stage OUT sequentially
from offset zero before claim. Offset zero restarts staging. Claim consumes
the staging count, including on rejection. One slot serializes ownership
and blocks staging through result retirement. RX writes only beyond the
committed prefix. Read offsets below actual during result_valid, sampling
read_byte on read_valid one clock later. Result ready retires the slot.
Reset invalidates ownership. The caller must reconcile reset and stale
traffic before reuse. No application CDC, multiple outstanding contexts,
split scheduling, PING, HS qualification or ISA freeze is implied.

## ApplicationHost packet integration

Include the four SystemVerilog sources listed in ApplicationHost.SOURCES.
The local 32 KiB classic Wishbone window uses full-word accesses. The
existing loader occupies byte offsets below 0x6000 and requires a trusted
sys-domain loader_access qualifier supplied by the integrator. It defaults
low in the LiteX wrapper. No application register grants that privilege.
The remaining window starts at byte offset 0x6000. The table uses **word
indices relative to that base**. Errors terminate locally without waiting
for USB. Every application write carries status generation in bits 31:16
and the value below in bits 15:0. Use one serialized consumer.

| Index | Access | Meaning |
|---|---|---|
| 0 | R | Generation 31:16. Bits 0 through 8 respectively enabled and online with generation available, idle, owned, published, byte busy, releasing, cancel requested, fault, byte available |
| 1 | W | Kind 15:14 (0 control, 1 IN (interrupt with interval, otherwise bulk), 2 bulk OUT), pipe 13:11 (0–6), endpoint 10:7, address 6:0 |
| 2 | W | MPS 8, 16, 32, 64 or 512. EP0 limited to 64 |
| 3 | W | Length through 512, at most one MPS outside control |
| 4–7 | W | Eight SETUP bytes, low byte first, required for control |
| 8 | W | 1 submit, 2 request cancellation, 3 retire published result, 4 discard idle staging |
| 9 | W | Fetch one byte at offset below published actual |
| 10 | R | Missed window bit 17, published detail 16:13, result code 12:10, actual 9:0 |
| 11 | R | Generation 31:16 and fetched byte 7:0 when available and byte busy clear |
| 12 | R | Generation 31:16 and completed staging count 9:0 |
| 13 | R/W | Read published mask 16:10, owned mask 9:3, selected bank 2:0. Write bank 0–6 using current selection generation while byte interface idle. |
| 14 | W | Periodic IN interval in nominal 7,500-clock microframes, 1–255. Zero selects ordinary service. |
| 15 | W | Zero for direct service. For Single-TT, hub address 11:5, port 4:2 (1–4), speed 1:0 (1 FS, 2 LS). Bits 15:12 zero. |
| 16 | R/W | Selected generation 31:16. Bits 0–6 are attached, busy, negotiation failed, detached, HS, clock/startup fault, request pending. Write tagged 1 to request root reset. |
| 17 | R | Latest coherent snapshot of completed TX packet count modulo 128 in 31:25, microframe in 24:11 and PC in 10:0. |
| 18 | R | Latest terminal trace. Valid bit 31, low 11 generation bits 30:20, bank 19:17, detail 16:13, code 12:10 and actual 9:0. |
| 512–1023 | W | Sequential OUT byte at index minus 512, starting at zero |

Bank 1 is selected after launch. Read status after selecting a bank.
Each bank has its own generation, configuration, staging count, continuation
and terminal record. Serialize selection and accesses, including retries
after transport interruption. Switching banks invalidates the byte latch.
Wait for idle, program fields, then stage OUT sequentially, waiting for byte
busy to clear after each. Check the cursor after lost acknowledgments.
Banks 0–1 reserve 512 bytes each and banks 2–6 reserve 64 each. One shared
SETUP staging register switches owner when another bank writes a field.
Complete all four fields before submitting EP0. One active control request
holds a separate snapshot until retirement. Each pipe's first submission pins
kind, address, endpoint, MPS, path and split endpoint type until reset. Duplicate bindings and concurrent
reuse of a pipe are rejected. Native generates its own descriptor SETUP
and rejects generic polls and sends. Bridge accepts supported direct and translated operations.

CLAIM rotates across seven banks, skipping unposted, sleeping and completed
entries. YIELD and packet completion save a 62-bit continuation per bank
(PC, link, flags, remaining, actual, serial, retries and result). EP0 alone
needs saved SETUP bytes. The shared engine drains issued work before switching.
Periodic IN requires MPS through 64. Its first window opens at synchronized
submission. Packet issue starts the next interval. NAK or duplicate defers
resumption to the next opening. Cancellation makes a sleeping context eligible.
A window without issue sets a sticky per-request late flag sampled at publication.
A new poll requires another submission.

### Single-TT scheduling

The application engine emits SOF every 7,500 nominal 60 MHz clocks with
the upper 11 bits of the 14-bit microframe counter and token CRC5.
New transactions start before phase 6200. The application watchdog caps
each wire exchange at the smaller of DEADLINE and 1200 clocks, leaving
room before SOF. These are byte-interface bounds with a responsive
adapter. Physical interpacket timing and hub behavior remain unqualified.

One hub address is pinned for translated pipes. FS uses the existing
8/16/32/64 MPS set. LS accepts MPS 8 for control and interrupt IN only.
Translated intervals are whole frames (8–248 microframes). Each owned
interrupt reserves a distinct start phase from 0 through 4, including
while its result is retained. The engine permits one downstream start per
microframe. Asynchronous control and bulk share one outstanding reservation
and rotate grants after issue. Their starts wait until phase 2000 to
leave the early part of the microframe for scheduled work.

Interrupt IN reserves on the start token without a handshake. Control
and bulk reserve on hub ACK after the start token and any OUT data.
Internal service disposition 4 saves the same instruction without byte
commit or procedural retry. Completion starts at offset +2. NYET polls
once per subsequent microframe through +4 for interrupt or +8 for
asynchronous service, then reports timeout. A final NAK or duplicate
returns to the existing bounded microcode retry path. CSPLIT IN checks
DATA PID and CRC and commits without upstream ACK. CSPLIT OUT sends no
payload. Cancellation drains a reservation before publishing. Reset
revokes it locally. A timeout cannot establish downstream disposition
or clear a physical hub buffer. Hub recovery remains an integration task.

Direct HS bulk OUT NYET commits once and arms PING on that pipe.
A 512-byte-MPS OUT NAK also arms PING without commit. PING NAK uses
the bounded retry branch. PING ACK resumes OUT with the current toggle.
The older small-MPS direct model retains ordinary NAK retry.

The application regression uploads the bridge image through the loader,
then drives only Wishbone and the byte peer for mixed traffic. The peer
checks SOF cadence, token and split residues, phases, reservations,
retry counts and payloads at both clock ratios. Separate cases exhaust
interrupt NYET and revoke an outstanding transfer during stopped-clock
reset. These traces cover the modeled schedule only.

Poll published before reading metadata. For each payload fetch wait for
byte busy clear and byte available. Retirement revokes reads immediately.
Retirement, staging discard and loader release advance generation. At
0xffff admission stops until FPGA reconfiguration. Reconcile status after
transport interruption and never assume cancel acknowledgment undoes a
wire transaction. A racing completion can win. STOP invalidates the slot
and drains issued work through the loader halt handshake. System reset
revokes publication and asynchronously resets USB even with CLK stopped.
A paused USB clock alone stalls progress while Wishbone remains responsive.
Online indicates execution release, not clock health or device attachment.

Submit and byte requests use separate four-phase level handshakes with
two-flop control synchronizers. Descriptors stay stable through publication. The USB domain copies
REPORT into the reserved terminal entry and immediately frees the engine.
The entry and buffer stay pinned until synchronized retirement. RX has write
priority over staging and OUT prefetch has read priority over retained reads. Byte request fields remain stable through acknowledgment
return to zero, and the USB read snapshot is held until the next fetch.
Cancellation remains asserted through publication or reset. Physical
integration must constrain bundled data to settle before synchronized
capture and verify reset release and CDC timing. No extra payload RAM.

### Direct concurrency resource check (before split scheduling)

Run `python3 -B projects/g2-usb-console/tests/test_application.py` for both
clock ratios. The test fills all seven banks, delays consumption across the
retry window and reads committed data after out-of-order retirement.

```sh
yosys -p 'read_verilog -sv shared/usb_host/*.v; synth_xilinx -family xc6s -top application_host -noiopad -noclkbuf; stat -tech xilinx'
```

Yosys 0.33 maps one 1344×8 payload array (one synchronous read and one
write) and the 2048×18 control store to one and two RAMB16BWER respectively.
Seven continuations occupy 434 bits and seven terminal records 126 bits.
The complete modeled hierarchy reports 4369 LUT1–6 primitives, 2085 flip-flops,
nine RAM32M and 3509 estimated logic cells. The aperture alone estimates
2108 cells and the sequencer 863. Continuations, terminal records and
period counters expand into registers. The LUT review target is exceeded.
The mapper warns about write-enable ranges in brams_xc3sda_map.v.
This estimate establishes neither physical packing nor functional BRAM
mapping. Resource review remains open before progression.


### Rev B operational binding

Use the project entry point with `--operational` for offline composition.
PMC byte addresses are 0x0800 for the original diagnostic and permit,
0x8800 for privileged control store access and 0xe800 for application
word zero. The trusted management master can access both windows. This
address decode provides separation of functions, not caller authentication.
Complete the Gate 1 ID and Scratch checks and explicitly permit the hub.
Permit hands the pins to the adapter and blocks diagnostic commands.
Revoke permit or restart to return to diagnostics.

After upload and launch, poll word 16 for attach, request reset and wait
for word 0 ready. HS negotiation precedes SOF and a recovery interval
during which ordinary admission stays closed. Reset, disconnect and clock
failure revoke all banks and invalidate their generations. Reread the
selection and generation before submitting again. Detach stays indicated
until the next reset attempt. Clock failure requires Gate 1 restart and
requalification. Trace words are independently sampled, overwrite old
events and clear when offline. Use retained results for ownership.
