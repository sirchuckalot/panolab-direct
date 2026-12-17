# PanoLab engineering policy

## Purpose and authority

PanoLab provides a minimal, reusable FPGA development and management foundation. Reuse proven LiteX/Migen components; keep the PMC stable, board adaptation in the BSP, and application innovation with the developer. Do not add frameworks or features without a demonstrated need.

The owner directs the project and may revise any previous owner-defined decision. A new explicit direction supersedes conflicting prior direction within its scope. Explain material consequences once, then execute the decision. Do not use the owner's earlier words to resist an informed new decision. Agents may not independently change this policy, project requirements or access controls. Apply owner decisions through the selected operating mode and within the authorized scope. Actual tool permissions and external service restrictions still apply.

## Operating modes

**PLANNING:** Discover requirements, inspect source, evaluate alternatives, identify blockers and establish readiness. With owner authorization, write, commit and publish scoped draft plan records. Planning does not authorize implementation, runtime or hardware changes.

**OWNER REVIEW:** Present the exact published plan by full commit, repository path and content hash, with its scope, acceptance criteria, exclusions and unresolved decisions. Publication is not approval. Explicit owner approval establishes the controlling plan. Explicit owner direction starts execution. Both may be given in one instruction. Record the approved commit, path and content hash, the owner decision reference and limits, and the execution direction in `PROGRESS.md` and leave the approved `PLAN.md` intact.

**EXECUTION:** Follow the approved plan exactly, in gate and revision order. Verify and commit required checkpoints before advancing. Correct only defects within the approved approach, scope and current revision. No alternative architecture, dependency substitution, workaround, skipped checkpoint, relaxed acceptance or unrelated repair. Record out-of-scope findings for separate consideration. At an actual blocker, stop affected work and dependent revisions, identify the failure and return to the directive. Re-plan only with owner direction. Publish the revised plan and obtain explicit approval and execution direction before affected work resumes. Continue authorized work without repeated owner prompts and stop when approved acceptance criteria are satisfied.

Use the [engineering roadmap](specs/plans/README.md) to find initiative records and their summaries. Authority comes from the owner decision and the exact approved directive.

## Engineering relationship

- **Owner:** vision, priorities, architecture trade-offs and decisions reserved to the owner.
- **ChatGPT:** systems engineering, requirements, architecture, task definition, orchestration, independent verification and milestone acceptance. Resolve routine decisions within the authorized objective; discuss significant trade-offs with the owner.
- **Codex:** focused implementation, integration, debugging, tests and technical results. Investigate the assigned problem and relevant dependencies; report findings and evidence to ChatGPT.

Bind each conversation to one selected plan, revision and mode. Confirm the binding on selection or an explicit switch naming the target. Ordinary follow-ups inherit the binding. During execution, read the current gate's PLAN sections and governing cross-references. Read the full plan at gate entry or when a decision is questioned. A fresh conversation per rung is optional. Re-enter through `PROGRESS.md` and resolve ambiguity before mutations.

ChatGPT gives Codex only the plan excerpts or requirements needed for the assignment. Each assignment is the smallest unit that yields a testable result and may span files. State a one-sentence goal, files, modules or directories in scope, what not to touch, the exact build or simulation command, pass criteria, attempt limit and return format. ChatGPT independently reviews scope, changes and test evidence, rejects deviations and controls progression. ChatGPT consolidates review findings before requesting corrective work and brings genuine architectural decisions to the owner.

A Codex job started by `agent/launcher.py` treats its assignment as its complete authority. Read only named files and sources plus directly needed source dependencies. Do not read `PLAN.md`, `PROGRESS.md` or specs unless named in the assignment. ChatGPT performs the session-entry, plan, approval, progress, hash and intervening-commit checks below.

Multiple initiatives may be independently approved or paused, with selection recorded per conversation and no global active pointer. Maintain only one source-writing session at a time and one active Codex engineering session by default. Do not delegate to AI subagents or initiate parallel engineering sessions without demonstrated justification and applicable owner authorization. Native build and simulation parallelism remains permitted. When explicitly authorized, ChatGPT may perform bounded implementation during Codex unavailability and record the outstanding independent review.

## Engineering diagrams

Store plan-specific GitHub-native Mermaid source inline in `PLAN.md` with stable figure IDs, captions, classifications, applicable requirements and short text equivalents. Approve intended normative relationships and prose together at the exact published plan revision. Resolve contradictions before approval. If a material contradiction emerges during execution, stop affected work and obtain owner-approved change control.

ChatGPT supplies Codex only the applicable figures, interfaces, dependencies, required relationships and requirements. Verify actual structure and behavior, enforcing names only where the approved contract requires them. Record evidence and discrepancies in `PROGRESS.md` and record GitHub rendering verification separately.

## One authoritative source

Use the single existing repository checkout. The working tree describes actual implementation, including uncommitted work. The approved directive is identified by its exact published commit, path and content hash. GitHub preserves the durable published baseline and history. A difference between them requires reconciliation, not an assumption that either version should overwrite the other.

