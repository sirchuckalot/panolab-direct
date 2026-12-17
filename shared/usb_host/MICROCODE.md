# R2 transaction map and control store

These are modeled packet traces, not captures. The existing RegisterSlice
only exchanges PHY register commands. No packet engine runs in this test.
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
