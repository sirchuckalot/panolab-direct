# Fresh installation progress

## Status and authority

PAUSED / R8.1 — V0 incomplete; owner-directed stopping point after VM provisioning, guest identity enrollment and SSH provider rejection. Owner authorized Dev-only derivative and personally executed the exact corrected published build and replacement commands. Corrected controlling plan commit f3fe562bd8012beed7f6d5b9d94ac0a354cdaa91, path specs/plans/fresh-installation/PLAN.md, SHA-256 ea475f215aa395902658ef41de970ff615fcd2d6cdcffb5b35b989b12a8b7529. Original R8 baseline 598964acefe34ed54e2d67a6f54c0aa1810e8db7 preserved; last assessed HEAD a1a799d37c43bcb9af71b7cbf8389f92e7d647b6. No broader C1/C2 credential/admin/egress approval inferred.

## Starting evidence

- Canonical Yoga checkout on platform was clean at `f559d6e30c100655a2e3de14834067b4e828c7fa`, matching published platform. Root AGENTS.md read. Bounded lab status reported Access, Modern Dev and ISE available; this is not host process or image inspection. No Codex or vendor job had been launched at R1 admission.
- Owner selected Lenovo ThinkPad E570, existing Ubuntu 20.04.4 LTS x86_64, kernel 5.15.0-136-generic. Owner-confirmed network topology is Wi-Fi laptop to router, wired G2 to router and direct laptop USB JTAG. New host remains a normal existing Linux installation, not a custom OS.
- Before this plan was established, owner attempted LAN SSH; port 22 refused and ssh.service was absent. Owner ran apt update (Ubuntu repositories available; unrelated Chrome signing-key warning), installed openssh-server (four new packages, one SSH client update, no general upgrade), enabled ssh and verified active. Successful password-authenticated SSH from Yoga to ThinkPad with matching host fingerprint confirmed. Owner declined passwordless SSH. No Docker or PanoLab install on ThinkPad has been performed in this conversation.
- Current documentation consolidation R7/DOCS-17 and R7-03 record the fresh-host qualification gap. Source inspection confirms host/rootless-install.sh rejects default legacy install. Current deployment uses three consolidated Compose recipes and a native host tunnel. Actual private paths/inputs and compatible fresh-host steps are still unknown.

## Discovery log

| Finding | Evidence / outcome |
| --- | --- |
| FI-01 | Installer default deliberately disabled; source-backed, not a ThinkPad-specific failure. Further install defects not yet tested. |
| FI-02 | OS/kernel reported by successful owner SSH session; dependency support and security maintenance not verified. No OS upgrade authorized. |
| FI-03 | Private storage defaults known from source; actual inventory and license portability not inspected. No secrets collected. |
| FI-04 | Existing three service availability verified; independent installation/recovery not qualified. |
| FI-05 | Owner SSH verified. No direct AI host administration route to new host. No new access mechanism authorized. |

## R2 discovery and owner direction — 2026-12-13

Owner explicitly directs a clean-sheet installer design from the current standardized three-container runtime, ignoring the old install/migration workflow; clone reviewed repository, then one install command; reuse compatible Git without unnecessary upgrades. One bounded read-only Codex job `86ce25ab50804f5295505f57d0165301` finished exit 0, native turn completed, zero event parse errors. Report `build/codex-jobs/86ce25ab50804f5295505f57d0165301/final-message.txt`; input baseline f559d6e plus local R1 planning records. Codex could not inspect masked Git metadata; ChatGPT independently verified canonical gateway baseline and scope. Reported usage 327954 input tokens, including 279552 cached, 4022 output; usage is not billing. No further Codex job required for this checkpoint. ChatGPT independently checked current Compose fragments, Native/base Dockerfiles, storage/modern build, ISE setup/commissioning, native systemd unit, prerequisite audit, R7 and relevant dated evidence. Findings agree; narrowed proposed changes to new orchestration entry point and necessary compatibility/provisioning glue. FI-06 systemd/Python, FI-07 bridge acquisition and FI-08 bootstrap objects recorded; no credential-delivery variant approved. Source-backed discovery, not runtime qualification. No host changes, vendor build or hardware operation. Git status before draft revision showed only the R1 planning paths.

## R3 owner corrections and focused review — 2026-12-13

Owner directs host-only minimum dependency versions, targeted supported changes with consent, no blanket upgrades, source-built SPI bridge (no binary distribution or transfer), automatic firmware extraction from licensed installation and reuse of automated ISE batch setup. Codex read-only job 6e711c1db380492a9a3fc6c2daee21ae succeeded with native completed turn, zero event parse errors, exit 0; report build/codex-jobs/6e711c1db380492a9a3fc6c2daee21ae/final-message.txt. Usage 379018 input incl 337280 cached, 2780 output; no vendor/host execution. ChatGPT independently checked shared/source_registry.py tomllib import, host modern build call and hardcoded bridge pins, Dockerfile offline verifier, BSP stage-bridge, current ISE batch/owner confirmation and firmware bind; verified upstream feature version sources. R3 records candidate host floors, explicitly distinguishes features from qualification, source-only bridge ordering dependency, firmware extraction and owner acceptance. systemd 245 on Focal remains below current 247 requirement; no unsupported system package transplant or credential change approved. No actual running host prerequisite audit, builds or physical changes. Prior R2 bridge transfer proposal superseded.

## R4 minimum-host challenge — 2026-12-13

Owner directs Ubuntu 20.04 E570 as minimum qualification target, Ubuntu 22.04 LTS recommended not mandatory, no OS release or systemd/Python upgrade requirement. Challenge incidental versions and retain existing automated ISE commissioning; no new separate license prompt. Codex read-only job bd45277c497846b5a29f959778679e46 succeeded exit 0, completed native turn, zero parse errors; report build/codex-jobs/bd45277c497846b5a29f959778679e46/final-message.txt. Usage 182821 input incl 155648 cached, 2354 output. ChatGPT independently reviewed exact systemd unit, storage/registry/modern helper, Compose historical mount and network MAC, audit and upstream official documentation/archives. R4 supersedes R3's host floors and 24.04 recommendation. Python 3.8 target via compatibility or temporary bootstrap; systemd 245 native file delivery candidate, direct persistent service-account read difference explicitly unresolved; historical subpath and build lint optional for fresh install; Engine 25 feature candidate, full version set not qualified. Docker Focal archive ends 28.1.1; static upstream route is candidate with explicit maintenance, not Focal support proof. No code/runtime/hardware changes or host qualification; no credential variant accepted.

## R5 common backward-compatible deployment study — 2026-12-13

Owner expands planning scope to redesign host integration and packaging, including permissions/authentication delivery and Docker/Compose recipes, for one standard backwards-compatible deployment on Focal and newer hosts. Container tool/userspace pins and existing functional behavior are invariant. Codex read-only job 936fae7ef25048b3a4ed5b90248e55dc completed exit 0, native completed turn, zero event parse errors; report build/codex-jobs/936fae7ef25048b3a4ed5b90248e55dc/final-message.txt. Usage 176812 input incl 146688 cached, 2598 output. ChatGPT independently reviewed three Compose fragments, unit, native and modern Dockerfiles, storage and registry, ISE bringup --mac-address, historical reader, upstream Docker/Ubuntu/systemd documentation. Agrees on common systemd 245 service-private bind candidate, Python 3.8 glue and temporary source checks, separate image builds from Compose runtime, optional history mount, staged exact contexts if old embedded frontend cannot handle named contexts. Corrected Codex blanket older MAC recommendation: API 1.52 removes container-wide setting; admit a narrow compatible CLI/Compose representation for same licensed network identity instead. Focal Docker 20.10 cgroup v2/rootless capability and ESM security patch evidence are not actual installed/rootless extras or build compatibility proof. Newer independently maintained daemon remains bounded fallback; no forced OS upgrade. R7-02 credential conflict retained for owner disposition; no weaker access authorized. R5 FI-09 and proposed INSTALL-03 recorded. No implementation, runtime, credential or hardware changes. Existing local draft remains unpublished.

