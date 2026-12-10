# Canonical vendor toolchain MCP contract

Every FPGA vendor build appliance is a **persistent runtime container**
with a specified operating system, libraries, separately installed
licensed vendor toolchain and embedded MCP server. Pin exact versions
before reproducible build claims. The MCP server runs **inside the same
container as the build tools**; no MCP sidecar, SSH build controller,
agent shell or second runtime worker is required. A multi-stage
image build used to compile the MCP binary is allowed.

All vendor workers implement exactly these **five mandatory MCP tools**:

| Tool | Purpose |
| --- | --- |
| `toolchain_info` | Report identity, installed version, part support, license availability, image/runtime identity and capabilities |
| `build_start` | Validate a declared project/target/profile and enqueue one bounded build; return a stable job ID |
| `build_status` | Return state, progress/stages and bounded metadata for a job |
| `build_result` | Return bounded logs, stage outcomes, artifact names/sizes/hashes and optionally artifact byte chunks |
| `build_cancel` | Request cancellation of a specific running job; preserve recorded evidence |

The standard build profile `ise14-implementation` executes real
ISE stages as supported by the installed owner-supplied license and
project (for example XST, NGDBuild, MAP, PAR, TRACE, BitGen). A source
fixture is a **client-selected project**, not an embedded appliance
smoke test. External clients decide pass/fail and retrieve verifiable
artifacts. The worker remains running across multiple jobs and
retains bounded durable job status; do not recreate it per build.

The native Manager additionally admits `ise14-implementation-litex` for
the same staged projects. Use
`ise_toolchain_info` to discover it and supply its name as `Profile` to
`ise_build_start`. The recipe uses the pinned LiteX ISE backend's XST
settings (`MIXED`, new parser, `SPEED`, register balancing, and the
vendor default optimization level) and `-ol high -w` for MAP and PAR.
It retains the worker's explicit part, staged paths, six stages,
TRACE options and `design.bit` contract. LiteX's `Binary:Yes` would
produce a separate raw binary and is omitted. Inputs and request
fields follow the existing allowlist.

The fixed profiles `ise14-implementation-litex-t2`,
`ise14-implementation-litex-t3` and `ise14-implementation-litex-t4`
use the LiteX recipe and give Spartan-6 MAP the starting placer cost
table `-t 2`, `-t 3` or `-t 4`, respectively. PAR and the other stages
retain the LiteX arguments. Use the same staged project ID with each
profile. PRP-5/R5 tries the profiles in ascending order, one job at a
time, and stops at the first route with verified timing closure.

The worker durably records the selected recipe. All five implementation
profiles are eligible for `design.twr:identity` and subsequent native
reference and diagnostic timing with the existing four-digest check.
The Manager's identity response explicitly reports `profile` for the
LiteX recipes. Legacy summary and failing-path readers accept all five
profiles when built with the updated broker source. The guarded
native Manager/worker refresh leaves the deployed broker image in
place, so its legacy readers for newly created LiteX jobs require a
separate broker deployment. Use the native identity and timing
operations to qualify the new recipe through the guarded refresh.

A successful `build_result` does **not** authorize programming any
FPGA. Programming/JTAG/SPI/flash operations require an independent
explicit approval boundary. Vendor MAC/HOSTID requirements must be
verified and licensing respected.

Workers must reject unchecked shell commands, traversal paths,
unsafe mounts, cross-project artifact access and unrelated host
operations. Keep build inputs read-only, outputs and logs isolated
by job, and published diagnostics free of private tokens or license
material. Do not add vendor-specific agent-facing tools without
owner-approved interface revision.

