# Owner-local tools and native runtime recipes

The consolidated runtime consists of [access](compose.consolidated-access.yaml),
[development](compose.consolidated-development.yaml) and
[ISE](compose.consolidated-ise.yaml). The systemd tunnel is defined in
`host/panolab-tunnel.service`. See the [architecture](../docs/ARCHITECTURE.md)
and [operating guide](../docs/GETTING_STARTED.md) for deployment status and
private prerequisites.

| File | Supported use |
| --- | --- |
| `rootless-install.sh` via `panolab-install.sh` | Host checks, rootless Engine startup, native tunnel archive staging, Git credential provisioning and scoped historical maintenance |
| `fresh-host-audit.py` | Read-only prerequisite inventory |
| `build-modern-image.sh` | Guarded modern base image build with the exact canonical OFL source and private qualified bridge |
| `upgrade-dev-image.sh --preflight` | Read-only admission of the existing development layout and owner-selected USB profile |
| `access-refresh.sh` | Repeatable owner-local access-only refresh; use the recorded successful image and atomically journal the next successful deployment ([procedure](../docs/GETTING_STARTED.md#owner-local-access-only-refresh)) |
| `enable-github-push.sh` | Owner-local provisioning of the existing scoped credential for the integrated gateway |
| `install-rootless-buildx.sh` | Install the pinned CLI plugin when needed |
| `finalize-dev-maintenance.sh` | Guarded cleanup of the named previously approved dev rollback |
| `ise14-bringup.py` / `ise14-diagnose.py` | Specialized owner-local vendor provisioning and diagnostic tools |
| `jtag-detect.py` | Owner-local cable qualification |
| `migrate-external-storage.py` | Journaled data migration helper for [owner-local recovery](../docs/GETTING_STARTED.md#owner-local-storage-recovery) |

## Historical entry points. DO NOT RERUN

The legacy stack installer, development replacement and activation modes,
standalone gateway refresh, proof-only Manager deployment, source migration
cutover, external storage service cutover, and temporary remote maintenance
are retired in current source. Recovery for a previously recorded cutover
uses the original reviewed revision and existing journal.

`reconcile-and-upgrade.sh` and `ise14-repair.py` retain their historical
revision pins. Normal remote builds use the native `@ise14` route.
Historical `@ise-e2e` status and result records remain available through
native access.