## R6 integrated planning — 2026-12-13 local (December 14 UTC)

Owner authorizes all seven planning packages, independent review and scoped commit/push of the finalized plan. No execution or live host/hardware modification authorized. Canonical platform baseline f559d6e30c100655a2e3de14834067b4e828c7fa verified equal to remote before study. Root AGENTS read. Prior unpublished changes limited to the initiative and roadmap. Three sequential bounded Codex source studies completed; each report retrieved and independently reviewed, no owner wake-up, no vendor builds or host qualification.

| Study / work packages | Native managed job / actual result | Independent review and integrated disposition |
| --- | --- | --- |
| 1 — A Docker, B licensed MAC, D packaging | 3070b325ddf84951b87f74d66d38c965; exit 0, native turn completed, zero parse errors; report build/codex-jobs/3070b325ddf84951b87f74d66d38c965/final-message.txt | Verified three Compose fragments, actual legacy --mac-address call, Dockerfiles/contexts and historical reader. Docker official API 1.44 endpoint support and 1.52 removal; Canonical documents distro rootless packaging starting 26.04, so Focal ESM fix alone does not admit rootless tuple. No mixing archived extras with patched distro daemon. Adopt common prebuilt runtime model and exact source closure; fallback only maintained matching tuple. |
| 2 — C authentication/permissions, E host utilities | 83cd4ab6a90643dba61c5f030f313a33; exit 0, native turn completed, zero parse errors; report build/codex-jobs/83cd4ab6a90643dba61c5f030f313a33/final-message.txt | Verified unit and host Python closure, existing protected ingress and credential consumers. Explicitly challenged same-UID procfs/descriptor/process access and persistent-inode lifecycle; dummy comparison and negative tests required, no claim of security equivalence. Host 3.8 minimal glue, pinned one-shot validation with host Git manifest. R7-02 explicit C1 owner disposition before execution. |
| 3 — F installation sequence, G acceptance/cutover | 7bef6b7a974b4668a18b5979b1c1d532; exit 0, native turn completed, zero parse errors; report build/codex-jobs/7bef6b7a974b4668a18b5979b1c1d532/final-message.txt | Verified staging digest algorithm matches BSP script; current worker source has fixed profile and bounded artifact selectors, owner-local read_rpc. Reviewed actual D5 two-build payload reproducibility and timing criteria. Integrated ISE-first bootstrap, firmware extraction, retry state and controlled handoff; extended physical acceptance beyond detect-only to explicit volatile newly-built bridge load/read-only/normal boot restoration (no flash mutation), because existing physical evidence is for historical artifact. No claim new host or binary qualified. |

Independent external references in PLAN include Docker API history, official rootless/cgroup and binary install docs, Canonical USN-9736-1 and rootless packaging, named-context feature release, systemd 245 and procfs access semantics. Code inspection confirms some image base tags and distro packages are not fully digest/version pinned; preserve existing explicit locks, record resolved identities, no byte-reproducibility overclaim. Codex Git metadata intentionally masked; canonical gateway and GitHub comparison provide independent baseline/roadmap verification. R6 consolidates R1–R5 into one controlling candidate; prior historical reports retained in ignored build evidence. All seven work packages studied; integrated independent review completed and accepted as recorded below. Proposed gate tests are not executed tests.

## Integrated review and correction closure

- Audit ce3fa11665ef464bb82d17037b461a61: completed native turn, exit 0, zero parse errors; initial plan SHA-256 35dd44b4868173aa9e11d8ce0b1c80bea8a4013f940746e30191a66582caa59b; **NEED CORRECTION** for missing pre-Modern registry inputs, E1 newer-systemd proof ordering, required history continuity before handoff. ChatGPT corrected all three and independently found optional host JTAG uses hashlib.file_digest as well as pathlib.is_relative_to (prefer existing container loader, if selected adapt both).
- Recheck d87b6154bcb44201a9ac688f0d0cc002: completed native turn, exit 0, zero parse errors; confirmed fixes at SHA-256 7a572df615c395eb193492a2b0528f19f65cb61268412c8639049c5aa661335f, identified newer fixture reboot could interrupt production Yoga. Corrected E1 to require separate independently rebootable newer Ubuntu host or disposable VM; unavailable fixture holds real key and dependent acceptance.
- Final recheck 64737db9504c4e1ba4d4c70184303da6: completed native turn, exit 0, zero parse errors; **PASS FOR OWNER REVIEW**. Codex and ChatGPT independently verified exact final PLAN.md SHA-256 `40e796d1b1ae7128de823c7a23ae40900b92852f81435bd2a8fa78b340228312`. All three prior audit issues and JTAG/reboot corrections confirmed. All six managed jobs' results retrieved in the same active turn and reviewed; full reports retained under build/codex-jobs/<job-id>/final-message.txt. No source implementation or runtime qualification claimed. 

## R6 publication and owner-directed R7 change — 2026-12-13 local

R6 published at ab19ccc935e4eb22b471580f31d8488c027e5e20; prior PLAN SHA-256 40e796d1b1ae7128de823c7a23ae40900b92852f81435bd2a8fa78b340228312. Local/remote content and clean platform verified. Owner authorizes the remaining engineering objective and expressly directs a temporary Ubuntu 20.04 VM on Yoga, isolated source clone and implementation experiments in guest, validated install before reconciling and publishing implementation, and continued Codex review. Material change to R6 E0/E1 and publication sequence; no R6 implementation begun. R7 retains C1, bounded physical and handoff requirements and adds explicit limited test-clone authorization; exact revised plan approval and execution direction required before affected work.

Codex job 959a73fcd23447478bc340ddfb8adad0 completed native turn, exit 0, zero event parse errors; report build/codex-jobs/959a73fcd23447478bc340ddfb8adad0/final-message.txt. Independently reviewed: QEMU/KVM preferred, separate rebootable 22.04 dummy fixture, signed image provenance, isolated guest, local candidate commits and pristine replay, reviewed canonical reconciliation only after guest acceptance. Current tool discovery confirms dev_exec is container-only, repository methods canonical-only, and no supported host hypervisor or guest-control tool. No attempt to bypass access controls. Actual Yoga virtualization/resources and guest control unknown. Canonical official QEMU/libvirt and Focal image sources checked. VM kernel may differ from E570; physical qualification remains mandatory. R7-V0 adds owner-local targeted capability check, no assumed access; no VM, software, credential or runtime modifications made. No implementation publication.

## R7 independent review and interruption recovery — 2026-12-13 local

- Audit 1ccd5eb400a347a48edc6288820c413a completed native turn, exit 0, zero event parse errors; report build/codex-jobs/1ccd5eb400a347a48edc6288820c413a/final-message.txt. One material R7-P gap: tree equality covered only implementation paths and replay was required only for subjective substantive differences. Other VM-first requirements passed source review. The chat interrupted after receipt of this result, before correction/publication.
- Recovered the existing job result and canonical platform state without restarting the study. Local/remote baseline ab19ccc935e4eb22b471580f31d8488c027e5e20; unpublished delta restricted to three planning paths. Corrected R7-P to require the entire Git tree path/object/mode identity, including all build/validation/dependency inputs. Only the publication-only progress record and fresh-installation roadmap row may differ, with explicit diff showing they are not execution inputs; any other difference requires pristine guest replay before push.
- Final recheck 01c386f8d732407681ea22aa95a4dd59 completed native turn, exit 0, zero event parse errors; report build/codex-jobs/01c386f8d732407681ea22aa95a4dd59/final-message.txt. **PASS FOR OWNER REVIEW**. Both agents independently verified exact final PLAN.md SHA-256 `a60b21969a47c7f48e0c2f2caf87c2d103c3f411ccbe9e1725be4e8db506e615`. No implementation, VM provisioning or host qualification has occurred. No duplicate Codex study or active job.

## R8 private SSH engineering plan — 2026-12-13 local

