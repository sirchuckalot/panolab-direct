# PanoLab engineering roadmap

[AGENTS.md](../../AGENTS.md) governs engineering work. Each initiative has a `PLAN.md` for its scope and acceptance checks and a `PROGRESS.md` for its approval, current status and handoff. Use the [execution history conventions](#execution-history) for the division of records. Git records publication and job records establish job state and results.

| Initiative | Objective | Phase / status | Current checkpoint or next step |
| --- | --- | --- | --- |
| [Documentation cleanup](documentation-cleanup/PLAN.md) · [Progress](documentation-cleanup/PROGRESS.md) | Consolidate the existing documentation into a clear, current, visual and traceable engineering suite. | Planning / Draft R7 | Joint review accepted DOCS-16–22 and the traceable findings R7-01–14 for scoped draft publication. Review the findings with the owner. Clause disposition, owner approval, GitHub rendering and cleanup execution remain pending. |
| [Slot 0 flash](slot0-flash/PLAN.md) · [Progress](slot0-flash/PROGRESS.md) | Develop and qualify the intended Slot 0 flash programming functionality; approach and bounds remain to be decided. | Planning / Draft | Specify the programming scope, protected regions, recovery and qualification checks for review. |
| [Fresh installation](fresh-installation/PLAN.md) · [Progress](fresh-installation/PROGRESS.md) | Establish and independently qualify a normal-user installation of the current PanoLab Direct laboratory on existing Linux. | Paused / R8.1 — V0 incomplete | Owner-directed stop: stock Focal VM, network, key enrollment and temporary Dev SSH layer preserved; documented restart, reconstruction and scoped reversal procedure; provider rejected authenticated SSH attempt. |
| [G2 application exploration](g2-application-exploration/PLAN.md) · [Progress](g2-application-exploration/PROGRESS.md) | Explore future G2 computers and applications. | Planning / Draft R2 | First application selected: G2 USB Console, a separate initiative. Preserve PC/XT, MSX1 and other candidate research for subsequent exploration. |
| [G2 USB Console](g2-usb-console/PLAN.md) · [Progress](g2-usb-console/PROGRESS.md) | Standalone G2 native/virtual Console, independently reusable CPU-less microcoded USB host with uploaded native/bridge microprogram substitution and sanitized HID/raw BLOCK_0, separate transport-independent disk-image adapter. | Execution G2/R2 — development checkpoint (partial) | Gate 1 functional proof; outstanding evidence deferred. Native 2,048 × 18-bit loader readback and internal comparison passed on hardware; PHY diagnostic command stalls management. Full M2 not accepted. |
| [Virtual I/O exploration](virtual-io-exploration/PLAN.md) · [Progress](virtual-io-exploration/PROGRESS.md) | Define useful application-level peripheral semantics and evaluate existing implementations. | Planning / Draft R2 | Choose a virtual peripheral use case. Preserve the separate archived USB authority. |
| [KV260 and x86 exploration](kv260-x86-exploration/PLAN.md) · [Progress](kv260-x86-exploration/PROGRESS.md) | Evaluate a second FPGA platform through a concrete x86 workload. | Planning / Draft R2 | Review stock z86_pc v0.2 LITE against XL and the December z486 integration path. |
| [LiteX upstream adoption](litex-upstream-adoption/PLAN.md) · [Progress](litex-upstream-adoption/PROGRESS.md) | Review stock LiteX reuse and the portable scope of PMC. | Planning / Draft R2 | Review standard setup, optional PMC profiles and bounded native bench reuse. |
| [Multi-target lab](multi-target-lab/PLAN.md) · [Progress](multi-target-lab/PROGRESS.md) | Explore explicit device bindings and concurrent hardware/simulation comparison. | Planning / Draft R2 | Review target/run binding, host UDP ports and paired verification. |

Update the affected row in the same checkpoint commit as its `PROGRESS.md` summary change. Follow `PROGRESS.md` for current status and approvals. Add a dependency only when an initiative has a documented prerequisite.

## Operating modes and initiative status

Use the [operating modes](../../AGENTS.md#operating-modes) and [execution decisions](../../AGENTS.md#execution-decisions) in AGENTS.md.

Each initiative has one recorded lifecycle status: Draft, Ready for review, Approved, Executing, Paused, Blocked or Completed. A conversation mode is separate from that status; reviewing an approved plan does not start execution.

## Engineering diagrams as design records

Use GitHub-native fenced Mermaid diagrams throughout planning, review and execution. Store plan-specific diagram source inline in PLAN.md; use stable figure IDs, descriptive captions, classifications and short text equivalents. Link applicable requirements and evidence. Distinguish exploratory alternatives, verified as-is views (state the evidence level), intended normative design and illustrative examples.

The owner approves the normative diagrams and prose together at an exact published revision. Required component responsibilities, connections, interface boundaries and lifecycle transitions bind execution. Resolve inconsistencies before approval. If one appears during execution, stop the affected work and request owner-approved change control; do not redraw the design to fit the implementation.

ChatGPT assigns Codex only the relevant figures and requirements. Verify the actual structure and behavior against those requirements, not cosmetic layout or arbitrary module naming. Record results and discrepancies in PROGRESS.md. Use simple GitHub-supported Mermaid syntax, legible labels and distinctions that work without color; check the actual GitHub rendering at review and publication when accessible. Record unverified rendering honestly. No separate renderer or image pipeline is required.

## Select once and work in conversation

Bind the conversation to one initiative, its plan revision and the requested mode. Confirm that binding on selection or switch. In the same conversation, ordinary requests such as “continue,” “pause” and “commit changes” apply to that binding. If context is missing or ambiguous, confirm the binding before acting. Selection and mode are conversation context.

Replace [initiative] with its name or ID when selecting or switching. After that, the short prompts refer to the selected initiative.

| Intent | Copy-ready owner prompt |
| --- | --- |
| Create | `Create a plan for [initiative]. Enter planning mode.` |
| Select | `Select [initiative] in planning mode.` |
| Discover | `Continue discovery. Identify requirements, options and gaps.` |
| Create diagram | `Draw a Mermaid diagram of [design question] in the selected plan.` |
| Revise diagram | `Revise [figure ID] to reflect [decision]. Reconcile the requirements and acceptance checks.` |
| Discuss diagram | `Use [figure ID] to explain this relationship and identify open decisions.` |
| Review | `Review the selected plan. Return findings and readiness.` |
| Publish plan | `Commit and push the current plan for my review.` |
| Approve | `I approve the published plan. Record approval only.` |
| Approve and execute | `I approve the published plan. Enter execution mode and execute it.` |
| Execute approved plan | `Enter execution mode. Follow the approved plan.` |
| Verify design | `Verify the implementation against approved [figure ID]. Record the structural and behavioral evidence.` |
| Continue | `Continue.` |
| Local checkpoint | `Commit changes.` |
| Publish checkpoint | `Push the accepted checkpoint.` |
| Pause | `Pause at the next safe checkpoint. Commit the completed work.` |
| Resume | `Resume execution from the last verified checkpoint.` |
| Switch | `Pause and commit the completed work. Switch to [initiative] in planning mode.` |
| Change control | `Stop execution. Return to planning mode for the identified blocker.` |

Review is read-only except for explicitly directed approval or roadmap bookkeeping. Planning can draft in conversation or update scoped plan records when authorized and the checkout is available. The create prompt authorizes initial draft records, not implementation. "Continue" advances the selected mode and current authority; it does not override an explicit pause, block or approval boundary. "Commit changes" requests a local scoped commit, not a push. Publishing needs authority covering the entire outgoing range.

Approval identifies the exact published commit and `PLAN.md` path, plus any limits the owner sets. Record the owner's decision in `PROGRESS.md` and synchronize the roadmap. If the checkout is held, carry the explicit decision forward for recording when available. Execution needs explicit owner direction, which may accompany approval in the same message. Resolve the exact published revision from the review context; ask only if it is ambiguous. A revised plan that changes approved scope, risk or acceptance needs approval at its own published revision before affected work proceeds.

**ROADMAP-01 · Illustrative.** Plan selection, approval and execution.

```mermaid
flowchart LR
    S["Select plan and mode"] --> P["Planning and review"]
    P --> A["Owner approves exact published revision"]
    A --> E["Owner explicitly directs execution"]
    E --> H["Pause at safe checkpoint"]
    H -->|"Resume and assess current baseline"| E
    H -->|"Explicit switch after handoff"| S
    P -->|"Explicit switch after any required handoff"| S
```

Select for planning or review, record approval against a published revision, and wait for execution direction. Paused execution can resume after the baseline check. A named switch selects the target after any required handoff and carries only the target mode and authority already established for that work.

## One branch across initiatives

Use the existing owner-approved shared branch (currently `platform`) and canonical checkout. Independent initiatives may be draft, approved, paused or awaiting results at the same time. Give one session source write access at a time as a working agreement. Keep each commit scoped to its initiative and include the plan ID in its subject.

**ROADMAP-02 · Illustrative.** Checkpoints on the shared branch.

```mermaid
flowchart LR
    B["platform baseline"] --> D1["documentation-cleanup checkpoint"]
    D1 --> F1["slot0-flash checkpoint"]
    F1 --> D2["documentation-cleanup resumes and checkpoints"]
    D2 --> F2["slot0-flash resumes and checkpoints"]
```

This example shows one Git history over engineering time. Documentation cleanup hands off to Slot 0 flash, then each initiative can return after assessing the other's commits. The checkpoints illustrate possible future execution.

### Multiple initiatives over engineering time

**ROADMAP-03 · Illustrative.** Initiative states over engineering time.

```mermaid
flowchart LR
    subgraph T1["Period 1"]
        direction TB
        D1["DOCS: execute"]
        F1["FLASH: plan"]
        Q1["PRP: plan"]
    end
    subgraph T2["Period 2"]
        direction TB
        D2["DOCS: paused"]
        F2["FLASH: execute"]
        Q2["PRP: review"]
    end
    subgraph T3["Period 3"]
        direction TB
        D3["DOCS: resume"]
        F3["FLASH: paused"]
        Q3["PRP: review"]
    end
    D1 --> D2 --> D3
    F1 --> F2 --> F3
    Q1 --> Q2 --> Q3
    classDef writer fill:#d1fae5,stroke:#047857,color:#064e3b
    class D1,F2,D3 writer
```

Illustrative only: three initiatives retain their own states. Exactly one source writer in each period; the labels identify that writer even in monochrome. PRP here is an example, not a registered or approved initiative. Read-only planning can overlap if existing laboratory admission permits it.

### Pause and switch

- Finish or safely stop source-affecting work. Publish a coherent checkpoint when authorized and verify the published revision and clean checkout. Record the verified source SHA in progress, using an earlier commit when the progress commit would otherwise have to refer to itself. If a clean, published checkpoint already suffices, use it. Include the evidence, outstanding review, job IDs and next action in the handoff.
- Before pushing, inspect the **entire** outgoing range on `platform` and verify that authorization covers every commit. If the tree is dirty or has unpublished commits that cannot be safely published, pause the work and preserve the checkout as a hold. Report the last verified published checkpoint, pending local changes or commits, and what is needed to release the hold. A local commit alone leaves the hold in place. Another plan may be discussed or reviewed read-only while the checkout is held. Defer source-writing handoff and report the switch as pending if it requires that handoff.
- Check who is writing, the checkout state and outstanding jobs before taking over. On a busy response, timeout or uncertain start, inspect the existing job by ID or check job records before retrying. Retrieve and verify its result. A running job can outlast handoff when it uses immutable inputs, isolated outputs and available capacity. Record its input revision and who retrieves the result. A job that can write source or still needs mutable checkout inputs retains the hold until it finishes or is safely stopped. These checks are coordination practices. Job and Git tools provide no checkout-wide enforcement of this agreement.

### Start or resume

Verify the selected plan revision and scope, the execution instruction, the branch, the published checkpoint, and any open job. Keep the original execution baseline fixed. Compare current HEAD with the last assessed HEAD (or establish the initial baseline on first execution). Check intervening commits for impacts on affected files, shared inputs, requirements, hardware assumptions and prior evidence. Record the assessment. If assumptions hold, continue from current HEAD. Revalidate affected checks within scope and seek revised approval for material changes in scope, risk or acceptance. Reconcile unexpected local work or divergence before proceeding.


## Completion and retirement

ChatGPT verifies each gate and required revision checkpoint before advancing; Codex returns at its assigned boundary. Stop when the approved acceptance criteria are satisfied. Record accepted results and remaining limitations in the evidence ledger. Mark the initiative completed. Build the permanent documentation suite from the approved Mermaid diagrams and accompanying prose. Reuse agreed views directly as fenced Mermaid in their owning Markdown documents, from system and context through component, interface and state views. During documentation cleanup, recover useful prior diagrams from Git and available design records; preserve distinct views with one authoritative maintained copy of each enduring view, without a separate redraw or export pipeline. Reconcile each view and its prose against actual source and evidence. Distinguish intended design, demonstrated as-built structure and behavior, qualification level and open gaps; label superseded design as historical when retained. Approval establishes the intended baseline, not proof of conformance. Verify conformance separately and use owner-approved change control for material changes to normative design. Update owning documents at accepted checkpoints where appropriate and complete the handoff before authorized retirement. Preserve stable figure IDs and record destination anchors, pinned approved plan commits and paths, and supporting evidence in progress and milestone records. Preserve unique design history in Git. Retire active records and roadmap row only after the authorized handoff; do not create duplicate active authority or archive directories.

The roadmap is a human-readable summary, not a global active-plan pointer or an authorization to execute.

## Plan template requirements

ChatGPT reads this README before creating or revising any plan. Each new or revised `PLAN.md` must include:

- An **Evidence order** section referencing AGENTS.md [Evidence order](../../AGENTS.md#evidence-order), [Plan basis](../../AGENTS.md#plan-basis) and [Execution decisions](../../AGENTS.md#execution-decisions), without copying those rules.
- Named final route milestone(s) and plan-specific examples of hazard signals and non-hazards, using the closed generic classes in AGENTS.md.
- A gate ladder applying the referenced evidence order: functional simulation → recorded timing targets → one route for hazards and resources → bounded board test as the gate's last step. Identify the plan-specific checks at each gate and final-route margin closure; reference the shared rule instead of repeating it for every row.
- A reference to the [execution history conventions](#execution-history), including the 20 KB PROGRESS.md limit.

## Execution history

At execution entry, move dated planning entries from `PROGRESS.md` to append-only `HISTORY.md` beside it. Preserve dates and references. Keep the approved plan identity, approval reference, current disposition, open jobs, blockers, next action and links to history in `PROGRESS.md`. Read history when a decision is questioned. Leave historical sections of the approved plan in place.

The authoritative checkpoint discipline is [AGENTS.md — Completion and documentation](../../AGENTS.md#completion-and-documentation). Apply it when maintaining these records:

| Record | Responsibility |
| --- | --- |
| `PROGRESS.md` | Current approval, state and handoff; concise Next action and one-line accepted-rung summaries; 20 KB rollover threshold. |
| `HISTORY.md` | Dated completed-rung and rolled-over history. |
| [docs/EVIDENCE.md](../../docs/EVIDENCE.md) | Consolidated tooling, infrastructure, deployment and lasting milestone evidence; never put those operational records in a plan's PROGRESS.md. |
