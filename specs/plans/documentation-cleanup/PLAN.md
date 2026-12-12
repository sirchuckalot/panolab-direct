# Documentation consolidation

Plan ID: documentation-cleanup
Draft revision: 1

## Objective
Consolidate the existing documentation into a clear, current, visual and traceable engineering suite.

## Scope and inputs
Use the completed December audit and reviewed consolidation proposal to define the seven permanent specifications, architecture diagrams, operations guide, component documentation, evidence preservation, exact-content renames and retirement through Git history. Recover and reuse agreed engineering diagrams and prose from prior design records and Git where available, verifying current applicability and distinguishing intended design from demonstrated implementation. Reconcile the plan registry with the new suite. Preserve frozen sources and applicable requirements. No functional or infrastructure development.

## Decisions and open questions
The consolidation approach is proposed; exact requirement mapping, file dispositions, allowed paths, acceptance tests and publication boundaries require a complete plan and owner approval.

## Engineering diagrams
Keep plan-specific figures inline as Mermaid. For each, identify the stable figure ID, caption, classification, applicable requirements and text equivalent. Classify as exploratory/alternatives, existing/verified as-is (cite evidence and qualification level), intended/normative (define required responsibilities, interfaces, directions, conditions and lifecycle transitions), or illustrative. Reconcile normative figures with prose and acceptance before approval. The approved Git revision locks them together. Diagrams are pending planning; no new architecture has been selected by this template.

## Gates and revisions
Develop the reviewed stage sequence into bounded revisions with inputs, permitted changes, evidence, acceptance, checkpoints and stopping conditions. No execution authority yet.

## Acceptance, publication and stopping conditions
Define traceability, link/anchor checks, diagram review, regression checks, Git lineage and clean committed milestone acceptance. Hold implementation publication until explicitly authorized. No deviations without owner approval.