R7 publication verified at b7112ca8f6012ebac0cc73dcf8b53ef284bbd5c4, PLAN SHA-256 a60b21969a47c7f48e0c2f2caf87c2d103c3f411ccbe9e1725be4e8db506e615. Owner directs Dev/Codex to control a disposable Ubuntu 20.04 guest using existing network capability and SSH, full repository clone and guest-only experiments, minimal owner involvement; no changing current host workloads/memory configuration. Owner-supplied host read-only checks: x86-64, 22 logical CPUs, 30 GiB RAM (7.3 GiB available), 2.5/8 GiB swap used, 621 GiB disk free, /dev/kvm accessible; virtualization tools absent from PATH. Actual VM launch/build fit untested. Initial conservative sequential guest allocation proposed, no host memory tuning or service shutdown. Dev actual checks: no ssh/sftp or Paramiko/AsyncSSH/cryptography; dpkg-deb, apt-get, curl, ldd and Git available; root read-only and tmpfs confirmed in Compose. No tools installed, no credentials created, no network probe or VM provisioning performed.

- Codex study 42140a1af6e8481887edb3b861518993 completed native turn, exit 0, zero event parse errors; report build/codex-jobs/42140a1af6e8481887edb3b861518993/final-message.txt. Proposed private libvirt NAT guest, signed official image, signed Noble SSH client extracted to Dev private tmpfs (no production rebuild), guest-only ephemeral key and pinned host key, durable guest jobs and full Git clone/replay. ChatGPT independently checked actual Dev utilities, Compose, native exec and normative Zero Trust §§6/10; verified upstream libvirt NAT/rootless loopback behavior. Do not assume reachability or source identity through rootless networking. Prefer direct private guest IP; no production network changes or new connector. To minimize owner intervention ChatGPT proposed explicitly owner-approved guest-only sudo, bounded where sufficient or full guest-root-equivalent where required; isolation enforced outside guest, guest root exposure stated. Proposed limited outbound public HTTPS/DNS acquisition windows only with explicit owner acceptance if exact allowlist not feasible; private/LAN denial remains mandatory. No change to permanent platform boundary; time-limited C2 exception requires exact R8 approval.
- Integrated audit b3d3f3b120bf40bc9b11a96b7ddccc52 completed native turn, exit 0, zero event parse errors; report build/codex-jobs/b3d3f3b120bf40bc9b11a96b7ddccc52/final-message.txt. Required correction: external isolation before any delegated sudo, guest root real-input exposure, F/VM-E1 guest-only administration wording, suspend route/egress on hold and revoke all temporary authority before E570 rather than E5. ChatGPT corrected these, including explicit re-admission for later fixture use.
- Final recheck 154f05ffef914cdab92e7a24190f4e71 completed native turn, exit 0, zero event parse errors; report build/codex-jobs/154f05ffef914cdab92e7a24190f4e71/final-message.txt. **PASS FOR OWNER REVIEW**. Both agents independently verified exact PLAN SHA-256 `a323ea4a17aa331508ca9b75e56a182af2f7de667b7ea5a7efd58f5ae4937b56`. No material contradiction in recheck scope. All three job results retrieved and reviewed, no active job remaining. All seven R6 packages and R7 full-tree replay retained. No implementation or infrastructure changes, no actual VM/SSH qualification claimed.

## R8 execution admission and interruption recovery — 2026-12-13 local

- Owner directs execution without redesign: verified stock Ubuntu 20.04 LTS, normal supported same-release package maintenance only, no release upgrade, cross-release dependencies or undocumented workaround. Iterate only within approved approach and guest clone; material blocker returns affected work to planning. Final proof is pristine installation using the single installer command after ordinary source acquisition and legitimate input provisioning; no manual PanoLab preparation or preinstalled Docker/artifact reuse.
- Owner prefers an ordinary guest account/password. Codex job `4eaea0d1fcf74ae197848a08c2c3cdcb` completed 2026-12-14 02:53:20 UTC, exit 0, native turn completed, zero event parse errors; retrieved after chat interruption from build/codex-jobs/4eaea0d1fcf74ae197848a08c2c3cdcb/final-message.txt. Codex recommends preserving R8: owner may use normal console username/password, while the noninteractive Dev interface uses the already planned temporary guest-only OpenSSH key, not a password in arguments/logs or an askpass helper. Owner suggestion of a password is not treated as a mandate to implement password-only automation. No password or key generated. ChatGPT independently agrees that no new revision is needed for this recommendation; disclose the distinction to owner. If password-only agent access is made mandatory, stop and replan affected C2 access. Codex could not independently verify Git commit because its Git metadata is masked; ChatGPT recovered exact clean local and remote platform HEAD through approved repository tools and verified plan SHA on the preceding turn.
- Record owner's ordinary package allowance: apt-get update refreshes indexes, apt-get upgrade if used is limited to signed Focal sources and recorded as an actual version transaction. No force of held packages, distro upgrade or replacement systemd/Python from newer release. Preserve a clean powered-off snapshot after documented ordinary guest provisioning and chosen maintenance, before any PanoLab dependencies, Docker, builds or experiments. Record image digest and package state, use same baseline for final replay. No host-wide upgrades or changes to host memory/workloads.
- R8 scope remains bounded: guest-only source changes, ordinary approved guest administration after external isolation, no physical Yoga host access from Dev, no production credentials copied, no standing authorization, no changes to pinned container workloads. C1 and C2 remain as documented, not relaxed by the owner's desire for simplicity. Confirm any still unresolved specific privilege/credential/egress disposition before exercising it; no physical hardware or cutover action inferred from this recovery.
- Actual blocker V0: no guest VM or endpoint has been provisioned. Dev exec is container-only; no supported Yoga hypervisor/host administration tool is available. Owner-local virtualization and guest bootstrap are required; prior owner evidence already records accessible KVM and absent virtualization CLI on PATH. No source implementation, SSH probe, VM provisioning, package installation, licensing or test performed. Lab status at recovery: all three services available. No duplicate active Codex job.

## R8 V0 — physical VM provisioned; SSH client admission blocker (2026-12-13 local)

- Assessed intervening published recovery commit `45eace9270934daf4792302b75717fc0e104412f`: only progress and roadmap changed; exact controlling PLAN SHA remains unchanged. Canonical checkout clean and matched remote at that HEAD before this checkpoint; no effect on implementation inputs.
- Owner terminal evidence: installed QEMU 8.2.2, libvirt 10.0.0 and virtualization dependencies on Noble Yoga (69 newly installed, 0 upgraded, 0 removed); KVM and required virtualization checks passed, secure guest support unknown and not required. Signed Canonical Focal image downloaded (647992832 bytes), good signature using Ubuntu UEC Image Automatic Signing Key fingerprint D2EB44626FDDC30B513D5BB71A5D6C4C7DB87C81 dated 2025-06-25, SHA256SUMS check passed; exact image hash value still to record. No host release upgrade or workload/memory tuning.
- Owner defined and started dedicated persistent, non-autostart libvirt NAT network panolab-test, virbr-panolab, 192.168.150.0/24, DHCP reservation 192.168.150.10 for guest MAC 52:54:00:15:00:10. Verified actual host nft table inet panolab_vm_guard: input denies guest-initiated traffic except DHCP and established/related, forward denies all traffic to/from guest bridge. Rules are not persistent on host reboot; no live negative-control isolation qualification yet. Owner created running panolab-focal using 2 vCPU, 4096 MiB, sparse 80 GiB qcow2 copy, cloud-init ordinary panolab account/password with password-required sudo and SSH password login disabled; no guest apt upgrades, keys or PanoLab dependencies provisioned. DHCP lease confirmed exact IP. No Jammy fixture or clean snapshot yet.
- Actual Dev socket probe connected only to designated private guest TCP22 and returned SSH-2.0-OpenSSH_8.2p1 Ubuntu-4ubuntu0.13. Transport PASS; host identity, key authentication, guest OS inventory, isolation, delegated admin, durable jobs and clean clone remain unqualified. This demonstrates the proposed direct Dev-to-VM network path without host forwarding or another connector.
- Actual Dev Noble 24.04.5, uid0 rootless/cap-drop, read-only root, no installed SSH/SFTP client, zero apt package indexes, trusted Ubuntu archive keyring present. Temporary apt metadata acquisition using signed Noble sources and private /tmp lists/cache failed exit100 with setgroups/setegid/seteuid EPERM, HTTPS method failure and read-only cache cleanup denial. Actual /tmp tmpfs is noexec, independently preventing the proposed extracted-client execution. Original planning failed to verify these actual mount/capability constraints. Removed own temporary staging directory, no package installed, no key generated, no runtime control relaxed, no source or guest modifications by agents; lab status all three services available.
- Codex read-only corrective review `e3869fb8afa64776833f5516a1e599e0` completed native turn, exit0, zero parse errors; report build/codex-jobs/e3869fb8afa64776833f5516a1e599e0/final-message.txt. ChatGPT independently reviewed report, canonical Modern Dockerfile, Native.Dockerfile and consolidated Development Compose. Agree on proposed narrow correction: standard signed Noble openssh-client installation at build time in temporary derivative of exact *final deployed Dev image* (not the intermediate Modern toolchain image); preserve inherited manager, bridge and toolchain, existing runtime privileges, mount flags, network, entrypoint and storage. No workaround of noexec/capability restrictions. Requires revised approved plan and owner-local controlled replacement of only Dev; preserve predecessor for rollback/restoration at C2 teardown, drain jobs, verify exact parent and package delta, candidate smoke tests, all service availability and recheck guest transport after replacement. Existing Dev tmpfs/session state would be lost at recreation. No derivative built, no service replaced, and no new authorization inferred. Permanent SSH package addition is a separate decision, not needed for this temporary experiment.

