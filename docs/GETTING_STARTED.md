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

### Clean-host prerequisite admission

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

1. Launch an **independent disposable Linux x86_64 VM/host** with a
   known OS image and confirmed owner approval for first-time OS setup;
   it must not share the working laptop's Docker images, volumes,
   Git checkout or secret directories.
2. Record the clean baseline, rootless prerequisites, image/cache
   state and absence of PanoLab services. Run
   `bash panolab-install.sh --fresh-host-check` and record all blockers.
3. Establish the host runtime explicitly and safely. If system packages,
   uidmap or kernel changes are required, handle them through a reviewed
   OS provisioning step, never through the temporary PanoLab sidecar.
4. Provide private owner-approved credentials and media through
   a separate encrypted input channel or already-authorized local
   facility. Validate exact vendor SHA-256 and licensing scope; do not
   send credentials/media to a public CI runner.
5. Run the **normal one-command launcher** and make it build the manager,
   broker, repo gateway, modern tools, optional setup and licensed
   worker from reviewed source. Validate typed lifecycle, authenticated
   remote MCP, resource limits and setup-off-by-default behavior.
6. Run `@ise-e2e start` from the **normal MCP route**, wait for
   `passed` + `disposed:true`, verify all six vendor stages, artifact
   hashes and strict cleanup.
7. Exercise a persistent installed worker, reboot the independent host
   and confirm automatic return of the intended six services. Keep
   temporary maintenance absent for the entire acceptance execution.
8. Preserve the evidence/known-good versions and destroy **only the
   independent clean-host test environment** after qualification.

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

From the repository checkout on the laptop:

```bash
bash ./panolab-install.sh --fresh-host-check  # read-only missing-prerequisite inventory, even before Docker
bash ./panolab-install.sh --status   # read-only status
bash ./panolab-install.sh --check    # local configuration preflight
bash ./panolab-install.sh            # build missing/stale-labeled images; start/reuse services
bash ./panolab-install.sh --upgrade-dev   # explicitly upgrade only the dev image/container
bash ./panolab-install.sh --enable-github-push  # opt-in GitHub direct push for repo-git only
```

The launcher verifies the user rootless Engine and private inputs,
merges the three Compose recipes, builds missing images **on the
laptop**, and brings up broker/repo/manager **without activating the
optional `ise-setup` profile**. It creates the bounded development
container if absent, checks available HDL tools, resource quotas
and Codex login, probes authenticated MCP (including anonymous denial),
then starts the outbound tunnel. The optional setup image can be built
but its container is not started during ordinary deployment.
This adjusted startup path has passed source/Compose tests, **not
an independent fresh-host installation**. Nothing in this recipe
touches the system/rootful Docker Engine, installs host packages,
changes unrelated containers or programs an FPGA.