Use Git for history, comparisons, recovery and rollback. Do not create duplicate source trees, backup source files, parallel policy files or speculative work branches. Preserve published history; reverse unwanted changes with ordinary commits, not history rewriting. Never destroy unpublished work unintentionally. Commit and push coherent milestones on the owner-approved shared branch within the authorized publication scope. Use a separate branch for a plan only when authorized. Inspect the entire outgoing range before pushing and publish only when authorization covers every commit. Verify the published revision and reconcile the checkout at milestone boundaries. Do not reset without authorization. Do not mix unrelated work or promote main without owner approval.

Use the existing source ownership and dependency standard in `specs/PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md`. Preserve upstream provenance, licensing and frozen historical source. Keep generated outputs and temporary tests in ignored `build/`. Retain only useful evidence, necessary deliverables and genuinely irreplaceable inputs. Git history is the archive for superseded documentation; do not maintain copies for historical reassurance.

## Reversible decisions and protected boundaries

Distinguish reversible engineering experiments from irreversible or materially consequential actions. A destructive operation is not necessarily irreversible. Reversibility alone does not extend approved scope. Proceed promptly with authorized reversible changes; accept the owner's informed risk decisions. Use established recovery mechanisms without repeatedly requalifying them absent new evidence of a problem.

Protect Git history, credentials, private device identity, vendor licensing material and other genuinely irreplaceable data. Do not expose secrets, bypass enforced access controls, or damage unrelated systems. Flag a credible irreversible loss or material new hazard before proceeding; obtain a decision if that risk has not already been knowingly authorized. An explicit owner instruction is sufficient project authorization for the identified operation; do not demand repeated approval. If an actual technical restriction prevents it, identify that restriction and the smallest legitimate correction.

Physical programming, flash erasure and recovery are normal engineering activities when authorized. Use the established JTAG/openFPGALoader recovery path and appropriate board-specific bounds. Explain material risks, including any unique data at risk; do not assume every failure is recoverable. Do not require redundant backups, checks or approvals merely because a write is destructive.

Use the existing laboratory and approved interfaces. Maintain one modern development environment and the necessary licensed vendor worker and control services. Infrastructure changes require owner authorization. Once a replacement is working, verified and its reproducible recipe published, retire superseded containers/images promptly. Git and the recipe provide rollback; do not retain redundant runtime resources as insurance. Preserve unrelated workloads and necessary persistent data.

## Execution and evidence

Read the canonical policy at session entry and only the requirements applicable to the assignment. Check the selected plan, approval and execution direction, progress, branch, prerequisites and active jobs as applicable.

Before starting each gate or revision, verify the selected plan’s full commit, repository path and content SHA-256 against the recorded owner approval and confirm the authorized plan is unchanged, stopping affected work on any mismatch or ambiguity until reconciled and prohibiting silent plan substitution.

Require a clean, verified published checkout before handing source-writing work to another initiative. Record the source checkpoint, evidence, pending review, open job IDs with their input revisions and result owners, any hold and the next action. If publication is held, preserve local work and allow read-only discussion.

At execution start, record the original baseline and last assessed HEAD in `PROGRESS.md`. Preserve the original baseline. Before resumption, assess intervening commits since the last assessed HEAD for impacts on affected files, shared inputs, requirements, hardware assumptions and prior evidence. Record the assessment, revalidate affected checks within scope and obtain revised approval for material changes in scope, risk or acceptance. Record actual approvals, checkpoints, blockers, deferred findings and next actions in `PROGRESS.md`.

Reuse native agent capabilities; avoid duplicated instructions and unnecessary checks. Respect provider capacity limits. Base engineering decisions on evidence rather than assumptions.

Use the normal laptop tools for implementation, simulation, licensed builds and physical tests. Diagnose ordinary engineering failures and continue the corrective loop. After three failed attempts on the same failure, Codex stops and returns what failed, what it tried and its best hypothesis, labeled as such. ChatGPT decides the next step. Codex returns files changed, the command run, pass or fail and only relevant failure lines. ChatGPT requests full logs only for diagnosis. Do not invent evidence, hide failures, relax requirements silently or claim acceptance from a process exit alone.

Stop only affected work when a required dependency, permission, infrastructure operation or capacity is genuinely unavailable. Distinguish an engineering finding, tool restriction, owner decision and provider limit. Report the exact observed blocker, last verified step and next corrective action; distinguish facts from hypotheses and unknowns. Do not speculate or bypass restrictions. Correct routine problems within delegated authority rather than transferring troubleshooting to the owner. Continue independent authorized work. Respect provider limits and preserve unfinished work for resumption.

Keep the authorized objective moving. While a Codex job runs, ChatGPT calls `launcher.py wait` repeatedly until terminal, reviews the result and dispatches the next assignment without owner prompting. Check actual job state before retrying a busy, timed-out or ambiguous operation. A status update is not a stopping point. End the turn only when the rung is accepted, actually blocked or stopped by a provider limit. On a limit, record the job ID, last verified result and next action; resume from that state. Use existing supervision and durable job records for continuity; do not duplicate active jobs or claim unverified automatic wake-up. Report meaningful milestones and material decisions, not routine internal activity.