The ISE 14.7 worker implementation lives in `docker/ise14/mcp/`.
**Vendor implementation acceptance for generic unconstrained XC6SLX150
smoke designs was achieved on 2026-11-24:** two real runs completed all
six stages and generated independently hashed nonempty bitstreams
([evidence](EVIDENCE.md#licensed-ise-bring-up)).
The node-locked license is satisfied by an explicitly managed,
Docker-**internal** virtual Ethernet identity without publishing the
private host ID. This does **not** qualify any board-specific pinout,
timing budget or physical programming.

The manager exposes additional *adapter* operations
`ise_project_stage`, `ise_worker_diagnostics` and named wrappers for
the five worker operations. Those adapter operations are not extra
mandatory tools inside the vendor worker. During development, the
owner-approved `@ise14` compatibility route and temporary maintenance
bridge provide remote control; see
[temporary maintenance controls](ARCHITECTURE.md#temporary-maintenance-and-retirement).

### Ordinary implementation bitstream export

The existing Manager adapter accepts `ise_build_result` with the exact
successful implementation job ID and `Artifact: "design.bit:export"`.
The broker uses the existing authenticated worker MCP `build_result`
operation for metadata and bounded 49,152-byte binary pages. It verifies
the job, admitted implementation profile, page identity/order/length/EOF,
and the complete artifact size and SHA-256 before publishing into the
canonical development build directory. Maximum bitstream size is 8 MiB.
The existing serialized engineering-idle admission and worker/dev
mount validation apply. The receiver accepts no caller path; it creates
`/repo/build/ise-artifacts/<job-id>.bit` with no-follow directory and
file access, private permissions and atomic no-overwrite publication.
An already present identical artifact is accepted; a differing existing
file is rejected. The remote result contains only artifact identity and
relative path, not binary pages or private vendor storage details.

This adds no vendor MCP tool, worker mount, network access or host
service. It does not program hardware or confer timing/physical acceptance.
Compare the returned SHA-256 with the independent routed identity and
recheck the development file before any separately authorized load.
Activation requires the owner-local broker refresh and live normal-path
verification; source changes alone do not establish deployed capability.

Platform verification, 2026-12-10: the 87-test control regression passed
on the canonical laptop dev container. The live normal-path
`design.bit:export` request for completed implementation job
1796875213070887942 returned the existing matching 4,222,793-byte artifact
at the fixed destination. Independent file rehash matched
`39348bd5141ff973ec19aa353b5545bd0f98c537b87e3ae0587d82917bc5083c`;
mode 0600 verified. This checks the deployed retrieval and existing-file
verification path, not physical programming.

### Bounded SPI bridge build and artifact export

The fixed `ise14-implementation-spi-bridge` profile extends the existing
native worker and Manager; it adds no tool, command execution interface,
service, mount, or credential. Capability discovery requires the profile
and `bridge_artifact_version: "b1"`. Existing implementation/timing
profiles and ordinary result projections are unchanged. Qualification of
this interface requires the owner-local candidate build/refresh and live
normal-path validation before use.

Use ordinary `ise_project_stage` to publish an immutable staged
project. The worker requires a content-addressed stage ID (the existing
12-hex digest suffix), top `spiOverJtag`, exact supported part
`xc6slx150-fgg484-2`, declared Verilog and a UCF, with no memory
initialization files. The worker independently reconstructs the full
staging digest over the exact manifest and source bytes copied into the
job and checks the suffix. Compare the full returned digest against the
stage result. The existing six implementation stages and 20-minute
execution bound apply. Only the new profile changes BitGen argv to:

```text
bitgen -w -g UnusedPin:Pullnone -g StartUpClk:JtagClk design.ncd design.bit
```

These are fixed, reviewed settings, not caller-supplied flags. The
ordinary source admission and lab-wide engineering-idle check apply;
the native worker owns vendor execution. The worker requires a nonempty
bitstream and actual `design.bgn` and `design.twr` reports before
recording a successful bridge job. It captures exact source identity
and artifact sizes/SHA-256, and produces a deterministic gzip container
of the generated bitstream. No claim about actual option values, pin
mapping, routing or timing is made by profile admission alone.

After a successful terminal bridge job, call the existing
`ise_build_result` with the numeric ID and:

| Artifact selector | Result |
| --- | --- |
| `bridge-metadata` | Full staged source SHA-256, job/project/profile and exact artifact names, sizes and digests |
| `bridge-file:design.bit.gz:0` | First bounded compressed bitstream page |
| `bridge-file:design.bgn:0` | First page of the actual BitGen configuration report |
| `bridge-file:design.twr:0` | First page of the actual TRACE report |
| `bridge-file:NAME:OFFSET` | Next page of a fixed available bridge artifact |

Other fixed optional report names are `design.pad`,
`design_pad.txt`, `design_pad.csv`, `design.par` and
`design_map.mrp`; availability is determined from the actual output,
not assumed. Missing required implementation evidence must be resolved
before acceptance. The raw `design.bit` identity is metadata-only;
retrieve the gzip artifact and verify both compressed and decompressed
lengths and SHA-256. The raw bitstream limit is 8 MiB, gzip limit
8 MiB + 64 KiB, each report at most 1 MiB, pages at most 8192 raw bytes.
Offsets are nonnegative 8192-byte multiples, and pages must be
consecutive and complete. The worker compares the current file against
its captured identity on each request; the Manager independently
validates job/profile/project/source identity, artifact name/media/size,
base64, offsets, lengths and EOF, and returns only the selected fields.
The client must compare each page's identity to the original metadata,
reassemble in ignored development build storage, hash the complete
bytes, and verify raw bitstream identity after decompression.
No arbitrary files, stage logs, license material, host paths, ordinary
job bitstreams, invalid offsets or nonterminal/failed jobs are admitted
by these export selectors. The native Manager never receives a
Docker socket; there is no broker-side vendor execution or fallback.

Failed bridge jobs retain stage logs. Capability
`bridge_diagnostic_version: "d1"` permits the existing result operation
with `bridge-diagnostics:ngdbuild.log` (or one of the fixed xst.log,
map.log, par.log, trce.log, bitgen.log names). Only failed bridge jobs
with positive exit status and valid full staged source identity are
admitted. The worker reads a regular stage log of at most 1 MiB and
returns its exact size and SHA-256 with the number of ERROR records,
up to 32 typed diagnostic records, and an explicit truncation flag.
Records contain a fixed vendor category, numeric diagnostic code,
recognized UCF line number (zero when unavailable), and a set of
allowlisted diagnostic terms. These are extracted terms, not verbatim
messages or a root-cause verdict. Unrecognized error categories are
counted as unclassified. The Manager independently validates and
projects those fields, not the raw stage log, arbitrary paths,
source excerpts, license material or opaque diagnostic strings.
Compare job, project, source and log identity to previously recorded
results; missing detail is not a diagnostic pass. This selector
supports retained failures without rerunning the vendor job and
does not admit ordinary job logs, failed bitstreams, or arbitrary
files. The b1 success-only export rules are unchanged.

Use the existing owner-local native Manager/ISE worker refresh
procedure. It verifies all six implementation profiles, both timing
profiles, q1 timing, b1 bridge export and d1 diagnostic capability
in the authenticated canary.
After activation, verify the existing fixture and retained timing
results, build a bridge through ordinary staging/admission, verify its
actual configuration report and retrieve its bitstream through b1.
This interface is not a hardware programming operation. No vendor
artifact is loadable until the separate board implementation and
physical-approval gates pass.

### Declared ISE project input closure

The staging source is `/workspace/ise-staging/<project>/`. Its
`build.json` declares `top`, `part`, `verilog` (1–64 basename-only
`.v` sources), and `ucf` (one basename-only `.ucf` or the empty
string). An optional `memory_init` list declares up to 64 basename-only
`.init` data files. For example:

```json
{
  "top": "application",
  "part": "xc6slx150-fgg484-2",
  "verilog": ["application.v"],
  "ucf": "application.ucf",
  "memory_init": ["rom.init", "sram.init"]
}
```

Omitting `memory_init` preserves the existing four-field manifest
for designs without memory-file references. The supported generated HDL
profile uses literal relative basenames in `$readmemh` or `$readmemb`
calls. Every referenced initialization file must be declared, and every
declared initialization file must be referenced. The input check permits
ASCII hex digits and whitespace, including empty generated RAM initialization
files; the vendor compiler remains responsible for memory word width,
radix, depth and HDL semantics. Dynamic names, path components, other
file extensions, duplicate/unknown manifest fields, duplicate filenames,
missing inputs and nonregular or multiply linked files are rejected.
The reference check is intentionally scoped to the generated literal-file
profile, not a general-purpose Verilog parser or sandbox.

The manifest is limited to 8,192 bytes; each input file to 8 MiB and
the complete declared input set (including the manifest) to 16 MiB.
The broker includes all declared filenames and exact bytes in the
existing content-addressed staging digest. The worker independently
validates the manifest and input closure, then copies memory data
unchanged into its isolated job working directory beside the Verilog.
The generated XST project lists only HDL, not memory data. The five
worker operations, six implementation stages, read-only project mount
and physical-operation boundaries are unchanged. Ordinary project
iteration does not require a broker or worker rebuild.

The ISE worker reports the pinned installation version and license file
availability separately from execution evidence. A readable regular license
file starts as `not_yet_validated`. The worker reports `validated` with
`license_validation_job_id` only after a persisted successful six-stage build
with a nonempty bitstream and matching private license identity before and
after execution. Evidence belongs to the current worker process and clears
when the observed identity changes or becomes unavailable. Failed builds
leave existing proof for the same observed identity intact.
`toolchain_info` invokes no vendor stages and discloses no license identity.

The named `ise_build_result` adapter accepts `ID` and optional
`Artifact: "design.twr"` for the summary, or `Artifact: "design.twr:paths:0"`
for the first page of structured failing-path samples. The compatibility request is
`["@ise14", "build_result", "<job-id>", "design.twr"]`. Omitting the
selector returns the usual metadata and diagnostic categories without
reading artifact pages. The remote adapter accepts only the timing summary
and its bounded failing-path projection. Direct worker clients retain the chunk interface. For
`design.twr` the worker sends pages of at most 8,192 raw bytes. In this
interface an omitted zero offset means zero and an omitted EOF means false.

The broker accepts a terminal job, verifies consecutive pages against the
report's exact metadata size and SHA-256, and bounds the report at 1 MiB
and the operation at 110 seconds. It returns the verified artifact metadata
and bounded TRACE facts, including coverage and reported constraint targets,
setup and hold errors, analyzed paths and reported slack when available.
Constraint indices follow report order. The result uses `constrained`,
`unconstrained`, `unknown` or `incomplete` for recognized evidence, and
rejects unreadable or inconsistent results. `vendor_reported_all_constraints_met`
records an explicit TRACE conclusion associated with the timing summary,
including the layout with an intervening Data Sheet report. The
`all_constraints_met` field additionally requires corroborating coverage and
constraint details. The overall summary can include the reported minimum
period, maximum frequency and separate setup and hold scores. Scores do
not establish error counts. Each recognized constraint carries its path
counts, including explicit zeros, and worst reported slack by verified form.
TRACE's untyped data-path slack and component low-pulse, high-pulse and
period-limit slack are separate fields. Setup and hold slack require
explicit vendor labels. Named PERIOD constraints can
include a bounded ASCII TIMESPEC identifier and clock group. A direct
derived period also reports its reference TIMESPEC and frequency ratio,
with the target period calculated from a recognized absolute reference.
Recognized PATH TIG constraints include their path group identifier.
Raw timing path text, vendor logs and bitstream bytes stay within the
worker and broker boundary. The owner-approved failing-path projection
accepts `design.twr:paths:N` (zero-based page, N up to 9999). It verifies
the terminal job and complete original report size and SHA-256 using the
same page-transfer checks as the summary. It returns up to 16 recognized
negative data-path samples per response, with the constraint index, slack
and its reported type, constrained logical HDL endpoint and clock names,
and data delay and logic levels where recognized. Absolute paths,
credential-like names, free-form primitive labels and other raw text are
withheld. Null or absent fields are unavailable, not invented. Each page
reports total recognized samples, incomplete sample count, original reported
timing error count, and next page. Coverage is explicitly `reported_samples_only`:
TRACE verbosity limits the report, and no count equality or path ownership
inference establishes complete timing coverage. A numeric negative Slack in a
reported failing constraint with both recognized logical endpoints but an
unrecognized formula is labeled `untyped`; it is not classified as a setup,
hold or data-path timing violation. The formula itself remains private. The 1 MiB report, 24,000-byte
result and operation deadline limits remain. No artifact bytes or arbitrary
file selector are exposed.

### Bounded same-route reference timing

**Native ISE MCP transport, fixed reference collection and generalized
q1 runtime diagnostic queries are live verified. Independent Codex
revalidation remains pending.** The preserved three-container architecture
draft is outside this scope.

The rejected broker-side execution published at `4f64af2` has been removed
from the active source tree. The pre-extension broker, manager and host
recipe sources are restored to their exact verified earlier versions;
the board-owned checker retains its fixed TRACE test seam. This is a
source correction. The prior live
`ise_build_result` request with `Artifact: "design.twr:identity"` for
retained job `1796431554275610893` returned `INVALID_RESULT_ARGUMENTS`;
the direct native replacement now returns all four independently
recorded original digests for that exact job.
The existing summary and failing-path projections remain available, with
their existing reported-samples-only limitation.

Required native refinement:

- Return verified SHA-256 identities of the fixed original
  `design.ncd`, `design.pcf`, `design.twr` and `design.bit` for a
  successful terminal implementation job. Preserve the read-only
  `design.twr:identity` selector at the normal agent-facing interface.
  Existing independent recorded identities remain authoritative for retained
  jobs; do not replace them with newly observed values to obtain a match.
- Provide a bounded native diagnostic operation for sufficient failing-path
  evidence, including the presently missing RX input endpoints. Extra
  TRACE execution, if required, is a managed native job, not a result read.
  Distinguish reported samples from full path/constraint coverage; do not
  claim missing or unreported paths pass.
- Run the existing board-owned `boards/pano_g2_rev_b/timing_check.py`
  reference checks and the three established alternate TRACE views
  (`mii`, `design-duty`, `mii-duty`) inside the licensed worker. Bind
  the installed checker identity, exact original routed-artifact hashes,
  successful original job identity, and explicit ICAP/video/terminal
  profile. Terminal requires video. The existing numerical requirements,
  constraint transformations and board checker verdicts are unchanged.
- Admit any execution through `build_start` as an approved bounded
  reference/diagnostic profile; use the existing managed job status,
  cancellation, exclusivity, deadline and durable-result mechanisms.
  `build_result` is read-only and returns only validated bounded metadata
  and evidence. Retain exactly the five native vendor tools. Do not run
  an injected Python program or TRACE through broker-side Docker exec.
  Existing adapters may forward the fixed typed native requests, but
  must not own vendor execution or gain administrative capability.

Preserve originals and separate verified analysis artifacts. Retain exact
profile, original/checker/alternate hashes and bounded numeric metrics and
finding categories. Preserve the existing checker preflight behavior:
an original finding prevents reference-pass collection and yields
`REVIEW_REQUIRED` / `SKIPPED_ORIGINAL_FINDING`; a separate diagnostic
job does not constitute reference acceptance. Missing, changed or
interrupted evidence fails closed. Keep the prior 128 MiB original-artifact,
1 MiB report, 24,000-byte remote evidence and bounded execution limits.
Terminate timed-out vendor process groups. No arbitrary executable,
script, host path, constraint file, TRACE flag, environment, license
material, raw log or bitstream may be supplied or exposed through this
refinement. Do not synthesize, MAP, PAR or program hardware merely to
analyze an existing route.

The independently testable native timing-job core is
[`docker/ise14/reference_timing.py`](../docker/ise14/reference_timing.py).
It validates the fixed successful source-job record, running native
analysis-job record and exact admitted request, verifies the four
original artifact digests, and writes a fresh bounded evidence record
only after analysis and final digest verification. Reference jobs reuse
the board checker and its three exact TRACE -v 5 views. Diagnostic jobs
use unmodified original NCD/PCF copies and a bounded TRACE report
(default -v 16; q1 permits depth 1–64), require the same original timing
summary and constraint set, and are explicitly diagnostic-only. Neither diagnostic report verbosity nor
the number of reported samples proves full endpoint coverage.

The native job core uses the private, fixed positional argument sequence
`mode original_job_id analysis_job_id IVT NCD PCF TWR BIT`; the analysis
job record must identify the corresponding profile
`ise14-reference-timing` or `ise14-diagnostic-timing` and exact project
selector `original_job_id:IVT:NCD:PCF:TWR:BIT` with an optional
q1 suffix for diagnostics only. The private program takes the optional
query as a ninth argument. The embedded
worker's `mcp/timing.go` implements selector validation, original digest
verification, native job admission, the two-minute job deadline,
process-group cancellation and read-only result retrieval. Native
`build_result` accepts `design.twr:identity` for a successful original
implementation and `timing-evidence` for a completed timing job.
The private program argument syntax is not a standalone agent-facing
execution interface. The activated Manager routes these selectors and profiles directly
to the native worker.

On the normal laptop development container, 19/19 native timing-job core
tests (including the RX equation and runtime-query corrections) and 11/11
existing board checker tests passed; 72/72 restored broker
Python tests passed at the preceding source milestone. The timing-job
tests use synthetic reports and an injected local test runner, not real
vendor TRACE. The legacy no-suffix projection prioritizes RX input
samples; generic q1 queries do not require a board-specific signal.
Both exclude unsafe endpoint names and retain reported-samples-only
coverage. The unrelated repository baseline-documentation test
still expects nine upstream snapshots although the unchanged registry
contains ten.

The owner-local rootless Docker build of the `final` ISE image completed
successfully after the explicit `!reference_timing.py` build-context
allowlist correction. The supplied build log shows all 27 steps completed,
including `go test ./...`, both binary builds, installation of the
board checker and timing-job core, and the legacy Python import check.
The native timing Go regression suite was included in that build.
The subsequent rootless build and deployment established live native
MCP access and real licensed TRACE execution on the retained Slot 2
route. The corrected RX parser was subsequently built and deployed by the
owner-local worker refresh; retained job identities and prior evidence
survived the restart.

The permanent direct connection is implemented in
`docker/control/mcp/ise_native.go` and the existing Manager registration.
The owner-local `host/compose.ise-native.yaml` overlay attaches only
the Manager to the existing internal ISE network, with a read-only mount
of the existing ISE-specific owner-protected token. The rootless installer
selects the overlay for a provisioned worker after checking token
ownership/mode, network identity, permitted peers and the worker's exact
credential mount. Unprovisioned initial installation retains the base
management configuration. No public port, Docker socket, license or
result-directory access is added to the Manager. The fixed native
endpoint uses authenticated stateless MCP HTTP on port 8765; redirects
are denied, requests and responses bounded, and no raw artifact or log
chunks are forwarded by the native timing route.

With the connection configured, the Manager sends build admission,
status, cancellation, toolchain information, and the new routed
identity and timing-evidence selectors directly to the embedded ISE
server. The existing shared lab-wide engineering-idle check remains
required before build admission; it does not execute the new timing
operation. Existing staging, worker diagnostics and legacy report
projections remain on their existing interfaces until independently
migrated. They are not a fallback for native timing operations.
The new timing profiles and selectors fail closed if the direct
connection is not configured or unavailable. No new broker capability
or maintenance route is introduced.

The owner-local Manager candidate image build completed all 15 steps,
including its Go regression suite and binary compilation. Both candidate
images are now build-verified. The existing rootless installer provides
a coordinated, owner-local `--activate-native-ise` operation for the
exact tested image IDs, reusing the guarded ISE worker rebind recipe.
It preserves all worker data binds and licensing identity, stops remote
admission during cutover, retains the previous worker and image tags
until acceptance, and checks the authenticated Manager capability
probe. A failed local activation attempts rollback to the prior images.
The coordinated activation completed successfully on the owner-user
rootless Engine. The owner-local canary verified authenticated Manager
access, anonymous Manager rejection, repository access and both native
timing profiles. Six steady-state services run; the initial stopped
ISE rollback container and rollback image tags remain until acceptance.
The following actual normal-path operations were verified:

- Retained Slot 2 original job 1796431554275610893: all four hashes
  matched the recorded PRP evidence before and after analysis.
  An intentional NCD digest mismatch was rejected.
- Diagnostic job 1796524933029860769: succeeded, retained 134 timing
  errors, setup score 54430, hold score 0; report SHA-256
  8dd5498d8175ac0a69966f5cc19455726540aba4d1549ff78360f7bb6c95d2c0.
  Twenty failing-path samples were recognized; none were RX inputs.
  Repeated evidence retrieval returned identical structured results.
- Reference job 1796524967682989298: REVIEW_REQUIRED and
  SKIPPED_ORIGINAL_FINDING on the failing original.
- Historical PMC fixture 1796263269792753027: independently recorded
  four original hashes matched; reference jobs 1796525059170864434
  and 1796525089178376106 returned a profile finding and did not
  collect alternatives. The older fixture lacks the newer PRP RX
  placement profile; a compatible passing route is needed.
- Cancellation job 1796525528893743855: running -> cancelled,
  exit 1; timing-evidence retrieval rejected. Original hashes still
  matched. Malformed native selector and raw analysis artifact
  requests were rejected.

The owner-local parser refresh passed. Live diagnostic job
1796525898646202736 recovered both RX setup violations:
eth_rx_data<6> -> capture_rx_data_6 and eth_rx_data<2> ->
capture_rx_data_2, each -0.001 ns. Ten numeric RX slack headers,
two negative headers, two complete endpoints and zero unparsed
negative headers were observed. Report SHA-256:
33c4f37884d24a9673ae2c5b42fbed512bd3db248949a34905704befd6d44da1.
All four original Slot 2 hashes and the earlier diagnostic report
identity survived the worker restart. The total remains 134 timing
errors; no product timing correction is inferred.

Fresh non-deployable Slot 0 fixture staged with SHA-256
ae86617cda51b055b99ee2130ccdf81668760f90e8cf3e5925958cfaf2fc68f9
from the canonical generator and nine verified dependencies.
Original implementation job 1796526066408510953 reported zero timing
errors; reference job 1796527470597962618 returned
REFERENCE_CHECK_PASS with zero errors and scores in all four views.
Worst RX setup slack +0.003 ns; system slack +0.321 ns.
Original routed identities (NCD, PCF, TWR, BIT):
f7d3f572ce87cca3f59b70213b8f7a6e12ff5d45b948d40f8b61e028fd268881,
5c6663864363da0bb0f8bdcca0f38bac622652f0d39528588890aa0d047a3173,
e5c1b51c5ff4f55e8e47545ebf80046cfaba92bce516ece082236a72e518abe5,
69f4cd1f913b70408fbddc45a5114119ea1bf49683dac90357b71690df56738b.
Repeated original identity reads matched after all alternate views.
Alternate TWR SHA-256 (mii, design-duty, mii-duty):
408adcfc18857fceb6e35abbe6973f71b8f91a59f0b98da6ea111f0820954c17,
9d240bf3aac16588f38351782d792587ef2af6d73e7106c143216c4812a5fc6f,
cc2578d1200bc3d36f3ee10275f8053c46d9a1dffe544229d0160e0606908b37.
This qualifies the fixed native reference collection, not a physical
product or gate. Existing implementation warning categories remain
separate from this infrastructure test.

The generalized runtime-query source adds an optional versioned request
suffix to the existing diagnostic profile. The worker validates the
query before admission, binds it to the durable job record and evidence,
and executes TRACE on copies of the exact original NCD/PCF. The
Manager validates the bounded transport envelope and the worker owns
semantic validation. No board or application-specific name is required
by the generic query. The original no-suffix diagnostic remains a
compatibility operation; the reference profile remains the fixed
board-owned acceptance procedure. All 19 Python core regressions,
11 board checker tests and the existing installer regression pass.
The updated owner-local rootless image builds completed all 27 ISE
steps and 15 Manager steps, including their Go regression suites and
binary compilation. The legacy Python import check passed. The
coordinated `--refresh-native-ise` operation passed with both images
replaced and the authenticated canary advertising q1. No broker, dev,
tunnel, private data or hardware change occurred. Initial and rolling
rollback resources remain until approved publication and exact-resource
retirement. The failure/rollback branch has not been deliberately
fault-injected in the live system.

Live q1 qualification (same installed images throughout):

| Query job | Runtime selection | Verified result |
| --- | --- | --- |
| 1796528459059302543 | Slot 2, depth 16, OFFSET IN, exact eth_rx_data<6>, negative slack | 1 match; capture_rx_data_6; -0.001 ns; data delay 6.364 ns; one logic level |
| 1796528480911360150 | Slot 2, depth 24, PERIOD, RAM source and response destination prefixes, negative slack, limit 2 | 20 matching samples; first two -1.993 and -1.951 ns; next_offset 2 |
| 1796528503457289399 | Same RAM selection, offset 2 | 20 matching samples; distinct next two -1.734 and -1.526 ns; next_offset 4 |
| 1796528530053533039 | Slot 0, depth 12, constraint 5, PERIOD, crg_clkout_buf, slack <=1000 ps, limit 3 | 12 matching samples; three positive-slack FF-to-RAM paths at +0.321 ns; zero original timing errors |

Report SHA-256 values in job order:
39e55887746b49924a46066dd33ca9bf2c8c5a878157f943094951b68bc6ccd6,
7ac0e0ad5c5b3af40f47548492bd8ed6dc6d02604189e019f38d160a031c777f,
ec17c1f066db09d6a0dbfe6bfa380e36078fb7ebe72984a9d2c4ca58ad4256bd,
82d3460dff479f43cc34f10ea67dfe85ec33c856a8a4e9fbb0a9efcc2a1bad65.
All four jobs succeeded with DIAGNOSTIC_ONLY and the exact admitted
query. Invalid depth 65, traversal-shaped endpoint and duplicate
depth options were rejected before admission. Repeated result reads
returned the same report identities and query/count metadata. Both
original four-artifact identities and the prior Slot 0 reference
verdict and three alternate digests remained unchanged. The RAM
query reported 177 incomplete/unknown-kind records among 287
observed samples; these were not treated as matching complete paths.
The passing-route query likewise counted 12 incomplete/unknown-kind
records among 24 observed samples. Pagination reruns TRACE and does
not promise a byte-identical report or exhaustive graph traversal.
After worker restart toolchain_info reported license available but
not yet validated (new-instance implementation proof is separate
from successful licensed TRACE).

The scoped runtime timing-query functionality is verified for the
current supported interface. Independent Codex revalidation, product
timing closure and physical acceptance remain separate obligations.
Agent-facing operation guide (not an authority grant):

1. Call `ise_toolchain_info`; confirm the native timing profiles are
   present. For a completed implementation, use `ise_build_result`
   with `ID` and `Artifact: "design.twr:identity"`. Record the four
   digests in trusted evidence at original build completion; use the
   previously recorded independent digests for historical routes.
2. Call `ise_build_start` with `Profile: "ise14-diagnostic-timing"`
   or `"ise14-reference-timing"` and `Project` equal to
   `original_job_id:IVT:NCD:PCF:TWR:BIT`. Each digest is 64 lower-case
   hexadecimal characters, IVT is three bits for ICAP, video, terminal
   in that order, and terminal requires video. Choose the flags from the
   actual source/manifest (e.g. Slot 2 with ICAP disabled is 011).
   For a generic diagnostic query, append `:q1;` and the supported
   options below. The IVT field remains for provenance/compatibility;
   it does not select or restrict generic path filters.
3. Poll `ise_build_status` for the returned job ID, then read
   `ise_build_result` with `Artifact: "timing-evidence"` after terminal state.
   Use `ise_build_cancel` for the running job if necessary. A failed,
   cancelled or interrupted native timing job returns terminal metadata
   and a fixed `timing_failure` classification, never timing evidence.
   DIAGNOSTIC_ONLY and REVIEW_REQUIRED are not reference acceptance;
   a successful job exit does not mean its route passed.
4. The Manager forwards these fixed MCP operations to the native ISE
   worker; the existing shared engineering-idle check and legacy
   staging/summary interfaces remain separate. Never execute TRACE in
   the broker, use a maintenance fallback, send arbitrary commands,
   expose raw reports or change the original route. A missing
   capability, report or required evidence remains a hard stop.

#### Runtime timing query (live verified)

Confirm `ise_toolchain_info` reports `timing_query_version: "q1"`.
Use the existing `ise_build_start` diagnostic profile and append a
versioned query suffix to the six-field Project selector:

```text
:q1;depth=32;kind=offset_in;clock=eth_rx_clk;source=eth_rx_data<6>;slack_max_ps=-1;limit=4
```

Options are semicolon-separated key=value pairs; order is immaterial,
unknown or repeated keys are rejected. At most 1200 ASCII characters
including q1. No arbitrary flags, expressions, commands or files.

| Key | Meaning | Bounds/default |
| --- | --- | --- |
| depth | TRACE verbose items per constraint | 1–64 / 16 |
| constraint | One-based primary constraint index (0 = all) | 0–4096 / 0 |
| kind | Constraint type | all, period, offset_in, offset_out, from_to, other / all |
| clock | Either reported source or destination clock | exact HDL name, trailing literal prefix *, or * / * |
| source | Reported source endpoint | same name grammar / * |
| destination | Reported destination endpoint | same name grammar / * |
| slack_max_ps | Maximum included signed slack in picoseconds | -1000000000 to 1000000000 / 1000000000 |
| offset | Zero-based matched sample offset | 0–4096 / 0 |
| limit | Maximum returned complete records | 1–12 / 12 |

Filters use AND across selected dimensions, except clock matches either
clock. Negative-only uses `slack_max_ps=-1` for integer-ps failures;
a threshold of zero also includes zero slack. Source/destination names
are exact or literal prefix matches, not regular expressions. The report
order defines the constraint index; lookup uses the original primary
constraint order and requires the generated order to match. No
constraint transformation is applied by this diagnostic profile.
Numeric slack is returned with a recognized kind or explicit unknown
kind; incomplete or redacted endpoints are counted rather than
presented as complete records. Returned evidence contains the exact
query, resolved defaults, all observed/matched/returned counts,
next_offset, constraint indices, endpoint/clock/primitive names, slack,
and available data-path delay and logic levels. A next page is another
managed diagnostic request with the same options and changed offset;
it currently reruns bounded TRACE rather than mutating a result read.
The underlying original and new report digests are preserved. Evidence
retains the 22,000-byte worker/24,000-byte Manager limits and two-minute
native deadline. Original implementation and alternate reference acceptance
reports remain limited to 1 MiB. Generated diagnostic TWR files are limited
to 8 MiB by both the Python reader and native Go verifier. TRACE subprocess
writes have a separate 32 MiB per-file RLIMIT_FSIZE (including intermediate
TWX and logs); this is not an aggregate storage quota. Filters and pagination
do not reduce vendor report generation. The prior 1 MiB process-wide file cap
truncated intermediate XML on retained Slot 2 job 1796530925441349426 at
depth 64, after successful timing analysis. The larger bounded capacities are
not a guarantee that every possible design or query fits.

#### Native timing failure classification

For a terminal unsuccessful timing job, the existing `timing-evidence`
selector returns job ID, terminal state, exit code and `timing_failure`.
`ok: true` means the result was retrieved, not that the job passed. No
success evidence, raw error strings, private request, vendor logs or report
contents are returned. The Manager independently validates the fixed
category against the worker exit code and terminal state. The job record
persists the exit code, so classifications survive worker restart.

| Exit | Category |
| --- | --- |
| 20 | TRACE_FILE_LIMIT_EXCEEDED (known output reached the per-file cap) |
| 21 | REPORT_LIMIT_EXCEEDED (generated TWR exceeds its profile limit) |
| 22 | TRACE_EXECUTION_FAILED |
| 23 | REPORT_PARSE_FAILED (diagnostic report grammar or decoding) |
| 24 | ARTIFACT_IDENTITY_MISMATCH (digest, copied artifact or report identity changed) |
| 25 | EVIDENCE_LIMIT_EXCEEDED |
| 26 | EXECUTION_TIMEOUT (cancelled state) |
| 27 | EXECUTION_CANCELLED (cancelled state) |
| 29 | EVIDENCE_VALIDATION_FAILED (worker post-execution verification) |
| Other | UNCLASSIFIED_TIMING_FAILURE (including historical failures and interrupted jobs) |

A classification is not acceptance or permission to retry a hard stop.
The reference checker retains its existing REVIEW_REQUIRED semantics for
validly collected evidence with profile/view findings. Source regression
qualification is separate from owner-local image build, live deployment and
normal-path revalidation of the failed depth-64 query.

**Resource-limit and failure-reporting correction, 2026-12-06 UTC.**
Owner-local inspection of failed job 1796530925441349426 found a 1-byte
TWR, a 1,048,576-byte TWX and TRACE's XML error (missing closing twDest
tag) after the original 134 errors and setup score 54430 were reproduced.
The subprocess file cap, not the final report parser, caused the failure.
Both corrected image builds passed their mandatory Go tests and legacy
Python import check; 26 timing-core, 11 board-checker, 31 ISE proxy and
one MCP protocol regression passed before deployment. Guarded native
refresh passed authenticated capability/anonymous-denial checks without
changing the broker, modern developer, tunnel, hardware or private data.
Live qualification on the refreshed images used only the native MCP route:

| Job | Verification |
| --- | --- |
| 1796532595886956471 | Exact failed depth-64 query replay (kind=period, slack_max_ps=-1, limit=12); DIAGNOSTIC_ONLY; 698 reported samples, 68 matches, 12 returned, next_offset 12, 15 constraints; 134 timing errors, setup score 54430, hold 0 |
| 1796532639242600167 | Fresh Slot 0 reference collection on original 1796526066408510953; all four views pass, zero errors/scores; system slack +0.321 ns, RX setup +0.003 ns |
| 1796532679767836223 | Deliberate native cancellation; terminal cancelled, exit 27, EXECUTION_CANCELLED, no timing evidence |
| 1796532718882760769 | Slot 2 failing-original reference preflight; REVIEW_REQUIRED, SKIPPED_ORIGINAL_FINDING, nonzero_timing finding |

Replay report SHA-256:
8cb15e3cac3c6ea5a2acc3457531b7d9ee44601a6e9d4f49bb46ffacd11d028f.
Repeated reads preserved report identity and exact query; all four
original identities for both Slot 2 and Slot 0 and the preceding Slot 0
reference digests remained unchanged. Historical failed-job retrieval
now yields UNCLASSIFIED_TIMING_FAILURE (old exit 1). Invalid depth 65
and deliberate original digest mismatch were rejected before admission.
The new Slot 0 alternate report SHA-256 values (mii, design-duty, mii-duty):
1b1c828fcf120b89cbe8eb7d5823423bb806a6fc392ac74de443b7068cf80394,
ce9b44ff68f8f1a75e2d9f419ce84c6193828453c669da0ca41376de6b77514f,
b2b63ff0d72c46322bf30c10ed433c898093478106db757286f984a5e23e6fb5.
The depth-64 replay counted 428 incomplete/unknown-kind samples; no
exhaustive path coverage is inferred. Worst reported system RAM response
slack -1.993 ns and TX CRC slack -0.176 ns remain engineering findings.
The bounded file-limit and other failure classifications were tested
with synthetic regression fixtures; no live resource exhaustion,
timeout or rollback failure was deliberately induced. Independent Codex
review and exact owner-local retirement of superseded resources remain
outstanding. This closes the demonstrated diagnostic execution failure,
not PRP-5/R5 timing or product acceptance.

TRACE -v limits reported samples per constraint (Xilinx UG628 v14.7,
Chapter 13). Filters apply to the reported samples, not to the
underlying timing graph; an empty result is not proof of absence or
timing acceptance. This is generic constrained-path investigation
within the supported ISE 14.7 target, not unrestricted vendor-command,
unconstrained-path, arbitrary constraint-editing, physical or
all-device access. The live qualification above demonstrates different
runtime requests on failing Slot 2 and passing Slot 0 routes,
bad-query denial and preserved original and prior reference evidence.

Qualification must include retained identity and digest mismatch rejection,
bounded diagnostic evidence, passing/failing reference preflight,
alternate execution, cancellation/restart, result-read non-mutation,
original-artifact preservation and denial of unsupported inputs.
`REFERENCE_CHECK_PASS` applies only to the exact artifact and profile;
it is not PRP gate, physical or independent acceptance. Do not advance
PRP-5/R5 on missing evidence.

When the job advertises XST, NGDBuild, MAP, PAR, TRACE or BitGen
logs, the broker reads those allowlisted artifacts under the same
operation deadline. Each report is limited to 1 MiB, and the selected
reports together are limited to 4 MiB and 192 pages. The byte budget
counts decoded report data, with each page required to match its expected
length. The broker verifies the terminal job identity, page sequence, EOF,
size and SHA-256 for every retrieved report. An invalid page, limit
violation, digest mismatch or oversized structured result fails the request
without returning partial evidence. The broker caps the serialized
structured result at 24,000 bytes.

The installed worker returns up to 49,152 raw bytes per log or bitstream
page and up to 8,192 for `design.twr`. Only the internally selected stage
log page calls use the private 73,728-byte broker capture limit. The
worker-local client bounds their MCP response at 147,456 bytes to account
for the two representations of a page. Generic command and RPC output
keep the 24,000-byte limit. The broker selector accepts only the timing summary, its structured
failing-path pages, the routed identity and reference selectors above, or
an omitted selector for metadata.

`implementation_resources` contains MAP and PAR artifact metadata and
recognized utilization rows for logic, memory (including both Spartan-6
BRAM sizes), clocking, I/O and DSP resources. Capacity and vendor-reported
percentage are included when available. An absent row is unknown.
`implementation_stages` gives per-stage metadata, observed warning and
error counts, reported totals and filtered counts when recognized, and
bounded diagnostic categories and numeric identifiers. Identifiers are limited
to 32 per stage, with explicit truncation and category counts across the full
verified log. The separate `diagnostic_context` field counts verified warning
forms for HDLCompiler and XST synthesis, MAP/PAR/TRACE timing, PAR loadless
signals, BitGen design rules and Security notices 42–44. A header-only form
does not establish the contents of a continuation. For each nonempty report,
`form_counts` plus unsupported warnings in `missing_counts.warning` reconcile
to the observed warning count. `missing_counts.error` covers observed errors
because this projection has no verified error forms. `detail_missing_counts`
is a subset of recognized occurrences with unavailable or withheld detail.
It can overlap sample counts. Empty reports give unknown counts.

The only samples are numeric expression and target widths and PAR loadless
signal counts. Each form keeps the first two distinct samples per stage and
counts their repeat occurrences across the verified report.
`sample_truncated_count` counts occurrences omitted by this limit or the
24,000-byte response budget. The broker retains form counts when dropping
samples for the response budget. The context status is incomplete when a
report is empty, forms or details are missing, samples are truncated, or an
observed count differs from a reported total.
Message text, unverified source and HDL identities, property values,
license details, paths and continuation lines stay private. If additional
details are required for engineering acceptance but cannot be retrieved
through the normal bounded MCP Manager interface, stop the affected work
and identify the missing evidence. Do not use temporary trusted maintenance
as an alternative engineering execution path. Review additional fields
for provenance and disclosure before any separately authorized extension
to this contract. PAR routing
reports the last phase and unrouted count when recognized. A full-routing
result requires the saved fully routed design marker and a final observed
phase with zero unrouted connections. Missing stages, vendor totals and
unsupported routing facts are represented as unknown.

The implementation evidence status is incomplete when a stage report is
missing or empty, diagnostic identifiers were truncated, or either MAP
or PAR has no recognized utilization rows. Complete means those checks
passed. Qualification still depends on the expected timing constraints,
resource rows, routing and diagnostic evidence for the particular build.

**Disposable installation acceptance is owner-local only.**
Ordinary broker start/preflight requests return OWNER_LOCAL_INFRASTRUCTURE_REQUIRED.
Historical status/result requests remain readable. Prior successful evidence
does not authorize remote creation. See [operations](GETTING_STARTED.md#disposable-unattended-ise-147-acceptance).