## R8.1 narrow amendment — 2026-12-13 local

Owner response: “Yeah, let's go ahead and do that. I authorize that.” Scope is the temporary Modern Dev image layer and controlled Dev-only replacement/rollback proposed by Codex and independently reviewed by ChatGPT. Existing stock Focal VM and private network preserved. Actual saved deployment model exists, project panolab-native, service development, recorded old Dev image sha256:21cf4f599b9ef60ffe5180618570b5e9a4ae4bae7399d44c897f8cf7be84631f; verify on owner host before use. Prior access-only refresh procedure is precedent, not authorization to change Access. No build or cutover yet. Exact R8.1 amendment records package-only build, no existing package mutation without review, candidate smoke, effective configuration equivalence and rollback. Host Docker commands remain owner-local. C1/C2 and later gates unchanged. Original R8 SHA a323ea4a17aa331508ca9b75e56a182af2f7de667b7ea5a7efd58f5ae4937b56; original execution baseline 598964acefe34ed54e2d67a6f54c0aa1810e8db7; last assessed HEAD 881e24a54455708e29b8462c87d58e61413e050a. 

## R8.1 deployment evidence correction

Owner-local preflight reported actual Dev image sha256:5e25129bd75067351d00a4adba13d23e84701b9bddc775ea3df8fc1e4b9f97d0, differing from the earlier saved cutover image. The guard stopped before creating a workspace, tagging, building or replacing anything. ChatGPT independently reconciled the actual ID against the December 13 live attachment-exchange qualification in docs/EVIDENCE.md and its saved post-rollout model build/attachment-exchange-rollout/owner-recreate.00UsPHKy/recreate.json, SHA256 e80c74a40867f17404c86502bf938449057938d8ec72b7ba06ed5202c109cdcf. That model's development image matches the owner report exactly, project panolab-native, read-only root, cap-drop ALL, NNP and bridge network; the file contains all three services and has no development build entry. All three services remain available; no host or VM mutation. The earlier R8.1 model reference was stale (agent planning error). Correct only that factual reference in the published amendment; owner authorization, architecture, controls and acceptance criteria are unchanged. Record intervening R8.1 documentation commit 1bf5978895358aa0db55b8a336db30436e73a14c and use corrected exact published version for review/owner-local execution. Verify current live config against the new model before replacement; use recreate.json as predecessor configuration for this experiment, not its rollback.json, which would regress the attachment deployment. No runtime approval expansion or V0 pass.

## R8.1 client extension deployed and externally verified

- Intervening R8.1 commits 1bf5978895358aa0db55b8a336db30436e73a14c and f3fe562bd8012beed7f6d5b9d94ac0a354cdaa91 assessed: PLAN narrow correction and verified deployment reference, PROGRESS and roadmap only; product implementation inputs unchanged. Exact current PLAN SHA verified from actual Dev. Owner personally executed build and replacement following publication and prior explicit authorization.
- Actual owner-local rootless build: original sha256:5e25129bd75067351d00a4adba13d23e84701b9bddc775ea3df8fc1e4b9f97d0, candidate sha256:8823d229187325509ef7088779b287dcb82ddf82e4d14c124e1f076273144d92. Tags panolab-direct-modern:rollback-y0A8etnP and panolab-direct-modern:focal-ssh-y0A8etnP; protected evidence/recipe/configuration build/focal-ssh.y0A8etnP/. Four added packages only: adduser 3.137ubuntu1, libcbor0.10:amd64 0.10.2-1.2ubuntu2, libfido2-1:amd64 1.14.0-1build3, openssh-client 1:9.6p1-3ubuntu13.20; all existing versions unchanged. Build warning InvalidDefaultArgInFrom expected with required explicit BASE. Candidate ssh, ssh-keygen, sftp and inherited manager/Codex checks passed. Historical Codex job 5813944d1928440eaac2513bb7f156b3 reconciled via status as lost, supervisor exited; no active Dev jobs before replacement (only docker-init, manager and diagnostic process).
- Owner-local selected service recreation succeeded, Access/ISE container IDs/images/start times unchanged by script. Actual Dev through MCP independently confirms ssh OpenSSH_9.6p1 Ubuntu-3ubuntu13.20, shared libraries resolved, Codex 0.171.0 present, read-only root, /tmp and /home noexec, CapEff/CapBnd zero, NNP=1, seccomp=2, pids.max=256, no standard Docker socket, /repo RW, .git masked RO noexec, protected third_party/rescue/research/auth/USB/firmware mounts RO, private Dev socket RW. Saved candidate and rollback configurations identical after normalizing Dev image. All three services available. Codex version command warns that it cannot create PATH helper aliases in noexec /tmp; preexisting restriction preserved, no managed inference test in new container yet. Full before/after effective host inspect was not captured, so no exhaustive effective configuration equivalence claim; model comparison, observed actual mount/control checks and owner identity guard are evidence. Original image and rollback.json retained.
- Actual Dev TCP22 post-replacement returns SSH-2.0-OpenSSH_8.2p1 Ubuntu-4ubuntu0.13 at 192.168.150.10. Client provisioning blocker resolved; host identity, key enrollment, authentication, isolation negative controls, bounded egress, guest-only sudo, durable jobs, baseline snapshot, full clone and Jammy fixture remain pending. No guest implementation or delegated root yet. No secret or production credential copied. Next owner-local console verifies host key and enrolls only guest-specific public key; no password supplied to agents. Key use requires owner enrollment; specific C1/C2 privileged/egress dispositions remain to record before use.

## R8.1 V0 — authenticated SSH provider hold (2026-12-13 local)

