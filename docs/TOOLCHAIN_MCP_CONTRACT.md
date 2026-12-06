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

**Native timing-job core implemented and regression-tested; native MCP
integration, image build and live qualification pending.** The preserved
three-container architecture draft is outside this scope.

The rejected broker-side execution published at `4f64af2` has been removed
from the active source tree. The pre-extension broker, manager and host
recipe sources are restored to their exact verified earlier versions;
the board-owned checker retains its fixed TRACE test seam. This is a
source correction, not an image activation or a new execution route. The observed live
`ise_build_result` request with `Artifact: "design.twr:identity"` for
retained job `1796431554275610893` returns `INVALID_RESULT_ARGUMENTS`.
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
use the unmodified original NCD/PCF copies and one fixed TRACE -v 16
report, require the same original timing summary and constraint set, and
are explicitly diagnostic-only. Neither diagnostic report verbosity nor
the number of reported samples proves full endpoint coverage.

The native job core uses the private, fixed positional argument sequence
`mode original_job_id analysis_job_id IVT NCD PCF TWR BIT`; the analysis
job record must identify the corresponding profile
`ise14-reference-timing` or `ise14-diagnostic-timing` and exact project
selector `original_job_id:IVT:NCD:PCF:TWR:BIT`. The future embedded
worker admission must validate this selector, persist it, start the
installed worker program with the existing ISE environment, manage the
entire inherited process group and deadline, and expose sanitized
read-only results. This private argument syntax is not an available
agent-facing operation or authorization for standalone execution.

On the normal laptop development container, 11/11 native timing-job core
tests, 11/11 existing board checker tests, and 72/72 restored broker Python
tests passed; both restored host scripts passed Bash syntax checks.
The timing-job tests use synthetic reports and an injected local test
runner, not real vendor TRACE. The native worker core is not yet packaged
or wired to the embedded MCP job lifecycle. Its Python 2.6 runtime and
real licensed execution remain unverified.

The existing ISE image recipe uses its checksum-locked Go builder and
`go test ./...` before compiling the native server. The normal modern
development container does not supply Go (confirmed by `go: not found`
and absence at the standard executable locations); do not install an ad
hoc compiler or use a remote maintenance route. The native Go admission,
result projection, cancellation and process-group supervision, immutable
image packaging, compilation, regression execution and normal-path
live qualification remain outstanding.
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
