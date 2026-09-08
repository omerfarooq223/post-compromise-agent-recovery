# EXT1 External-Baseline Audit — MemoRepair

**Candidate:** *MEMOREPAIR: Barrier-First Cascade Repair in Agentic Memory*,
Zhao, Dai, Kou, and Xiu, arXiv:2605.07242v1, 8 May 2026.  
**Audit date:** 8 September 2026, before Benchmark-v0.2 results.  
**Decision:** `BLOCKED_NO_REPRODUCIBLE_IMPLEMENTATION`.

## Compatibility audit

- **Threat model:** a diagnosed deletion, correction, or interface migration
  invalidates a root; durable descendants may continue serving stale support.
  This is closely related to post-compromise descendant-state recovery.
- **State representation:** a directed provenance graph over durable summaries,
  cached outputs, skills, and procedures, with influence and semantic edges.
- **Provenance assumption:** affected scope is reachability through complete
  influence provenance. The paper explicitly identifies missing influence edges
  as the principal limitation; its ablation reports substantial leak after even
  small edge-drop rates.
- **Repair semantics:** withdraw the affected cascade first, construct successors
  from retained valid support and staged repaired predecessors, then republish
  only validated predecessor-closed successors.
- **Selection:** fixed-lambda scalarized repair utility minus cost, solved as a
  maximum-weight predecessor-closure/min-cut problem.
- **Required privileged information:** complete influence provenance for the
  paper's guarantee, plus candidate executability, predecessor requirements,
  repair utility/cost, and a validation oracle.
- **Datasets/environments:** ToolBench via StableToolBench and MemoryArena;
  deletion, correction, and migration events.
- **Implementation and license:** the primary arXiv record and paper expose no
  official code or reproducible artifact link. A targeted repository search did
  not locate an author implementation. Consequently code license, exact data
  transformations, selector inputs, validation implementation, and end-to-end
  reproduction procedure cannot be verified.

## Scientific classification

A faithful direct reproduction cannot presently satisfy the repository's
implementation, license, and reproducibility gates. Reimplementing the paper
from its mathematical description would be a substantial new implementation,
not a direct reproduction.

If official code later becomes available, a complete-provenance MemoRepair
reference could be audited as a clearly labelled contextual/oracle-style prior-
work reference. It must not receive hidden P25/P60 edges while being presented as
an incomplete-provenance deployable competitor. Any adapted incomplete-
provenance version would need a separate, predeclared missing-edge policy and
would be labelled `ADAPTED PRIOR-WORK BASELINE`, never direct reproduction.

EXT1 remains outside the 2,268-cell core. This publication-strengthening item
does not block execution of the already-frozen core after its semantic/runtime
and Git-freeze gates pass.