- Owner console evidence: Ubuntu 20.04.6 LTS, kernel 5.4.0-216-generic, hostname panolab-focal, cloud-init done, ssh active. Owner enrolled restricted guest-only Ed25519 public key and reported guest host public identity and fingerprint. Dedicated Dev private key remains only in protected temporary storage. No passwordless guest sudo or guest acquisition egress enabled. No authenticated SSH success established.
- Attempted authenticated compound operation through current ChatGPT MCP interface returned explicit provider safety rejection: "This tool call was blocked by OpenAI's safety checks. Please double check what you are sending." No detailed cause, provider request ID, remote command output or exit status available. Do not infer a particular policy trigger, SSH authentication failure, or universal SSH prohibition. No repeat, delegation or circumvention of rejected operation. Existing lab all three services available.
- Codex read-only reviews a6bb9c2cb5a74612afb6d84bae248894 and e3777c850591479385b845c65db15e19 completed native turns, exit0, zero parse errors. First evaluated console-led option; owner explicitly rejected that and installing Codex in guest. Mandatory requirement remains existing Modern Dev to disposable stock guest via standard authenticated SSH. Second challenged ChatGPT conclusion against current official OpenAI troubleshooting, custom MCP and support guidance and OpenSSH docs. No documented remedy specific to rejection demonstrated; no runtime, SSH, network or credential operations attempted in either review. Explicit safety block is not ordinary approval; changing permissions or reconnecting is not documented to override it. Provider support clarification/correction is required before any further attempt at rejected path. No alternative architecture approved.
- Preserve exact R8.1 plan, guest and existing external isolation, temporary Dev image and rollback references, completed evidence. Owner does not authorize more speculative terminal steps. No V0 acceptance. When provider confirms supported path, minimum evidence is an authenticated noninteractive read-only invocation through intended interface with strict independently verified host identity, dedicated user/key and expected guest identity/release, exit0; remaining original V0 gates unchanged. Last assessed HEAD 3127222cf93acd8e4fef644c73e8b0f74673b8c4: intervening checkpoint records verified temporary SSH client deployment only, no product source changes. No new implementation or plan revision.


## R8.1 owner-directed stopping point — 2026-12-13 local / 2026-12-14 UTC

**PAUSED, not accepted.** Owner directs documentation, review and publication only: preserve a running VM if already running, no requirement for VM autostart after laptop reboot, no additional authentication experiments, no host/guest configuration changes, no shutdown or rollback now. Preserve the path to resume, recreate, or reverse the experiment. The original requirement is standard SSH from existing Modern Dev/Codex to a stock disposable guest; no Codex installed as a controller inside the guest. Owner subsequently explicitly prefers username/password authentication over key-based agent access, but no supported secure interactive password input through current MCP has been demonstrated. No password was provided to either agent; no password-login setting changed. Retain the already-enrolled guest-only public key as historical as-built state, not evidence of successful authentication or a decision to mandate keys on resumption. Reconcile auth choice in an approved amendment if necessary before further execution; no attempts to bypass prior tool rejection. Exact R8.1 PLAN remains unchanged (commit f3fe562bd8012beed7f6d5b9d94ac0a354cdaa91; SHA-256 ea475f215aa395902658ef41de970ff615fcd2d6cdcffb5b35b989b12a8b7529); original execution baseline 598964acefe34ed54e2d67a6f54c0aa1810e8db7. Intervening checkpoint a1a799d37c43bcb9af71b7cbf8389f92e7d647b6 documented SSH hold only; no product source changes. Last assessed HEAD a1a799d37c43bcb9af71b7cbf8389f92e7d647b6. This runbook documents evidence and future owner-local recovery options, not authorization to execute them, not another normative PLAN, and not an installation deliverable.

### As-built inventory and evidence boundary

| Component | Last verified state / evidence |
| --- | --- |
| Physical Yoga | Owner's existing Yoga laptop, Ubuntu 24.04 Noble amd64. Existing working PanoLab left in place; no OS upgrade, global firewall change, host memory tuning or workload shutdown. Owner installed virtualization packages: 69 new, 0 upgraded, 0 removed. QEMU 8.2.2, libvirt 10.0.0, virtinst 4.1, cloud-image-utils 0.33. KVM available; initial 22 logical CPUs, 30 GiB memory, 7.3 GiB available, 2.5/8 GiB swap used, 621 GiB disk free are historical, not current. |
| Libvirt | System guest panolab-focal; network panolab-test, dedicated bridge virbr-panolab, NAT 192.168.150.0/24, gateway .1, DHCP range .100–.200 and reservation .10 for MAC 52:54:00:15:00:10. Persistent definitions; dedicated network and guest autostart not enabled. Libvirt default network was active after install; pre-install state not fully inventoried. Existing host/LAN/Docker networks were checked for overlap at provisioning. |
| Host firewall | Dedicated nft table inet panolab_vm_guard, live owner verification of rule structure only; not persistent through host reboot. No external isolation negative tests completed. No guest acquisition egress or guest-only delegated sudo approved/enabled. |
| Stock image | ~/panolab-vm/images/ubuntu-20.04-server-cloudimg-amd64.img, 647992832 bytes, signed manifest verified against Ubuntu UEC Image Automatic Signing Key D2EB44626FDDC30B513D5BB71A5D6C4C7DB87C81 (manifest signature dated 2025-06-25), image checksum passed. Exact hexadecimal image digest not captured in conversation; recover from retained file and signed manifest, not invented. |
| Guest | panolab-focal, 2 vCPU, 4096 MiB, sparse 80 GiB disk /var/lib/libvirt/images/panolab-focal/disk.qcow2 copied from original. Local NoCloud seed (exact attached seed path recover with domblklist/dumpxml). Ubuntu 20.04.6 LTS, kernel 5.4.0-216-generic, cloud-init status done, ssh service active. Account panolab, owner-chosen console password, sudo password required per seed; actual noninteractive sudo not tested. ssh_pwauth false; no root SSH, no planned package upgrades applied. No PanoLab/Docker/installer/Codex controller installed in guest, no source clone, no clean snapshot, no Jammy fixture. |
| SSH | Actual Dev TCP22 returned SSH-2.0-OpenSSH_8.2p1 Ubuntu-4ubuntu0.13 before and after image change. Owner console showed guest Ed25519 host fingerprint SHA256:ru/4tmLqp00VMBKW9F7COL0vLScMopzBBNLSleBTD9Q; enrolled restricted public key with comment panolab-focal-temporary, fingerprint SHA256:EA6qaEkjZl7n7RipuQB6EfAgSkKtMncIjzDfwv42ank. Temporary Dev key created under /tmp/panolab-focal-ssh (0700, private key 0600). Tmpfs is volatile; after container recreation or reboot the private key may be gone, while guest enrollment remains. No proven pinned/authenticated connection, no authenticated remote execution. Do not assume credential still exists after restart. Never place private keys, passwords, hashes of passwords, seed contents, auth tokens or raw sensitive runtime dumps in Git. |
| Production Dev | Owner-built temporary derivative, original image and rollback references retained; read-only root, CapEff/CapBnd zero, NoNewPrivs=1, seccomp=2, pids.max 256, /tmp and /home noexec. Actual Dev image ID and four-package delta below. Access and ISE IDs/image/start time unchanged during cutover. All three services available as of pause documentation; no direct host access. |
| E570 | Existing Ubuntu 20.04.4 LTS, owner previously installed openssh-server and confirmed password SSH. No fresh PanoLab install performed. That earlier separate host change is not a Yoga VM rollback target. |
| Blocker | Explicit provider tool rejection on authenticated SSH compound invocation; no reason, request ID, remote result or exit status exposed. Password route has separate server configuration and secure-interactive-input gap (dev_exec accepts Argv and User only). Prior password-review launcher rejected its prompt path before starting; no completed password feasibility review then. Provider restriction unresolved, V0 not passed. |

Evidence sources: owner console outputs and commands in this initiative, earlier PROGRESS checkpoints, available repository build artifacts inspected read-only and two completed Codex review reports (above). No Yoga system journal, libvirt XML, seed, apt logs or current guest console accessible to agents. The snippets below distinguish exact recovered operations and **reconstructed recovery equivalents**. They are not a complete literal shell history, not a tested automated installer, and have not been run during this pause. Host-only evidence remains owner-local. Before any destructive undo, capture actual names/paths and confirm dependencies/ownership, compare current state to this record; unrelated production changes since the checkpoint take precedence over these historical commands.

### Reproduction: owner-local virtualization bootstrap

Exact initial owner command (already executed; do not rerun merely to resume):
```sh
sudo apt-get update && sudo apt-get install qemu-kvm qemu-utils libvirt-daemon-system libvirt-clients virtinst cloud-image-utils
```
APT selected qemu-system-x86 for qemu-kvm. Do not remove those six names blindly later: the resolved transaction contained 69 new packages, with exact list obtainable from host /var/log/apt/history.log* and /var/log/dpkg.log*. There is no captured pre-install apt-mark or service-enable baseline. The owner can reconstruct the actual transaction from date, Commandline, Install, Upgrade, Remove and dpkg logs. Keep those logs privately if desired.

