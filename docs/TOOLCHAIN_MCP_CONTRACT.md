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

The owner-authorized normal result interface also accepts:

- `design.twr:identity` — returns the verified SHA-256 digests of the four
  fixed original routed artifacts (`design.ncd`, `design.pcf`, `design.twr`,
  `design.bit`) for a successful terminal job. Existing recorded digests
  remain the authority for retained jobs; do not replace them with newly
  observed identities merely to obtain a match.
- `design.twr:reference:IVT:NCD:PCF:TWR:BIT` — substitute three explicit binary
  flags (ICAP, video, terminal, e.g. `011` for the combined terminal fixture),
  then four colon-separated, lowercase SHA-256 digests in the stated order.
  The terminal profile requires video. The flags must match the actual
  generated configuration. This is an alternate timing analysis of the
  exact existing route, never synthesis, MAP, PAR, programming or a new
  vendor build job.

The owner-local broker build includes the existing board-owned
`boards/pano_g2_rev_b/timing_check.py` from its explicit named build context.
The immutable installed checker is the only analysis program admitted.
The broker runs a fixed worker-side operation using the numeric terminal
job identity, validates the recorded job and original artifact identities,
and invokes only the existing approved TRACE views. No caller-supplied
script, executable, host path, constraint file, environment, or TRACE flag
is accepted. The analysis operation is serialized with development and
vendor build mutations by the restricted admission policy.

The checker validates the original report and profile before running any
alternate view; it returns `REVIEW_REQUIRED` and
`SKIPPED_ORIGINAL_FINDING` when the original has a finding. The original
artifacts remain unchanged. On a passing original, the three existing
alternate reports and exact transformed PCFs are retained in the isolated
worker's result storage under one fixed analysis directory per routed job.
The retained digest record is used for repeat verification without another
TRACE run; missing, changed or interrupted evidence fails closed and is
never overwritten. Each original artifact is bounded at 128 MiB, each TWR
at 1 MiB, and the fixed analysis operation at 80 seconds inside the existing
110-second broker deadline. A timed-out TRACE process group is terminated.
Only bounded digest, profile, checker metric and finding-category evidence
crosses the normal agent-facing interface. No raw logs, PCF text, license
material or binary artifacts are returned.

`REFERENCE_CHECK_PASS` is the existing board reference-check verdict for
the exact artifact and profile, not PRP gate, physical or independent
acceptance. The source-level synthetic integration regressions cover
identity, preflight, all three alternate invocations, reuse, artifact
integrity and rejection. Live legacy-worker execution and the owner-local
broker/manager image build remain required before relying on the new
interface.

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
