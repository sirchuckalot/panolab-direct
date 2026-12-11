# Architecture and operating baseline

The current decision baseline is an ordinary-user rootless Docker FPGA laboratory with an
authenticated MCP control plane and a separately licensed vendor worker.
The [source and project standard](../specs/PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md)
governs repository ownership. Anchor is the active product. The
[Rescue project](../projects/rescue/README.md) is frozen engineering history.
The [evidence index](EVIDENCE.md) identifies the scope of earlier results.

## Agent execution

The agent reset uses one canonical `AGENTS.md`, native Codex instruction
discovery and one bounded assignment. The existing detached launcher adapts
remote request lifetime to native execution, event and final-message output;
engineering acceptance remains independent of process exit. The existing
broker and Git gateway remain in place pending laboratory consolidation.
See [managed Codex execution](GETTING_STARTED.md#managed-codex-execution).

## Implemented and observed on the laptop

```text
ChatGPT
   │ outbound authenticated Secure MCP tunnel
   ▼
tunnel ─── manager (Go MCP endpoint, private RPC)
               ├── repo-git (Python, constrained source checkout)
               └── docker-broker (rootless Docker/ISE broker)
                       └── licensed ISE 14.7 worker (persistent)
development (Ubuntu 24.04): ONE modern tools image; Codex, Python,
   Yosys, Icarus, Verilator, LiteX/BIOS, LiteEth/SPI, Migen, RISC-V
optional on demand: setup (stopped; vendor media and install inspection)
temporary, retained: trusted-maintenance sidecar (rootless Docker access)
```

The prior LM1 baseline was **six running containers**. The 2026-11-24
ISE bring-up initially expanded this to **eight active engineering
containers** (including setup and temporary trusted maintenance).
A subsequent [on-demand setup stress test](EVIDENCE.md#on-demand-ise-setup)
proved that setup can stay offline while normal development and licensed
ISE compilation continue. Setup is now stopped with `restart: no`;
Compose gives it an opt-in `ise-setup` profile, and manager/tunnel
no longer have setup startup dependencies. **Seven containers are now
active:** the proposed six steady-state services plus temporary maintenance.
The final **six-service** topology (tunnel, manager, docker-broker, repo-git,
modern dev and ISE worker) is a target, not a reboot-accepted deployment.
Provisioning the persistent setup service from complete absence, and
fresh-machine installation, are not yet proven. The independent **disposable**
ISE installation/build/cleanup path has passed twice through normal MCP
([evidence](EVIDENCE.md#disposable-ise-installation)); it does not establish
full host provisioning. The development container continues to use
approved source mounts and a private Codex bind with
**No container-imposed CPU or memory quota; 256 PIDs**. The normal manager and developer
container have no Docker socket; the broker and, **temporarily**, the
owner-approved trusted-maintenance sidecar do. That temporary sidecar
has broad user-rootless Docker authority and must be retired before
production hardening claims. Rootless container UID 0 is mapped to the laptop owner's
ordinary UID, **not host root**; it can still affect files owned by
that user.

**Image boundary (accepted):** compatible general FPGA tools share
[one modern development image](../docker/modern/Dockerfile), organized
into functional sections. Board-specific hardware adaptation
belongs in BSPs, not new per-tool Docker images. The legacy/licensed
ISE 14.7 stack remains isolated in its separate vendor environment.
The new LiteX recipe and [guarded developer-image refresh](GETTING_STARTED.md#controlled-development-image-upgrade)
were **accepted on the actual laptop** following a rootless image rebuild,
23 passing tests, an unchanged six-service system and live generic
LiteX BIOS simulation. See the [acceptance evidence](EVIDENCE.md#unified-development-image). A stopped rollback container is
retained temporarily during acceptance, not promoted to another service.

The deployment merges `docker/compose.setup.yaml`,
`docker/compose.manage.yaml` and `host/compose.rootless-laptop.yaml`.
`panolab-install.sh` delegates to `host/rootless-install.sh`; the
modern development container is created by the owner-local installer
rather than as a Compose service.

The software-lab baseline was accepted on the owner's **already
provisioned** laptop on 2026-11-23: project-only teardown and
unmodified-installer rebuild, local/remote authenticated MCP acceptance,
and all six services auto-recovering after reboot. The standalone
development container required the `unless-stopped` restart policy.
At the LM1 freeze, the laptop `development` checkout matched
GitHub `main` at `006b6ee`; later engineering commits continued only on
`development`. New work must not modify `main`. A brand-new host install
and physical FPGA acceptance are not yet proven. However, later
**licensed ISE execution passed** with two
real six-stage Spartan-6 builds and distinct bitstream hashes on
2026-11-24. See [the ISE acceptance evidence](EVIDENCE.md#licensed-ise-bring-up);
the original [LM1 record](../specs/LAB_MILESTONE_1.md) remains historical
and correctly excludes these later achievements.

## Current PRP native ISE timing transport

The 2026-12-05/06 PRP infrastructure refinement uses the six steady-state
services, with a temporary stopped original ISE rollback container.
The owner-local activation replaced the Manager and licensed worker;
the broker, repo-git, dev and tunnel were unchanged. It is an incremental
native transport correction, not the proposed three-container migration.

```text
ChatGPT -> authenticated tunnel -> Manager
    Manager -> direct authenticated MCP -> native ISE worker
    Manager -> existing broker -> legacy staging / summary / idle check
    Manager -> existing repository gateway -> canonical Git checkout
```

The fixed direct interface owns vendor build admission, status,
cancellation, toolchain information, routed identity and timing evidence.
The native worker owns actual TRACE execution, immutable original
identities, bounded managed jobs and read-only results. The Manager uses
the existing ISE-specific credential through a read-only file mount and
the existing internal ISE network, with no host socket, new listener or
access to the private ISE installation, license or results directories.
The Manager necessarily has service-level authority to call the five
native ISE MCP tools; it does not thereby receive Docker administration.
The existing shared engineering-idle admission is preserved. The
new timing profiles and selectors have no broker fallback.

The [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md#bounded-same-route-reference-timing)
defines the exact agent-facing request format, verified live results
and limitations. The [owner-local installer](GETTING_STARTED.md)
owns coordinated activation and refresh. Native timing execution,
identity, cancellation, restart persistence, both RX endpoint
records and passing/failing reference collection are live verified.
The generalized q1 diagnostic interface selects depth, constraints,
endpoint/clock filters, signed slack and pagination per request.
The worker validates and executes the bounded query, rather than
hardcoding application names or changing installed configuration;
the board checker retains its independent acceptance responsibility.
The generalized candidate has passed both updated image builds,
coordinated native refresh and live q1 queries on separate failing and
passing routes, including bounded pagination. Independent Codex
revalidation remains pending; no product gate acceptance is implied. The older deployment descriptions below
are historical where superseded by this section.

## Accepted external storage and source mounts

The laptop uses separate protected configuration and data roots. The canonical
checkout is mounted read-only at `/repo`, with a read-only tmpfs masking
`/repo/.git`. Workspace and Codex authentication have separate writable binds.
See [operations](GETTING_STARTED.md) for paths.

At development commit `31534ed99072af490360a7882103031de8609594`,
independent verification recorded matching clean laptop and GitHub revisions,
seven running services, actual private mount boundaries, 172 migration tests
and successful managed Codex canary `93b0b562e05b42ec925d6ce594b8ee25`.
Generic ISE job `1795685528446716627` succeeded and returned metadata for
eight artifacts, including a 4,220,305-byte bitstream. At that checkpoint, `toolchain_info` still reported license validation as
false and the remote adapter could not retrieve large timing reports.
See the [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md) for the revised
result and license evidence interfaces.

## FPGA design and evidence boundaries

The [system specification](../specs/PANOLAB_DIRECT_v1_0.txt) defines the
CPU-less LiteX/LiteEth/Etherbone application roadmap for the Pano Logic G2 Rev B
(XC6SLX150-2-FGG484). The [boot and recovery standard](../specs/PANOLAB_RESCUE_V1.md)
defines the separate recovery configuration, protected identity, independent
recovery, boot policy and A/B qualification. The [G2 BSP](../boards/pano_g2_rev_b/README.md)
owns board adaptation. The historical [iteration-15 checkpoint](../projects/rescue/experiments/iteration-15/README.md)
records a named G2 read-only diagnostic ISE timing pass and distinct simulated
components. [Stock research](../research/pano-stock/README.md) records physical
discovery and a 16 MiB acquisition from a stock board. Physical product boot,
Etherbone, flash, and recovery qualification remain open. Source and generated
artifact redistribution require separate review.

## Source and configuration inventory

| Purpose | Canonical source |
| --- | --- |
| Ordinary-user entrypoint | `panolab-install.sh` → `host/rootless-install.sh`; read-only prerequisite inspection `host/fresh-host-audit.py` |
| Rootless Compose configuration | `docker/compose.setup.yaml`, `docker/compose.manage.yaml`, `host/compose.rootless-laptop.yaml`, and optional scoped Git-push overlay `docker/compose.git-push.yaml` |
| Modern HDL/LiteX tools | `docker/modern/Dockerfile`, `litex-bootstrap.py`, `litex-requirements.txt`, `litex-upstream.lock.json` |
| Normal MCP control plane | `docker/control/mcp/`, `docker/control/broker.py`, `ise_proxy.py`, `ise_setup.py`, `ise_staging.py`, `ise_acceptance.py`, `repo_gateway.py` and their Dockerfiles |
| Legacy vendor setup/worker | `docker/ise14/Dockerfile`, `entrypoint.sh`, `ise-system-edition.batch`, `mcp/main.go`, `mcp/setup/main.go` and tests |
| Authorized disposable acceptance | `docker/ise14/acceptance-policy.json`, `acceptance_build.json`, `acceptance_design.v`; the policy applies **only** to the exactly identified ISE 14.7 archive and known terms |
| Physical board BSP | `boards/pano_g2_rev_b/` |
| Frozen Rescue source | `projects/rescue/` (project manifest, SoC, firmware/BIOS overlay, tests and build entrypoints) |
| Active product ownership | `projects/anchor/` under the source and project standard |
| Shared and third-party source | `shared/`, `third_party/registry.toml`, individual `upstream.toml`, retained license texts and per-file SHA-256 manifests |
| Security/licensing | [source architecture](../specs/PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [license summary](../LICENSES/README.md) and original upstream notices |
| Git publishing | [Scoped approved-work-branch push](GETTING_STARTED.md#scoped-github-push); `main` remains frozen |

**Owner-private artifacts:** operational state in the [external config and data roots](GETTING_STARTED.md#owner-local-storage-recovery), personal
tokens, Codex login state, node-locked license, proprietary Xilinx archive
and installed binaries, generated HDL/build directories, bitstreams and
private diagnostic traces. Local Docker image tags and backup containers
remain in the owner-user rootless Engine; committing sources does not
publish or serialize those images. The complete media/credential bootstrap
of a new host is **not** covered by a Git push.

## Remote staging and control-plane updates

The broker stages approved regular Verilog, UCF, manifest and explicitly
declared memory initialization data as bounded, atomic content-addressed
revisions. The worker independently validates the declared input set, reads
from its read-only project mount, copies the exact memory initialization bytes
into its isolated job directory and retains private per-job outputs. See the
[declared input contract](TOOLCHAIN_MCP_CONTRACT.md#declared-ise-project-input-closure). Project iteration needs no vendor worker rebuild or restart.
Nonprivileged diagnostics run within the bounded development workspace.

The installed broker code is read-only and is not reloaded from the editable
checkout. The owner deploys reviewed broker changes locally. Ordinary image
build, pull, development creation/replacement and disposable ISE provisioning
RPCs return OWNER_LOCAL_INFRASTRUCTURE_REQUIRED. The trusted maintenance
exception remains available as explicitly described below.

The manager's ISE staging adapter (also @ise14 stage) reads bounded inputs
from the existing /workspace/ise-staging directory through a read-only
broker bind and publishes directly into the existing worker project store.
The ISE worker retains its read-only /projects mount. No helper container is
created. The normal licensed compilation and result paths are unchanged.

## Temporary maintenance and retirement

The owner explicitly retains the unrestricted remote @maintenance route and
the existing trusted-maintenance sidecar. This is a deliberate temporary risk
acceptance, not a least-privilege security guarantee. Routine agent calls
cannot create, build, pull or replace infrastructure; unrestricted maintenance
still has that technical ability. Neither agent may use it for such work
without specific owner authorization identifying the affected resources.
Owner-local deployment is the default. Keep the existing maintenance tools
(docker/control/Maintenance.Dockerfile and host/trusted-maintenance.sh)
available for diagnosis, authorized cleanup and recovery.

The owner alone decides when to retire the maintenance capability.
See the [host script index](../host/README.md) and
[retirement gate](#approved-future-retirement-gate).

## Docker image lifecycle

The historical ISE bring-up checkpoint retained local Docker rollback
objects; see [the milestone review](EVIDENCE.md#remote-ise-milestone).
That inventory is historical evidence, not a required deployment state.
After a reviewed replacement passes live verification and its source is
published, retire the exact superseded containers, unused images and
duplicate/test tags in the same milestone. Retain canonical image tags,
declared reusable build dependencies, private persistent data and unique
verification evidence. See the [retirement procedure](GETTING_STARTED.md#retire-superseded-docker-resources).
No global prune, force removal or change to existing operation-specific
approval boundaries is implied.

## Approved future retirement gate

Retirement of the temporary trusted maintenance capability remains a
separate owner decision. Demonstrate normal authenticated development, ISE
staging/build/result retrieval and scoped Git operations before removing that
capability. Do not add a replacement remote updater or extra service without
owner approval. This gate is not a reason to retain obsolete Docker images
after a successful replacement.

## Security and trust boundaries

Use approved source and private mounts, the owner-user rootless Engine and
the authenticated, restricted MCP broker. Default prohibitions include sudo,
host package installation, rootful Docker, privileged containers, broad home
mounts, host networking, a Docker socket in dev, unchecked outbound services,
public Etherbone or vendor listeners, and automatic FPGA programming.

### Laptop trust map

- `manager` and `repo-git` communicate using private RPC paths.
- Under the normal/target model, only `docker-broker` sees the **user
  rootless Docker socket**, bound as `/var/run/docker.sock` inside the
  broker. Its typed operation allowlist is a security boundary.
  **Temporary 2026-11-24 engineering exception:** the explicitly enabled
  `panolab-direct-trusted-maintenance` sidecar also mounts that
  ordinary-user rootless Docker socket. The authenticated `@maintenance`
  compatibility route is intentionally broad and can affect other
  user-owned containers/files through rootless Docker. It is not
  production-hardened, even though it has no network namespace access
  and drops capabilities. See [the retirement plan](#temporary-maintenance-and-retirement).
- Rootless container UID 0 maps to the ordinary laptop owner's
  host UID, **not host root**. It can still read/write that owner's
  accessible files if a mount is granted.
- `dev` has unrestricted CPU and memory allocation, a 256-PID limit and approved source/workspace
  mounts; its auth mount belongs to the owner's private directory.
- `tunnel` connects out to the platform and uses private on-disk
  credentials. The internal MCP endpoint is bearer-protected; a
  request without a bearer must be rejected.
- The external config and data roots keep credentials, media and operational
  state outside the canonical checkout. Source admission rejects legacy
  private files, unsafe links and unapproved entries before creating new dev
  mounts. The whole checkout is read-only at `/repo`, with an empty read-only
  tmpfs masking `/repo/.git`. The agent workspace and Codex credentials have
  separate writable mounts.
- The Git gateway retains the checkout and its Git metadata to perform its
  permitted source operations. Its RPC directory lives in the data root. The optional Git push Compose overlay mounts
  only `PANOLAB_CONFIG_DIR/github-git-auth` in the gateway, read-only at
  `/run/panolab-git-auth`. Clean, non-force approved-work-branch pushes invoke the
  existing scoped `GIT_ASKPASS` helper. [GitHub publishing](GETTING_STARTED.md#scoped-github-push)

### Rescue appliance Ethernet trust — separate from MCP

The proposed first-use Rescue `trusted-lan` mode intentionally enables
**unpaired** network updates of inactive application slots on a single-owner,
**isolated Ethernet lab**. No account/certificate/pairing is needed; this is
not cryptographic sender authentication. Every reachable host can issue the
supported, partition-scoped app update and boot operations. A button held
at startup selects Rescue mode, **not** the identity of a network caller.
Never expose this unpaired endpoint to guest/shared networks or the internet.
Status/discovery and the CLI must prominently identify unpaired operation.
Paired developer/production profiles require network authentication;
production also requires encrypted transport and signed artifacts.

All profiles retain protected BOOT/RESCUE/IDENTITY, A/B last-known-good,
manifest and readback verification, redundant journals and bounds checks.
The normal network API never exposes arbitrary erase/address or raw bus
master controls. See the [BIOS implementation plan](RESCUE_IMPLEMENTATION.md)
and [Rescue v1 standard](../specs/PANOLAB_RESCUE_V1.md).

**The laptop agent remains separately gated:** Factory SPI flash, JTAG,
volatile FPGA programming and physical network access require separate,
exact owner authorization, trusted recovery provisions and evidence.
A remote MCP tool is not blanket consent.

The licensed ISE 14.7 CentOS 6.10 userspace is EOL. The successful
2026-11-24 licensed build runs in a rootless, read-only worker with
dropped capabilities and an isolated Docker **internal** network
carrying the previously licensed virtual Ethernet identity. The
license and physical NICs were not edited; no vendor service port is
published. This preserves node-locked vendor behavior, but does not
make the legacy environment or temporary maintenance control
production-safe. [Real build evidence](EVIDENCE.md#licensed-ise-bring-up).

**Owner-authorized unattended vendor installation is narrowly scoped.**
The disposable ISE acceptance route uses the normal authenticated
manager/rootless broker, **not** `@maintenance`. It requires the exact
approved System Edition 14.7 archive SHA-256 and size from the reviewed
[acceptance policy](../docker/ise14/acceptance-policy.json) before sending
the existing vendor-install confirmation. It creates uniquely labeled,
Docker-internal / network-none disposable setup and worker containers
with fresh private Docker volumes, dropped capabilities, and read-only
vendor media/license mounts. It deletes **only** test-tagged resources
after verifying real six-stage bitstream artifacts. Results preserve
hashes, not license keys or host MAC identities. This does not authorize
other EULAs, new license entitlements, host changes or FPGA programming.
A temporary maintenance sidecar can still inspect/correct the framework,
but **its participation as a test executor invalidates acceptance**.
See [independent installation evidence](EVIDENCE.md#disposable-ise-installation).
The regular broker's Docker-socket authority still requires long-term
hardening independently of the temporary maintenance retirement.

### Transparent development USB forwarding

The existing modern development container is the selected PRP-2 integration
path. The default `disabled` profile exposes no USB or private firmware.
The owner-selected `usb` and `xilinx` profiles bind the complete host USB
node directory read-only, with the latter adding the private original cable
firmware read-only. Dynamic node creation and cold/warm access have been
demonstrated without a container restart. Rootless host permissions still
govern character-device opens; read-only mount metadata does not prevent
USB I/O. No host packages, driver services, privileged container or extra
hardware container are required.

The owner directs both agents to use the normal authenticated, serialized
development interface while USB is enabled; the prior owner-local-only
broker denial is removed in source. Exact mount admission, the existing
owner-local activation/revocation path, job exclusivity, and all other
infrastructure controls remain. Raw USB access is not detect-only, and
target operations require specific owner approval and recovery evidence.
The deployed stock image builds unmodified pinned openFPGALoader and
includes stock fxload for separate firmware initialization when required.
The platform H4 unified-image recipe instead compiles the reconciled
canonical native source, installs checked system dependencies and pinned
runtime data including the exact qualified Pano bridge, and preserves
the same USB forwarding and rootless configuration. H4 build and H5
installed-environment qualification remain distinct; the candidate
recipe does not establish that the running container has been replaced.
The [owner-local builder](../host/build-modern-image.sh) supplies scoped
source and single-artifact contexts; no private device or recovery
contents enter the image.
The previously measured warm reenumeration and device open qualify USB
forwarding only, not the stock loader's single-process reload or target
identification. The corrected stock-tool image and broker were deployed and normal remote
USB admission, native compilation, repository synchronization and platform
regression tests passed. The connected target subsequently returned raw
JTAG IDCODE 0x3401d093 with no reported USB transfer error, matching the
prior physical observation; stock v1.2.0 does not recognize this part entry.
This is positive remote cable/target communication evidence, not complete
chain, board identity, programming or recovery qualification. Independent
Codex audit remains outstanding.
[Image and forwarding qualification](GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification)

The dedicated openFPGALoader board-support branch now contains the
[preliminarily qualified native implementation](../boards/pano_g2_rev_b/spi_bridge/README.md),
not the installed stock binary. The normal authenticated interface and
existing dev container qualified native direct and temporary loopback
XVC operations, without a new service or alternate source tree. Gate G
passed on the named board at 750 kHz, subject to documented limitations
and independent review. The installed stock image is unchanged until
H4/H5 controlled owner-local deployment and installed-tool verification.

The previously published owner-local detector remains available as a
separately authorized diagnostic and recovery aid; it is not a second
MCP execution route. The measured host diagnostic and its limitations
are retained in the [qualification procedure](GETTING_STARTED.md#december-6-2026-owner-local-diagnostic).