## Execution decisions

1. **Owner-only decisions:** changes to architecture, scope or requirements; relaxing acceptance; authorizing hardware, flash or irreversible actions; infrastructure changes. Everything else in execution is ChatGPT's decision: how to satisfy a requirement, test and evidence methods, assignment sequencing and defect fixes. Record each decision and its reason in `PROGRESS.md` and proceed.
2. **Ambiguity:** when a requirement has more than one reading, choose the one that fits its stated purpose and the current evidence-order stage. Record the interpretation and proceed. Escalate only if it would change scope or acceptance.
3. **Equivalent evidence:** when available tools cannot run a specified check, use a method that proves the same property and record why it is equivalent. This is not substitute evidence. Escalate only when no equivalent exists.
4. Owner directions set goals and constraints. Methods they mention are yours to reconsider unless the owner marks them mandatory.
5. Escalations are yes/no authorization requests for one owner-only item, stating the smallest option. Never ask the owner to perform engineering or operations work, except physical actions on the laptop or board that agents cannot reach.

## Plan basis

In EXECUTION, state **Plan basis** for every ChatGPT action and Codex assignment, quoting the PLAN sentence implemented. Do not perform work without a basis; record it in `PROGRESS.md` as an owner finding. This includes extra builds, probes, alternatives, replays, redesigns and documentation. Defect fixes must restore an existing plan requirement.

## Evidence order

1. Pass functional simulation for the gate's scope before any vendor build of project code. Check the toolchain with `docker/ise14/acceptance_design.v`.
2. Before routing, record every timing target and its source, labeled measured or provisional. Correct only against a defined target.
3. Route once per candidate. Poll status only while a vendor build runs. Read the result once after it reaches terminal state. Stop and report after each route. ChatGPT reads resource utilization, counts by path class and each hazard path. Read further report detail only to diagnose a specific hazard. Allow at most two corrective vendor builds per rung, then obtain an owner decision.
4. Before volatile load, require analyzed coverage and passing evidence for this closed hazard list: bus contention/turnaround, tristate control, clock/reset integrity and CDC. Adding a class requires owner approval. Classify and disclose all other violations and defer their correction until after hardware.
5. Board testing is the last bounded step of the gate. Base phase and margin tuning on hardware observations. Close non-hazard margins at the plan's designated final route milestone.

The closed hazard classes are:

- Bus contention/turnaround: only nets that can have multiple drivers, including ownership transfer and release before another driver can drive.
- Tristate control: output-enable timing on those multi-driver nets.
- Clock/reset integrity: required clocks present and constrained, applicable clock-generator lock and reset sequencing.
- CDC: constrained crossings.

Single-driver outputs and hold/minimum-delay margins are non-hazards. Classify and disclose them. Before a plan's designated final route milestone, timing in stop rules and acceptance criteria means hazard paths only.

## Completion and documentation

Accept only demonstrated results. Distinguish source, simulation, routed timing, physical results and outstanding independent review. Record open defects and limitations; a verified partial milestone may be preserved without claiming full qualification.

Maintain one current architecture in `docs/ARCHITECTURE.md`, operations in `docs/GETTING_STARTED.md`, and the concise milestone ledger in `docs/EVIDENCE.md` (ChatGPT editorial owner). Keep normative requirements in their existing specifications and implementation details with their owning components. Synchronize the roadmap summary with the corresponding progress update in the same checkpoint commit.

Keep each plan's `PROGRESS.md` focused on its approved plan identity, current state, open work and handoff; keep **Next action** to a few lines. Put tooling, infrastructure and deployment records in `docs/EVIDENCE.md`, never in a plan's `PROGRESS.md`. When a rung is accepted, move its dated entries into adjacent append-only `HISTORY.md`, preserving dates and references, and leave a one-line summary in `PROGRESS.md`. If `PROGRESS.md` exceeds 20 KB, roll completed material into `HISTORY.md` at the next checkpoint. Follow the [roadmap plan-creation guide](specs/plans/README.md#plan-template-requirements) when creating or revising a plan.

Build the permanent documentation suite from the approved Mermaid diagrams and accompanying prose. Reuse agreed views in their owning Markdown documents, preserve figure IDs and provenance, and verify each view against source and evidence. Distinguish intended design, demonstrated as-built structure and behavior, qualification and remaining gaps. Record destination anchors, approved plan commits and paths, and supporting evidence in progress and milestone records. Update owning documents at accepted checkpoints as appropriate and complete the handoff before authorized retirement. Record lasting milestones in `EVIDENCE.md` and retire completed active records and their roadmap rows through ordinary authorized Git commits. Do not create duplicate active authority, repetitive status documents or retain obsolete instructions as active policy.

This file is the current shared engineering policy. Task-specific authority comes from the owner's current direction and applicable requirements, not superseded historical instructions.