Reconstructed inspection/download procedure matching earlier commands and recorded parameters. Use the saved signed files if present; the upstream current URL may change. A new download is not automatically the same fixture.
```sh
sudo virt-host-validate qemu
sudo virsh -c qemu:///system list --all
sudo virsh -c qemu:///system net-list --all
mkdir -p ~/panolab-vm/images
cd ~/panolab-vm/images
# Only if reconstructing a missing fixture, never overwrite retained originals:
# wget https://cloud-images.ubuntu.com/focal/current/ubuntu-20.04-server-cloudimg-amd64.img
# wget https://cloud-images.ubuntu.com/focal/current/SHA256SUMS
# wget https://cloud-images.ubuntu.com/focal/current/SHA256SUMS.gpg
(
  set -euo pipefail
  IMAGE=ubuntu-20.04-server-cloudimg-amd64.img
  test -f "$IMAGE"
  gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg SHA256SUMS.gpg SHA256SUMS
  # Select exactly the intended image's signed manifest entry; fail if absent/ambiguous.
  ENTRY=$(awk -v image="$IMAGE" '$2 == image || $2 == "*" image {print}' SHA256SUMS)
  test "$(printf '%s\n' "$ENTRY" | wc -l)" -eq 1
  printf '%s\n' "$ENTRY" | grep -Eq '^[[:xdigit:]]{64} [ *]'
  printf '%s\n' "$ENTRY" | sha256sum --strict -c -
  sha256sum "$IMAGE"
  qemu-img info "$IMAGE"
)
```
Use the installed trusted Ubuntu cloud-image keyring; if absent or provenance fails, stop and resolve through the official signed distribution process. Record the actual image SHA-256 and verify against signed manifest before reuse, check x86_64 and disk image type. Preserve original, copy for experiments. Do not update Yoga distribution or guest beyond approved same-release Focal maintenance.

Reconstructed dedicated network XML, based on the earlier proposal and actual verified parameters (save only if a definition must be recreated; inspect existing XML first):
```xml
<network>
  <name>panolab-test</name>
  <forward mode='nat'/>
  <bridge name='virbr-panolab' stp='on' delay='0'/>
  <ip address='192.168.150.1' netmask='255.255.255.0'>
    <dhcp>
      <range start='192.168.150.100' end='192.168.150.200'/>
      <host mac='52:54:00:15:00:10' name='panolab-focal' ip='192.168.150.10'/>
    </dhcp>
  </ip>
</network>
```
Owner-local commands for a **missing** network only, after checking subnet/bridge collisions. Save XML as ~/panolab-vm/network.xml. Do not replace another network with the same name.
```sh
sudo virsh -c qemu:///system net-define ~/panolab-vm/network.xml
sudo virsh -c qemu:///system net-autostart panolab-test --disable
```
Exact recorded guard semantics (restore before the guest can run; save as owner-local ~/panolab-vm/panolab-vm-guard.nft if needed, not a global ruleset):
```nft
table inet panolab_vm_guard {
 chain guest_input {
  type filter hook input priority filter - 10; policy accept;
  iifname "virbr-panolab" ct state established,related accept
  iifname "virbr-panolab" udp sport 68 udp dport 67 accept
  iifname "virbr-panolab" counter drop
 }
 chain guest_forward {
  type filter hook forward priority filter - 10; policy accept;
  iifname "virbr-panolab" counter drop
  oifname "virbr-panolab" counter drop
 }
}
```
Check `sudo nft list table inet panolab_vm_guard` first; if absent and guest stopped, validate with `sudo nft -c -f ~/panolab-vm/panolab-vm-guard.nft`, then load with `sudo nft -f ~/panolab-vm/panolab-vm-guard.nft`. Inspect table again. If present but differs, stop/reconcile instead of appending duplicate rules or clearing global firewall. Start dedicated network with `sudo virsh -c qemu:///system net-start panolab-test` only if inactive; verify `net-info panolab-test`, `net-dumpxml panolab-test`. This guard permits DHCP and replies to host-initiated traffic, blocks guest-initiated host input otherwise and forwarding both directions. NAT alone is not isolation. It is temporary and does not survive reboot; no live negative controls demonstrated. No new egress, SSH forwarding or bridge changes authorized.

Reconstructed guest creation, **only if rebuilding from an absent guest/disk**. Never resize/overwrite an existing disk or seed. Use private owner-local files and normal libvirt ownership/access on the chosen host; inspect actual paths first. A private NoCloud user-data and meta-data are needed; actual seed filename and XML are recoverable from the existing definition. Never copy a credential-bearing seed to Git or pass an actual password/hash through chat. Example schema (placeholder must be replaced locally with the owner's chosen password hash using the standard distro procedure, not a literal placeholder; no password-based SSH enabling):
```yaml
#cloud-config
hostname: panolab-focal
users:
  - name: panolab
    groups: [adm, sudo]
    shell: /bin/bash
    lock_passwd: false
    passwd: <owner-local password hash>
    sudo: ["ALL=(ALL:ALL) ALL"]
ssh_pwauth: false
disable_root: true
package_update: false
package_upgrade: false
```
Metadata example: instance-id panolab-focal and local-hostname panolab-focal; a genuinely new guest requires a fresh instance identity and host keys. Exact initial seed contents not available here. The historical creation used cloud-localds, qemu-img copy/resize, virt-install import, KVM, and the resource/network values above. Equivalent owner-local commands using a new seed.iso path (not asserted as original):
```sh
# PRECONDITIONS: verified source, no existing domain, no existing target files,
# guarded network active, private owner-prepared ~/panolab-vm/user-data and meta-data.
sudo install -d -m 0750 /var/lib/libvirt/images/panolab-focal
sudo qemu-img convert -f qcow2 -O qcow2 \
  "$HOME/panolab-vm/images/ubuntu-20.04-server-cloudimg-amd64.img" \
  /var/lib/libvirt/images/panolab-focal/disk.qcow2
sudo qemu-img resize /var/lib/libvirt/images/panolab-focal/disk.qcow2 80G
sudo cloud-localds /var/lib/libvirt/images/panolab-focal/seed.iso \
  "$HOME/panolab-vm/user-data" "$HOME/panolab-vm/meta-data"
# Ensure seed and disk owner/group and mode permit only the necessary
# libvirt/QEMU service and owner access; seed contains sensitive data.
sudo virt-install --connect qemu:///system --name panolab-focal \
  --virt-type kvm --memory 4096 --vcpus 2 --os-variant ubuntu20.04 \
  --import --disk path=/var/lib/libvirt/images/panolab-focal/disk.qcow2,format=qcow2,bus=virtio \
  --disk path=/var/lib/libvirt/images/panolab-focal/seed.iso,device=cdrom \
  --network network=panolab-test,model=virtio,mac=52:54:00:15:00:10 \
  --graphics none --console pty,target_type=serial --noautoconsole
sudo virsh -c qemu:///system autostart panolab-focal --disable
```
Check available host memory/disk beforehand; keep Focal and later Jammy sequential. New guest must be independently re-admitted, not trusted by the previous guest fingerprint. Recreated VM is not a claim of byte-identical replay. No guest package maintenance, Docker, installer or credential provisioning beyond ordinary owner bootstrap authorized by this runbook.

### Resume or restart existing guest (no rebuilding)

Owner requested that current VM may remain running and may stay stopped after laptop reboot. **No commands need to be run now.** The exact installed VM persists as its disk and definition, not as an autostart commitment. On future resumption, owner-local inspection:
```sh
sudo virsh -c qemu:///system list --all
sudo virsh -c qemu:///system dominfo panolab-focal
sudo virsh -c qemu:///system domblklist panolab-focal --details
sudo virsh -c qemu:///system domiflist panolab-focal
sudo virsh -c qemu:///system net-info panolab-test
sudo virsh -c qemu:///system net-dumpxml panolab-test
sudo nft list table inet panolab_vm_guard
```
Do not assume that guard survives reboot. If guest unexpectedly running without verified guard, owner should stop it or disconnect only its network and restore/verify the scoped guard before resuming; do not allow acquisition or delegate guest admin. Restore missing guard using recorded rules above while guest stopped; start only missing dedicated network, then existing domain with `sudo virsh -c qemu:///system start panolab-focal`. If already running and guard intact, no restart needed. Confirm lease via `sudo virsh -c qemu:///system net-dhcp-leases panolab-test`. No global firewall flush, no host network changes. Console (owner-only):
```sh
sudo virsh -c qemu:///system console panolab-focal
```
Enter, log in locally as panolab; detach Ctrl+]. Previously executed owner checks (after key enrollment):
```sh
cloud-init status --wait
hostname
cat /etc/os-release
uname -r
systemctl is-active ssh
cat /etc/ssh/ssh_host_ed25519_key.pub
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```
These gave the verified Focal release, kernel, active service and public host fingerprint above. To resume, compare identity to recorded fingerprint and establish supported SSH authentication before declaring a connection. The original enrollment procedure used mkdir -p ~/.ssh, chmod 700, umask 077, touch ~/.ssh/authorized_keys, idempotent grep -qxF/printf append of **restricted public key only** with comment panolab-focal-temporary, chmod 600. No actual secret needed for this record. Do not enroll another key, enable password SSH, or reattempt blocked remote operation until owner-approved supported path is established. Temporary Dev key may vanish on restart; remove stale authorization on future approved re-admission/teardown. A normal owner console login is not agent SSH qualification.

