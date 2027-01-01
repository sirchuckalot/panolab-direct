# PanoLab specifications and owner directives

This directory is the canonical repository home for preserved owner-supplied
requirements, architecture specifications, and engineering execution directives.
The original text documents are retained verbatim under stable repository
filenames; filename changes do not change their contents or authority.
One correction by the owner, January 1, 2027: the application Ethernet stream is 32 bits wide in
the PMC, Application and Virtual I/O specifications, not 8. Each of them carries a note.

Read [AGENTS.md](../AGENTS.md) for the binding engineering process,
[architecture](../docs/ARCHITECTURE.md) for the actual system structure,
[operations](../docs/GETTING_STARTED.md) for current procedures, and
[the engineering milestone ledger](../docs/EVIDENCE.md) for verified results
and outstanding qualifications. This index is navigation and provenance, not
a replacement for those owners or an independent authorization to execute work.

## Platform and architecture

| Document | Role and applicability |
| --- | --- |
| [Virtual I/O plan](VIRTUAL_IO_PLAN.md) | Current work on the [roadmap](../ROADMAP.md). |
| [PanoLab Direct v1.0 — original owner input](PANOLAB_DIRECT_owner_input_v1_0.txt) | Original platform direction; retain unchanged. |
| [PanoLab Direct v1.0 — system specification](PANOLAB_DIRECT_v1_0.txt) | Concise CPU-less laboratory baseline, distinct from the original owner input. |
| [Source and project architecture](PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md) | Existing normative source ownership, dependencies, provenance and licensing standard. |
| [Zero-trust native MCP architecture v1.0](PANOLAB_DIRECT_ZERO_TRUST_NATIVE_MCP_ARCHITECTURE_V1_0_FINAL_DRAFT.txt) | Preserved design draft; current deployed architecture and binding policy take precedence for operations. |
| [PMC minimal hardware architecture v1.0](PANOLAB_PMC_MINIMAL_HARDWARE_ARCHITECTURE_V1_0_FINAL.txt) | Original owner PMC requirements. |
| [PMC implementation contract](PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) | Governs implemented PMC interfaces. |
| [Application minimal integration architecture v1.0](PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) | Original owner application integration requirements. |
| [Host interface minimal software architecture v1.0](PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt) | Original owner host interface requirements. |
| [Virtual I/O minimal peripheral integration architecture v1.0](PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) | Original owner virtual peripheral integration requirements. |
| [PRP minimal physical integration architecture v1.0](PANOLAB_REFERENCE_PLATFORM_V1_0.txt) | Owner-directed PRP implementation and acceptance specification. |
| [Boot and recovery standard](PANOLAB_RESCUE_V1.md) | Normative specification for Anchor; Rescue remains frozen historical engineering. |

## Historical roadmaps and plans

**History, not direction.** These are kept unchanged to look things up. They no longer decide what is worked on. The only
roadmap is [ROADMAP.md](../ROADMAP.md). Where a status below says "governing", "latest" or "active", it means at that time.

| Document | Status / scope |
| --- | --- |
| [Anchor product finalization directive](PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt) | Preserved original owner direction; Anchor implementation is paused pending separate authorization. |
| [PMC trusted-component rebaseline](PANOLAB_PMC_TRUSTED_COMPONENT_REBASELINE_DIRECTIVE.txt) | Preserved owner directive; consult PMC evidence and policy for actual accepted work and remaining audit obligations. |
| [PRP gate and revision execution plan v1.0](PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt) | Owner-adopted PRP roadmap; PRP development is paused during the native programming objective. |
| [Native openFPGALoader implementation and engineering execution plan v1.0](PANOLAB_OPENFPGALOADER_EXECUTION_PLAN_V1_0.txt) | Preserved governing project roadmap, OFL-A through OFL-J; consult the ledger for actual acceptance and limitations. |
| [Native openFPGALoader minimal additive source reconciliation v1.0](PANOLAB_OPENFPGALOADER_SOURCE_RECONCILIATION_V1_0.txt) | Completed OFL-H-R3 corrective directive; retained for provenance, not for re-execution. |
| [Toolchain integration and complete physical qualification v1.0](PANOLAB_TOOLCHAIN_INTEGRATION_DIRECTIVE_V1_0.txt) | Superseded by v1.1 for the proposed system-integration phase; retained verbatim as history. |
| [Toolchain integration and complete physical qualification v1.1](PANOLAB_TOOLCHAIN_INTEGRATION_DIRECTIVE_V1_1.txt) | Latest preserved directive for OFL-H-R4 through H-R6, including separate `toolchain-integration` branch admission. Not evidence of completed integration, deployment, physical qualification, or additional authorization. |

## Historical supporting references

- [Laboratory milestone 1](LAB_MILESTONE_1.md)
- [Rescue upstream adoption review](PANOLAB_RESCUE_UPSTREAM_ADOPTION_REVIEW.md)

## Revision and branch boundaries

The preserved native openFPGALoader physical qualification checkpoint is
[`e53e06f1d9c103161a22617fc37904a756b51688`](https://github.com/sirchuckalot/panolab-direct/commit/e53e06f1d9c103161a22617fc37904a756b51688)
on `openfpgaloader-pano-g2-rev-b`. The subsequent document-preservation commit
adds only original specifications and this index; it does not modify the
qualified implementation or establish a new physical qualification.

Toolchain integration v1.1 explicitly names that original checkpoint as its
required branch base. The later documentation-only descendant is not a silent
replacement for that instruction. At actual branch admission, reconcile the
owner's selected branch base and current policy, and obtain explicit approval
if the required parent must change. Preserve the original documents and
qualification checkpoint. The archive itself neither creates
`toolchain-integration` nor authorizes a merge into `development` or `main`.

Always use the applicable current owner direction, binding policy, and
published qualification evidence before starting or resuming engineering.
A preserved plan is not blanket authority to reopen a completed gate,
perform physical mutation, alter security or deployment, or resume a paused
project. Keep superseded documents unchanged; publish coherent revised
directives separately when approved. Do not archive private credentials,
flash acquisitions, transient logs, generated binaries or copied source trees
here.
