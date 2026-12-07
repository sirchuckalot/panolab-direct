# Managed Codex jobs

Use Python 3.9+ in the existing Linux development container. The deployed
launcher is executed directly from `/repo/agent/launcher.py` in restricted mode; use `/repo` as its workdir and put its temporary prompt, prerequisites and job records in ignored `/repo/build/`. The previous private launcher is not active source. Each start requires an absolute
workdir, a UTF-8 prompt, and a JSON prerequisite manifest. Declare every
required input and tool for the assigned task and pin expected SHA-256 values
when the task requires a specific file revision.

```json
{
  "files": [{"path": "/repo/AGENTS.md", "sha256": "<replace with expected lowercase SHA-256>"}],
  "directories": ["/repo/docs"],
  "executables": ["python3"]
}
```

The manifest permits up to 64 KiB and 128 entries per array. All three arrays
are required. Use explicit empty arrays only when the task has no additional
requirements of that kind. Paths must be absolute within `/repo`. Use approved, nonprivate paths without symlinks. For directories
the launcher checks accessibility and identity. List revision-critical files
individually to verify their contents. Executable names are resolved through
absolute entries on the inherited PATH. Tool checks inspect executable
identity and permissions without running shell probes. Codex is always
required. The launcher always reads the current policy from
`/repo/AGENTS.md`.

```bash
JOB_ID=$(python3 -B /repo/agent/launcher.py start --workdir /repo \
  --prompt-file /repo/build/codex-job-control/my-prompt.txt \
  --prerequisites /repo/build/codex-job-control/my-prerequisites.json)
python3 -B /repo/agent/launcher.py status "$JOB_ID"
python3 -B /repo/agent/launcher.py result "$JOB_ID"
python3 -B /repo/agent/launcher.py tail "$JOB_ID" --bytes 8192
```

On successful admission, `start` prints the job ID and returns once the
detached supervisor has spawned. The supervisor rechecks admission inputs and
the stored instructions before starting Codex, then waits without a runtime
timeout. Keep launch inputs available through that recheck. The job keeps the
exact canonical policy bytes at the start of its stdin snapshot and records
`policy_sha256`. Failed initial admission exits 2 with an
`INFRASTRUCTURE_BLOCKED` diagnostic on stderr and spawns nothing. For an
existing blocked job, `status` and `result` print the diagnostic to stderr,
retain the job JSON on stdout, and exit 2. Diagnostics identify the failed
resource, error, last step, and stopped work.

## Available development environment

Use the canonical [agent policy](../AGENTS.md#owner-directed-transparent-usb-access-2026-12-07-utc)
and [operations guide](../docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification).
Normal authenticated execution remains available with the owner-selected
USB profile enabled. Compile, run simulations and experiment in the
existing dev container; place transient output in `/repo/build`. Do not
create alternate source trees, restart the container for ordinary tests,
or ask the owner to run development commands. Stock openFPGALoader and
fxload are available alongside the native and LiteX tools. The [qualified
Pano board-support development candidate](../boards/pano_g2_rev_b/spi_bridge/README.md)
is separate from the installed stock loader pending H4/H5. Inspect the
actual attached device and select an approved physical operation; USB
availability does not itself authorize FPGA writes. ISE remains accessible
through the existing bounded vendor interface. Record only coherent verified
milestones, not experimental binaries. Honor the capacity hard stop; an
authenticated Codex CLI is not proof of restored quota.

## Job records

The existing job directories, combined `codex.log`, prompt snapshot, supervisor
lock, and atomic `status.json` remain in use. `result` includes the relative
log filename and `tail` creates a private snapshot. Historical terminal
records remain readable with their original fields and logs.

| State | Execution meaning |
| --- | --- |
| `running` | Supervisor holds the lock and a terminal record is pending. |
| `succeeded` | Codex exited with code 0. |
| `failed` | Codex exited nonzero or was terminated by a signal. Negative codes denote signals. |
| `interrupted` | The supervisor or Codex could not start, including failed readmission. |
| `lost` | The supervisor lock was released before a terminal record appeared. |

The Codex CLI writes the final assistant message to `final-message.txt` using
`--output-last-message`. The last line must be a standalone JSON object.
`{"outcome":"COMPLETED"}`, `{"outcome":"ENGINEERING_BLOCKED"}`, and
`{"outcome":"PASS"}` populate `engineering_outcome`. Workers use `PASS` only
for an assigned gate with verified acceptance criteria. Explicit infrastructure
reports use a single line in this format:

```json
{"outcome":"INFRASTRUCTURE_BLOCKED","resource":"/repo/example","error":"required file is missing","last_step":"read policy","stopped_work":"dependent verification"}
```

A missing or malformed final verdict blocks acceptance, including when
`state` is `succeeded`. Review the execution result, infrastructure verdict,
and actual evidence independently before accepting an engineering outcome.
The reporting convention depends on workers following the canonical policy at
runtime. A lost supervisor can leave its Codex process running. Inspect the
affected job through the approved interface before restarting it. Each job
uses its own lock and files.

## Verification and activation

Run the existing launcher regression from the canonical checkout with
`python3 -B /repo/agent/test_launcher.py`. Synthetic fixtures are scoped
to the ignored build root and removed by the tests.

ChatGPT independently reviews and activates through the existing approved
deployment interface. Confirm the canonical job store, launcher and
installed Codex CLI are accessible, including support for
`--output-last-message`. Pause submissions and drain all jobs.
Commit and push coherent changes from the existing checkout. No launcher
copy, private startup shim replacement or writable credential mount is
needed in the restricted environment.

Run a read-only canary through managed `start`, `status` and `result`.
Check its reported SHA-256 against the actual root file, job `policy_sha256`
and exact injected bytes. Verify the explicit canary verdict and record the
evidence before resuming submissions.

If activation fails, keep submissions paused and preserve the job store, owner
work and failure evidence. Diagnose the failure and plan recovery from the
current system state through the approved maintenance process. Verify the
normal-path canary before resuming submissions.