GitHub publishes through the connected integration even without a laptop PAT.
To enable direct `repo_push` through the existing container, use the
[one-time fine-grained GitHub setup](#scoped-github-push), which puts
only a narrowly scoped token in the external owner configuration directory.
Never put that token in the ordinary development container or Git config.

A first-time Codex account may need an interactive owner-approved
login **inside the local development container** before installation
can complete. The dedicated private authentication bind preserves the login.
After a local tunnel start, verify remote `lab_status` and `repo_status`.

## 4. Operate and inspect

See [architecture](ARCHITECTURE.md) for current services and reboot evidence.
The optional setup container must already exist for normal `lab_lifecycle start`.

Inspect with authenticated PanoLab MCP `lab_status` / `repo_status`
or the read-only `--status` command.
The ordinary installer is **not yet** a clean-room reproducer of this
expanded configuration; see [the ISE milestone review](EVIDENCE.md#remote-ise-milestone). The user Docker socket is
`/run/user/$(id -u)/docker.sock`; never manage PanoLab through
the default system/rootful Docker Engine.

Use `dev_exec` for approved operations **inside** the already
running development container at `/repo`, with output under `/repo/build`.
The normal `dev_exec` operation runs inside the approved modern development
container and is not host Docker access. The historical temporary `@maintenance` route is denied by the restricted
broker; infrastructure changes are owner-local. The separate `@ise14` path
stages immutable RTL revisions and calls the installed licensed worker.
The owner-selected USB profile leaves normal dev execution enabled; use
stock cable utilities inside dev for approved hardware work. Neither the
USB mount nor the vendor build API grants blanket physical-write authority.
Avoid restarting the authenticated tunnel or worker for ordinary source edits.

The installer reuses existing services with `--no-recreate`. When the modern
image recipe changes, it rebuilds and smoke-tests the image tag and reports
that the running dev container still needs an explicit
[dev-only upgrade](#controlled-development-image-upgrade).
Before any service replacement,
review effects on the remote tunnel, host resources, private mounts,
licenses and persistent results. Do not globally prune Docker.
Reboot recovery was accepted for the **earlier six-service LM1 configuration**
on the owner's provisioned laptop, using `unless-stopped` for the
standalone developer container. Clean reboot acceptance remains open for the current setup-on-demand
deployment and the proposed six-service topology. The earlier
test does not prove unattended headless startup before login or a
fresh-host installation.

### Restricted sequential engineering experiment

The approved restricted configuration uses the canonical checkout as the
only persistent writable development location. Git already ignores root
`build/`; the development container uses `/repo` and `/repo/build` directly,
with no `/workspace` compatibility mount.
The Git gateway retains publication ownership and the developer container masks
`.git`, protects upstream and frozen history, and uses a read-only private
Codex credential mount with ephemeral runtime state. The manager does not
advertise workspace writes, branch creation/switching, infrastructure
changes or installation starts. The broker rejects remote maintenance in
restricted mode. Existing ISE staging and job results remain in the isolated
vendor store; no second active product source tree is authorized.

The change requires an owner-authorized deployment of the manager and broker
images plus the guarded modern-container mount migration (the existing modern
toolchain image need not be rebuilt). From the existing checkout on the laptop, as its ordinary owner (not sudo), run:

```bash
bash ./panolab-install.sh --activate-single-tree
```

This checks idle workers, builds the two management images, migrates the dev
mounts with the existing rollback procedure, and replaces only the manager
and broker. Remote maintenance is then disabled. Activation checks infrastructure, tool availability, credentials and mount
restrictions only; it does not build an FPGA project or generate project
artifacts. Ordinary project builds are separate engineering operations.
This activation path is not yet live-verified. Verify the normal authenticated MCP path,
mount and write denials, serial admission, Git operations and ordinary builds
before accepting the experiment. If the restricted deployment fails, recover
using the owner-local prior Git revision and its existing deployment recipe,
never by creating a private source clone.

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
before the process. The existing broker admits sequential engineering.
Private job records under `/repo/build/codex-jobs/JOB_ID` retain the task
prompt, native `events.jsonl`, `final-message.txt`, diagnostic `codex.log`
and atomic `status.json`. Result fields expose the native session identifier,
turn state and reported usage where present. `tail` returns bounded existing
log text without creating a copy. Older terminal records remain readable.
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

### Historical temporary management recovery

The restricted deployment retires the remote maintenance route and stops
the known old maintenance sidecar while preserving owner data. Maintenance
and recovery are owner-local; normal broker operations reject infrastructure
changes. The old opt-in profile is retained solely for historical recovery
and must not be started during ordinary engineering.

### Verify ISE result retrieval and license evidence

Build and test the worker and manager in the approved laptop rootless
Engine from the reviewed candidate checkout. These two stages run the
checksum-locked Go suites and compile the binaries.

```sh
docker buildx build --builder default --load --platform linux/amd64 --target mcp-builder \
  --build-context board=boards/pano_g2_rev_b \
  -t panolab-direct-ise14-worker:coherence-test -f docker/ise14/Dockerfile docker/ise14
docker buildx build --builder default --load --target build \
  -t panolab-direct-manager:coherence-test -f docker/control/Manager.Dockerfile docker
```

For the native timing-interface refinement, build the complete ISE and
Manager candidate images locally using the established image recipes,
without replacing any running containers:

```sh
docker buildx build --builder default --load --platform linux/amd64 \
  --target final --build-context board=boards/pano_g2_rev_b \
  -t panolab-direct-ise14-worker:timing-candidate \
  -f docker/ise14/Dockerfile docker/ise14
docker buildx build --builder default --load --platform linux/amd64 \
  -t panolab-direct-manager:timing-candidate \
  -f docker/control/Manager.Dockerfile docker
```

The permanent `host/compose.ise-native.yaml` overlay is selected by
the rootless installer for a provisioned ISE worker only after the
private credential and existing internal network preflight. It does
not itself activate or replace the worker. With both candidate image
builds reviewed and the worker idle, use the owner-local activation mode
with the exact tested image IDs:

```sh
bash ./panolab-install.sh --activate-native-ise \
  "$(docker image inspect -f '{{.Id}}' panolab-direct-ise14-worker:timing-candidate)" \
  "$(docker image inspect -f '{{.Id}}' panolab-direct-manager:timing-candidate)"
```

Use the same owner-user rootless Docker engine as the candidate builds.
The installer verifies both candidate tags, existing service ownership,
private mounts and job inactivity before replacing only the Manager and
worker. It keeps the previous worker stopped and both previous image
tags for rollback until live qualification and publication. A local
activation failure attempts restoration; do not repeat the transition
over unresolved rollback resources. The direct native timing
route must be verified against the existing retained jobs before
acceptance. The legacy report projection/staging interfaces and global
engineering-idle admission remain unchanged. Do not use an ad hoc
network attachment, remote maintenance operation or unverified image
replacement as a substitute for coordinated owner-local activation.

For ordinary implementation bitstream export, the reviewed broker-only
refresh is `bash ./panolab-install.sh --refresh-ise-export JOB SHA256`.
Supply the exact successful job and independently verified bitstream
digest. The command preserves the ISE worker, Manager, development
container, networks and existing mounts; builds the tested broker image,
replaces only that service, verifies retrieval and the development file,
and attempts rollback to the previous broker on failure. Complete
authenticated Manager MCP verification before acceptance. The result
selector is `design.bit:export`; the output is under
`/repo/build/ise-artifacts/`. No manual Docker artifact copy is required
once qualified. The refresh does not program an FPGA or publish Git
changes.

For a subsequent native interface correction, use the existing
rootless Engine, installed ISE license/network and guarded rebind.
The native Manager and worker can be refreshed together, or the
existing Manager reused for a worker-only correction. Build and
test the affected candidate images on the owner-user rootless Engine
explicitly; do not rely on the default Docker context. Stage only
reviewed new source entries so canonical source admission recognizes
them; staging is not publication.

```sh
(
  set -euo pipefail
  unset DOCKER_CONTEXT DOCKER_HOST
  ENGINE="unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
  docker -H "$ENGINE" info --format '{{json .SecurityOptions}}' \
    | grep -q '"name=rootless"'
  docker -H "$ENGINE" buildx build --builder default --load \
    --platform linux/amd64 --target final \
    --build-context board=boards/pano_g2_rev_b \
    -t panolab-direct-ise14-worker:timing-candidate \
    -f docker/ise14/Dockerfile docker/ise14
  docker -H "$ENGINE" buildx build --builder default --load \
    --platform linux/amd64 -t panolab-direct-manager:timing-candidate \
    -f docker/control/Manager.Dockerfile docker
  bash ./panolab-install.sh --refresh-native-ise \
    "$(docker -H "$ENGINE" image inspect -f '{{.Id}}' panolab-direct-ise14-worker:timing-candidate)" \
    "$(docker -H "$ENGINE" image inspect -f '{{.Id}}' panolab-direct-manager:timing-candidate)"
)
```

The refresh verifies the existing native Manager mount and network,
candidate identities, initial rollback resources if present, and prior
refresh image tags. It refuses rotation of a refresh image still in use.
It pauses remote admission by stopping the existing Manager, checks
durable ISE job state, preserves the exact immediately preceding images
under the rolling refresh rollback tags, removes only the stopped
verified superseded worker container and rebinds with unchanged private
mounts. It recreates the Manager only if its image changes. No additional
persistent container is created and no image is deleted by the refresh.
The original first-cutover rollback pair remains preserved until
acceptance. The local authenticated canary must advertise all six implementation profiles,
both timing profiles, q1 runtime-query support, b1 bridge artifact export
and d1 bounded failed-bridge diagnostics.
See the [bounded SPI bridge contract](TOOLCHAIN_MCP_CONTRACT.md#bounded-spi-bridge-build-and-artifact-export). On failure restoration is attempted from
the immediately preceding images. After live qualification and approved
publication, retire only the exact superseded resources under the
existing retirement procedure. Normal runtime requests do not need any
deployment action or permanent worker configuration change.

Build the worker `final` image with `--platform linux/amd64` for the existing guarded worker rebind,
with its exact image ID and restart policy. Before replacement, check the
live mounts and confirm the worker is idle. A superseded worker may exist
only during the unverified transition. Preserve the results bind so historical
jobs remain available. Deploy reviewed broker and manager changes from the owner's local terminal,
with authenticated canaries. After verification and publication, complete the
[exact-resource retirement procedure](#retire-superseded-docker-resources).

After rebind, check `ise_toolchain_info` and `@ise14 toolchain_info` for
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

For the existing setup service, use authenticated `lab_lifecycle` with
`Container=panolab-direct-connect-setup-1` and `Operation=start`.
Inspect it using `@setup info`, `@setup status` or `@setup inspect`.
When finished, use the same lifecycle call with `Operation=stop`.
Vendor installation requires separate owner authorization, approved terms
and checksum validation.

### Controlled development image upgrade

1. Verify the clean canonical development checkout and reviewed revision.
   Use the guarded synchronization procedure in [development](#working-milestone-and-commit-discipline).
2. Run `bash ./panolab-install.sh --check`, then the explicitly authorized
   `bash ./panolab-install.sh --upgrade-dev`. The helper checks rootless
   preconditions, exact mounts and the recipe label, then smoke-tests the
   reviewed modern image offline before swapping the running dev.
   To explicitly rebuild the current recipe using the embedded BuildKit
   builder, the owner runs locally:
   `PANOLAB_REBUILD_DEV=1 bash ./panolab-install.sh --upgrade-dev`.
   The development container uses all available CPU and memory without
   artificial Docker quotas.
3. Confirm the same dev name, canonical writable checkout, ignored build
   directory, private login, limits, read-only installed filesystem and Git
   mask. HOME and cache use writable tmpfs; credentials and protected source
   stay read-only. Verify live tool health and the relevant access checks. The helper may temporarily retain the exact old container during
   the unverified transition and restore it on failure. After live acceptance
   and source publication, complete the exact-resource retirement procedure;
   do not retain it as a long-term rollback checkpoint.

Keep the canonical checkout, private Codex authentication bind and management
services available throughout the upgrade. The installer reuses the single
modern image tag and leaves the ISE worker separate.

Record the reviewed source SHA, applicable `SOURCE_UPDATE` result,
`LITEX_REQUIRED_TOOLS`, `DEV_UPGRADE_RESULT`, image ID and any
`ROLLBACK_CONTAINER` line. For failures, report the exact step and nonsecret
error. Confirm live tool health, access restrictions and normal service
availability via authenticated MCP, then retire the exact
superseded container and unused image or duplicate tags before closing the
upgrade milestone. See [laptop evidence](EVIDENCE.md#unified-development-image).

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

The existing operation-specific approval boundaries continue to apply.
Reproduce the accepted configuration from the published repository and
normal installation recipes; do not depend on temporary image tags or
private repair scripts. A fresh installation from a reviewed revision uses
`docker/control/Broker.Dockerfile` and `docker/ise14/Dockerfile` to compile,
test and install the committed broker and worker sources, including
[declared memory initialization support](TOOLCHAIN_MCP_CONTRACT.md#declared-ise-project-input-closure).
The private licensed ISE media, license and normal owner configuration remain
installation prerequisites. This source closure is not a claim that a fresh
unprovisioned-host installation has been executed.

### Disposable unattended ISE 14.7 acceptance

Disposable vendor installation creates infrastructure and is owner-local
only. The ordinary remote broker rejects @ise-e2e start and preflight;
historical status/result reads remain available. The previously accepted
[disposable ISE evidence](EVIDENCE.md#disposable-ise-installation) is
historical, not permission to provision another container remotely.
Normal staging and licensed builds use the existing ISE worker and never
require new Docker objects. A fresh installation requires separate owner
approval and the pinned media and acceptance policy.

## 5. Source synchronization boundary

The canonical checkout is `~/Projects/repos/panolab-direct-main`,
but its **active branch** is `development`, tracking
`origin/development`. GitHub has exactly `main` and `development`.
At the LM1 freeze both were identical at `006b6ee`, with `main`
preserved as the accepted baseline. All engineering goes through
`development`, and promotion to `main` requires explicit owner
acceptance. Use guarded fast-forward sync only while the checkout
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

### Scoped GitHub push

Use the existing `repo-git` service for direct pushes. Keep GitHub write
credentials out of the modern development container.

The token goes in this ignored, owner-private file.

```text
${PANOLAB_CONFIG_DIR}/github-git-auth/github-push-token
```
The containing directory is mode **0700**, token file **0600**. The opt-in [Compose overlay](../docker/compose.git-push.yaml) mounts **only that directory** read-only at `/run/panolab-git-auth` in the existing `repo-git` service. Owner credentials and operational data are stored in the external roots. No GitHub credential goes in the runtime `.env`, `~/.gitconfig`, a remote URL, git command-line argument, Dockerfile, test log or chat.

The helper [`docker/control/github_askpass.py`](../docker/control/github_askpass.py) is enabled **only** for the gateway's allowlisted push. It reads the token directly from the read-only mount. The gateway continues to verify the expected GitHub origin and clean working tree, refuses force pushes, and permits direct pushes **only** to the active, approved work branch (`development`, `pmc`, `applications`, `anchor`, `prp`, `openfpgaloader-pano-g2-rev-b`, or `platform`); `main` remains protected. Remote branch protections and GitHub's normal permissions still apply.

#### Owner-local setup and renewal

1. In your browser, use [GitHub fine-grained personal access tokens](https://github.com/settings/personal-access-tokens/new). Choose owner **`sirchuckalot`**, access to **only `panolab-direct`**, repository permission **Contents: Read and write**, and a finite expiration. Metadata read permission is added automatically. Do not select broad organization/all-repository scopes.
2. From the local checkout, run the one command below as your ordinary laptop user **without sudo**. It will prompt for the token *without echoing it*, write it to the ignored private file, rebuild **only** the existing `repo-git` image and recreate **only** its service with the opt-in read-only mount. No ISE, dev-container or FPGA changes.
3. The script validates the mount scope and checks authentication through
   the credential helper with `git push --dry-run origin HEAD:refs/heads/development`.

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
python3 -m py_compile docker/control/broker.py docker/control/repo_gateway.py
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

Use the original helper's read-only preflight and repeat its dry-run before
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
Use the clean published source baseline. With the default mounts and the programmer
disconnected, verify the built image and running dev locally:

```sh
bash ./panolab-install.sh --check
bash ./panolab-install.sh --upgrade-dev
dev_docker() { docker -H "unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock" "$@"; }
dev_docker exec panolab-direct-dev-1 sh -ec '
  test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0"
  cables="$(openFPGALoader --list-cables)"
  printf "%s\n" "$cables" | grep -E "^xilinxPlatformCableUsb[[:space:]]"
  printf "%s\n" "$cables" | grep -E "^dirtyJtag[[:space:]]"
  command -v fxload
  openFPGALoader --list-fpga >/dev/null
  test ! -e /dev/bus/usb
  test ! -e /run/panolab-usb/xusb_emb.hex
'
```

#### Activate or revoke USB on the laptop

The private PanoLab `.env` in the existing external configuration directory
selects `PANOLAB_DEV_USB_PROFILE`. Omit the setting or use `disabled` for the
standard layout. Use `usb` for the read-only, private-propagation bind of the
entire host `/dev/bus/usb` at the same container path. Use `xilinx` for that
bind plus the single licensed `xusb_emb.hex` from the same external config
directory at `/run/panolab-usb/xusb_emb.hex`, read-only. Place the original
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

After source review and explicit deployment approval, drain remote and
owner-local engineering work and keep the queue idle throughout activation.
Record the current broker and dev image/container IDs and the previous private
profile value. Change the private `.env`, then run from the reviewed checkout
as the ordinary laptop owner:

```sh
bash ./panolab-install.sh --check
bash ./panolab-install.sh --activate-dev-usb
```

Activation refreshes the installed broker image, recreates only the broker
service and runs the guarded dev replacement. A profile change replaces dev
even with the same image. The other services keep their existing containers.
The selected USB profile admits normal authenticated agent execution and
serial engineering work after the ordinary exact-mount and idle checks.
Verify normal remote `dev_exec` with a harmless command, then enumerate
and open-close the single enrolled cable's current device node inside dev.
No host command is required for routine subsequent development. The owner
retains control of activation, revocation and physical target approvals.

If replacement fails, the guarded dev upgrade attempts to restore the old dev,
and activation restores the previous broker image and profile. Restore the
previous `.env` value before the next installer invocation. If recovery fails,
keep engineering idle, stop any enabled dev to close USB descriptors, use the
reported stopped rollback container and recorded broker image/profile to
restore the prior deployment, then verify exact identities, mounts and service
health through the existing controlled-upgrade procedure. For normal revocation
set `disabled` and rerun the two commands. Verify that neither mount is present
and that no devices, requests or device cgroup rules were supplied. Retain
rollback identities through verification and apply the existing exact retirement
procedure afterward.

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