If the domain definition is missing but its disk remains intact, do not run the fresh creation block. First recover a privately retained exact domain XML, inspect disk/seed/interface paths and identity, and use owner-local virsh define only for that verified definition; otherwise reconstruct the definition from the known resource/network inventory and attach the intact disk without converting, resizing or overwriting it. Check for conflicting domains and attached disks; restore/verify guard before starting, then recheck guest identity. If the disk itself is missing, inspect surviving private XML/seed and the verified original image; create a fresh disk only under the absent-target preconditions above. Do not overwrite recoverable disks. There is no snapshot yet. Preserve no false claim that a guest can resume from a clean baseline snapshot.

### Modern Dev SSH layer: actual reproducible build and controlled rollback

Existing owner-local protected build directory: ~/Projects/repos/panolab-direct-main/build/focal-ssh.y0A8etnP. Read-only artifact inspection at pause verified:
- context/Dockerfile SHA256 f271a5d077d6907ed4007d89ac723bbba4ff8f69bed766cf23de339c54d7dfc6; actual recipe below (blank lines retained in stored file).
- rollback.json SHA256 ac282a5db79182bd18ccc04830211adc021eed386f75eb7918967b074afe0fa1; candidate.json SHA256 d19d452d73260147b746406158865e07ffd03c57b9c4812b7a92688fa8c09bcd. Both models identical except development image. The prior attachment-exchange post-rollout recreate.json at build/attachment-exchange-rollout/owner-recreate.00UsPHKy/recreate.json SHA256 e80c74a40867f17404c86502bf938449057938d8ec72b7ba06ed5202c109cdcf is the exact predecessor; NOT that directory's older rollback.json.
- packages-old.tsv SHA256 610adb28ddf0cc46064fde00029fd429ef9e21e8c081531fa5ff5e09033d7330; packages-new.tsv SHA256 1c96b87cd38c2193f98f883eeb9641c8cfefd830db903eb9fa3d9b149c80b7e2. Four added packages only: adduser 3.137ubuntu1, libcbor0.10:amd64 0.10.2-1.2ubuntu2, libfido2-1:amd64 1.14.0-1build3, openssh-client 1:9.6p1-3ubuntu13.20. No existing version changed or removed.
- Original image sha256:5e25129bd75067351d00a4adba13d23e84701b9bddc775ea3df8fc1e4b9f97d0, tag panolab-direct-modern:rollback-y0A8etnP. Temporary candidate sha256:8823d229187325509ef7088779b287dcb82ddf82e4d14c124e1f076273144d92, tag panolab-direct-modern:focal-ssh-y0A8etnP. Do not confuse manifest list ID with child config digest.
```Dockerfile
ARG BASE
FROM ${BASE}

RUN apt-get update && \
    apt-get install -y --no-install-recommends openssh-client && \
    rm -rf /var/lib/apt/lists/*
```
Actual build used the rootless Docker socket and existing default docker-driver builder, exact original verified local ID tagged as BASE, empty dedicated context, no forced pull, `docker buildx build --builder default --platform linux/amd64 --load --pull=false --build-arg "BASE=$BASE" --tag "$CANDIDATE" "$WORK/context"`. The recipe's expected empty-default warning was nonfatal; actual supplied BASE valid. New signed package versions may differ in future; reproduce recorded result by retained candidate, not assume future apt build bit-identical. Actual owner tests used `docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint /usr/bin/ssh "$CANDIDATE" -V`, compared sorted dpkg-query package lists from old/new, checked ssh-keygen/sftp and manager/Codex executables; subsequent ldd resolution, security checks and TCP banner verified via live MCP. No runtime apt install or noexec relaxation. Historical cutover used the rootless engine and `docker compose -p panolab-native -f "$WORK/candidate.json" up -d --no-deps --no-build --pull never --force-recreate development` only after all four added-package and preserved-package checks passed; compared other services' IDs/images/start times and checked `docker exec panolab-direct-dev-1 ssh -V`, `findmnt -T /tmp -n -o OPTIONS` and `docker ps`. This cutover is already complete; do not rerun it as a restart procedure.

