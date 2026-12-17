# Install and operate the rootless laptop laboratory

This describes the **current supported deployment recipe** and its
explicit prerequisites. Read the [operating baseline](ARCHITECTURE.md)
for current acceptance results and the
[host script index](../host/README.md) before running an old helper.
The installer does not perform host Docker installation and has not
been validated as an unattended fresh-machine install.

## 1. Host prerequisites

Use an ordinary non-root user on Linux x86_64 with Git, Bash,
Python 3, Docker CLI/Compose and **Buildx**, and an already provisioned **rootless
Docker Engine** with systemd cgroups v2 and CPU/memory/PID delegation.
The laptop installation uses the preprovisioned user helper at
`~/.local/libexec/panolab-rootless-29.1.3/dockerd-rootless.sh`.
If a different host lacks this helper or delegated resources,
**stop and review the prerequisite**; do not silently run `sudo`,
host `apt` or a nested/rootful Docker daemon.

Containerized tooling includes Python, Git, Yosys, Icarus, Verilator,
Codex and the [pinned LiteX/VexRiscv Rescue stack](#verify-the-pinned-litex-environment):
LiteX BIOS, LiteX-Boards, LiteEth, LiteSPI, Migen, SPI/PHY support,
RISC-V GCC/binutils, Meson/Ninja and simulation C libraries.
Licensed ISE remains separately approved. **Host Docker Buildx** is a
Docker CLI extension (not another Docker image or development service).
For the owner-laptop version-pinned, no-sudo bootstrap and exact
old-development-rollback cleanup, see the
[toolchain cleanup procedure](#buildx-and-the-guarded-rollback-cleanup).
The installer now builds images with BuildKit and fails rather than
falling back to Docker's deprecated legacy builder.

### Stage the native tunnel candidate

On Linux x86_64, run `bash ./panolab-install.sh --stage-native-tunnel`
as the ordinary owner user. This only stages the official OpenAI v0.0.21
runtime ZIP in `build/native-tunnel-v0.0.21/` using the release-pinned SHA256.
It rechecks a staged ZIP on rerun. The normal installer and current ingress
continue to use the existing deployment.

The candidate unit sets `--control-plane.residency=global` alongside the
fixed `https://api.openai.com` base URL. With ordinary TLS, v0.0.21 uses the
same endpoint, rejects conflicting base URLs, and declines all control-plane
HTTP redirects. With residency omitted and runtime API key authentication,
polling already declines redirects, while other control-plane operations
retain Go's default redirect handling. The selector keeps the existing
registration and adds no geographic constraint. It restricts the native
client's destination. Independent host-level hostname filtering is a
separate control. Gate B remains open with its acceptance criteria intact.
[OpenAI v0.0.21 endpoint selection](https://github.com/openai/tunnel-client/blob/v0.0.21/docs/configuration.md#residency-endpoint-selection)

For the one-time privileged installation, the owner reviews
[`host/panolab-tunnel.service`](../host/panolab-tunnel.service) and performs
the following provisioning from a trusted administrative session. Leave the
unit disabled and stopped.

1. In an owner-controlled staging directory, obtain
   [the official Linux runtime ZIP](https://github.com/openai/tunnel-client/releases/download/v0.0.21/tunnel-client-runtime-v0.0.21-linux-amd64.zip)
   or copy in the staged ZIP, then verify it there against the independently
   published [release checksums](https://github.com/openai/tunnel-client/releases/download/v0.0.21/SHA256SUMS.txt).
   The pinned digest is
   `fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e`.
   Extract the `tunnel-client-runtime` member and install it root-owned at
   `/usr/local/libexec/panolab/tunnel-client-runtime-v0.0.21` with mode 0755.
2. Create the dedicated non-login system user and group `panolab-tunnel`,
   with no Docker or repository group grants. Install the reviewed unit as
   root-owned `/etc/systemd/system/panolab-tunnel.service` with mode 0644.
   Use identical installed bytes on rerun and investigate any unexpected
   difference before replacing an installed file. Run `systemctl daemon-reload`
   after installing the unit. The privileged session does not execute any
   installer code from the working checkout.
3. Provision root-only `/etc/panolab-tunnel/` (0700). Use mode 0600 for
   `identity.env`, containing only the existing `CONTROL_PLANE_TUNNEL_ID`
   assignment, and `tunnel-api-key`, containing the existing API key.
   The unit reads the API key through systemd `LoadCredential=` and the
   pinned client's documented `file:` reference. This uses the [upstream
   native systemd deployment pattern](https://github.com/openai/tunnel-client/blob/v0.0.21/docs/deployment/systemd-vm.md)
   and [native file-reference authentication](https://github.com/openai/tunnel-client/blob/v0.0.21/docs/configuration.md#api-key-via-file),
   not a custom secret store. The service's environment file contains
   only the registration identity, never the API key. Use the existing
   tunnel runtime key with only the required tunnel-use permissions;
   do not substitute an administrative key. Keep the existing registration
   and preserve the current credential source for rollback. No TPM or
   additional encryption service is required. This baseline protects
   against unprivileged access, not compromise of the trusted host; use
   the host's normal disk and backup protections. Confirm that the actual
   service can read its runtime credential while the other accounts and
   containers cannot, without exposing credential contents.

The candidate Manager mode uses `PANOLAB_MANAGER_INGRESS=unix` and a
dedicated directory mounted at `/run/panolab-mcp` only in Manager. The
owner-local proof must provision the matching host ingress directory with
mode 2750, owned by Manager's mapped host UID and grouped to `panolab-tunnel`.
Place it beneath a root-owned, non-container-writable parent that allows
traversal only by the owner and tunnel service account (for example a host
POSIX ACL). Bind only the inner directory into Manager. In the proposed
permanent arrangement the host path is `/var/lib/panolab-mcp/ingress`, mounted
at `/run/panolab-mcp` inside Manager. Manager binds `manager.sock` with
mode 0660; the native service connects to the fixed host path
`/var/lib/panolab-mcp/ingress/manager.sock`. The root-owned parent remains the
host-side access boundary even if Manager changes its own socket/directory
permissions. Provision the persistent root-owned parent and inner directory with host ACLs before actual deployment. The host socket path is outside RootlessKit's private `/run` mount: the owner-local December 11 proof passed under `/var/lib` after the `/run` bind source was not visible to the rootless Engine. Keep these permissions across reboot; the socket itself is recreated by Manager. The owner verified socket access under the tunnel service account in the isolated proof. An authenticated round trip through the installed systemd service remains to be demonstrated. Manager holds an exclusive lock on
the directory while listening. On restart it recovers a Manager-owned
socket that refuses connections. Live sockets, foreign ownership, symlinks
and other file types block startup. This mode serves MCP over the local socket
and uses the existing ISE worker credential on the internal licensing network.

Use the historical isolated proof as prior evidence. At cutover verify MCP
access under the actual tunnel account, denial under an unrelated account,
and the absence of the ingress mount from development and ISE.

### Historical isolated native Manager proof

The following records the earlier isolated proof and rollback procedure.
The proof-only installer options and Compose definition are retired in
current source. The separate native
Compose project uses the existing Manager Dockerfile and a candidate tag.
It has no network and mounts only the fixed ingress directory. An empty
read-only tmpfs at `/repo/build` supports local MCP checks without exposing
the checkout or live job data.

From the reviewed checkout on the laptop, as the ordinary owner:

```bash
bash ./panolab-install.sh --stage-native-tunnel --manager-build
bash ./panolab-install.sh --stage-native-tunnel --manager-check
```

The build runs the Dockerfile's Go test step on a cache miss and prints
the resulting image ID. Record the reviewed source revision and working
diff alongside that ID. The existing Dockerfile uses moving Go and Debian
base tags. Exact rebuilds require the same resolved base digests, source,
Go module inputs, and build platform. The check is read-only and requires
an installed, disabled, inactive native unit, an empty fixed ingress
directory, and the running legacy tunnel and its local image. It prints
the exact legacy container and image IDs and candidate image ID. Neither
action reads private tunnel inputs or starts a service. The existing
`--stage-native-tunnel` action without a suboption still stages the archive.

### Historical owner-local native service proof and rollback plan

Keep this as a plan until separately authorized. Gate B acceptance
precedes dependent migration. An isolated round trip can provide evidence
for host-only tunnel authentication. Production Manager integration and
legacy retirement are later work.

The installed native service can reuse the existing registration and key
for a brief proof if the owner can guarantee exclusive polling and quiesce
all other users and automation for that registration. OpenAI queues work
by tunnel ID and hands it to whichever poller asks first. The isolated
Manager and live Manager expose different capabilities and state. If any
legacy or other poller can still poll, or if unrelated traffic can be
queued during the test, do not reuse the registration for this proof.
Use a separate approved registration or defer the test.
[Upstream v0.0.21 tunnel queue behavior](https://github.com/openai/tunnel-client/blob/v0.0.21/docs/enterprise-customer-onboarding.md#operations--best-practices)

1. Before scheduling the interruption, rerun the read-only check and
   record its IDs. From the owner-local console, verify a fresh legacy MCP
   call, the installed unit and runtime against the reviewed hashes, and
   the matching registration with the existing private local procedure.
   Confirm the persistent ACL limits parent traversal to the owner and
   tunnel account, the inner directory has no extra ACL grants, and the
   host enforces the approved network pinholes. The installer checks
   ownership and modes and leaves those host enforcement tests to the
   owner. Verify that local authority to stop the system service and
   restart the exact legacy container will be available throughout.
2. For a later authorized proof, stage the isolated Manager while the
   legacy poller still runs. Use the commands below from the reviewed
   checkout as the ordinary owner, with `candidate_image_id` set to the
   ID from preflight. Inspect the created container and compare its
   immutable image ID and mounts before starting it. Verify MCP over the
   Unix socket under the tunnel account and verify unrelated identity
   denial before interrupting legacy service.

   ```bash
   repo="$(pwd -P)"
   rootless="unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
   unset DOCKER_CONTEXT DOCKER_HOST
   native=(docker -H "$rootless" compose --project-name panolab-native-tunnel-proof
     --project-directory "$repo/docker" --env-file /dev/null
     -f "$repo/host/compose.manager-native.yaml" --profile native-tunnel-proof)
   "${native[@]}" create --no-recreate --no-build --pull never manager-native
   proof_id="$("${native[@]}" ps -aq manager-native)"
   docker -H "$rootless" container inspect -f '{{.Image}} {{json .Mounts}}' "$proof_id"
   # Compare .Image to $candidate_image_id and confirm the single fixed bind.
   "${native[@]}" start manager-native
   ```

3. Agree on a short deadline and keep an independent owner-local recovery
   console ready to execute rollback even if the test session drops.
   Pause callers and drain in-flight work. Stop only the recorded legacy
   tunnel container by ID on the rootless Engine. Verify it is stopped
   and confirm there are no other pollers or automated restarts for the
   registration. Then the owner may start the installed
   `panolab-tunnel.service` without enabling it. Use a fresh authenticated
   external MCP session for initialization, tool listing and a read-only
   workspace call. End the proof and roll back on success, failure,
   unexpected traffic, or the deadline. Allow for an interruption and
   fresh MCP sessions when returning to legacy.
4. Roll back from the local console. Stop `panolab-tunnel.service` and
   verify it is inactive, with `MainPID=0` and no pending restart or
   surviving poller. If this cannot be established, defer restarting
   legacy until the native poller is confirmed down. Start the recorded
   legacy container by ID with `docker -H "$rootless" start "$legacy_id"`.
   Verify that exact container and image are running and repeat a fresh
   authenticated legacy MCP call. Stop and remove the proof container
   by its recorded ID. Confirm the fixed ingress directory is empty and
   the native unit is inactive and disabled. Preserve the legacy
   container, service files, and both credential copies throughout.

### Clean-host prerequisite admission

Add `--native-tunnel` to the fresh-host audit to also check the running
systemd version, staging tools and the unit template's file metadata.
The additional checks neither read credentials nor contact OpenAI.

Use `bash ./panolab-install.sh --fresh-host-check` before attempting
an installation on a new host. This **read-only** check reports missing
Docker/Compose/Buildx, rootless/user-session/cgroup requirements,
subordinate UID/GID mappings, checkout identity and private-input
presence. It does not start services, provision operating-system packages,
download vendor media, read secret values or accept license terms.
A missing-prerequisite report returns exit code `10`; even a `READY`
report establishes **prerequisite readiness only**, not a working
installation. A genuinely new host may require a reviewed OS
administrator provisioning step and owner-provided private media.
Read [the actual test and remaining gates](EVIDENCE.md#fresh-host-admission).

### Independent fresh-host qualification

The existing read-only audit reports host prerequisite readiness. Independent
clean-host provisioning and end-to-end acceptance of the consolidated runtime
remain unverified. Earlier installation and reboot results apply to the
specific configurations in the [evidence index](EVIDENCE.md).

## 2. Owner-private inputs

Provision two separate owner-owned mode 0700 directories outside the
checkout. The defaults are `${XDG_CONFIG_HOME:-$HOME/.config}/panolab`
and `${XDG_DATA_HOME:-$HOME/.local/share}/panolab`. Use
`PANOLAB_CONFIG_DIR` and `PANOLAB_DATA_DIR` to override them with absolute,
non-overlapping paths. The roots and their path components must be free of
symlinks.

| Directory | Owner-provisioned input |
| --- | --- |
| Config | Copy `docker/.env.example` to `.env`, mode 0600, and supply the tunnel ID and MCP token |
| Config | `tunnel-api-key`, `mcp-bearer`, and `Xilinx.lic`, mode 0600. The bearer file contains `Bearer <PANOLAB_MCP_TOKEN>` |
| Config | `codex-auth/` plus optional `github-git-auth/`, mode 0700 |
| Data | `agent-workspace/`, `repo-rpc/`, `Xilinx/`, `ise-work/`, mode 0700 |
| Data | Exactly one owner-provided ISE archive (`.tar`, `.tar.gz`, `.tgz`, or `.tar.bz2`). Existing `sync-backups/` and worker credentials remain under this root |

The installer requires these inputs to exist and preserves the existing
vendor installation. Keep credential contents, license details and archives
private. The owner laptop completed the external-storage migration. The
[cutover runbook](#owner-local-storage-recovery) preserves the original rollback
procedure and checkpoint-specific inputs.

## 3. Commands

From the laptop checkout, use the owner-local entry point for host work:

```bash
bash ./panolab-install.sh --fresh-host-check
bash ./panolab-install.sh --check
bash ./panolab-install.sh --status
bash ./panolab-install.sh --stage-native-tunnel
```

The launcher retains rootless engine startup through
`--start-rootless-engine`, private Git credential provisioning through
`--enable-github-push`, and the named historical rollback cleanup through
`--finalize-maintenance` under its original scope. Legacy automatic
installation, image and gateway refreshes, and activation modes refuse
before service operations.

## 4. Operate and inspect

The consolidated recipes are the source baseline for future deployment.
Use `host/` as the Compose project directory. With owner-provisioned
environment values, render and review the complete model together.

```sh
docker compose --project-directory host \
  -f host/compose.consolidated-access.yaml \
  -f host/compose.consolidated-development.yaml \
  -f host/compose.consolidated-ise.yaml config
```

The model contains `manager-consolidated` (container
`panolab-direct-mcp-access`), `development`, and `ise`. The host systemd
tunnel and optional owner-local ISE setup are separate. The provided recipes
expect the pre-provisioned internal ISE network, existing Git egress network,
owner-only socket directories, external storage, and pinned local base
images. The ISE worker uses the existing licensed MAC. All three services
use the rootless Engine's `unless-stopped` policy. Docker's init reaps
orphaned subprocesses from detached Codex jobs and cancelled vendor builds.

Use authenticated `lab_status` and `repo_status` for service and source
status. `dev_exec` runs inside the development container at `/repo`.
`@ise14` stages immutable revisions and calls the licensed worker. The
Manager coordinates sequential engineering while the gateway retains Git
operations on the single checkout. The development container masks `.git`,
protects frozen source mounts, and copies owner-provisioned Codex login
files to writable ephemeral storage. Source and Compose validation do
not establish live deployment, reboot or fresh-host acceptance.

Create or edit generated inputs in `/repo/build` through `dev_exec`. Read
them through `workspace_list` and `workspace_read`. Use `repo_write` for
approved source changes on the current work branch.

### Owner-local consolidated cutover

From the canonical checkout, export these owner-local values in the cutover
shell before running the checks. The installer's `--check` validates its own
inputs and cannot populate the calling shell.

| Export | Owner-local value |
|---|---|
| `PANOLAB_REPO_HOST` | Absolute path to this canonical checkout |
| `PANOLAB_CONFIG_DIR`, `PANOLAB_DATA_DIR` | Existing external config and data roots |
| `PANOLAB_CODEX_AUTH_HOST` | Existing protected Codex auth directory |
| `PANOLAB_DEV_MCP_HOST` | Provisioned owner-only development socket directory |
| `PANOLAB_ISE_WORKER_MAC` | Verified existing worker network MAC |
| `PANOLAB_GIT_EGRESS_NETWORK` | Existing Git egress network if it differs from the Compose default |
| `PANOLAB_CONSOLIDATION_GIT_IMAGE`, `PANOLAB_MODERN_BASE_IMAGE`, `PANOLAB_ISE_BASE_IMAGE` | Three approved local named image references usable in Dockerfile `FROM` |
| `PANOLAB_GIT_BASE_ID`, `PANOLAB_MODERN_BASE_ID`, `PANOLAB_ISE_BASE_ID` | Full `sha256:…` image IDs independently recorded for those approved bases |

Use explicitly selected local tags or locally available repository digest
references. A bare image ID is evidence for comparison. Use a named
reference in the build arguments. Keep the selected tags fixed through
the build.

```bash
engine() (
  unset DOCKER_CONTEXT
  docker -H "unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock" "$@"
)
native() {
  engine compose -p panolab-native --project-directory host \
    -f host/compose.consolidated-access.yaml \
    -f host/compose.consolidated-development.yaml \
    -f host/compose.consolidated-ise.yaml "$@"
}
(
  set -eu
  bash ./panolab-install.sh --check
  python3 -B host/ise14-bringup.py verify-existing-worker-license
  python3 -B docker/control/dev_source.py --usb-preflight xilinx "$PANOLAB_CONFIG_DIR"
  engine info --format '{{json .SecurityOptions}}' | grep -F '"name=rootless"' >/dev/null
  builder=$(engine buildx inspect default)
  printf '%s\n' "$builder"
  printf '%s\n' "$builder" | awk '
    $1 == "Driver:" && $2 == "docker" { local_driver = 1 }
    $1 == "Endpoint:" {
      endpoints++
      if ($2 == "default" || $2 == socket) local_endpoint = 1
    }
    END { exit !(local_driver && local_endpoint && endpoints == 1) }
  ' socket="unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
  check_base() {
    case "$1" in sha256:*|scratch) return 1 ;; esac
    test "$(engine image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' "$1")" = "$2 linux/amd64"
    metadata=$(engine image inspect --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} user={{json .Config.User}} workdir={{json .Config.WorkingDir}} healthcheck={{if .Config.Healthcheck}}present{{else}}none{{end}} onbuild={{len .Config.OnBuild}} volumes={{len .Config.Volumes}}' "$1")
    printf '%s %s %s\n' "$1" "$2" "$metadata"
    case "$metadata" in
      *' healthcheck=none onbuild=0 volumes=0') ;;
      *) return 1 ;;
    esac
  }
  check_base "$PANOLAB_CONSOLIDATION_GIT_IMAGE" "$PANOLAB_GIT_BASE_ID"
  check_base "$PANOLAB_MODERN_BASE_IMAGE" "$PANOLAB_MODERN_BASE_ID"
  check_base "$PANOLAB_ISE_BASE_IMAGE" "$PANOLAB_ISE_BASE_ID"
  native config
  native build --check --builder default
)
```

Stop on a failed check, wrong builder endpoint, missing reference, or
unexpected metadata. The Docker driver on the selected rootless socket
uses that Engine's image store. The Compose build check exercises the
actual targets and named contexts through that same builder. Review the
printed metadata against the approved base recipes and the effective
Compose startup. Access supplies its own entrypoint, user and working
directory. Development supplies its shell entrypoint, command, user and
working directory. ISE supplies its shell entrypoint, command and user
and inherits the worker's `/results` working directory. Recheck the
reference-to-ID matches immediately before `native build --builder default`.

Before stopping services, record the built image IDs and inspect their
effective configuration against the reviewed render. Check the internal ISE network and licensed MAC, Git
egress network, historical result volume and subpath, and every bind
source in the render. The development socket directory must be owner-owned
and mode 0700 at a path visible to the rootless Engine. Verify the ingress
owner, group, 2750 mode and parent ACL, the private input modes, and the
installed tunnel unit against `host/panolab-tunnel.service`. Record the
old service IDs, image IDs, names and restart policies.

Drain Codex and ISE jobs and quiesce source writers. Stop legacy ingress
first, then stop the old Manager, gateway, broker, development and ISE
instances identified in preflight. Disable their restart policies and
rename only stopped containers whose names the reviewed model needs.
Start the three reviewed images with
`native up -d --no-build --pull never development ise manager-consolidated`.
Verify the local Unix MCP endpoint as the tunnel account and denial as an
unrelated account. Then enable and start the installed `panolab-tunnel.service`.

Through the registered external tunnel, initialize MCP and run
`lab_status`, `repo_status`, a known `repo_read`, `dev_exec` with
`["pwd"]`, and a short managed Codex job through status and result.
Confirm the installed tool versions, approved LAN discovery and Xilinx
binds. Use an approved work-branch change to verify selected-file commit
and non-force publication against GitHub, then exercise the ISE report and
bitstream checks below, including busy admission, cancellation and a
subsequent successful build. Restart access and development and verify
socket reconnection. Restart ISE and retrieve the known job. Verify enabled
state and recovery across an owner-scheduled reboot before retiring the
superseded containers. Physical USB tests follow the separate approval
procedure below.

### Owner-local access-only refresh

From the canonical laptop checkout, run the published recipe during an idle
engineering window, in the ordinary owner's terminal (no sudo):

```sh
cd "$HOME/Projects/repos/panolab-direct-main" && bash host/access-refresh.sh
```

The recipe reuses the successful December 12 cutover render in
`build/final-native-cutover.vdLW2w1Q/final-model.json` and the existing local
Git base with ID
`sha256:89094557a961ff6a339ab9b66c1f8fdaadd38c04f4c966e2b247ddd7801eb8d3`.
These are the existing deployment's private prerequisites, not portable
installation defaults. Their original digest and identity guards remain.
The earlier ignored `build/git-autonomy-access-refresh.sh` is historical;
do not rerun it.

The published initial record `host/access-refresh-baseline.json` identifies
the verified December 13 attachment-exchange deployment recorded in
EVIDENCE.md, not the superseded Git autonomy or initial cutover image. The private, ignored
`build/access-refresh-state.json` becomes the authoritative local success
journal on the first successful run. Its last entry supplies the expected
starting image on every later run. A refresh lock serializes invocations.
The script checks the live image, running state and Compose labels against
the recorded identity; never adopt an arbitrary live image as a baseline.
Malformed or unexpected state stops before changes.

The existing rootless builder, saved-model digest, pinned Git base, isolated
network-disabled packaged gateway tests, canonical bind checks, access-only
Compose recreation, unchanged development/ISE worker fingerprints, and
local Unix MCP initialization checks remain mandatory. Only after those pass
does the recipe atomically append the new image, previous image, UTC timestamp
and private run directory to the success journal. Preserve that journal and
the saved model with the existing deployment state. A failed deployment
does not advance the success journal; if it changed the live image, the
next refresh refuses rather than treating the failed image as accepted.

After local initialization, refresh the registered connector's tool schema
(Scan Tools), establish a fresh external MCP session, verify repository
status and a heading-scoped read, development and ISE availability, and
direct managed-job wait on a known completed job. Record external validation
separately from the local deployment success. No engineering job or FPGA
operation is required for this refresh.

If access initialization fails after recreation, do not edit the journal or
blindly retry. Reconcile the actual host state; the last successful record
and its saved access-only configuration identify the rollback image. Use the
recorded access-only configuration with `--no-deps --no-build --pull never`
under the existing owner-local recovery boundary. For the initial record,
the saved configuration is
`build/attachment-exchange-rollout/owner-recreate.00UsPHKy/recreate.json`
(select only `manager-consolidated`); later records
identify their own run directory containing `access.json`. Reverify service
identity and external access after recovery. This does not authorize worker
recreation, new services or a change in runtime privileges.

### Managed Codex execution

Codex runs from `/repo` in the existing development container and discovers
the canonical `AGENTS.md` natively. The launcher passes only the assignment;
the startup recipe does not copy a global project-policy shim. Existing
authentication and required configuration are unchanged. Use the local
`codex debug prompt-input` diagnostic to investigate instruction discovery
without a model assignment; inspect only necessary facts, not private context.

Place a task-specific UTF-8 prompt under `/repo/build`. Through the normal
authenticated development interface:

```bash
python3 -B /repo/agent/launcher.py start --workdir /repo \
  --prompt-file /repo/build/task.txt
python3 -B /repo/agent/launcher.py status JOB_ID
python3 -B /repo/agent/launcher.py result JOB_ID
python3 -B /repo/agent/launcher.py tail JOB_ID --bytes 8192
```

Supply `--prerequisites /repo/build/inputs.json` only when additional inputs
or tools need explicit admission. The optional JSON object contains `files`
(objects with `path` and optional `sha256`), `directories` and `executables`
(string arrays); paths must be approved absolute paths in `/repo`.
Use `--resume SESSION_UUID` with a new prompt for related work when the
native session is available.

The launcher retains a detached supervisor because remote requests may end
before the process. The Manager coordinates sequential engineering through the native services.
Private job records under `/repo/build/codex-jobs/JOB_ID` retain the task
prompt, native `events.jsonl`, `final-message.txt`, diagnostic `codex.log`
and atomic `status.json`. Result fields expose the native session identifier,
turn state and reported usage where present. `tail` returns bounded existing
log text without creating a copy. Older terminal records remain readable.
Through native `dev_exec`, managed reads return complete JSON within a
64 KiB launcher stdout budget and a 128 KiB serialized result budget.
These bounds account for JSON escaping and the Manager's 768 KiB MCP
response cap. The default tail request is 8,192 log bytes. The launcher
accepts up to 1 MiB locally. A remote request within that range can still
exceed the transport budget after encoding. On `MANAGED_OUTPUT_TOO_LARGE`,
request a smaller tail. Status and result use the same output budget.
Process exit and native completion are not engineering acceptance; review
the final message, actual source changes and tests. Native error events
retain the evidence needed to distinguish provider limits from other failures.

`CODEX_HOME` currently uses temporary container storage; session retention
between executions still needs live qualification and must not be assumed
across container replacement/restart. Do not alter the private credential
mount. The previous startup command can copy the old mounted shim until
the corrected recipe is deployed or the exact obsolete shim is removed
through owner-local configuration maintenance.

Deterministic regression: `python3 -B /repo/agent/test_launcher.py`.

### Artifact exchange v1

Run `python3 -B /repo/agent/artifact.py` through the existing authenticated
`dev_exec` interface while development is idle. Use separate arguments in
its argument array. The helper stores published files in
`build/artifacts/ID/file-NAME`. Artifact IDs bind the basename, byte count
and SHA-256. Published files are visible to readers after verification and
atomic publication. The helper treats payloads as bytes.

Use [native connector import](#native-chatgpt-attachment-import) when a
file binding is available and Access permits its download host. For an
unavailable binding or an unapproved host, the owner can stage original
files and their manifest in the canonical checkout. Supply a JSON array with
`name` (basename), `size` (byte count), and `sha256` (lowercase hex) for the
exact bytes. This example stages two originals while the lab is idle.

```bash
cd "$PANOLAB_REPO_HOST"
umask 077
mkdir -p build/artifact-inbox
inbox="$(mktemp -d build/artifact-inbox/webps.XXXXXXXX)"
cp -- /path/to/downloads/frame-01.webp /path/to/downloads/frame-02.webp "$inbox/"
cp -- /path/to/supplied/manifest.json "$inbox/manifest.json"
python3 -B agent/artifact.py import "${inbox##*/}" manifest.json
```

The helper reads only the files named in that manifest. A batch publishes
one file at a time. If an entry fails, earlier verified entries remain
published and rerunning after correcting the input reuses their IDs.
Archives are opaque files. Import returns the verified entries with IDs.

For clients that already have the bytes, each line below is a command in
the development container. Under `dev_exec`, send e.g.
`["python3","-B","/repo/agent/artifact.py","info","ID"]` with the usual
development identity.

```text
python3 -B /repo/agent/artifact.py begin NAME SIZE SHA256
python3 -B /repo/agent/artifact.py put ID OFFSET BASE64
python3 -B /repo/agent/artifact.py finish ID
python3 -B /repo/agent/artifact.py info ID
python3 -B /repo/agent/artifact.py list [--after ID]
python3 -B /repo/agent/artifact.py get ID OFFSET
python3 -B /repo/agent/artifact.py get-range ID OFFSET
python3 -B /repo/agent/artifact.py abort ID
python3 -B /repo/agent/artifact.py gc
```

`begin` returns the ID. Start `put` at byte offset 0 and send 2,250 raw bytes
per chunk, with a shorter final chunk as needed. Encode each chunk as
standard padded base64 (at most 3,000 characters) and advance using
`next_offset`. Retry an interrupted request with the same bytes and offset.
For an empty file, go directly to `finish`. Download by calling `get` from
offset 0 through the declared size. Each response carries up to 12,000 raw
bytes (16,000 base64 characters), the next offset and the verified
manifest. Decode each chunk separately, concatenate the bytes, and verify
the final byte count and SHA-256 before publishing on the client side.
Use `get-range` for larger returns. It verifies the full file at offset zero, then reads only the requested range
on each subsequent call. Check every response's ID, size, digest and offset
against the first response. Verify the assembled SHA-256 even after a
successful first call. The original `get` verifies the entire file on each call.

The default reservations are 16 MiB per file, 256 MiB total and 128 entries.
Owner-local manifest import accepts up to 32 entries. `list` inventories
pending and published identities and returns `next_after` for the next page.
Use `info` to verify a published artifact and `gc` to see quota usage, clear
abandoned stream staging, and expire incomplete uploads inactive for 24 hours.
Starting an upload also runs this cleanup. A complete manual upload with a
hash mismatch is discarded. Use `abort` for an incomplete upload. Published
files persist until the owner removes their ID directories while the lab is idle.

Keep originals and generated previews under ignored `build/`. Keep maintained
diagrams and prose in their owning Markdown documents. Record artifact IDs,
byte counts, digests and the approved retrieval location for irreplaceable
originals before releasing their working copies. Keep the original bytes
through review and handoff. Generated previews can be regenerated from the
maintained sources and their recorded inputs.

Attach published images to a new managed job using one `--image-list` argument
containing an ordered JSON array of up to 32 distinct artifact IDs. Pass the
entire array as one argument in `dev_exec`. The 20-argument limit still applies
to the overall command. Existing invocations may instead repeat `--image ID`.
The launcher accepts PNG, JPEG, WebP or GIF filenames, verifies each file at
admission and again in the supervisor, and returns ID, basename, size and digest
in order in `status` and `result`. Image flags require a new session.

```text
python3 -B /repo/agent/launcher.py start --workdir /repo --prompt-file /repo/build/task.txt --image-list '["ID1","ID2"]'
python3 -B /repo/agent/launcher.py result JOB_ID
```

For a live visibility check after the current job ends, import a synthetic
PNG with a known visual feature and start a fresh job. Ask Codex to describe
the attached image without using tools and keep the expected details out of
the prompt. Compare the final response to the image and check the recorded
attachment hash. Run the deterministic tests with
`python3 -B -m unittest discover -s /repo/agent -p 'test_*.py'`.

Live v1 qualification: independent ChatGPT-side synthetic PNG (1,056
bytes) and WebP (472 bytes) were uploaded via begin/put/finish and
downloaded via get over the deployed MCP route, with exact byte comparison
and matching source SHA-256. ChatGPT visually inspected the returned PNG.
Managed job `bf8e51ea6e6a4f4b81da5608d2b051a4` received both original
images through native image arguments, correctly reported their shapes,
colors, positions and readable labels, and emitted no tool-use events.
Both attachment identities are retained in its status. All 39 agent
tests (32 launcher, 7 artifact), 28 existing native Manager tests and
28 recipe/documentation/snapshot checks passed. This qualifies the
laboratory exchange for callers holding bytes. See the native import
results below for the original 19 reference WebPs. These repository-mounted
helpers require no image rebuild or service replacement.

### Native ChatGPT attachment import

Use `artifact_import_file` for one bound file or `artifact_import_files` for an
ordered selection of 1–32 files in one call. The respective tool arguments
`file` and `files` are declared in `openai/fileParams`. Each file object has
`download_url` and `file_id`, with optional `mime_type` and `file_name`.
Select files through the connector so it supplies the temporary download
URLs. Batch results contain a zero-based `index` for each submitted file and
an `all_imported` summary. Earlier publications survive later failures.
Reselect failed originals with fresh bindings if the URLs may have expired.
Repeating a completed import with the same basename and bytes yields the
same artifact ID. If the caller loses the result, inspect the inventory
or repeat the call. Use the returned IDs in order with `--image-list`.

Set attachment configuration through the owner-controlled Compose environment.
Values are read at service startup and invalid values prevent startup of the
affected service.

| Variable | Default and bounds |
| --- | --- |
| `PANOLAB_ATTACHMENT_FETCH_POLICY` | `exact`. Other supported value is the explicit opt-in `public-https`. |
| `PANOLAB_ATTACHMENT_HOSTS` | Unset uses `files.oaiusercontent.com`, `oaisdmntprwestus3x01.blob.core.windows.net`, and `oaisdmntprwestus3.blob.core.windows.net`. A set value replaces the list with up to 64 distinct comma-separated lowercase DNS hostnames. Include existing names you intend to retain. Omit this variable in public mode. |
| `PANOLAB_ARTIFACT_FILE_BYTES` | 16,777,216 bytes. Use the same positive decimal value for Access and Dev, up to 25,165,824 bytes. |
| `PANOLAB_ATTACHMENT_BATCH_BYTES` | 67,108,864 bytes per call. Range is the configured file limit through 268,435,456 bytes. Bytes read during failed body transfers also count. |
| `PANOLAB_ARTIFACT_STORE_BYTES` | 268,435,456 reserved bytes on Dev. Range is the configured file limit through 1,073,741,824 bytes. The 128-entry cap still applies. |

To add a storage hostname, independently confirm it, edit the exact list,
render the Compose configuration and recreate Access from its current image.
For an unconfirmed hostname, use the owner-local inbox and manifest import.
A rejection includes the exact hostname where parseable, stage, code, reason,
corrective action and a correlation ID also present in the owner-local Access
container log. The importer omits URLs, queries, file IDs, and raw upstream
errors from these diagnostics.

The connector file ID and URL are arguments. They do not authenticate the
provider or establish ownership of a storage tenant. Exact mode allows only
the configured hosts and grants no suffix-wide Azure trust. In both modes,
Access only issues direct HTTPS GETs on port 443. It resolves the original
hostname as an absolute DNS name, rejects the entire answer set if any address
is private or special-use, dials a validated address, and verifies TLS for
the original hostname. Both modes also reject Azure's publicly numbered
virtual platform address, `168.63.129.16`, even in a mixed DNS answer. Fetches reject userinfo, IP literals, redirects and
encoded responses. They send no authorization headers or cookies and use no
proxy.

An owner enabling `public-https` accepts that any authorized tool caller can
cause a GET to a publicly addressed hostname. This can reveal the lab's
egress address, invoke a public application endpoint, or reach a service that
trusts traffic from the lab. Only use this mode with controlled DNS and host
or cloud egress rules that block lab, host, management, metadata and other
protected destinations, including locally routed or privileged public IPs.
Keep cloud platform endpoints and protected routes blocked in host-controlled
egress in either mode. Application address checks have no visibility into
local routing, cloud-specific exceptions or upstream IP trust rules. The
consolidated recipe defaults to exact mode. Credentials in a temporary URL
stay scoped to its requested HTTPS destination.

Access stages one file at a time in its existing 32 MiB tmpfs and computes
its byte count and SHA-256. It sends raw bytes over the existing private Dev
Unix socket. Dev reserves quota, independently verifies the bytes and
publishes atomically. Budget the configured store reservation plus one
configured maximum file on the host-backed build filesystem for an in-flight
replacement of a pending upload. Access also needs one file's worth of free
space on its separate tmpfs. A retry of a published ID hashes incoming bytes
without staging a second Dev copy. After interruption, inventory recovery
verifies a published file's size and digest before removing helper staging
that aliases it or matches its bytes. Conflicting bytes are preserved for
owner inspection. Interrupted pending uploads retain their resumable
partial data. A canceled call can leave a published result or pending
reservation. Retry from the beginning after inspecting inventory. It can
take additional calls to retrieve a large result through the existing
range protocol. That protocol requires a client that can assemble and
verify the returned bytes. It does not create a ChatGPT attachment from a
lab artifact. The ISE bitstream envelope remains 8 MiB.

The prior single-file release was qualified live on December 12, 2026 (PST).
After deployment of the first observed Azure hostname, eight original WebPs imported with
exact source size and SHA-256; eleven were correctly rejected on the
second observed hostname. After adding that exact hostname and redeploying,
all eleven outstanding files imported successfully. ChatGPT independently
rehashed all 19 mounted originals and all 19 stored files: 1,398,114 bytes,
19/19 matching sizes and SHA-256 digests, no manual file staging.
Repeating the first import returned the same artifact ID.

Managed Codex job `ec4b114f5f78446ea4576e76df8590a3` received four
representative original WebPs as native image attachments, correctly
described the flash layout, width conversion, Linux adapter and four
attachment configurations without invoking tools, and exited successfully.
The native event record contains only the agent response, not file reads.
A newly rendered 21,399-byte Mermaid PNG was registered and returned to
ChatGPT via two bounded artifact get calls, exactly matching the original
render bytes (SHA-256
`d41ae529ef281f12caf159cf8e83c13a5ec41b6e1fa4ef59b8013131c94d7fef`);
ChatGPT viewed the actual returned image. Evidence is retained under
`build/attachment-import-tests/`, including
`original-19-live-manifest.json`, `owner-recreate.p4ojvPgL/`, and
`return-canary-dklnzsyh/`. Only Dev and Access were replaced; ISE's
fingerprint remained unchanged. No original screenshots or rendered
artifacts are tracked. This evidence applies to the prior release and its
observed hosts.

Native import preserves valid basenames and replaces ASCII spaces with underscores
when the result passes the artifact store's basename rules. For missing or
invalid names, Access uses `attachment.png`, `attachment.jpg`,
`attachment.webp` or `attachment.gif` when it recognizes the corresponding
signature in the bounded download. Other content uses `attachment.bin`.
Supplied MIME metadata does not affect this choice. The tool returns the
artifact ID, name, byte count and SHA-256. Use that ID with the existing artifact and
Codex image workflows.

For an owner-authorized rollout from the canonical checkout, drain engineering
jobs and run `artifact.py gc` in Dev while idle. Use the existing rootless
`engine` and `native` shell functions and provisioned environment from the
[consolidated cutover](#owner-local-consolidated-cutover). Save the accepted
Compose model and the current Access and Dev image references and IDs.
Render and review the candidate with fresh local tags for those two services
before running the build and recreation.

```sh
native -f "$attachment_candidate_override" config --quiet
native -f "$attachment_candidate_override" build development manager-consolidated
native -f "$attachment_candidate_override" up -d --no-deps --no-build --pull never \
  --force-recreate development manager-consolidated
```

The owner-local override only sets `services.development.image` and
`services.manager-consolidated.image` to the selected tags. Confirm the built
image IDs before recreation. For service rollback, use the saved configuration
and an override selecting the prior image references. Verify the saved IDs
before recreating the two services.

```sh
native -f "$attachment_rollback_override" config --quiet
native -f "$attachment_rollback_override" up -d --no-deps --no-build --pull never \
  --force-recreate development manager-consolidated
```

Preserve the host build directory. If also reverting the mounted Python
helper to a revision with a 16 MiB limit, first retrieve
and verify any larger retained files. The old helper cannot inventory a store
containing larger manifests. Arrange owner-approved retention outside that
store before reverting the helper.

After recreation, verify `lab_status`, refresh the connector tools or run
Scan Tools, and check both import tools using original files. The connector
file-array schema and lab-local tests establish the tool interface. Live
connector binding and display require this deployment check. Compare returned
byte counts and SHA-256 values with the mounted originals and stored files.
Native fetches have a 20-second deadline per file, and batches have a
five-minute server deadline. The connector may cancel sooner.
Use one ordered list in a fresh managed Codex job and verify descriptions of
visible details omitted from the prompt. Check the owner-local log with a
sanitized rejection and correlate it with the tool result.

### Verify ISE result retrieval and license evidence

For reviewed native images, verify typed and compatibility ISE operations
over authenticated ingress. Ordinary implementation export uses
`design.bit:export` and writes the validated bitstream to
`/repo/build/ise-artifacts/` through the native development endpoint.
Legacy activation and refresh commands are retired. Keep the existing
worker results and historical record mounts when preparing the
consolidated recipes.

After an owner-authorized deployment, check `ise_toolchain_info` and `@ise14 toolchain_info` for
`not_yet_validated` when the license is readable. Retrieve job
`1795652101955866441` through both normal result routes using
`Artifact: "design.twr"` and verify 71,042 bytes and SHA-256
`a238e8410ad444f76cb12b36c775a88dc64825e6649192c5a66cde554a273a88`.
Check metadata-only retrieval and rejection of an unsupported selector.
Stage and run an approved constrained fixture through the normal build
route. Confirm that both info adapters cite the new successful job, and
that the verified timing report includes its expected constraint target,
coverage and available setup and hold facts. Record source checks and live
licensed evidence separately.

### On-demand ISE setup controls

The separate `docker/compose.setup.yaml` remains available for owner-local
commissioning and repair. Setup is outside the three-service runtime model.
Vendor installation requires the existing approval, terms and checksum
validation.

### Controlled development image upgrade

The existing `host/build-modern-image.sh` builds the guarded modern base
image. The consolidated development recipe adds the native MCP binary to
that base. The legacy development replacement helper retains read-only
`--preflight`; container replacement and USB profile activation through
that helper are retired. Source validation does not change the currently
running developer or its rollback resources.

### Retire superseded Docker resources

Use the existing authorized rootless Engine. Once the replacement passes its
applicable live checks and its reviewed source is published, reconcile the
actual container/image inventory against the deployment's recorded IDs.
Keep the canonical running services and `:local` image tags. Remove only
the exact stopped superseded containers and their unused image tags, the
unused test images created for the replacement, and redundant candidate tags
that resolve to the same verified canonical image. Check the exact IDs and
container references before removal; use non-force `docker container rm`
and `docker image rm` for the selected resources only. Do not remove
volumes, private mounted data, shared build dependencies, or unique
engineering evidence. Recheck the normal authenticated service health and
inventory. No broad prune or persistent rollback image collection.

The consolidated source recipe is `docker/control/Native.Dockerfile`.
The private licensed ISE media, license and owner configuration remain
prerequisites. Current verification is limited to source and recipe checks.

### Disposable unattended ISE 14.7 acceptance

Disposable vendor installation creates infrastructure and is owner-local
only. Native access rejects `@ise-e2e start` and `preflight`;
historical status/result reads remain available. The previously accepted
[disposable ISE evidence](EVIDENCE.md#disposable-ise-installation) is
historical, not permission to provision another container remotely.
Normal staging and licensed builds use the existing ISE worker and never
require new Docker objects. A fresh installation requires separate owner
approval and the pinned media and acceptance policy.

For the existing worker, the ordinary laptop owner may run the read-only
`python3 -B host/ise14-bringup.py verify-existing-worker-license` check from
the canonical checkout. It verifies protected original/staged license
identity, the existing read-only mount and the node-locked Ethernet MAC
against the managed rootless worker, reporting only PASS or a failure
category. This does not reinstall, restart, program hardware, or print
license contents. It is configuration evidence, not a new licensed build.

## 5. Source synchronization boundary

The canonical checkout is `~/Projects/repos/panolab-direct-main`.
Use the current approved branch reported by `repo_branches`; do not
infer it from the directory name or historical milestones. At the LM1
freeze `main` and `development` were identical at `006b6ee`. Subsequent
owner-approved focused branches are described below. Promotion to `main`
requires explicit owner acceptance. Use guarded fast-forward sync only while the checkout
is clean and source history permits it; never reset or force-push
to hide divergence. Follow [development and publishing](#working-milestone-and-commit-discipline)
and [LM1 evidence](../specs/LAB_MILESTONE_1.md).

### Focused branch workflow

Use `repo_branches` to check local and published revisions, `repo_branch_create`
to create and switch to a new approved local work branch from synchronized
`development`, and `repo_branch_switch` to select an existing published branch.
The owner-directed `prp` branch is established directly from the approved
PMC baseline and selected as a published branch; the development-based
creation operation does not create PRP. The owner-directed
`openfpgaloader-pano-g2-rev-b` branch is established from the approved
published PRP baseline, not from development. In the restricted single-tree
configuration, the owner selects published branches locally with the same
clean/synchronized and engineering-idle prerequisites; remote branch
creation/switching remain disabled.

The owner-directed platform branch originates directly from published
openfpgaloader-pano-g2-rev-b revision
80bc77fd6265f55f395c9fa623899714e3522334.
Its admission and activation use the restricted owner-local procedure,
not the development-based branch creation operation.
The current checkout must be clean and identical to its live GitHub branch
before switching; commit and publish selected work first. Existing target
branches may fast-forward only; unpublished or divergent targets are refused.
`repo_push` publishes the active approved work branch without force, including
first publication of a newly created branch. Do not create another checkout or
container for a branch. `main` is read-only through the source gateway except
for synchronization to its already-published revision. Review integrations
separately and follow the owner-approved branch scopes in `AGENTS.md`.

Repository source maintenance includes ordinary additions, modifications and
deletions, including infrastructure recipes and policy source. In the gateway,
root admission includes public documentation, shell scripts and Makefile.
Top-level Docker admission includes Compose and Dockerfile recipes. The two
retired top-level legacy Compose files are eligible only as tracked deletions.
Use development tools to remove source in the working tree and pass exact
paths to `repo_commit`. For a larger milestone, split it into coherent
batches of up to 20 explicit files, then publish once the checkout is clean.
Preserve pinned upstream and frozen source, provenance, and private and
generated data boundaries. The owner controls actual deployment, installed
security controls, credentials and privileges.

### Scoped GitHub push

Use the private Git gateway in the access service for direct pushes. Keep GitHub write
credentials out of the modern development container.

The token goes in this ignored, owner-private file.

```text
${PANOLAB_CONFIG_DIR}/github-git-auth/github-push-token
```
The containing directory is mode **0700**, token file **0600**. The consolidated access recipe mounts that directory read-only at `/run/panolab-git-auth`. Owner credentials and operational data are stored in the external roots. No GitHub credential goes in the runtime `.env`, `~/.gitconfig`, a remote URL, git command-line argument, Dockerfile, test log or chat.

The helper [`docker/control/github_askpass.py`](../docker/control/github_askpass.py) is enabled **only** for the gateway's allowlisted push. It reads the token directly from the read-only mount. The gateway continues to verify the expected GitHub origin and clean working tree, refuses force pushes, and permits direct pushes **only** to the active, approved work branch (`development`, `pmc`, `applications`, `anchor`, `prp`, `openfpgaloader-pano-g2-rev-b`, or `platform`). The existing gateway denies pushes to `main`.

#### Owner-local setup and renewal

1. In your browser, use [GitHub fine-grained personal access tokens](https://github.com/settings/personal-access-tokens/new). Choose owner **`sirchuckalot`**, access to **only `panolab-direct`**, repository permission **Contents: Read and write**, and a finite expiration. Metadata read permission is added automatically. Do not select broad organization/all-repository scopes.
2. From the local checkout, run the provisioning command as the ordinary
   laptop user. It prompts without echoing the token and writes the private
   file. The legacy gateway-only rebuild and redeploy were retired.

```bash
cd "$HOME/Projects/repos/panolab-direct-main" && bash ./panolab-install.sh --enable-github-push
```

**Never paste a token into ChatGPT or send `github-push-token` file contents.** If it expires, revoke it in GitHub and use the same owner-local renewal workflow after inspecting the existing private file; the script deliberately refuses silently overwriting an existing credential.

The gateway permits explicit-file commits of at most 20 paths, checks parent
directories and recognizes the approved `research/` root. For larger atomic
changes, use reviewed local staging or the connected integration. Verify the
expected remote SHA after publication. Historical authentication results are
in [the evidence index](EVIDENCE.md#scoped-github-authentication).

### OFL-B-R3 controlled upstream source development

This procedure applies only after owner-local activation of the reviewed
manager and Git gateway revision and normal authenticated-path verification.
On `openfpgaloader-pano-g2-rev-b` only, the existing `repo_write` and
explicit-file `repo_commit` interfaces admit text files under
`third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/`
and that snapshot's `files.sha256` and `upstream.toml`. Source-text extensions
and Makefile are explicitly admitted; generated binary extensions are denied.
The manager filters the exact path; the gateway independently checks the
actual active Git branch, path safety and integrity before accepting a
commit. The original license, central registry, unrelated snapshots,
xc3sprog reference, frozen Rescue and research paths remain protected.
The dev container's third_party mount stays read-only, and build/ remains
the only generated-output root. No additional direct filesystem write
authority or branch switching is granted.

After a deliberate source edit, calculate the current complete source
manifest in dev (read-only) using sorted relative paths and SHA-256.
Use the existing authenticated repository write interface to refresh
`files.sha256` and update only `file_count` and
`file_manifest_sha256` in `upstream.toml`, adding
`local_modifications = true` and
`local_base_commit = "70ec1d1abc3ba87b331f122833a86b5e2e01212c"`.
Preserve all original provenance/selection fields and the license bytes.
The pristine import is recoverable from that Git commit; the live
snapshot is not described as pristine after modification.
Then run the registry and revision-specific tests from the canonical
source. Select all changed source and both metadata files together in
the explicit-file commit; incomplete manifests, wrong origins, omitted
changes and unauthorized paths are rejected before staging.
Git history, not another source checkout or patch queue, records changes.
The existing 20-file explicit commit limit remains in force.

This gateway-mediated access enables the authorized ChatGPT fallback
without a new dev mount. It does not give the in-container Codex CLI a
new writable upstream filesystem; independent Codex revalidation remains
required, and any future additional write capability must be reviewed
under the existing owner-directed process. Owner-local infrastructure
activation is required; remote deployment and permission bypass remain
prohibited. See the [native build procedure](../boards/pano_g2_rev_b/spi_bridge/README.md#canonical-native-source-and-build-ofl-b-r1r2).

## Development and verification

Follow [engineering session policy](../AGENTS.md) and the
[source and project standard](../specs/PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md).

### Choose the test venue

| Goal | Default execution |
| --- | --- |
| Bash/Python/Go lint and unit tests, HDL simulation and synthesis checks | Existing laptop development container; output under `/repo/build` |
| Dependencies, incompatible fixtures and repeatability experiments | Existing dev, using scoped temporary builds under `/repo/build`; no per-tool container |
| Rootless Docker, systemd/cgroups, mounts, authenticated MCP, network and Codex behavior | The **actual laptop** and running PanoLab services; never hosted CI as proxy |
| Licensed ISE, bitstream implementation and reproducibility | Separately approved persistent laptop-local ISE worker |
| JTAG/Etherbone, FPGA identity, configuration or flash | Owner-authorized physical laptop/board environment with recovery |
| Repository hygiene, deterministic clean-environment unit/lint/security checks | Local first; optional small, explicitly justified CI gate |

GitHub Actions is legitimate CI for fast reproducible checks,
review gates and platform portability tests. It is **not** a substitute
for the laptop's Docker/rootless setup, private credential environment,
licensed ISE or hardware. Before adding a workflow, state the concrete
question, clean-runner assumptions, trigger, timeout, cost budget and
what PASS can establish. No Actions workflows are required or shipped
in this baseline. Avoid hosted KVM and push/CI debugging loops.

### Working milestone and commit discipline

Follow the binding [development process](../AGENTS.md#mandatory-development-process)
and [repository ownership rules](../AGENTS.md#repository-ownership) when
planning, reviewing and publishing milestones.

Engineer directly in the canonical checkout; use its ignored root `build/`
for output. No candidate checkout or external development workspace.
Do not commit and push each trial. Commit and push meaningful, coherent
verified progress at the established publication boundaries.
Use `lab_status` and `repo_status` to inspect the laptop baseline and compare
the reported source revision with the current approved GitHub work branch. Use the connected
GitHub integration for publication, or follow the owner-local
[scoped GitHub push setup](#scoped-github-push) to enable the gateway route.
Before calling `repo_sync`, verify the published GitHub SHA and confirm that
the gateway supports the branch and both histories share ancestry. Apply
the remaining binding sync conditions and check `repo_status` afterward to
confirm the expected revision and a clean checkout.

### Local source checks

For a separately scoped audit of the frozen Rescue checkpoint, verify source bytes before compiling:

```sh
python3 shared/source_registry.py verify --project projects/rescue/project.toml
PANOLAB_LAB_MAC=02:00:00:00:00:01 bash projects/rescue/build.sh
bash projects/rescue/test.sh
```

Use the provisioned modern development toolchain; output is isolated
under `/repo/build/rescue-g2b/` through the source registry. Frozen historical
scripts are not ordinary development entry points.
The historical G2 source checks and the platform suite are
separate test gates.

Use an approved laptop container with the project available:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_litex_recipe.py' -v
python3 -m unittest discover -s tests -p 'test_upgrade_reconcile.py' -v
python3 -m unittest discover -s tests -p 'test_bios_overlay.py' -v
bash -n panolab-install.sh host/rootless-install.sh
python3 -m py_compile docker/control/ise_direct.py docker/control/repo_gateway.py
```

The Go MCP manager and vendor MCP worker have in-tree Go tests,
normally executed inside locally built Go toolchain stages or
an approved local Go container. Keep the external
`tests/fixtures/ise_counter/` RTL/manifest and
`tests/ise_mcp_smoke_client.py` separate from the vendor worker.
The fixture is not a bitstream ready to program.

The [BIOS warning cleanup](EVIDENCE.md#toolchain-warning-cleanup) uses
six SHA-256-guarded, build-output-only overlays for the exact pinned
LiteX/Compiler-RT sources: no blanket warning suppression or rewrites
of the pristine upstream checkouts. A full G2 source build with zero
compiler/link warnings and RX/RW (not RWX) BIOS ELF LOAD segments
passed in the laptop development container. Docker image construction
uses owner-local Buildx on the existing rootless Engine, never a
second BuildKit service.

**Unified modern development image:** All open-source FPGA development tools share [one Dockerfile](../docker/modern/Dockerfile). Dedicated legacy vendor ISE remains separate. The [controlled dev-only upgrade](#controlled-development-image-upgrade) verifies source history and mounts and requires retirement of the stopped superseded container after accepting and publishing a rebuilt image. Do not delete or recreate the running lab merely to add another HDL package.

See the [early LiteX BIOS bootstrap and source-build evidence](EVIDENCE.md#litex-bootstrap). The image
pins seven upstream checkouts and Python build versions; standard LiteX
BIOS builds do not require copying old Pano FPGA frameworks. A clean
workspace-install PASS and static recipe tests do **not** demonstrate
a new Docker image build, ISE bitstream, real FPGA boot, or TAP Ethernet
simulation (upstream TAP setup still needs a nonprivileged solution).

Under the restricted sequential experiment, the standalone development
container uses the canonical checkout at `/repo` and ignored `/repo/build`.
Git administration and protected source remain masked or read-only. There
are no secondary engineering checkouts.

```sh
python3 -B -m unittest discover -s /repo/tests -p 'test_panolab_csr_demo.py' -v
```

On the owner-host checkout, rerun the full source suite; tests
requiring Icarus/Yosys report `SKIP` if those tools are not installed
there, so a passing **container** simulation is still required.
For runtime changes, syntax and source tests are insufficient:
validate actual service and authentication behavior on the laptop.
Vendor/physical acceptance requires separate authorization and tests
per [architecture](ARCHITECTURE.md) and [security](ARCHITECTURE.md#security-and-trust-boundaries).


### Verify the pinned LiteX environment

In the modern dev container, load and verify the installed environment offline.

```sh
. /opt/panolab/litex/env.sh
python3 /opt/panolab/recipes/litex-bootstrap.py \
  --prefix /opt/panolab/litex \
  --lock /opt/panolab/recipes/litex-upstream.lock.json \
  --requirements /opt/panolab/recipes/litex-requirements.txt --verify-only
```

The image build fetches pinned public dependencies. Runtime verification uses
the installed pins. Advance corresponding source locks, the image marker and
verification evidence together when changing versions.

### Optional LiteScope hardware diagnostics

LiteScope is an owner-approved reusable development dependency, not a
production PMC/PRP component. The central source registry selects the
[BSD-2-Clause upstream snapshot](../third_party/litescope/b28dccce/upstream.toml)
from [Enjoy-Digital LiteScope](https://github.com/enjoy-digital/litescope/tree/b28dcccea1009fa983684cabd55e61e4082d53a1).
The pinned import includes the synthesizable analyzer, host drivers and
waveform export utilities. No separate container, global package
installation, permanent debug transport or automatic instrumentation is
required.

For a new diagnostic task, choose the signals, capture clock domain,
depth, trigger and host-access transport appropriate to that design.
Explicitly select LiteScope alongside the project's pinned compatible
Migen/LiteX dependencies in the diagnostic source configuration; use
`shared.source_registry.resolve` to validate the selected sources before
adding them to that diagnostic process's Python path. Keep normal PMC and
PRP manifests unchanged; their exact dependency sets intentionally
exclude LiteScope. A future dedicated diagnostic project/profile must
declare its own entry point and source closure rather than relax those
production checks. The source registry's verification API can also be
used for a non-hardware smoke check with an in-memory dependency selection.

The upstream `LiteScopeAnalyzer` accepts a design-specific signal list;
the host `LiteScopeAnalyzerDriver` uses the exported analyzer layout and
an explicitly chosen compatible CSR access transport. Export digital
traces in VCD/CSV or other supported formats for inspection. Keep capture
data and generated debug bitstreams under the ignored build root.
Diagnostic builds have separate artifact identity and qualification;
instrumentation can affect routing, timing and resource use. No analyzer
or transport is automatically embedded in a production image. Remove
task-specific instrumentation after diagnosis, preserving only the
validated production correction and useful evidence. Physical loads and
debug access still require the existing operation-specific approval.

The [GMII clock correction](../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10)
is the original successful hardware troubleshooting example, not a
required diagnostic implementation. On 2026-12-10 the optional snapshot's
source and license hashes passed the registry verification; a generic
8-bit, 32-sample analyzer was constructed and its host driver imported
from the selected source in the normal dev container. Production PMC
and PRP dependency resolution separately passed with four and nine
components, respectively, and neither selected LiteScope. This smoke
check does not qualify an arbitrary future instrumented design or
transport.

### Buildx and the guarded rollback cleanup

The [owner-local installer](../host/install-rootless-buildx.sh) pins Buildx
v0.36.1 and checks the release binary against its recorded SHA-256. It installs
under `~/.docker/cli-plugins` when needed and preserves a working plugin.
A missing binary requires network access. Image builds use
`docker buildx build --builder default --load` with the existing rootless
Engine's default Docker driver.

The historical, separately approved `bash ./panolab-install.sh --finalize-maintenance`
checks the rootless Engine, reviewed image and running dev identity, mounts,
tools and Buildx driver. Its only removal target is the exact stopped
`panolab-direct-dev-1-rollback-20261124T020818Z` with matching image and
workspace. The operation fails closed on mismatch and is idempotent if absent.
See the [original acceptance and scope](EVIDENCE.md#toolchain-warning-cleanup).

## Owner-local storage recovery

The [original cutover and rollback runbook](EVIDENCE.md#external-storage-cutover)
is revision-locked. Use an owner-local terminal because stopping ingress
disconnects the tunnel. Block submissions, drain all jobs, quiesce writers
and preserve the previous source, exact image and container IDs, restart and
mount metadata, private inputs and the metadata-only migration journal outside
the checkout. Recheck image IDs and ownership before any replacement action.

At the recorded historical revision, use the original helper's read-only preflight and repeat its dry-run before
moves. Disable recorded restart policies before stopping the old containers,
tunnel first and maintenance last. Keep the old containers and tags available.
The storage helper checks overlapping live binds and journals same-filesystem
renames. Verify the read-only source and Git mask, writable mount scope,
authenticated and anonymous MCP behavior, Codex and resource limits, and
normal setup and ISE operations after replacement.

For rollback, stop and remove only identified replacements, preserve the
original RPC volume and network, and reverse the journal with the candidate
source while affected writers are stopped. Verify legacy paths, entry
identities and modes before starting any original container. Restore the
previous source, names, tags and restart policies by recorded ID, start only
the original running set with the tunnel last, and verify the original
authenticated interface. Keep services quiescent and retain the journal if
a rename cannot be reconciled.

## Owner-local JTAG cable qualification

The [modern development container](#modern-container-jtag-source-and-owner-local-qualification)
is the selected PRP-2/R1 and R3 design. The prior source entry point
[host/jtag-detect.py](../host/jtag-detect.py) implements the fixed host-side
operation described here for context. It initializes the enrolled cable's FX2
RAM from a cold start and checks the target's ordered JTAG IDCODEs. Reserve
physical use for a separately approved target, operation and recovery path.
The command takes no arguments and returns one bounded JSON result. A
successful result has `status: detected` and an ordered `idcodes` array
of zero-padded words reported by the loader. The wrapper requests 750 kHz.
A rejection has `status: rejected`, a bounded `reason` and nonzero exit.
An attempt may load the cable's volatile firmware before rejecting a later
check. Power-cycle the cable after a rejected attempt and resolve the failure
before trying again.

### December 6, 2026 owner-local diagnostic

The owner observed cold USB identity `03fd:000d` at the privately recorded
port. `fxload -t fx2` loaded the ISE 14.7 `xusb_emb.hex` into FX2 RAM
(7,458 bytes across 85 segments), then reset the FX2 CPU. The cable
reenumerated on the same port as Platform Cable USB II, `03fd:0008`.
The initial warm-PID override failed because the driver tried its default
firmware. The working diagnostic used openFPGALoader v1.2.0 (tag commit
`befbab4`) with XPCU enabled, the cold PID, and explicit firmware:

```sh
./approved-openFPGALoader --cable xilinxPlatformCableUsb --pid 0x000d \
  --probe-firmware ./xusb_emb.hex --freq 750000 --detect
```

Before the device-table patch, the loader reported unknown IDCODE
`0x3401d093` (raw revision nibble `3`). With the change it reported one
device at index 0, `idcode 0x401d093`, manufacturer `xilinx`, family
`spartan6`, model `xc6slx150` and IR length 6. It reported FX2 version
`0404`, CPLD version `1200`, status `43` connected, and an actual rate
of 750,000 Hz. The zero-padded normalized IDCODE `0401d093` provides no
raw revision reading, board revision, FPGA package or speed grade.

This was a historical diagnostic build with a one-line device-table edit.
The active modern recipe now uses unmodified upstream source. The raw
IDCODE observation is retained; recognition by a stock utility is separate
from USB forwarding.

The diagnostic did not capture source, binary or firmware SHA-256 values.
For the next approved owner-local repeat, record
`sha256sum src/part.hpp ./approved-openFPGALoader ./xusb_emb.hex` in
the private qualification record using those exact inputs. Power-cycle the
cable, confirm `03fd:000d` at the enrolled port, then run the command above
directly from cold and record the warm identity and scan. The December 6
observations leave integrated cold detection, runtime USB isolation and
independent recovery unverified.

### Modern container JTAG source and owner-local qualification

The platform branch integrates the reconciled native openFPGALoader v1.2.0
source from the canonical snapshot at upstream revision
`ea44bb1beab9057da40815ef34df3e5b05938e76`, with the reviewed local changes
and all admitted cable/vendor features. The existing installed stock
recipe remains operational until H4 build verification and H5 deployment.
The new recipe label is `modern-unified-dev-20261209-native-ofl`.

The existing installer and guarded dev-only upgrade both call
[the owner-local unified image builder](../host/build-modern-image.sh).
It requires a clean reviewed canonical revision, verifies the central
source registry, and supplies only the exact snapshot, board build helpers
and one qualified bridge file as scoped BuildKit contexts. On first
admission the helper preserves the exact 8168-byte bridge (SHA-256
`24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41`)
under the existing private data root in
`qualified-artifacts/openfpgaloader/<bridge-sha256>/`. It never overwrites
a retained artifact; subsequent builds use that durable input without
access to temporary build output. If the artifact is unavailable or
different, stop and recover the exact licensed ISE export. Raw flash
backups, device identities and credentials are excluded.

The Docker recipe compiles the tracked source, installs checked Ubuntu
dependency packages using the existing nine-archive lock, installs 117
upstream runtime bridge assets from the exact pinned upstream Git
object plus the qualified Pano bridge, and runs the maintained native
regressions against the installed executable. The native data directory
is `/usr/local/share/openFPGALoader`; no manual bridge environment variable
or workspace binary is needed. The installed source/asset/executable
and toolchain evidence is in `/usr/local/share/doc/openfpgaloader`.
The image probe `/usr/local/libexec/panolab/verify-openfpgaloader`
checks the exact installed files, board/device/cable listings, XVC and
library closure without physical access. The system-linked build
intentionally removes the development RPATH; compare its actual binary
and dependency identity with the known-qualified development reference
and complete renewed H5 physical qualification before claiming equivalence.

For H4 build-only verification, the owner may run from the reviewed
canonical checkout:

```sh
bash host/build-modern-image.sh "$(pwd -P)" "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
```

This builds the normal image tag without replacing the running dev.
Use the existing controlled upgrade only after H4 verification and
publication. The stock `fxload` and private owner-provided
`xusb_emb.hex` procedure remain unchanged; firmware is never baked
into the image. The earlier stock recipe and its measured USB forwarding
evidence below remain historical until H5 is accepted.

The owner has deployed the stock recipe and enabled the Xilinx profile.
Normal remote execution, native compilation, warm USB open-close and 44
platform regression tests passed. Leave USB enabled for routine work.
Use the existing remote development interface rather than asking the owner
to invoke Docker or reconfigure USB. For an approved target-identification
operation, the stock loader can be run directly inside dev with the private
firmware path, as below. A warm scan returned raw IDCODE `0x3401d093`
without reported USB transfer errors; the upstream part table does not
recognize that device. Do not patch the loader merely to qualify forwarding,
accept a failed chain scan as complete, or claim recovery from this evidence.

```sh
openFPGALoader --cable xilinxPlatformCableUsb --pid 0x000d \
  --probe-firmware /run/panolab-usb/xusb_emb.hex --freq 750000 --detect
```

For the dedicated board-support branch, the newer [qualified development
commands and capability matrix](../boards/pano_g2_rev_b/spi_bridge/README.md#current-operating-baseline-and-capability-matrix)
cover native board selection, SRAM, flash readback, scoped historical
program/verify, normal boot and temporary XVC. The tracked candidate is
not the installed stock binary above. Use only specifically authorized
physical operations; keep the existing cold firmware procedure and
private recovery artifacts. H4/H5 installation is not yet qualified.

Use independent stock utilities and bounded read-only diagnostics for
further authorized identification. If the device is not already warm, the
original firmware can be initialized with stock fxload from within dev,
then accessed from a fresh process; resolve the current node by its actual
identity and port before use. Do not automatically replay firmware writes.

After review and separate deployment authorization, use the existing
[controlled upgrade](#controlled-development-image-upgrade) on the laptop.
Use the clean published source baseline. After recreating development from
the reviewed Compose recipe, verify the built image and running dev locally
with the programmer disconnected.

```sh
dev_docker() { docker -H "unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock" "$@"; }
dev_docker exec panolab-direct-dev-1 sh -ec '
  test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0"
  cables="$(openFPGALoader --list-cables)"
  printf "%s\n" "$cables" | grep -E "^xilinxPlatformCableUsb[[:space:]]"
  printf "%s\n" "$cables" | grep -E "^dirtyJtag[[:space:]]"
  command -v fxload
  openFPGALoader --list-fpga >/dev/null
  test -d /dev/bus/usb
  test -r /run/panolab-usb/xusb_emb.hex
'
```

#### Activate or revoke USB on the laptop

The consolidated development fragment uses the existing `xilinx` layout.
It binds the entire host `/dev/bus/usb` at the same container path and the
single licensed `xusb_emb.hex` from the external config directory at
`/run/panolab-usb/xusb_emb.hex`. Both binds are read-only with private
propagation. Place the original
firmware in the config directory as an ordinary owner-owned, nonempty
regular file with mode `0600`. Keep the firmware out of Git and images.

The directory exposes all USB nodes and tracks newly created nodes. Read-only
mount metadata does not prevent opening character devices for USB transfers.
Host DAC/ACL, LSM and the running rootless runtime determine which opens
succeed. The profile supplies no Docker device mappings or cgroup rules.
Use only the owner-approved attached equipment during the session. The
existing scoped owner udev rules are the sole host customization. A generic
example, with `<owner>` replaced locally by the ordinary Docker owner's
account, is below. PanoLab never writes rules or reloads udev.

```udev
SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="03fd", ATTR{idProduct}=="000d", OWNER="<owner>", MODE="0600"
SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="03fd", ATTR{idProduct}=="0008", OWNER="<owner>", MODE="0600"
```

For an owner-approved profile transition, update the development bind set
and recreate the container. Use the `dev_source.py` definitions and USB
preflight for the selected layout. The `usb` layout keeps the device
directory bind alone. The `disabled` layout drops both USB binds.

#### Qualify USB access with separate physical approval

First disconnect the programmer from the FPGA. Verify the container UID map,
exact mounts, propagation, capability settings and device fields with the
owner's rootless Docker socket. Resolve each current node from sysfs VID/PID
and the observed port chain. Perform an open-close without I/O as the owner
and in dev. Record the exact errno and phase if access is denied, and keep
forwarding disabled if the rootless runtime cannot support the approved config.

```sh
dev_docker exec panolab-direct-dev-1 cat /proc/self/uid_map /proc/self/cgroup
dev_docker exec panolab-direct-dev-1 stat -c '%F %t:%T' "$node"
dev_docker exec panolab-direct-dev-1 python3 -B -c \
  'import os, sys; os.close(os.open(sys.argv[1], os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW))' "$node"
```

Check private read-only mount options for the USB directory and, in the
`xilinx` profile, the firmware. Verify cold and warm node access and dynamic
hotplug, preferably using the normal authenticated agent execution path.
An open-close without I/O of the enrolled node confirms the usable USB
boundary. The earlier owner-local tests demonstrated firmware loading,
reenumeration and a fresh-process warm device open. Subsequent experimental
driver modifications did not resolve a JTAG reply-size discrepancy; those
are utility-specific findings, not USB forwarding failures.

Stop the forwarding qualification at the USB boundary. Use stock tools
inside the running container for separately authorized cable/target work.
Do not require a successful FPGA IDCODE scan while the FPGA is disconnected.
Do not replay failed hardware writes automatically. Target identification,
programming, flash and independent recovery remain separately qualified
operations. Revocation stops/replaces dev to close USB descriptors and
restores the disabled profile; verify both mounts are absent. Enabled
processes may perform raw USB I/O subject to host permissions.

### Pano G2 SPI readback

For an expressly authorized readback of a connected XC6SLX150 target,
the Pano community's [xc3sprog procedure](https://github.com/tomverbeure/panologic-g2/wiki/xc3sprog)
uses a board-specific SRAM bridge that preserves JTAG reference voltage.
Do not load a generic bridge merely because the FPGA part matches.
The stock installed openFPGALoader v1.2.0 lacks this non-T LX150 ID entry
and Pano board profile. The verified alternative used the unmodified Ubuntu
Noble `xc3sprog` package `0+svn795+dfsg-4` and its runtime dependencies
extracted into the existing private ignored build area, not installed on
the host or into a replacement image. Use the actual current cable and
target identity and exact known bridge before any volatile loading.
The [upstream Pano bridge](https://github.com/skiphansen/pano_blocks/blob/master/cores/xc3sprog/xc6slx150.bit)
matched three owner-supplied archives, SHA-256
`af66b86bd1cf0aece5efe423ace7d6e4520141b29692c8eb91f30e702fe012c4`.
The observed read-only command form (from within the private build directory,
with the extracted runtime's library path) is:

```sh
runtime/usr/bin/xc3sprog -c xpc -v -j
# Load only the authorized volatile bridge, then probe 64 KiB:
runtime/usr/bin/xc3sprog -c xpc -Ixc6slx150.bit probe.bin:r:0:bin:65536
# Reuse loaded bridge for reads, with explicit byte offsets/lengths:
runtime/usr/bin/xc3sprog -c xpc -I chunk.bin:r:0:bin:1048576
```

Use fresh file names, private permissions, explicit read-only action `r`,
binary output, and bounded chunk sizes; never supply erase or write flags.
Check actual JEDEC identity and capacity, exact output lengths, ordered
address coverage and all transfer diagnostics. Concatenate contiguous
chunks and compare a second full read with different chunk boundaries.
Retain both raw images and private provenance/geometry/sector-hash manifest;
never commit them. The observed M25P128 geometry is 16 MiB, 256-byte pages,
64 256-KiB sectors. Identical reads are not proof of restore success or
historical factory identity; preserve all flash and reconcile actual
protected regions before any later approved mutation. The bridge may
remain loaded until an explicitly planned return to boot configuration.
The [board notes](../boards/pano_g2_rev_b/README.md#physical-access-and-recovery-qualification)
record scope and open qualifications.

### Retained owner-local detector

The previously published standalone detector remains available for separately
authorized host-side diagnostics. The superseded native MCP service was
retired; the modern container is the selected integration path.

#### Enroll and install locally

1. Independently establish the target, ordered IDCODEs and cable model from
   applicable BSP, device and recovery evidence. Obtain the vendor cable
   firmware privately and record its provenance. Inspect and qualify the
   exact openFPGALoader v1.2.0 build with the XPCU backend enabled. Record
   its version, build options and digest. The upstream XPCU backend looks up
   the selected cold VID/PID and subsequently opens `03fd:0008` by VID/PID.
   Its two USB opens are not port-bound. Confirm that the selected cold
   pair and firmware actually produce the expected warm pair on this
   cable. The observed Platform Cable USB II profile uses `03fd:000d`
   and ISE 14.7 `xusb_emb.hex`. Inspect
   [the release driver](https://github.com/trabucayre/openFPGALoader/blob/v1.2.0/src/xilinxPlatformCableUSB.cpp)
   and [FX2 initialization](https://github.com/trabucayre/openFPGALoader/blob/v1.2.0/src/fx2_ll.cpp).
2. Use a dedicated non-login host account and private group, both named
   `panolab-jtag` in the commands below. Give that account no agent,
   container, deployment or other device-access groups. Use owner-controlled
   host USB policy to grant its group read/write access only on the enrolled
   physical port and only for the verified cold and warm identities.
   For udev, match `SUBSYSTEM=="usb"`, `ENV{DEVTYPE}=="usb_device"`, the
   **full exact** controller/port `DEVPATH` (canonical sysfs path with
   `/sys` removed), and `ATTR{idVendor}`/`ATTR{idProduct}` in one rule per
   allowed pair. Assign the private group and mode `0660` to those nodes.

   ```text
   SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", DEVPATH=="<enrolled DEVPATH>", ATTR{idVendor}=="<vid>", ATTR{idProduct}=="<pid>", GROUP="panolab-jtag", MODE="0660"
   ```

   Check effective ACLs and rule ordering, including generic programmer
   rules and login-session grants. All other usbfs nodes must deny writes
   to the service account for the entire operation, including after
   hotplug. The script's before/after permission checks complement this
   continuously enforced host boundary. Keep the enrolled cable attached
   to the board and under owner physical control during the operation.
3. From the administrator's local session, stage **reviewed** source and
   approved inputs outside the agent-writable checkout. The following
   installation commands use `./reviewed-jtag-detect.py`,
   `./approved-openFPGALoader`, `./private-cable.hex` and
   `./enrollment.json` from that staging directory. They assume a
   systemd Linux host with Python 3.11 or newer.

   ```sh
   install -d -o root -g root -m 0755 /usr/local/libexec/panolab-jtag
   install -d -o root -g panolab-jtag -m 0750 /etc/panolab-jtag
   install -o root -g root -m 0755 ./reviewed-jtag-detect.py /usr/local/libexec/panolab-jtag/detect
   install -o root -g root -m 0755 ./approved-openFPGALoader /usr/local/libexec/panolab-jtag/openFPGALoader
   chgrp panolab-jtag /usr/local/libexec/panolab-jtag
   chmod 0750 /usr/local/libexec/panolab-jtag
   install -o root -g panolab-jtag -m 0640 ./private-cable.hex /usr/local/libexec/panolab-jtag/cable.hex
   install -o root -g panolab-jtag -m 0640 ./enrollment.json /etc/panolab-jtag/enrollment.json
   test -e /etc/panolab-jtag/detect.lock ||
     install -o root -g panolab-jtag -m 0640 /dev/null /etc/panolab-jtag/detect.lock
   ```

   Enrollment contains exactly these keys. Use the dedicated account's
   numeric `uid`, the observed full canonical USB sysfs `port`, the
   observed lowercase `cold` VID:PID, the lowercase SHA-256 values
   `loader_sha256` and `firmware_sha256`, and a nonempty ordered `chain`.
   Each chain item has an eight-digit lowercase hexadecimal `idcode`
   (without `0x`) and a boolean `ignore_revision`. Default that boolean
   to false. Set it true only with a device-specific justification for
   ignoring bits 31:28. Keep the qualification record and firmware private.
   For the measured loader profile enroll `0401d093` with
   `ignore_revision: false` to match the exact normalized word. This
   setting compares the reported word and cannot verify the raw nibble.
   Perform installation changes while the operation is idle.
4. With physical approval in place, first qualify the effective isolation
   under hotplug. Verify that an identical cable on a different port,
   including one connected after launch, cannot be opened for USB writes
   by the runtime identity. Test this under the actual launch isolation
   and repeat it after replugging and after a reboot. Confirm access for
   both USB identities on the enrolled port. Check that a cable on the
   wrong port, an ambiguous preflight and a changed enrollment reject.
   If the permissions are broader than intended, stop before detection.
5. With the enrolled target attached and the cable power-cycled, use the
   following fixed administrator-local launch. Record cold and warm
   observations, the exact pinned binary and firmware identities, and
   the resulting IDCODEs. Repeat from a cold cable to qualify reconnect.
   End physical verification at IDCODE and retain evidence for the
   separately evaluated R1 identity and R3 independent recovery criteria.

   ```sh
   systemd-run --quiet --wait --pipe --collect --unit=panolab-jtag-detect \
     -p User=panolab-jtag -p Group=panolab-jtag -p NoNewPrivileges=yes \
     -p PrivateNetwork=yes -p ProtectSystem=strict -p ProtectHome=yes \
     -p RuntimeMaxSec=30s -p TimeoutStopSec=2s \
     /usr/local/libexec/panolab-jtag/detect
   ```