**Future owner-local restore of original Dev only (not executed at pause).** Before restoring, drain active Dev jobs (historical 5813944d1928440eaac2513bb7f156b3 stale running file resolves through launcher status as lost, supervisor exited; don't treat raw stale file as active or delete it). Check current deployment and local original image. **Required before running the rollback block:** owner locally inspects the actual live Dev and the saved candidate model (including its recorded digest), verifies project panolab-native and development service labels, current image, bind sources/targets/access, effective user, entrypoint/command, environment, network mode, root read-only, caps, security options, PIDs, tmpfs, restart/init and other runtime settings agree with this checkpoint. The old/new full live inspect was not captured, so the model and observed effective checks are the reference; do not equate same image ID with configuration equivalence. Store inspect data privately and do not publish raw env/secrets. If drift, ambiguity, any subsequent independently approved service update, or mismatch is found, stop and reconcile with the latest qualified deployment; do not use this historical rollback blindly. Owner-local commands for the specific unchanged checkpoint, using exact rollback and only development service:
```bash
(
  set -euo pipefail
  umask 077
  cd ~/Projects/repos/panolab-direct-main
  unset DOCKER_HOST DOCKER_CONTEXT
  engine() { docker -H "unix:///run/user/$(id -u)/docker.sock" "$@"; }
  engine info --format '{{json .SecurityOptions}}' | grep -F '"name=rootless"' >/dev/null
  WORK="$PWD/build/focal-ssh.y0A8etnP"
  OLD="sha256:5e25129bd75067351d00a4adba13d23e84701b9bddc775ea3df8fc1e4b9f97d0"
  NEW="sha256:8823d229187325509ef7088779b287dcb82ddf82e4d14c124e1f076273144d92"
  test "$(engine inspect --format '{{.Image}}' panolab-direct-dev-1)" = "$NEW"
  test "$(engine image inspect --format '{{.Id}}' "$OLD")" = "$OLD"
  printf '%s  %s\n' ac282a5db79182bd18ccc04830211adc021eed386f75eb7918967b074afe0fa1 "$WORK/rollback.json" | sha256sum -c -
  printf '%s  %s\n' d19d452d73260147b746406158865e07ffd03c57b9c4812b7a92688fa8c09bcd "$WORK/candidate.json" | sha256sum -c -
  test "$(engine inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' panolab-direct-dev-1)" = panolab-native
  test "$(engine inspect --format '{{index .Config.Labels "com.docker.compose.service"}}' panolab-direct-dev-1)" = development
  fingerprint() { engine inspect --format '{{.Id}} {{.Image}} {{.State.StartedAt}}' "$@"; }
  OTHERS=$(fingerprint panolab-direct-mcp-access panolab-direct-ise14-worker-1)
  engine compose -p panolab-native -f "$WORK/rollback.json" config --quiet
  engine compose -p panolab-native -f "$WORK/rollback.json" up -d --no-deps --no-build --pull never --force-recreate development
  test "$(engine inspect --format '{{.Image}}' panolab-direct-dev-1)" = "$OLD"
  test "$OTHERS" = "$(fingerprint panolab-direct-mcp-access panolab-direct-ise14-worker-1)"
  engine ps --format 'table {{.Names}}\t{{.Status}}'
)
```
Then verify all three services through external MCP, inherited Codex, actual read-only/caps/NNP/PIDs/mount/noexec controls and unchanged Access/ISE identity. Restoration destroys Dev tmpfs and temporary key/session state. Revoke guest key before losing the ability to identify it; owner console can do that regardless of Dev connectivity. If rollback fails, stop and inspect, do not recreate other services or guess a different model. Once predecessor is verified and the temporary image no longer used, remove only the temporary candidate tag/image via owner-local Docker image rm, non-force after checking dependent containers/tags. Keep exact original image and necessary rollback metadata until full restoration verified; no general Docker prune or removal of production images. If private rollback artifacts/images lost, reconstruct the exact predecessor from authoritative deployment history and qualified recipe; do not silently select older image or claim lossless rollback.

### Scoped host reversal option (future explicit owner decision only)

1. Confirm no engineering job active and identify the original Dev rollback artifacts. If revoking experiment access, first use owner console before Dev recreation: inspect ~/.ssh/authorized_keys and public fingerprints, remove only the line matching dedicated comment and recorded fingerprint, preserve unrelated keys, chmod 600; if seed or another provisioning source contains that key, remove its enrollment there too. Actual key was appended manually, not included in initial seed. Retire corresponding private temporary key material if still present, without accessing or copying it to chat. Dev recreation can erase its temporary key while the guest enrollment survives. Then restore Modern Dev as described above if still the temporary image, verify production services, and retain or normally shut down the VM if wanted for later. Do not remove its disk/network unless discarding it. Do not modify host SSH or production credentials.
2. If fully discarding guest, verify no unique data: no PanoLab implementation or clean snapshot is known, but inspect current disk/definitions for later owner work before destruction. Inspect `sudo virsh -c qemu:///system domblklist panolab-focal --details`, `dumpxml panolab-focal`, `snapshot-list panolab-focal`, and `domiflist panolab-focal`. Save sanitized definition privately if recovery desired. Shutdown via `sudo virsh -c qemu:///system shutdown panolab-focal`; wait for actual shut off (`domstate`); do not force power off unless explicitly accepted. Undefine only that stopped VM with `sudo virsh -c qemu:///system undefine panolab-focal` after reviewing snapshot/NVRAM state; if undefine refuses, inspect rather than using broad delete options. This does not itself remove disk/seed. Delete only verified experiment-owned disk and seed files if full discard is explicitly chosen. Do not use --remove-all-storage, wildcard rm, or rm -rf libvirt directories. Preserve original signed source image if recreation wanted; if intentionally removing it, remove only verified experiment-owned download/manifest/seed and network definition files under ~/panolab-vm, not unrelated files. Secret-bearing seed and user-data must remain private until securely disposed of under owner policy; ordinary deletion is not guaranteed secure erase.
3. After VM is stopped/removed, ensure no other guests use panolab-test; `sudo virsh -c qemu:///system net-list --all` and each remaining guest's interface list, inspect network XML and bridge. If unused, `sudo virsh -c qemu:///system net-destroy panolab-test` if active, then `sudo virsh -c qemu:///system net-undefine panolab-test`. Remove only the experiment table if present: `sudo nft delete table inet panolab_vm_guard`. Verify scoped bridge/network/table absent; do not flush nftables, delete default network or change Docker/LAN firewall.
4. Host virtualization packages: inspect actual transaction from private owner terminal with `sudo zless /var/log/apt/history.log*` (or inspect matching rotated file individually with zcat/less), `sudo zless /var/log/dpkg.log*`, `dpkg-query -W`, `apt-mark showmanual`, `systemctl list-unit-files 'libvirt*' 'virt*'`, `sudo virsh -c qemu:///system list --all` and `net-list --all`. Identify exact 69 newly installed packages from the dated transaction, whether any now used by other work, any new group membership/service/socket changes, and default network state. No owner evidence of group changes was captured, so do not remove groups or user membership speculatively. Simulate removal of reviewed, experiment-only package list using `sudo apt-get -s remove <reviewed-new-package-list>` (placeholder, not copy-paste); inspect proposed removals and reverse only confirmed experiment additions using ordinary APT remove after owner authorization. No unconditional autoremove, purge, removal of shared dependencies, default libvirt network or global service changes. If logs unavailable or package ownership/dependency ambiguous, leave packages installed and document residuals. APT indexes/cache refresh and incidental service state cannot be proven identical to pre-experiment without prior baseline. Full bit-for-bit host restoration cannot be guaranteed. No host package removals performed now.
5. Verify original Yoga OS/production services, Git authority and existing network unaffected; confirm no remaining experiment-owned VM/network/guard/temporary credential/layer unless intentionally retained. Original lab stays active. E570 SSH service was a separate owner-directed change; do not change E570 during Yoga reversal.

### Resume decision and remaining work

Do not resume by rebuilding VM or changing credentials reflexively. Re-read AGENTS.md, exact PLAN/PROGRESS, compare current canonical local/remote platform, assess intervening changes and revalidate actual VM/guard/Dev state. Current owner wants pause; no more commands or tokens. Establish a documented permitted SSH authentication mechanism (owner preference username/password, but no secure interactive facility demonstrated; do not solicit password via chat, do not install Codex in VM or route around rejection). Provider support clarification remains outstanding. Only after supported authentication and approved C1/C2 dispositions, verify external isolation, guest-only administration, scoped acquisition egress, durable jobs/reboot, signed image digest, ordinary guest baseline inventory and snapshot, full exact clone, independent Jammy fixture, then original R8 gates. No fresh installer code written, no actual install qualification, no source publication from guest, no hardware or E570 cutover. Current host modifications are intentionally preserved for later resumption or the owner-local rollback procedure above.

### Independent stopping-point review

Codex read-only job edb24e3bb84e4797a00b14bdb54b39e1 completed 2026-12-14 06:20:14 UTC, exit 0, native turn completed, zero event parse errors; report build/codex-jobs/edb24e3bb84e4797a00b14bdb54b39e1/final-message.txt. Initial HOLD for publication: require live configuration drift precondition and key revocation before Dev recreation, fail-closed exact signed image verification, separate intact-disk recovery from new creation, clarify scoped reversal and blocked authentication, keep unnecessary machine identifiers private. ChatGPT incorporated and independently checked all corrections; verified exact PLAN hash, existing Docker recipe/model/package-inventory hashes and unchanged existing package versions, canonical checkout/diff scope separately through authorized Git gateway. Codex's masked Git metadata prevented independent commit verification; no host/guest operations, credential access or runbook execution occurred. Host live state, image digest, actual original XML/seed and full pre-install package/service inventory remain owner-local verification items. No claim of acceptance or bit-identical reversal.

## Next action

Owner-directed pause. Leave existing VM running if running; no autostart obligation or further terminal work. Preserve recovery and reversal instructions above. Resume only on explicit owner direction with supported SSH authentication and original V0 requirements; no guest administration or acquisition egress in the meantime.

## Handoff and publication

Plan/progress and matching fresh-installation roadmap row only. No untested implementation or permanent Modern Dockerfile change.
